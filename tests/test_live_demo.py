import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

if os.name == "posix":
    from demo.live import EVENT_PREFIX, REPORT_PREFIX, LiveRuns, RunBusy


@unittest.skipUnless(os.name == "posix", "La console Mininet usa il lock della VM Linux")
class LiveDemoTests(unittest.TestCase):
    def test_only_predefined_scenarios_are_accepted(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            runs = LiveRuns(root, root)
            for options in ({"scenario": "unknown", "profile": "nominal"},
                            {"scenario": "battery-drop", "profile": "degraded"},
                            {"scenario": "transition", "profile": "nominal", "command": ["other"]}):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    runs.start(options)
            with self.assertRaises(FileNotFoundError):
                runs.report("../report.json")
            self.assertIsNone(runs.snapshot()["run"])

    def test_progress_exclusive_execution_and_download(self):
        options = {"scenario": "transition", "profile": "degraded"}
        observed = {"target_id": "iot", "kind": "rule_verified", "action": "block", "elapsed_ms": 500}
        report = {"run_id": "switch-example", "status": "complete", "mode": "mininet",
                  "scenario": "transition", "network_profile": "degraded"}
        release = threading.Event()

        class FakeProcess:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            @property
            def stdout(self):
                yield EVENT_PREFIX + json.dumps(observed)
                release.wait(timeout=3)
                yield REPORT_PREFIX + json.dumps(report)

            def wait(self):
                return 0

        def wait_until(predicate):
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                if predicate():
                    return
                time.sleep(0.01)
            self.fail("La prova non ha raggiunto lo stato atteso.")

        with tempfile.TemporaryDirectory() as work, patch("demo.live.subprocess.Popen", return_value=FakeProcess()):
            root = Path(work)
            runs = LiveRuns(root, root)
            second = LiveRuns(root, root)
            run_id = runs.start(options)
            try:
                wait_until(lambda: runs.snapshot()["run"]["events"] == [observed])
                self.assertEqual(runs.snapshot()["run"]["status"], "running")
                with self.assertRaises(RunBusy):
                    runs.start(options)
                with self.assertRaises(RunBusy):
                    second.start(options)
                with self.assertRaises(FileNotFoundError):
                    runs.report(run_id)
            finally:
                release.set()
                wait_until(lambda: runs.snapshot()["run"]["status"] != "running")
            self.assertEqual(runs.snapshot()["run"]["status"], "complete")
            self.assertEqual(json.loads(runs.report(run_id)), report)
