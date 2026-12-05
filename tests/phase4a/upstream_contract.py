"""Project-owned typed internal transport fixture; never external inference."""
import unittest

from gateway.events import ResponseStarted, ResponseCompleted, TextDelta, ToolCallStarted
from gateway.upstream.base import Upstream, UpstreamRequest
from gateway.upstream.contract import checked_events, ContractViolation
from gateway.upstream.lab import LabUpstream


class OwnedFixture(Upstream):
    def __init__(self, events):
        self.events = events
        self.closed = False

    def produce(self, request):
        try:
            yield from self.events
        finally:
            self.closed = True


class TypedContract(unittest.TestCase):
    def request(self):
        return UpstreamRequest(model="fixture-only", system="", messages=[], tools=[])

    def test_text_handshake_and_terminal(self):
        fixture = OwnedFixture([ResponseStarted("fixture-only", "m", "t"), TextDelta("hello"), ResponseCompleted("end_turn")])
        self.assertEqual(len(list(checked_events(fixture, self.request()))), 3)
        self.assertTrue(fixture.closed)

    def test_malformed_sequences_fail_closed_and_cleanup(self):
        start = ResponseStarted("fixture-only", "m", "t")
        for events in ([TextDelta("early")], [start], [start, start],
                       [start, ResponseCompleted("end_turn"), TextDelta("late")],
                       [start, ToolCallStarted(0, "c", "not-declared")]):
            with self.subTest(events=events):
                fixture = OwnedFixture(events)
                with self.assertRaises(ContractViolation):
                    list(checked_events(fixture, self.request()))
                self.assertTrue(fixture.closed)

    def test_cooperative_timeout(self):
        with self.assertRaises(ContractViolation):
            list(checked_events(OwnedFixture([TextDelta("late")]), self.request(), timeout=-1))

    def test_lab_adapter_qualifies_for_text(self):
        request = self.request()
        request.messages = [{"role": "user", "content": "CC-01 hello"}]
        events = list(checked_events(LabUpstream(), request))
        self.assertEqual(events[-1].type, "response_completed")
