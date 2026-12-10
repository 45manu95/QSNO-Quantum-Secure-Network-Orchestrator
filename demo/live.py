"""Run the project's predefined defensive Mininet checks from the local demo."""

import fcntl
import json
import re
import secrets
import subprocess
import threading

from crypto.live_events import EVENT_PREFIX, REPORT_PREFIX


SCENARIOS = ("transition", "battery-drop", "hybrid-unavailable", "ids-alert", "hybrid-recovery")
PROFILES = ("nominal", "degraded")
RUN_ID = re.compile(r"[0-9a-f]{16}")


class RunBusy(RuntimeError):
    pass


class LiveRuns:
    def __init__(self, repo, lab):
        self.repo = repo
        self.lab = lab
        self.results = lab / "results" / "web-mininet"
        self.results.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.lock = threading.Lock()
        self.current = None

    def snapshot(self):
        with self.lock:
            if self.current is None:
                return {"available": True, "run": None}
            result = dict(self.current, events=self.current["events"].copy())
        result["events"].sort(key=lambda row: row["elapsed_ms"])
        return {"available": True, "run": result}

    def start(self, options):
        if not isinstance(options, dict) or set(options) != {"scenario", "profile"}:
            raise ValueError("Scegli uno scenario e una condizione di rete.")
        scenario, profile = options["scenario"], options["profile"]
        if scenario not in SCENARIOS or profile not in PROFILES:
            raise ValueError("Scenario o condizione di rete sconosciuti.")
        if scenario == "battery-drop" and profile != "nominal":
            raise ValueError("La prova batteria avvia il drone in rete nominale.")

        with self.lock:
            if self.current is not None and self.current["status"] == "running":
                raise RunBusy("C’è già una prova in corso.")
            guard = (self.results / ".lock").open("a")
            try:
                fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                guard.close()
                raise RunBusy("C’è già una prova Mininet avviata dalla console.") from error
            run_id = secrets.token_hex(8)
            directory = self.results / run_id
            try:
                directory.mkdir(mode=0o700)
                run = {"id": run_id, "scenario": scenario, "profile": profile, "status": "running",
                       "events": [], "report": False, "error": None}
                self.current = run
                threading.Thread(target=self.execute, args=(run, directory, guard)).start()
            except Exception:
                self.current = None
                guard.close()
                raise
        return run_id

    def report(self, run_id):
        if not RUN_ID.fullmatch(run_id):
            raise FileNotFoundError
        return (self.results / run_id / "report.json").read_bytes()

    def execute(self, run, directory, guard):
        lab = self.lab
        command = [
            "sudo", "-n", "--", "/usr/bin/timeout", "--signal=INT", "--kill-after=15s", "65s",
            "/usr/bin/python3", "-B", str(self.repo / "crypto/check_qsno_transition.py"),
            "--mode", "mininet", "--project-repo", str(self.repo), "--live-events",
            "--scenario", run["scenario"], "--profile", run["profile"],
            "--openssl-dir", str(lab / "openssl-3.5.9"), "--ca", str(lab / "tls-lab/ca.crt"),
            "--cert", str(lab / "tls-lab/server.crt"), "--key", str(lab / "tls-lab/server.key"),
            "--output", str(directory / "measurement"),
        ]
        report = None
        error = None
        completed = False
        try:
            with (directory / "launcher.log").open("x", encoding="utf-8") as log:
                with subprocess.Popen(command, cwd=self.repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                      errors="replace") as process:
                    for line in process.stdout:
                        if line.startswith(EVENT_PREFIX):
                            record = json.loads(line[len(EVENT_PREFIX):])
                            with self.lock:
                                run["events"].append(record)
                        elif line.startswith(REPORT_PREFIX):
                            report = json.loads(line[len(REPORT_PREFIX):])
                        else:
                            log.write(line)
                            if line.startswith(("Avvio rifiutato:", "sudo:")):
                                error = line.strip()[:360]
                    code = process.wait()
            if report is not None:
                (directory / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            completed = code == 0 and report is not None and (
                report.get("status"), report.get("mode"), report.get("scenario"), report.get("network_profile")
            ) == ("complete", "mininet", run["scenario"], run["profile"])
            if not completed:
                error = (report or {}).get("error") or error or "Mininet si è fermato prima di completare la prova."
        except (OSError, ValueError, subprocess.SubprocessError) as problem:
            completed, error = False, str(problem)
        finally:
            with self.lock:
                guard.close()
                run.update(status="complete" if completed else "failed", error=error,
                           report=(directory / "report.json").is_file())
