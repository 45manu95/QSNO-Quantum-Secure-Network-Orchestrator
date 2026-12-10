"""Compare fixed TLS profiles and adaptive QSNO in balanced experimental runs."""

import itertools
import json
import random
import subprocess
import sys
import time
import uuid


STRATEGIES = ("fixed-classic", "fixed-hybrid", "adaptive")
TARGETS = ("iot", "drone")
NETWORKS = ("nominal", "degraded")
INTERVAL_MS = 500
MESSAGE_BYTES = 1024
DURATION_S = 20
ALARM_AT_S = 10
PROFILES = ("CLASSIC", "HYBRID")
GROUPS = {"CLASSIC": "X25519", "HYBRID": "X25519MLKEM768"}


def wait_for_instant(instant_ns):
    remaining = (instant_ns - time.monotonic_ns()) / 1e9
    if remaining > 0:
        time.sleep(remaining)


def run_cell(args, run_id, process_events, event, block, send, read_events, report):
    """Drive one target with one policy and a common pre/post-alarm window."""
    target = args.target
    strategy = args.strategy
    path = args.output / (target + "-events.jsonl")
    initial_profile = "HYBRID" if strategy == "fixed-hybrid" else "CLASSIC"
    expected_profile = "CLASSIC" if strategy == "fixed-classic" else "HYBRID"
    outcomes = report["decisions"]
    report["experiment"] = {"interval_ms": INTERVAL_MS, "message_bytes": MESSAGE_BYTES,
                            "duration_s": DURATION_S, "alarm_at_s": ALARM_AT_S}
    experiment = report["experiment"]

    def events():
        yield event(target, "low", "campaign-start")
        yield event(target, "high", "campaign-alarm")

    if strategy == "adaptive":
        stream = process_events(events(), run_id, target, PROFILES, PROFILES, block, send,
                                battery=25, network=args.profile)
        initial = next(stream)
    else:
        # Fixed reference cases use the same helpers, TLS servers and SDN client.
        rule = block(target, initial_profile == "HYBRID")
        request = {"schema_version": 1, "message_type": "request", "action": "set_profile",
                   "request_id": uuid.uuid4().hex, "run_id": run_id, "target_id": target,
                   "policy_id": "campaign-start", "policy_version": 1, "timeout_ms": 10000,
                   "reason": "fixed_reference", "required_profile": initial_profile}
        helper = send(request) if rule.get("status") == "RULE_VERIFIED" else {"outcome": "UNKNOWN"}
        initial = {"event_id": "campaign-start", "policy_id": "campaign-start", "policy_version": 1,
                   "run_id": run_id, "target_id": target, "desired_profile": initial_profile,
                   "sdn": rule.get("status"), "outcome": helper["outcome"], "helper": helper}
    outcomes.append(initial)
    if initial.get("sdn") != "RULE_VERIFIED" or initial["outcome"] != initial_profile + "_ACTIVE":
        raise RuntimeError("Profilo iniziale non verificato: " + json.dumps(initial))

    initial_acks = [row for row in read_events(path) if row["event"] == "ack"]
    first = initial_acks[0]
    if first["profile"] != initial_profile or first["policy_id"] != initial["policy_id"]:
        raise RuntimeError("Primo ACK incompatibile con il profilo iniziale.")
    start_ns = first["monotonic_ns"]
    end_ns = start_ns + DURATION_S * 1_000_000_000
    alarm_due_ns = start_ns + ALARM_AT_S * 1_000_000_000
    experiment.update(start_ns=start_ns, end_ns=end_ns, alarm_due_ns=alarm_due_ns)
    wait_for_instant(alarm_due_ns)

    if strategy == "adaptive":
        alarm = next(stream)
        alarm_ns = alarm["event_received_monotonic_ns"]
    else:
        alarm_ns = time.monotonic_ns()
        alarm = {"event_id": "campaign-alarm", "severity": "high", "run_id": run_id,
                 "target_id": target, "event_received_monotonic_ns": alarm_ns,
                 "policy_id": initial["policy_id"], "policy_version": initial["policy_version"],
                 "outcome": "FIXED_PROFILE_KEPT", "desired_profile": initial_profile}
    outcomes.append(alarm)
    wait_for_instant(end_ns)

    rows = read_events(path)
    acks = [row for row in rows if row["event"] == "ack" and start_ns <= row["monotonic_ns"] < end_ns]
    before = [row for row in acks if row["monotonic_ns"] < alarm_ns]
    after = [row for row in acks if row["monotonic_ns"] >= alarm_ns]
    attempts = [row for row in rows if row["event"] == "message_attempt" and
                start_ns <= row["monotonic_ns"] < end_ns]
    acked_sequences = {row["sequence"] for row in acks}
    openings = [row for row in rows if row["event"] == "channel_opened" and row["monotonic_ns"] < end_ns]
    experiment.update(alarm_received_ns=alarm_ns, pre_alarm_acks=len(before), post_alarm_acks=len(after),
                      classic_acks_after_alarm=sum(row["profile"] == "CLASSIC" for row in after),
                      attempts_in_window=len(attempts), acks_in_window=len(acks),
                      unconfirmed_sequences=[row["sequence"] for row in attempts
                                             if row["sequence"] not in acked_sequences],
                      tls_openings=openings, event_to_first_hybrid_ack_ms=None, ack_gap_ms=None,
                      post_alarm_conformant=None if not after else after[-1]["profile"] == "HYBRID")

    if not alarm_due_ns <= alarm_ns < end_ns or not before or not after:
        raise RuntimeError("Finestra priva di allarme o ACK osservabili.")
    if not openings or openings[0]["connection_id"] != first["connection_id"]:
        raise RuntimeError("Apertura TLS iniziale non registrata.")
    if any(row["profile"] != initial_profile for row in before) or after[-1]["profile"] != expected_profile:
        raise RuntimeError("Profilo osservato fuori dallo scenario atteso.")
    if any(row["observed_group"] != GROUPS[row["profile"]] for row in acks):
        raise RuntimeError("Gruppo TLS osservato non coerente con il profilo.")

    if strategy == "adaptive":
        if alarm.get("outcome") != "HYBRID_ACTIVE" or alarm.get("sdn") != "RULE_VERIFIED":
            raise RuntimeError("Il cambio adattivo non è riuscito: " + json.dumps(alarm))
        hybrid = next(row for row in after if row["profile"] == "HYBRID")
        last_classic = next(row for row in reversed(acks) if row["profile"] == "CLASSIC")
        if (hybrid["source"] != "policy" or hybrid["connection_id"] == first["connection_id"]
                or any(hybrid[k] != alarm[k] for k in ("run_id", "target_id", "policy_id", "policy_version"))
                or last_classic["monotonic_ns"] >= hybrid["monotonic_ns"]):
            raise RuntimeError("Il primo ACK ibrido non appartiene alla policy dell'allarme.")
        experiment.update(first_hybrid_ack=hybrid, last_classic_ack=last_classic,
                          event_to_first_hybrid_ack_ms=(hybrid["monotonic_ns"] - alarm_ns) / 1e6,
                          ack_gap_ms=(hybrid["monotonic_ns"] - last_classic["monotonic_ns"]) / 1e6)
    elif any(row["connection_id"] != first["connection_id"] or row["profile"] != initial_profile
             for row in acks):
        raise RuntimeError("La strategia fissa ha cambiato connessione o profilo.")


def save_summary(path, summary):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def run_matrix(args, runner):
    root = args.output.expanduser().resolve()
    root.mkdir(parents=True, mode=0o700)
    rng = random.Random(args.seed)
    order = []
    for repetition in range(1, args.repeats + 1):
        block = list(itertools.product(STRATEGIES, TARGETS, NETWORKS))
        rng.shuffle(block)
        order.extend({"repetition": repetition, "strategy": strategy, "target": target, "profile": profile}
                     for strategy, target, profile in block)
    summary = {"seed": args.seed, "planned": len(order), "order": order, "attempts": [],
               "mode": args.mode, "interval_ms": INTERVAL_MS, "message_bytes": MESSAGE_BYTES,
               "duration_s": DURATION_S, "alarm_at_s": ALARM_AT_S, "status": "running"}
    index = root / "summary.json"
    save_summary(index, summary)
    command = [sys.executable, "-B", str(runner), "--mode", args.mode,
               "--server-name", args.server_name]
    for name in ("project_repo", "logic_repo", "network_repo", "openssl_dir", "ca", "cert", "key"):
        value = getattr(args, name)
        if value is not None:
            command.extend(("--" + name.replace("_", "-"), str(value)))

    try:
        for number, cell in enumerate(order, 1):
            name = "{:03d}-{}-{}-{}".format(number, cell["strategy"], cell["target"], cell["profile"])
            attempt = dict(cell, directory=name, status="running")
            summary["attempts"].append(attempt)
            save_summary(index, summary)
            print("[{}/{}] {}".format(number, len(order), name), flush=True)
            result = subprocess.run([*command, "--strategy", cell["strategy"], "--target", cell["target"],
                                     "--profile", cell["profile"], "--output", str(root / name)])
            path = root / name / "report.json"
            attempt["exit_code"] = result.returncode
            attempt["status"] = "passed" if result.returncode == 0 else "failed"
            if path.is_file():
                detail = json.loads(path.read_text(encoding="utf-8"))
                attempt.update(run_id=detail.get("run_id"), error=detail.get("error"))
                for key in ("post_alarm_conformant", "event_to_first_hybrid_ack_ms", "ack_gap_ms"):
                    attempt[key] = detail.get("experiment", {}).get(key)
            save_summary(index, summary)
    except KeyboardInterrupt:
        summary["status"] = "interrupted"
    else:
        summary["status"] = "complete"
    summary["passed"] = sum(row["status"] == "passed" for row in summary["attempts"])
    save_summary(index, summary)
    return 0 if summary["status"] == "complete" and summary["passed"] == len(order) else 1
