#!/usr/bin/env python3
"""Verify the automatic QSNO transition on Mininet or with local TLS and simulated SDN."""

import argparse
import contextlib
import hashlib
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .check_mininet_tls import NODES, load_module, preflight_network, stop_owned, verify_checkout
    from . import qsno_campaign
    from .qsno_tls import PROFILES
else:
    from check_mininet_tls import NODES, load_module, preflight_network, stop_owned, verify_checkout
    import qsno_campaign
    from qsno_tls import PROFILES


LOGIC_COMMIT = "5dbb7adeeac24df06e5075ff841814b5fec8b67f"
SOURCE = Path(__file__).resolve().parent
CAPABILITIES = ("CLASSIC", "HYBRID")
NODE_LAUNCHER = """
import subprocess
import sys
from pathlib import Path

with open(sys.argv[1], "ab") as log:
    process = subprocess.Popen(sys.argv[3:], stdin=subprocess.DEVNULL,
                               stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
Path(sys.argv[2]).write_text(str(process.pid))
"""

TCP_PROBE = """
import errno
import socket

try:
    with socket.create_connection(("10.0.0.1", 4433), timeout=1.5):
        print("QSNO_CONNECTED")
except socket.timeout:
    print("QSNO_TIMEOUT")
except OSError as error:
    print("QSNO_TIMEOUT" if error.errno == errno.ETIMEDOUT else "QSNO_ERROR: " + str(error))
"""


def wait_until(check, description, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result is not None:
            return result
        time.sleep(0.05)
    raise RuntimeError("Scadenza in attesa di " + description)


def exchange(directory, request):
    path = directory / (request["target_id"] + ".sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as channel:
        channel.settimeout(2 + request.get("timeout_ms", 0) / 1000)
        channel.connect(str(path))
        channel.sendall((json.dumps(request) + "\n").encode())
        with channel.makefile("rb") as stream:
            line = stream.readline(16385)
    if not line.endswith(b"\n") or len(line) > 16384:
        raise ValueError("Risposta helper incompleta.")
    return json.loads(line)


def read_events(path):
    data = path.read_text(encoding="utf-8")
    # Only complete JSONL records can be consumed while the helper is writing.
    return [json.loads(line) for line in data.split("\n")[:-1]]


def wait_for_acks(path, profile, count, after_ns=0):
    def enough():
        acks = [event for event in read_events(path)
                if event["event"] == "ack" and event["profile"] == profile
                and event["monotonic_ns"] > after_ns]
        return acks if len(acks) >= count else None
    return wait_until(enough, f"{count} ACK {profile} in {path.name}")


def event(target, severity, policy_id, *, source="qsno-scenario", **telemetry):
    return json.dumps({"target_id": target, "severity": severity, "event_id": policy_id,
                       "source": source, "timestamp": datetime.now(timezone.utc).isoformat(),
                       **telemetry})


def verify_profile_switch(path, decision, previous_profile, new_profile):
    acks = wait_for_acks(path, new_profile, 3, decision["event_received_monotonic_ns"])
    first = acks[0]
    events = read_events(path)
    transitions = [entry for entry in events if entry["event"] == "profile_switch"]
    previous = next(entry for entry in reversed(events)
                    if entry["event"] == "ack" and entry["profile"] == previous_profile)
    if (len(transitions) != 1
        or first["source"] != "policy"
        or any(first[key] != decision[key] for key in ("run_id", "target_id", "policy_id", "policy_version"))
        or first["observed_group"] != PROFILES[new_profile.lower()]["group"]
        or previous["observed_group"] != PROFILES[previous_profile.lower()]["group"]
        or first["connection_id"] == previous["connection_id"]
        or first["sequence"] <= previous["sequence"]
        or first["monotonic_ns"] < previous["monotonic_ns"]
        or transitions[0]["previous_ack_ns"] != previous["monotonic_ns"]
        or transitions[0]["monotonic_ns"] != first["monotonic_ns"]
        or any(ack["connection_id"] != first["connection_id"] for ack in acks)):
        raise RuntimeError("I log di {} non confermano il cambio di profilo con continuità di sequenza."
                           .format(decision["target_id"]))
    return previous, first, len(acks)


def verify_continuity(path, profile, before):
    after = wait_for_acks(path, profile, 2, time.monotonic_ns())
    connection = before[0]["connection_id"]
    if (len({ack["connection_id"] for ack in before + after}) != 1
            or any(ack["observed_group"] != PROFILES[profile.lower()]["group"] for ack in before + after)
            or after[0]["sequence"] <= before[-1]["sequence"]):
        raise RuntimeError("Il client {} non ha continuato sulla stessa connessione.".format(before[0]["target_id"]))
    return {"connection_id": connection, "before": before[-1], "after": after[0]}


def verify_iot_switch(path, alarm, injected_ns, baseline_count):
    received_ns = alarm["event_received_monotonic_ns"]
    last_classic, first, count = verify_profile_switch(path, alarm, "CLASSIC", "HYBRID")
    return {"classic_acks_before_alarm": baseline_count,
            "hybrid_acks_after_alarm": count,
            "last_classic_ack": last_classic, "first_hybrid_ack": first,
            "event_received_monotonic_ns": received_ns,
            "event_to_first_hybrid_ack_ms": (first["monotonic_ns"] - received_ns) / 1e6,
            "ack_gap_ms": (first["monotonic_ns"] - last_classic["monotonic_ns"]) / 1e6,
            "injection_to_ack_ms": (first["monotonic_ns"] - injected_ns) / 1e6}


def verify_blocked_iot(alarm, call, failures):
    requests = [r for r in failures if r["target_id"] == "iot"
                and r["state"]["policy_id"] == alarm["policy_id"]
                and r["state"]["policy_version"] == alarm["policy_version"]]
    if len(requests) != 1 or requests[0]["error"]["code"] != "connection_failed":
        raise RuntimeError("L'helper non ha confermato il guasto di connessione atteso.")

    snapshot = call({"schema_version": 1, "message_type": "request", "action": "get_status",
                     "run_id": alarm["run_id"], "target_id": "iot", "request_id": uuid.uuid4().hex})
    state = snapshot["state"]
    if (snapshot.get("ok") is not True or state.get("status") != "BLOCKED"
            or state.get("desired_profile") != "HYBRID"
            or state.get("policy_id") != alarm["policy_id"]
            or state.get("policy_version") != alarm["policy_version"]
            or any(state.get(field) is not None
                   for field in ("observed_profile", "observed_group", "connection_id"))
            or state.get("certificate_ok") is not False
            or state.get("application_ack") is not False):
        raise RuntimeError("Lo stato dell'IoT non conferma che il traffico sia fermo.")
    return state


def verify_decision(report, result, target, expected_outcome, action):
    report["decisions"].append(result)
    if (result.get("target_id"), result.get("sdn"), result.get("sdn_action"),
        result.get("outcome")) != (target, "RULE_VERIFIED", action, expected_outcome):
        raise RuntimeError("Decisione non confermata: " + json.dumps(result))


def verify_battery_drop(output, drive, report):
    iot_path = output / "iot-events.jsonl"
    drone_path = output / "drone-events.jsonl"
    initial_battery, low_battery, stability_seconds = 80, 25, 10
    report["battery_test"] = {"initial_battery_pct": initial_battery, "low_battery_pct": low_battery,
                              "stability_seconds": stability_seconds}
    iot_start, = drive("iot", [event("iot", "low", "iot-start")])
    verify_decision(report, iot_start, "iot", "CLASSIC_ACTIVE", "unblock")

    def samples():
        yield event("drone", "low", "drone-start")
        for sample in ("drone-battery-low", "drone-battery-confirmed"):
            yield event("drone", "telemetry", sample, battery_pct=low_battery, network="nominal")

    drone = drive("drone", samples(), battery=initial_battery, stability_seconds=stability_seconds)
    initial = next(drone)
    verify_decision(report, initial, "drone", "HYBRID_ACTIVE", "block")
    iot_before = wait_for_acks(iot_path, "CLASSIC", 3)
    hybrid_before = wait_for_acks(drone_path, "HYBRID", 3)

    pending = next(drone)
    report["decisions"].append(pending)
    if (pending.get("event_status") != "PENDING" or pending["reason"] != "low_battery"
            or pending["desired_profile"] != "CLASSIC" or pending["sdn_action"] != "keep"
            or pending["helper_requested"] is not False or pending["policy_version"] != initial["policy_version"]
            or pending["battery_pct"] != low_battery or pending["network"] != "nominal"):
        raise RuntimeError("Il primo campione non risulta in attesa di conferma.")
    pending_ns = pending["event_received_monotonic_ns"]
    still_hybrid = wait_for_acks(drone_path, "HYBRID", 1, pending_ns)[0]
    stable_at_ns = pending_ns + stability_seconds * 1_000_000_000
    qsno_campaign.wait_for_instant(stable_at_ns)

    confirmed = next(drone)
    verify_decision(report, confirmed, "drone", "CLASSIC_ACTIVE", "unblock")
    confirmed_ns = confirmed["event_received_monotonic_ns"]
    if (confirmed_ns < stable_at_ns or confirmed["event_status"] != "PROCESSED" or confirmed["reason"] != "low_battery"
            or confirmed["battery_pct"] != low_battery or confirmed["network"] != "nominal"
            or confirmed["alarm_active"] or confirmed["policy_version"] != initial["policy_version"] + 1):
        raise RuntimeError("Il cambio non rispetta la finestra di stabilizzazione della batteria.")
    last, first, count = verify_profile_switch(drone_path, confirmed, "HYBRID", "CLASSIC")
    if (len({ack["connection_id"] for ack in (*hybrid_before, still_hybrid, last)}) != 1
            or not pending_ns < still_hybrid["monotonic_ns"] < confirmed_ns):
        raise RuntimeError("Il drone non risulta sull'ibrido durante l'attesa.")
    report["drone"] = {
        "hybrid_ack_before_first_sample": hybrid_before[-1],
        "hybrid_ack_while_pending": still_hybrid,
        "last_hybrid_ack": last,
        "first_classic_ack": first,
        "classic_acks_after_confirmation": count,
        "sample_interval_ms": (confirmed_ns - pending_ns) / 1e6,
        "event_to_first_classic_ack_ms": (first["monotonic_ns"] - confirmed_ns) / 1e6,
        "ack_gap_ms": (first["monotonic_ns"] - last["monotonic_ns"]) / 1e6,
    }
    report["iot"] = verify_continuity(iot_path, "CLASSIC", iot_before)


def verify_alarm_scenario(output, run_id, drive, call, probe, report, trace=None, detect=None,
                          restore_hybrid=None):
    paths = {target: output / (target + "-events.jsonl") for target in ("iot", "drone")}

    drone_start, = drive("drone", [event("drone", "low", "drone-start")])
    verify_decision(report, drone_start, "drone", "CLASSIC_ACTIVE", "unblock")

    def iot_events():
        yield event("iot", "low", "iot-start")
        if detect is None:
            next_event = event("iot", "high", "iot-alarm")
        else:
            observed = detect()
            report["ids_detection"] = observed
            if trace:
                trace.publish("iot", "ids_alert", observed["received_monotonic_ns"],
                              engine=observed["engine"], signature_id=observed["signature_id"],
                              event_id=observed["event_id"], marker_to_detection_ms=observed["marker_to_detection_ms"])
            next_event = event("iot", "high", observed["event_id"], source="suricata")
        report["alarm_injected_ns"] = time.monotonic_ns()
        yield next_event
        if restore_hybrid is not None:
            yield event("iot", "service_ready", "iot-hybrid-restored")

    iot = drive("iot", iot_events())
    iot_start = next(iot)
    verify_decision(report, iot_start, "iot", "CLASSIC_ACTIVE", "unblock")
    iot_before = wait_for_acks(paths["iot"], "CLASSIC", 3)
    drone_before = wait_for_acks(paths["drone"], "CLASSIC", 3)

    alarm = next(iot)
    hybrid_unavailable = report["scenario"] in ("hybrid-unavailable", "hybrid-recovery")
    verify_decision(report, alarm, "iot", "BLOCKED" if hybrid_unavailable else "HYBRID_ACTIVE", "block")
    received_ns = alarm.get("event_received_monotonic_ns")
    if (alarm.get("event_status") != "PROCESSED" or alarm.get("severity") != "high"
            or alarm.get("run_id") != run_id or type(received_ns) is not int
            or received_ns < report["alarm_injected_ns"]):
        raise RuntimeError("L'allarme elaborato non contiene un timestamp monotono valido.")

    if hybrid_unavailable:
        state = verify_blocked_iot(alarm, call, report["helper_failures"])
        blocked_ns = time.monotonic_ns()
        report["iot"] = {"classic_acks_before_alarm": len(iot_before),
                         "event_received_monotonic_ns": received_ns,
                         "first_hybrid_ack": None, "event_to_first_hybrid_ack_ms": None,
                         "final_state": state, "blocked_observed_ns": blocked_ns}
        if trace:
            trace.publish("iot", "state_observed", blocked_ns, state=state["status"],
                          desired_profile=state["desired_profile"], policy_id=state["policy_id"],
                          policy_version=state["policy_version"])
    else:
        report["iot"] = verify_iot_switch(paths["iot"], alarm, report["alarm_injected_ns"],
                                          len(iot_before))
        if detect is not None:
            detection = report["ids_detection"]
            if alarm["event_id"] != detection["event_id"]:
                raise RuntimeError("La policy non corrisponde all'avviso Suricata osservato.")
            first = report["iot"]["first_hybrid_ack"]["monotonic_ns"]
            detection["detection_to_first_hybrid_ack_ms"] = (first - detection["received_monotonic_ns"]) / 1e6

    if probe is not None:
        report["iot_classic_probe"] = probe()
        if not report["iot_classic_probe"]["verified"]:
            raise RuntimeError("Il nuovo tentativo TCP classico dell'IoT non risulta bloccato.")
    # Observe the drone after the IoT outcome and the optional blocked-port check.
    report["drone"] = verify_continuity(paths["drone"], "CLASSIC", drone_before)
    if hybrid_unavailable:
        events = read_events(paths["iot"])
        if any(entry["event"] == "profile_switch" or
               (entry["event"] == "ack" and
                (entry["profile"] == "HYBRID" or entry["monotonic_ns"] >= blocked_ns))
               for entry in events):
            raise RuntimeError("L'IoT ha ricevuto ACK incompatibili con il blocco atteso.")
        if restore_hybrid is not None:
            outage = report["iot"]
            drone_during_outage = report["drone"]["after"]
            ready_ns = restore_hybrid()
            if trace:
                trace.publish("iot", "service_ready", ready_ns, profile="HYBRID")
            retry = next(iot)
            verify_decision(report, retry, "iot", "HYBRID_ACTIVE", "block")
            if (retry["severity"] != "service_ready" or not retry["alarm_active"]
                    or retry["policy_version"] != alarm["policy_version"] + 1):
                raise RuntimeError("Il nuovo tentativo non è legato alla policy di rischio attiva.")

            restored = verify_iot_switch(paths["iot"], retry, ready_ns, len(iot_before))
            first = restored["first_hybrid_ack"]
            retry_ns = retry["event_received_monotonic_ns"]
            if (not blocked_ns < drone_during_outage["monotonic_ns"] < ready_ns <= retry_ns < first["monotonic_ns"]
                    or retry["helper"].get("connection_id") != first["connection_id"]
                    or restored["last_classic_ack"]["monotonic_ns"] >= blocked_ns):
                raise RuntimeError("Tempi o connessioni incompatibili con il ripristino atteso.")

            recovery = {"blocked_state": outage["final_state"], "blocked_observed_monotonic_ns": blocked_ns,
                        "drone_ack_during_outage": drone_during_outage, "service_ready_monotonic_ns": ready_ns,
                        "retry_event_received_monotonic_ns": retry_ns, "first_hybrid_ack": first,
                        "blocked_to_first_hybrid_ack_ms": (first["monotonic_ns"] - blocked_ns) / 1e6,
                        "ready_to_first_hybrid_ack_ms": restored["injection_to_ack_ms"],
                        "retry_to_first_hybrid_ack_ms": restored["event_to_first_hybrid_ack_ms"]}
            report["recovery"] = recovery
            report["iot"] = restored
            if probe is not None:
                after = probe()
                recovery["classic_probe_after"] = after
                if (not after["verified"] or
                        after["drop_packets_before"] < report["iot_classic_probe"]["drop_packets_after"]):
                    raise RuntimeError("Il contatore della regola non conferma il blocco dopo il ripristino.")
            report["drone"] = verify_continuity(paths["drone"], "CLASSIC", drone_before)
            if any(row["event"] == "ack" and row["connection_id"] != report["drone"]["connection_id"]
                   for row in read_events(paths["drone"])):
                raise RuntimeError("Il drone ha cambiato connessione durante la prova di ripristino.")


def launch(args, log, node=None):
    start = subprocess.Popen if node is None else node.popen
    with log.open("wb") as stream:
        return start(args, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                     **({"start_new_session": True} if node is None else {}))


def stop_node_helper(pid_path, token):
    if not pid_path.exists():
        return
    pid = int(pid_path.read_text())
    cmdline = Path(f"/proc/{pid}/cmdline")

    def owned():
        try:
            return os.fsencode(token) in cmdline.read_bytes().split(b"\x00")
        except FileNotFoundError:
            return False

    if not owned():
        return
    if os.getpgid(pid) != pid:
        raise RuntimeError(f"Il processo {pid} non ha un gruppo proprio.")
    os.killpg(pid, signal.SIGINT)
    try:
        wait_until(lambda: True if not owned() else None, f"chiusura helper {pid}", 4)
    except RuntimeError:
        if owned():
            os.killpg(pid, signal.SIGKILL)
        wait_until(lambda: True if not owned() else None, f"arresto helper {pid}", 2)


def inline_python(source):
    # Keep a single shell input line so Mininet does not return continuation prompts.
    return [sys.executable, "-B", "-c", f"exec({source!r})"]


def start_helper(node, argv, socket_path, log, stack):
    if node is None:
        stack.callback(stop_owned, launch(argv, log))
        return
    # Start from the host shell to inherit its CPU group, including on Mininet
    # versions whose mnexec -g rejects underscores in CPULimitedHost names.
    pid_file = log.with_suffix(".pid")
    stack.callback(stop_node_helper, pid_file, str(socket_path))
    command = [*inline_python(NODE_LAUNCHER), str(log), str(pid_file), *argv]
    result = node.cmd(shlex.join(command))
    if not pid_file.is_file():
        raise RuntimeError("Avvio helper fallito in {}: {}".format(node.name, result.strip()))


def server_port(log):
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("READY "):
            return int(line.rsplit(":", 1)[1])
    return None


def run_components(args, output, binary, risk_events, helper_status, report, stack, network=None, sdn=None,
                   trace=None):
    host = NODES["h_server"] if network is not None else "127.0.0.1"
    base = Path("/run/qsno") if network is not None else Path("/tmp")
    if network is not None:
        base.mkdir(mode=0o755, exist_ok=True)
        if base.is_symlink() or base.stat().st_uid != 0 or base.stat().st_mode & 0o022:
            raise RuntimeError("La directory /run/qsno deve essere amministrata da root.")
    directory = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="switch-", dir=str(base))))
    run_id = directory.name
    report["run_id"] = run_id
    def start_server(name, port):
        log = output / (name + "-server.log")
        node = network.get("h_server") if network is not None else None
        argv = [str(binary), "serve", PROFILES[name]["group"], host, str(port), str(args.cert), str(args.key)]
        stack.callback(stop_owned, launch(argv, log, node))
        return wait_until(lambda: server_port(log), "avvio del server " + name)

    ports = {}
    reserved = None
    for name, profile in PROFILES.items():
        port = profile["port"] if network is not None else 0
        if name == "hybrid" and args.scenario in ("hybrid-unavailable", "hybrid-recovery"):
            if network is None:
                reserved = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
                reserved.bind((host, 0))
                port = reserved.getsockname()[1]
            ports[name] = port
        else:
            ports[name] = start_server(name, port)

    def restore_hybrid():
        if reserved is not None:
            reserved.close()
        if start_server("hybrid", ports["hybrid"]) != ports["hybrid"]:
            raise RuntimeError("Il servizio ibrido è ripartito sulla porta sbagliata.")
        return time.monotonic_ns()

    targets = (args.target,) if args.strategy else ("iot", "drone")
    for target in targets:
        path = directory / (target + ".sock")
        node = network.get("h_" + target) if network is not None else None
        argv = [sys.executable, "-B", str(SOURCE / "qsno_helper.py"), str(path),
                "--run-id", run_id, "--target-id", target, "--host", host, "--server-name", args.server_name,
                "--tls-worker", str(binary), "--ca", str(args.ca), "--classic-port", str(ports["classic"]),
                "--hybrid-port", str(ports["hybrid"]), "--events", str(output / (target + "-events.jsonl"))]
        if args.strategy:
            argv += ["--message-bytes", str(qsno_campaign.MESSAGE_BYTES),
                     "--interval-ms", str(qsno_campaign.INTERVAL_MS)]
        helper_log = output / (target + "-helper.log")
        start_helper(node, argv, path, helper_log, stack)
        wait_until(lambda: True if path.is_socket() and "In ascolto:" in
                   helper_log.read_text(encoding="utf-8") else None, "avvio dell'helper " + target)

    def call(request):
        if network is not None:
            response = helper_status.exchange_helper(request)
        else:
            response = exchange(directory, request)
        if request["action"] == "set_profile" and response.get("ok") is False:
            report["helper_failures"].append(response)
        return response

    def send(command):
        return helper_status.apply_profile(command, call)

    def block(target, blocked):
        if sdn is None:
            return {"target_id": target, "action": "block" if blocked else "unblock",
                    "status": "RULE_VERIFIED", "verification": "flow_stats", "simulated": True}
        # A failed verification can leave a newly installed flow behind.
        if blocked:
            stack.callback(sdn.set_classic_block, target, False)
        rule = sdn.set_classic_block(target, blocked)
        if trace and rule["status"] == "RULE_VERIFIED":
            trace.publish(target, "rule_verified", action=rule["action"])
        return rule

    def confirm_block(target, blocked):
        return sdn.confirm_classic_block(target, blocked) if sdn is not None else block(target, blocked)

    def packet_count():
        cookie = sdn.CLIENTS["iot"]["cookie"]
        flow, = [rule for rule in sdn.get_switch_flows() if rule.get("cookie") == cookie]
        return flow["packet_count"]

    def probe():
        before = packet_count()
        argv = ["timeout", "4s", *inline_python(TCP_PROBE)]
        result = network.get("h_iot").cmd(shlex.join(argv)).strip()
        after = packet_count()
        return {"result": result, "drop_packets_before": before, "drop_packets_after": after,
                "verified": result == "QSNO_TIMEOUT" and after > before}

    def drive(target, events, *, battery=25, **options):
        lines = trace.inputs(target, events) if trace else events
        results = risk_events.process_events(lines, run_id, target, CAPABILITIES, CAPABILITIES,
                                             block, send, battery=battery, network=args.profile,
                                             confirm_block=confirm_block, **options)
        return trace.decisions(results) if trace else results

    detect = None
    if args.scenario == "ids-alert":
        if __package__:
            from .suricata_ids import DESTINATION, PORT, SEND_DATAGRAM, LabSensor
        else:
            from suricata_ids import DESTINATION, PORT, SEND_DATAGRAM, LabSensor
        iot = network.get("h_iot")
        _, switch_interface = next(iter(iot.connectionsTo(network.get("s1"))))
        sensor = LabSensor(SOURCE.parent, output, switch_interface.name, stop_owned, stack)

        def send_datagram(payload):
            command = [*inline_python(SEND_DATAGRAM), DESTINATION, str(PORT), payload]
            if iot.cmd(shlex.join(command)).strip() != "QSNO_LAB_DATAGRAM_SENT":
                raise RuntimeError("Invio del datagramma di laboratorio non confermato.")

        def detect():
            return sensor.trial(send_datagram)

    if args.strategy:
        qsno_campaign.run_cell(args, run_id, risk_events.process_events, event, block, send, read_events, report)
    elif args.scenario == "battery-drop":
        verify_battery_drop(output, drive, report)
    else:
        verify_alarm_scenario(output, run_id, drive, call, probe if network is not None else None, report, trace,
                              detect, restore_hybrid if args.scenario == "hybrid-recovery" else None)


def run(args):
    if args.live_events:
        if __package__:
            from .live_events import LiveTrace, REPORT_PREFIX
        else:
            from live_events import LiveTrace, REPORT_PREFIX
    for name in ("project_repo", "logic_repo", "network_repo", "openssl_dir", "ca", "cert", "key", "output"):
        path = getattr(args, name)
        if path is not None:
            setattr(args, name, path.expanduser().resolve())
    integrated = args.project_repo is not None
    if integrated:
        if args.project_repo != SOURCE.parent:
            raise RuntimeError("Esegui il runner dalla copia indicata con --project-repo.")
        args.logic_repo = args.network_repo = args.project_repo
    logic_commit = verify_checkout(args.logic_repo, LOGIC_COMMIT, allow_descendant=integrated)
    real = args.mode == "mininet"
    network_commit = preflight_network(args.network_repo, args.output, allow_descendant=integrated) if real else None
    for path in (args.ca, args.cert, args.key, args.openssl_dir / "bin/openssl"):
        if not path.is_file():
            raise RuntimeError("File richiesto assente: " + str(path))
    args.output.mkdir(parents=True, mode=0o700)
    binary = args.output / "tls-stream"
    report = {"mode": args.mode, "scenario": args.scenario, "sdn": "ryu_openflow" if real else "simulated",
              "network_commit": network_commit, "network_profile": args.profile if real else None,
              "logic_commit": logic_commit, "decisions": [], "helper_failures": [], "status": "failed"}
    if integrated:
        report["project_commit"] = logic_commit
    if args.strategy:
        report.update(strategy=args.strategy, target_id=args.target)

    try:
        sources = ("check_qsno_transition.py", "check_mininet_tls.py", "qsno_helper.py",
                   "tls_channel.py", "tls_stream_demo.c", "qsno_tls.py", "qsno_campaign.py")
        if args.live_events:
            sources += ("live_events.py",)
        if args.scenario == "ids-alert":
            sources += ("suricata_ids.py",)
        report["source_sha256"] = {
            name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() for name in sources
        }
        if args.scenario == "ids-alert":
            files = ("configs/suricata/qsno.yaml", "configs/suricata/qsno.rules")
            report["ids_config_sha256"] = {
                name: hashlib.sha256((SOURCE.parent / name).read_bytes()).hexdigest() for name in files
            }
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-pthread",
                        "-I" + str(args.openssl_dir / "include"), str(SOURCE / "tls_stream_demo.c"),
                        "-L" + str(args.openssl_dir / "lib"), "-Wl,-rpath," + str(args.openssl_dir / "lib"),
                        "-lssl", "-lcrypto", "-o", str(binary)], check=True, timeout=30)
        report["openssl"] = subprocess.check_output([str(args.openssl_dir / "bin/openssl"), "version"],
                                                     text=True, timeout=5).strip()
        sys.path.insert(0, str(args.logic_repo))
        from orchestrator import helper_status, risk_events
        with contextlib.ExitStack() as stack:
            trace = stack.enter_context(LiveTrace(args.output, read_events)) if args.live_events else None
            if real:
                from mininet.net import Mininet
                from mininet.node import RemoteController
                topology = load_module("qsno_topology_transition", args.network_repo / "topology/qsno_topology.py")
                sdn = load_module("qsno_sdn_transition", args.network_repo / "controller/sdn_client.py")
                network = Mininet(topo=topology.QsnoTopology(profile=args.profile), controller=None, build=False)
                stack.callback(network.stop)
                network.addController("c0", controller=RemoteController, ip="127.0.0.1", port=6653)
                network.build()
                network.start()
                for name, address in NODES.items():
                    if network.get(name).IP() != address:
                        raise RuntimeError("Indirizzo inatteso per " + name)

                def flows_ready():
                    try:
                        return sdn.get_switch_flows()
                    except (OSError, ValueError, RuntimeError):
                        return None
                flows = wait_until(flows_ready, "connessione dello switch a Ryu")
                cookies = {client["cookie"] for client in sdn.CLIENTS.values()}
                if any(rule.get("cookie") in cookies for rule in flows):
                    raise RuntimeError("Sono già presenti regole QSNO. Usare uno switch pulito.")
            else:
                network = sdn = None
            run_components(args, args.output, binary, risk_events, helper_status, report, stack, network, sdn, trace)
        report["status"] = "complete"
    except (Exception, KeyboardInterrupt) as error:
        report["error"] = str(error) or type(error).__name__
        print(report["error"], file=sys.stderr)
    finally:
        (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if args.live_events:
            print(REPORT_PREFIX + json.dumps(report), flush=True)
    print("{} ({}): {}".format(report["status"], report["sdn"], args.output / "report.json"))
    return 0 if report["status"] == "complete" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("loopback", "mininet"), required=True)
    parser.add_argument("--scenario", choices=("transition", "hybrid-unavailable", "battery-drop", "ids-alert",
                                               "hybrid-recovery"),
                        default="transition")
    parser.add_argument("--strategy", choices=qsno_campaign.STRATEGIES)
    parser.add_argument("--target", choices=qsno_campaign.TARGETS, default="iot")
    parser.add_argument("--live-events", action="store_true", help="Pubblica gli eventi osservati durante una prova.")
    parser.add_argument("--matrix", action="store_true", help="Esegue tutte le combinazioni della campagna.")
    parser.add_argument("--repeats", type=int, default=1, help="Ripetizioni per combinazione della matrice.")
    parser.add_argument("--seed", type=int, default=20261204, help="Seed per l'ordine della matrice.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--project-repo", type=Path, help="Copia Git integrata con rete, logica e crittografia.")
    source.add_argument("--logic-repo", type=Path, help="Copia separata della logica per i collaudi precedenti.")
    parser.add_argument("--network-repo", type=Path)
    parser.add_argument("--openssl-dir", type=Path, required=True)
    parser.add_argument("--ca", type=Path, required=True)
    parser.add_argument("--cert", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--server-name", default="qsno-server")
    parser.add_argument("--profile", choices=("nominal", "degraded"), default="nominal")
    args = parser.parse_args()
    if sys.platform == "darwin" and sys.version_info < (3, 10):
        parser.error("Su macOS usa Python 3.10 o successivo per confrontare i tempi dei due processi.")
    if args.project_repo is not None and args.network_repo is not None:
        parser.error("--project-repo include già la rete.")
    if args.mode == "mininet" and args.project_repo is None and args.network_repo is None:
        parser.error("Mininet richiede --project-repo oppure --logic-repo e --network-repo.")
    if args.matrix and args.strategy:
        parser.error("--matrix include tutte le strategie.")
    if args.live_events and (args.matrix or args.strategy):
        parser.error("--live-events richiede un singolo scenario funzionale.")
    if (args.matrix or args.strategy) and args.scenario != "transition":
        parser.error("La campagna richiede --scenario transition.")
    if args.scenario == "battery-drop" and args.profile != "nominal":
        parser.error("Lo scenario batteria richiede la rete nominale per avviare il drone sull'ibrido.")
    if args.scenario == "ids-alert" and (args.mode != "mininet" or args.project_repo is None):
        parser.error("Lo scenario Suricata richiede la rete Mininet e la copia integrata del progetto.")
    if args.repeats < 1:
        parser.error("Sono richieste almeno una ripetizione per combinazione.")
    try:
        if args.matrix:
            return qsno_campaign.run_matrix(args, Path(__file__).resolve())
        return run(args)
    except (Exception, KeyboardInterrupt) as error:
        print("Avvio rifiutato: {}".format(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
