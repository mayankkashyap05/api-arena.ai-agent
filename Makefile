PYTHON ?= python3
export PYTHONPATH := src:.

install:
	@echo "No runtime dependencies. Dev/test SDKs: $(PYTHON) -m pip install -r requirements.txt"

run:
	$(PYTHON) -m gateway --port 8787

test:
	$(PYTHON) -m unittest discover -s tests -v

test-quiet:
	$(PYTHON) -m unittest discover -s tests

evidence:
	$(PYTHON) -m unittest tests.test_streaming_evidence

lint:
	$(PYTHON) -m compileall -q src tests && echo "compileall OK"
