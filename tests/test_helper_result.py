import json
import unittest
from copy import deepcopy

from orchestrator.helper_result import EXAMPLES, interpret_set_profile
from orchestrator.helper_status import apply_profile


class HelperResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with EXAMPLES.open(encoding="utf-8") as source:
            cls.scenarios = {s["name"]: s for s in json.load(source)["scenarios"]}

    def test_contract_examples(self):
        expected = {
            "start_classic": {"outcome": "CLASSIC_ACTIVE", "connection_id": "conn-iot-001"},
            "hybrid_success": {"outcome": "HYBRID_ACTIVE", "connection_id": "conn-iot-002"},
            "hybrid_timeout": {"outcome": "BLOCKED", "code": "timeout", "phase": "tls_handshake"},
            "hybrid_ack_timeout": {"outcome": "BLOCKED", "code": "timeout", "phase": "application_ack"},
            "stale_policy": {"outcome": "REJECTED", "code": "stale_policy"},
        }
        for name, result in expected.items():
            with self.subTest(name=name):
                case = self.scenarios[name]
                self.assertEqual(interpret_set_profile(case["request"], case["response"]), result)

    def test_no_reply_is_unknown(self):
        request = self.scenarios["hybrid_success"]["request"]
        self.assertEqual(interpret_set_profile(request, None), {"outcome": "UNKNOWN"})

    def test_readback_preserves_failure_and_uses_current_status(self):
        case = self.scenarios["hybrid_timeout"]
        cause = {"code": "connection_failed", "phase": "tcp_connect",
                 "detail": "Apertura TCP non confermata."}
        failure = dict(case["response"], error=cause)
        calls = []

        def exchange(request):
            calls.append(request["action"])
            if request["action"] == "set_profile":
                return failure
            self.assertNotEqual(request["request_id"], case["request"]["request_id"])
            return dict(request, message_type="response", ok=True, error=None,
                        duration_ms=1, state=failure["state"])

        result = apply_profile(case["request"], exchange)
        self.assertEqual(calls, ["set_profile", "get_status"])
        self.assertEqual(result, {"outcome": "BLOCKED", "source": "get_status",
                                  "original_error": cause})

    def test_failed_readback_keeps_both_diagnostics(self):
        case = self.scenarios["hybrid_timeout"]
        cause = {"code": "connection_failed", "detail": "Connessione rifiutata"}

        def exchange(request):
            if request["action"] == "set_profile":
                return dict(case["response"], error=cause)
            raise OSError("Socket non disponibile")

        result = apply_profile(case["request"], exchange)
        self.assertEqual(result, {"outcome": "UNKNOWN", "source": "get_status",
                                  "original_error": cause, "detail": "Socket non disponibile"})

    def test_unrelated_or_malformed_error_is_not_attributed_to_command(self):
        case = self.scenarios["hybrid_timeout"]
        failure = dict(case["response"], error={"code": "connection_failed"})
        for reply in (dict(failure, request_id="other"),
                      dict(failure, state=dict(failure["state"], policy_version=1)),
                      dict(failure, error={"code": 42})):
            with self.subTest(reply=reply):
                result = apply_profile(case["request"], lambda request: reply)
                self.assertEqual(result, {"outcome": "UNKNOWN", "source": "get_status"})

    def test_wrong_request_or_incomplete_evidence_is_unknown(self):
        case = self.scenarios["hybrid_success"]
        for location, key, value in [
            ("response", "request_id", "other"),
            ("state", "policy_version", 1),
            ("state", "observed_group", "X25519"),
            ("state", "application_ack", False),
            ("state", "certificate_ok", False),
            ("state", "connection_id", None),
        ]:
            with self.subTest(key=key):
                response = deepcopy(case["response"])
                target = response if location == "response" else response["state"]
                target[key] = value
                self.assertEqual(interpret_set_profile(case["request"], response), {"outcome": "UNKNOWN"})
