"""Publish observations while a single QSNO scenario runs."""

import json
import threading
import time


EVENT_PREFIX = "QSNO_EVENT "
REPORT_PREFIX = "QSNO_REPORT "


class LiveTrace:
    def __init__(self, directory, read_events):
        self.started_ns = time.monotonic_ns()
        self.directory = directory
        self.read_events = read_events
        self.offsets = {"iot": 0, "drone": 0}
        self.acknowledged = set()
        self.stopped = threading.Event()
        self.watcher = threading.Thread(target=self.watch)
        self.lock = threading.Lock()

    def __enter__(self):
        self.watcher.start()
        return self

    def __exit__(self, *exc):
        self.stopped.set()
        self.watcher.join()

    def publish(self, target, kind, at=None, **details):
        if at is None:
            at = time.monotonic_ns()
        record = dict(details, target_id=target, kind=kind, elapsed_ms=(at - self.started_ns) / 1e6)
        with self.lock:
            print(EVENT_PREFIX + json.dumps(record), flush=True)

    def inputs(self, target, lines):
        for line in lines:
            event = json.loads(line)
            self.publish(target, "input", event_id=event["event_id"], severity=event["severity"],
                         battery_pct=event.get("battery_pct"), network=event.get("network"), source=event.get("source"))
            yield line

    def decisions(self, results):
        for row in results:
            received = row["event_received_monotonic_ns"]
            self.publish(row["target_id"], "decision", received + round(row["event_to_decision_ms"] * 1e6),
                         desired_profile=row["desired_profile"], reason=row["reason"],
                         event_status=row["event_status"], policy_id=row.get("policy_id"),
                         policy_version=row["policy_version"])
            yield row

    def watch(self):
        while not self.stopped.wait(0.05):
            self.read_helpers()
        self.read_helpers()

    def read_helpers(self):
        for target, offset in self.offsets.items():
            path = self.directory / (target + "-events.jsonl")
            try:
                rows = self.read_events(path)
            except FileNotFoundError:
                continue
            for row in rows[offset:]:
                kind = row["event"]
                if kind not in ("ack", "channel_opened"):
                    continue
                details = {key: row[key] for key in ("connection_id", "policy_id", "policy_version", "profile")}
                if kind == "ack":
                    identity = (target, row["connection_id"])
                    details.update(sequence=row["sequence"], first_on_connection=identity not in self.acknowledged)
                    self.acknowledged.add(identity)
                self.publish(target, kind, row["monotonic_ns"], group=row["observed_group"], **details)
            self.offsets[target] = len(rows)
