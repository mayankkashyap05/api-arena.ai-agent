# Phase 3 gateway-lab — test results

- Executed: 2026-12-04T17:05:27Z
- Command: `PYTHONPATH=src:. python3 tests/report_gen.py`
- Environment: Debian 13, Python 3.13.18, Linux 6.1 (Arena sandbox) — NOT Windows
- **Ran 98: 98 PASS / 0 FAIL / 0 ERROR / 0 SKIP** (suite OK)

| Test | Status | Duration (s) | Detail |
|---|---|---|---|
| `tests.test_anthropic.TestAnthropicNonStream.test_d1_text_response_shape` | PASS | 0.011 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d2_system_string_and_blocks` | PASS | 0.003 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d3_tool_use_response` | PASS | 0.039 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d4_full_tool_roundtrip` | PASS | 0.04 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d5_tool_result_error_is_valid_failure` | PASS | 0.04 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d6_unknown_tool_result_rejected` | PASS | 0.001 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d7_duplicate_tool_result_rejected` | PASS | 0.042 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d8_malformed_result_rejected` | PASS | 0.04 |  |
| `tests.test_anthropic.TestAnthropicNonStream.test_d9_model_required` | PASS | 0.001 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e10_session_header_scoping` | PASS | 0.003 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e1_event_sequence` | PASS | 0.265 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e2_incremental_before_completion` | PASS | 0.266 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e3_unicode_split_boundaries` | PASS | 0.044 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e4_tool_stream_with_json_deltas` | PASS | 0.04 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e5_long_stream_over_ten_seconds` | PASS | 10.508 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e6_quiet_period_with_heartbeats` | PASS | 4.502 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e7_error_after_start` | PASS | 0.152 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e8_cancel_midstream_graceful_close` | PASS | 0.003 |  |
| `tests.test_anthropic.TestAnthropicStreaming.test_e9_client_disconnect_releases_turn` | PASS | 1.503 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x1_pinned_commit_matches` | PASS | 0.002 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x2_version_is_0_6_1` | PASS | 0.0 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x3_stream_limits_present_and_hardcoded` | PASS | 0.0 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x4_serve_is_operation_http_not_inference` | PASS | 0.0 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x5_runtime_rejects_unsupported_node` | PASS | 0.004 |  |
| `tests.test_api_anything_static.TestApiAnythingStatic.test_x6_no_arena_references` | PASS | 0.002 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b1_health_no_auth` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b2_models_requires_auth` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b3_models_ok` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b4_unknown_route_404` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b5_head_api_hello_probe` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b6_response_retrieval_not_implemented` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_b7_count_tokens_estimate` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c1_missing_credentials` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c2_wrong_bearer` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c3_correct_bearer` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c4_x_api_key_accepted` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c5_conflicting_credentials` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c6_non_bearer_scheme_rejected` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c7_failed_auth_creates_no_session` | PASS | 0.002 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_c8_token_not_in_error_bodies` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_n1_refuses_non_loopback_bind` | PASS | 0.0 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_n2_no_chunked_body_accepted` | PASS | 0.001 |  |
| `tests.test_auth_routing.TestAuthAndRouting.test_n3_body_too_large` | PASS | 0.003 |  |
| `tests.test_mcp_sdk.TestMCP.test_o1_lifecycle` | PASS | 0.024 |  |
| `tests.test_mcp_sdk.TestMCP.test_o2_tool_error_result` | PASS | 0.023 |  |
| `tests.test_mcp_sdk.TestMCP.test_o3_unknown_method_and_tool` | PASS | 0.023 |  |
| `tests.test_mcp_sdk.TestMCP.test_o4_parse_error_then_recover` | PASS | 0.022 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_anthropic_sdk_streaming` | PASS | 1.624 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_anthropic_sdk_text` | PASS | 0.017 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_anthropic_sdk_tool_use` | PASS | 0.048 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_openai_sdk_chat` | PASS | 0.337 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_openai_sdk_responses` | PASS | 0.117 |  |
| `tests.test_mcp_sdk.TestSDKConformance.test_p_openai_sdk_streaming` | PASS | 0.276 |  |
| `tests.test_openai.TestChatCompletions.test_g1_text_nonstream` | PASS | 0.002 |  |
| `tests.test_openai.TestChatCompletions.test_g2_tool_call_nonstream` | PASS | 0.04 |  |
| `tests.test_openai.TestChatCompletions.test_g3_multiple_tool_calls` | PASS | 0.076 |  |
| `tests.test_openai.TestChatCompletions.test_g4_streaming_chunks` | PASS | 0.266 |  |
| `tests.test_openai.TestChatCompletions.test_g5_unknown_tool_result_rejected` | PASS | 0.002 |  |
| `tests.test_openai.TestChatCompletions.test_h1_streaming_tool_call_argument_deltas` | PASS | 0.04 |  |
| `tests.test_openai.TestResponses.test_i1_text_nonstream` | PASS | 0.002 |  |
| `tests.test_openai.TestResponses.test_i2_function_call_items_and_distinct_ids` | PASS | 0.04 |  |
| `tests.test_openai.TestResponses.test_i3_streaming_lifecycle` | PASS | 0.265 |  |
| `tests.test_openai.TestResponses.test_i4_function_call_stream_events` | PASS | 0.039 |  |
| `tests.test_openai.TestResponses.test_i5_background_mode_rejected` | PASS | 0.001 |  |
| `tests.test_openai.TestResponses.test_i6_previous_response_id_rejected` | PASS | 0.001 |  |
| `tests.test_openai.TestResponses.test_i7_builtin_server_tools_rejected` | PASS | 0.001 |  |
| `tests.test_openai.TestResponses.test_i8_unknown_parameter_rejected` | PASS | 0.001 |  |
| `tests.test_schema_state.TestCancellation.test_m1_cancel_before_tool_result` | PASS | 0.041 |  |
| `tests.test_schema_state.TestCancellation.test_m2_cancel_unknown_turn` | PASS | 0.001 |  |
| `tests.test_schema_state.TestCancellation.test_m3_timeout_terminates_long_stream` | PASS | 2.003 |  |
| `tests.test_schema_state.TestCorrelation.test_l1_late_result_after_cancel_rejected` | PASS | 0.041 |  |
| `tests.test_schema_state.TestCorrelation.test_l2_denied_call_cannot_receive_result` | PASS | 0.041 |  |
| `tests.test_schema_state.TestCorrelation.test_l3_out_of_order_results_accepted` | PASS | 0.078 |  |
| `tests.test_schema_state.TestCorrelation.test_l4_request_ids_are_unguessable` | PASS | 0.233 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j1_valid_args` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j2_enum_violation` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j3_type_violation` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j4_missing_required` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j5_additional_property_rejected` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j6_nested_and_arrays` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j7_oversized_arguments` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j8_unknown_tool` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSchemaValidation.test_j9_invalid_tool_schema_rejected_at_load` | PASS | 0.0 |  |
| `tests.test_schema_state.TestSessionState.test_k1_two_sessions_are_isolated` | PASS | 0.079 |  |
| `tests.test_schema_state.TestSessionState.test_k2_restart_clears_state` | PASS | 0.502 |  |
| `tests.test_schema_state.TestSessionState.test_k3_unknown_session_reference` | PASS | 0.002 |  |
| `tests.test_schema_state.TestSessionState.test_k4_expiry_purges_idle_sessions` | PASS | 1.042 |  |
| `tests.test_security_network.TestNetworkBoundary.test_n4_full_suite_generates_no_external_connections` | PASS | 0.47 |  |
| `tests.test_security_network.TestNetworkBoundary.test_n5_no_hidden_provider_fallback` | PASS | 0.503 |  |
| `tests.test_security_network.TestNetworkBoundary.test_n6_no_shell_execution_surface` | PASS | 0.203 |  |
| `tests.test_security_network.TestNetworkBoundary.test_n7_session_api_does_not_expose_history` | PASS | 0.001 |  |
| `tests.test_security_network.TestNetworkBoundary.test_n8_gateway_state_is_outside_user_project_files` | PASS | 0.102 |  |
| `tests.test_security_network.TestSourceValidation.test_s1_stdlib_only_at_import_time` | PASS | 0.043 |  |
| `tests.test_security_network.TestSourceValidation.test_s2_no_arena_api_strings` | PASS | 0.002 |  |
| `tests.test_security_network.TestSourceValidation.test_s3_requirements_runtime_empty` | PASS | 0.0 |  |
| `tests.test_security_network.TestSourceValidation.test_s4_binds_loopback_only` | PASS | 0.0 |  |
| `tests.test_security_network.TestSourceValidation.test_s5_secret_redaction` | PASS | 0.0 |  |
| `tests.test_streaming_evidence.TestStreamingEvidence.test_collect` | PASS | 5.299 |  |

> A passing mock-backed test establishes gateway-protocol fidelity only. It does **not** establish Arena compatibility, and no Windows, Claude Code CLI, or Claude Desktop execution is claimed by this table.