#!/usr/bin/env python3
"""Export an observed QSNO scenario as a browser-ready timeline."""

import argparse
import json
from pathlib import Path

from crypto.qsno_tls import PROFILES


ORIGINS = {("mininet", "ryu_openflow"): "mininet_recording",
           ("loopback", "simulated"): "loopback_recording"}
SCENARIOS = ("transition", "hybrid-unavailable", "battery-drop")
TARGETS = ("iot", "drone")
GROUPS = {profile.upper(): config["group"] for profile, config in PROFILES.items()}


def build_replay(directory):
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    origin = ORIGINS.get((report["mode"], report["sdn"]))
    if report["status"] != "complete" or report["scenario"] not in SCENARIOS or origin is None:
        raise ValueError("Il replay richiede il rapporto di uno scenario completato.")
    run_id = report["run_id"]
    events = []

    def add(at, target, kind, **details):
        if type(at) is not int or at < 0:
            raise ValueError("Un evento contiene un istante monotono non valido.")
        if target not in TARGETS:
            raise ValueError("Dispositivo inatteso nel rapporto.")
        events.append((at, {"kind": kind, "target_id": target, **details}))

    for row in report["decisions"]:
        if row["run_id"] != run_id:
            raise ValueError("Una decisione appartiene a un'altra prova.")
        target = row["target_id"]
        start = row["event_received_monotonic_ns"]
        policy = {"policy_id": row.get("policy_id"), "policy_version": row["policy_version"]}
        add(start, target, "input", event_id=row["event_id"], severity=row["severity"],
            battery_pct=row.get("battery_pct"), network=row.get("network"))
        add(start + round(row["event_to_decision_ms"] * 1e6), target, "decision", **policy,
            desired_profile=row["desired_profile"], reason=row["reason"], event_status=row["event_status"])
        if row.get("sdn") == "RULE_VERIFIED":
            add(start + round(row["event_to_sdn_verified_ms"] * 1e6), target, "rule_verified",
                **policy, action=row["sdn_action"])

    for target in TARGETS:
        opened_profiles = {}
        acknowledged = set()
        with (directory / (target + "-events.jsonl")).open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if row["run_id"] != run_id or row["target_id"] != target:
                    raise ValueError("I log contengono eventi di un altro dispositivo o di un'altra prova.")
                kind = row["event"]
                if kind not in ("channel_opened", "ack"):
                    continue
                profile, group = row["profile"], row["observed_group"]
                if GROUPS[profile] != group:
                    raise ValueError("Gruppo TLS incoerente con il profilo.")
                connection = row["connection_id"]
                context = {key: row[key] for key in ("connection_id", "policy_id", "policy_version", "profile")}
                at = row["monotonic_ns"]
                if kind == "channel_opened":
                    opened_profiles[connection] = profile
                    add(at, target, kind, **context, group=group)
                else:
                    if opened_profiles.get(connection) != profile:
                        raise ValueError("La risposta appartiene a una connessione non registrata.")
                    add(at, target, kind, **context, group=group, sequence=row["sequence"],
                        source=row["source"], first_on_connection=connection not in acknowledged)
                    acknowledged.add(connection)
        if not acknowledged:
            raise ValueError("Mancano risposte verificate per " + target + ".")

    if report["scenario"] == "hybrid-unavailable":
        iot = report["iot"]
        state = iot["final_state"]
        if state["status"] != "BLOCKED":
            raise ValueError("Il rapporto del guasto non conferma il blocco.")
        add(iot["blocked_observed_ns"], "iot", "state_observed", state=state["status"],
            desired_profile=state["desired_profile"], policy_id=state["policy_id"],
            policy_version=state["policy_version"])

    events.sort(key=lambda pair: pair[0])
    start = events[0][0]
    return {
        "schema_version": 1,
        "scenario": report["scenario"],
        "origin": origin,
        "run_id": run_id,
        "project_commit": report.get("project_commit"),
        "network_profile": report["network_profile"],
        "parameters": report.get("battery_test", {}),
        "events": [dict(event, elapsed_ms=(at - start) / 1e6) for at, event in events],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Cartella con rapporto e log dei due client.")
    parser.add_argument("--output", type=Path, required=True, help="Nuovo file JSON per il replay.")
    args = parser.parse_args()
    try:
        replay = build_replay(args.directory)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(replay, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, "Replay non esportato. {}\n".format(error))
    print("{} · {} eventi · {}".format(replay["origin"], len(replay["events"]), args.output))


if __name__ == "__main__":
    main()
