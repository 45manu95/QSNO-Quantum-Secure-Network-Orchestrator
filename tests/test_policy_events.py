"""Controlli del responsabile A, con controller e helper sostituiti in memoria."""
import json
import unittest
from unittest.mock import Mock

from orchestrator.policy import AdaptivePolicy
from orchestrator.risk_events import process_events


PROFILES = ["CLASSIC", "HYBRID"]


class PolicyTests(unittest.TestCase):
    def test_selection_matrix(self):
        cases = [
            ("high", "CLASSIC", 15, "degraded", "HYBRID", "high_risk"),
            ("low", "HYBRID", 15, "degraded", "HYBRID", "service_minimum"),
            ("low", "CLASSIC", 29, "nominal", "CLASSIC", "low_battery"),
            ("low", "CLASSIC", 30, "nominal", "HYBRID", "default_preference"),
            ("low", "CLASSIC", 90, "degraded", "CLASSIC", "degraded_network"),
        ]
        for event, minimum, battery, network, expected, reason in cases:
            with self.subTest(event=event, minimum=minimum, battery=battery, network=network):
                result = AdaptivePolicy().decide("drone", event, minimum_profile=minimum,
                    battery_pct=battery, network=network, client_profiles=PROFILES,
                    server_profiles=PROFILES)
                self.assertEqual((result["decision"], result["desired_profile"], result["reason"]),
                                 ("REQUEST_PROFILE", expected, reason))


class EventTests(unittest.TestCase):
    def setUp(self):
        def verify(target, blocked):
            return dict(target_id=target, action="block" if blocked else "unblock",
                        status="RULE_VERIFIED", verification="flow_stats")
        self.block = Mock(side_effect=verify)
        self.send = Mock(return_value={"outcome": "UNKNOWN"})
        self.read = Mock(return_value=None)

    def events(self, entries, client=PROFILES, server=PROFILES, **options):
        lines = [json.dumps(dict(event_id=identifier, target_id=target, severity=level,
                                 source="test", timestamp="2026-11-23T10:00:00Z"))
                 for identifier, target, level in entries]
        return list(process_events(lines, "test-policy", "drone", client, server,
                                   self.block, self.send, battery=15, status_exchange=self.read, **options))

    def status(self, query, outcome, **changes):
        active = outcome == "HYBRID_ACTIVE"
        state = dict(status=outcome, policy_id="H1", policy_version=1,
                     desired_profile="HYBRID", supported_profiles=PROFILES,
                     observed_profile="HYBRID" if active else None,
                     observed_group="X25519MLKEM768" if active else None,
                     certificate_ok=active, application_ack=active,
                     connection_id="conn-drone" if active else None,
                     last_acked_seq=42 if active else None)
        state.update(changes)
        return dict(query, message_type="response", ok=True, state=state, duration_ms=1, error=None)

    def test_follow_up_reads_same_policy_until_active_without_resending(self):
        outcomes = iter(["TRANSITION", "HYBRID_ACTIVE"])
        self.read.side_effect = lambda query: self.status(query, next(outcomes))
        confirm = Mock()
        rows = self.events([("H1", "drone", "high"), ("L1", "drone", "low"),
                            ("L1", "drone", "low"), ("S1", "drone", "service_ready"),
                            ("S2", "drone", "service_ready")], confirm_block=confirm)
        self.assertEqual(rows[1]["outcome"], "TRANSITION")
        self.assertEqual(rows[2]["event_status"], "DUPLICATE")
        self.assertEqual(rows[3]["outcome"], "HYBRID_ACTIVE")
        self.assertEqual(rows[3]["helper"]["source"], "get_status")
        self.assertEqual((rows[3]["policy_id"], rows[3]["policy_version"]), ("H1", 1))
        self.assertEqual(rows[4]["event_status"], "REJECTED")
        self.block.assert_called_once_with("drone", blocked=True)
        self.send.assert_called_once()
        confirm.assert_not_called()
        queries = [call.args[0] for call in self.read.call_args_list]
        self.assertEqual([q["action"] for q in queries], ["get_status", "get_status"])
        ids = {query["request_id"] for query in queries}
        ids.add(self.send.call_args.args[0]["request_id"])
        self.assertEqual(len(ids), 3)

    def test_low_can_confirm_failure_but_only_service_ready_retries(self):
        self.send.side_effect = [{"outcome": "UNKNOWN"}, {"outcome": "HYBRID_ACTIVE"}]
        self.read.side_effect = lambda query: self.status(query, "BLOCKED")
        confirm = Mock(side_effect=self.block.side_effect)
        rows = self.events([("H1", "drone", "high"), ("L1", "drone", "low"),
                            ("S1", "drone", "service_ready")], confirm_block=confirm)
        self.assertEqual([row["outcome"] for row in rows], ["UNKNOWN", "BLOCKED", "HYBRID_ACTIVE"])
        self.assertEqual([row["policy_version"] for row in rows], [1, 1, 2])
        self.assertEqual([row["sdn_action"] for row in rows], ["block", "keep", "block"])
        self.read.assert_called_once()
        confirm.assert_called_once_with("drone", blocked=True)

    def test_service_ready_retries_only_after_confirmed_failure_and_sdn_check(self):
        self.send.side_effect = [{"outcome": "TRANSITION"}, {"outcome": "HYBRID_ACTIVE"}]
        self.read.side_effect = lambda q: self.status(q, "BLOCKED")
        confirm = Mock(side_effect=self.block.side_effect)
        rows = self.events([("H1", "drone", "high"), ("S1", "drone", "service_ready")],
                           confirm_block=confirm)
        self.assertEqual(rows[1]["outcome"], "HYBRID_ACTIVE")
        self.assertTrue(rows[1]["alarm_active"])
        self.assertEqual(rows[1]["reconciliation"]["policy_id"], "H1")
        self.assertEqual(rows[1]["reconciliation"]["outcome"], "BLOCKED")
        self.assertEqual([c.args[0]["policy_version"] for c in self.send.call_args_list], [1, 2])
        self.block.assert_called_once_with("drone", blocked=True)
        confirm.assert_called_once_with("drone", blocked=True)

    def test_failed_sdn_confirmation_keeps_recovery_available(self):
        self.read.side_effect = lambda query: self.status(query, "BLOCKED")
        self.send.side_effect = [{"outcome": "UNKNOWN"}, {"outcome": "HYBRID_ACTIVE"}]
        confirm = Mock(side_effect=[TimeoutError(), self.block.side_effect("drone", True)])
        rows = self.events([("H1", "drone", "high"), ("S1", "drone", "service_ready"),
                            ("S2", "drone", "service_ready")], confirm_block=confirm)
        self.assertEqual(rows[1]["sdn"], "UNKNOWN")
        self.assertFalse(rows[1]["helper_requested"])
        self.assertNotIn("helper", rows[1])
        self.assertEqual(rows[2]["outcome"], "HYBRID_ACTIVE")
        self.assertEqual([call.args[0]["policy_id"] for call in self.send.call_args_list], ["H1", "S2"])

    def test_unrelated_or_missing_status_does_not_authorize_retry(self):
        replies = iter([lambda q: dict(self.status(q, "BLOCKED"), run_id="other"),
                        lambda q: dict(self.status(q, "BLOCKED"), target_id="iot"),
                        lambda q: self.status(q, "BLOCKED", policy_id="other"),
                        lambda q: self.status(q, "BLOCKED", policy_version=2),
                        lambda q: dict(self.status(q, "BLOCKED"), request_id="old")])

        def read(query):
            reply = next(replies, None)
            if reply is None:
                raise TimeoutError("helper indisponibile")
            return reply(query)

        self.read.side_effect = read
        confirm = Mock()
        events = [("H1", "drone", "high")]
        events.extend((f"S{i}", "drone", "service_ready") for i in range(6))
        rows = self.events(events, confirm_block=confirm)
        self.assertEqual(self.read.call_count, 6)
        self.assertTrue(all(row["outcome"] == "UNKNOWN" and row["policy_version"] == 1
                            and row["sdn_action"] == "keep" for row in rows[1:]))
        self.send.assert_called_once()
        confirm.assert_not_called()

    def test_reset_supersedes_uncertain_hybrid_policy(self):
        self.send.side_effect = [{"outcome": "UNKNOWN"}, {"outcome": "CLASSIC_ACTIVE"}]
        rows = self.events([("H1", "drone", "high"), ("R1", "drone", "reset"),
                            ("L1", "drone", "low"), ("S1", "drone", "service_ready")],
                           confirm_block=Mock())
        self.assertEqual(rows[1]["outcome"], "CLASSIC_ACTIVE")
        self.assertEqual(rows[3]["event_status"], "REJECTED")
        self.read.assert_not_called()

    def test_unsupported_peer(self):
        for client, server, peer in [(["CLASSIC"], PROFILES, "drone"),
                                     (PROFILES, ["CLASSIC"], "server")]:
            with self.subTest(peer=peer):
                result, = self.events([("E1", "drone", "high")], client, server)
                self.assertEqual((result["outcome"], result["unsupported_by"]), ("BLOCKED", [peer]))
                self.block.assert_called_with("drone", blocked=True)
                self.send.assert_not_called()

    def test_wrong_target(self):
        result, = self.events([("E1", "ignoto", "high")])
        self.assertEqual(result["event_status"], "REJECTED")
        self.block.assert_not_called()
        self.send.assert_not_called()

    def test_duplicate_and_conflicting_id(self):
        rows = self.events([("E1", "drone", "high"), ("E1", "drone", "high"),
                            ("E1", "drone", "reset")])
        self.assertEqual([r["event_status"] for r in rows],
                         ["PROCESSED", "DUPLICATE", "EVENT_ID_CONFLICT"])
        self.block.assert_called_once_with("drone", blocked=True)
        self.send.assert_called_once()

    def test_alarm_latched_until_reset(self):
        rows = self.events([("E1", "drone", "high"), ("E2", "drone", "low"),
                            ("E3", "drone", "reset")])
        self.assertEqual([r["sdn_action"] for r in rows], ["block", "keep", "unblock"])
        self.assertEqual([r["alarm_active"] for r in rows], [True, True, False])
        self.assertEqual([r["policy_version"] for r in rows], [1, 1, 2])
        self.assertEqual(rows[0]["outcome"], "UNKNOWN")
        self.assertEqual(rows[-1]["desired_profile"], "CLASSIC")

    def test_no_helper_after_sdn_error(self):
        self.block.side_effect = OSError("controller simulato indisponibile")
        result, = self.events([("E1", "drone", "high")])
        self.assertEqual((result["sdn"], result["outcome"]), ("UNKNOWN", "UNKNOWN"))
        self.send.assert_not_called()

    def test_service_ready_requires_confirmation_of_the_existing_block(self):
        confirm = Mock(side_effect=[
            TimeoutError("regola non verificata"),
            dict(target_id="drone", action="block", status="RULE_VERIFIED", verification="flow_stats"),
        ])
        self.send.side_effect = [{"outcome": "BLOCKED"}, {"outcome": "HYBRID_ACTIVE"}]
        rows = self.events([("E1", "drone", "service_ready"), ("E2", "drone", "high"),
                            ("E3", "drone", "service_ready"), ("E3", "drone", "service_ready"),
                            ("E4", "drone", "service_ready"), ("E5", "drone", "service_ready")],
                           confirm_block=confirm)
        self.assertEqual([row["event_status"] for row in rows],
                         ["REJECTED", "PROCESSED", "PROCESSED", "DUPLICATE", "PROCESSED", "REJECTED"])
        self.assertEqual((rows[2]["sdn"], rows[2]["helper_requested"]), ("UNKNOWN", False))
        self.assertEqual((rows[4]["alarm_active"], rows[4]["outcome"]), (True, "HYBRID_ACTIVE"))
        self.block.assert_called_once_with("drone", blocked=True)
        self.assertEqual(confirm.call_count, 2)
        commands = [call.args[0] for call in self.send.call_args_list]
        self.assertEqual([(cmd["policy_version"], cmd["required_profile"]) for cmd in commands],
                         [(1, "HYBRID"), (3, "HYBRID")])
