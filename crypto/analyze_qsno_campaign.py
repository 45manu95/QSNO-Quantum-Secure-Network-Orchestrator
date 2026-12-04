#!/usr/bin/env python3
"""Recalculate the trial and condition tables from one or more QSNO campaign archives."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import statistics
import sys
import tarfile
from pathlib import Path

if __package__:
    from .qsno_campaign import GROUPS, NETWORKS, STRATEGIES, TARGETS
else:
    from qsno_campaign import GROUPS, NETWORKS, STRATEGIES, TARGETS


IDENTITY = ("run_id", "target_id", "policy_id", "policy_version")
CONDITIONS = tuple(itertools.product(STRATEGIES, TARGETS, NETWORKS))
CONFIGURATION_FIELDS = ("mode", "interval_ms", "message_bytes", "duration_s", "alarm_at_s")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def get_record(archive, name, optional=False):
    try:
        member = archive.getmember(name)
    except KeyError:
        if optional:
            return None
        raise
    require(member.isfile() and member.size < 1_000_000, "File inatteso: " + name)
    with archive.extractfile(member) as stream:
        return stream.read()


def analyze_trial(report, events):
    experiment = report["experiment"]
    start = experiment["start_ns"]
    alarm = experiment["alarm_received_ns"]
    end = experiment["end_ns"]
    require(start < alarm < end and end - start == experiment["duration_s"] * 1_000_000_000,
            "Finestra temporale incoerente.")
    require(all(row["run_id"] == report["run_id"] and row["target_id"] == report["target_id"]
                for row in events), "Identità inconciliabile nei log del client.")
    header = events[0]
    require(header["event"] == "helper_started" and header["message_bytes"] == experiment["message_bytes"]
            and header["interval_ms"] == experiment["interval_ms"], "Carico applicativo incoerente.")
    acks = [ack for ack in events if ack["event"] == "ack" and start <= ack["monotonic_ns"] < end]
    before = [ack for ack in acks if ack["monotonic_ns"] < alarm]
    after = [ack for ack in acks if ack["monotonic_ns"] >= alarm]
    require(bool(before and after) and len(acks) == experiment["acks_in_window"]
            and len(before) == experiment["pre_alarm_acks"] and len(after) == experiment["post_alarm_acks"],
            "Conteggi ACK incoerenti.")
    strategy = report["strategy"]
    initial_profile = "HYBRID" if strategy == "fixed-hybrid" else "CLASSIC"
    expected_profile = "CLASSIC" if strategy == "fixed-classic" else "HYBRID"
    require(all(row["profile"] == initial_profile for row in before)
            and after[-1]["profile"] == expected_profile
            and all(row["observed_group"] == GROUPS[row["profile"]] for row in acks),
            "Profili o gruppi TLS incompatibili con la strategia.")
    sequences = [ack["sequence"] for ack in acks]
    require(sequences == sorted(set(sequences)), "Sequenze ACK non crescenti.")
    classic_count = sum(ack["profile"] == "CLASSIC" for ack in after)
    require(classic_count == experiment["classic_acks_after_alarm"], "Traffico classico non coerente.")
    conformant = after[-1]["profile"] == "HYBRID"
    require(conformant is experiment["post_alarm_conformant"], "Conformità non coerente.")

    opens = [row for row in events if row["event"] == "channel_opened" and row["monotonic_ns"] < end]
    require(opens == experiment["tls_openings"] and bool(opens), "Aperture TLS non confermate dai log.")
    opened = opens[0]
    initial_ms = (opened["monotonic_ns"] - opened["channel_open_started_ns"]) / 1e6
    require(initial_ms >= 0 and math.isclose(initial_ms, opened["open_to_verified_tls_ms"]),
            "Tempo di apertura TLS non coerente.")

    attempts = [row for row in events
                if row["event"] == "message_attempt" and start <= row["monotonic_ns"] < end]
    confirmed = set(sequences)
    unconfirmed = [row["sequence"] for row in attempts if row["sequence"] not in confirmed]
    require(len(attempts) == experiment["attempts_in_window"]
            and unconfirmed == experiment["unconfirmed_sequences"], "Invii senza risposta non coerenti.")

    reaction = gap = None
    if strategy == "adaptive":
        decision = report["decisions"][-1]
        first = next(ack for ack in after if ack["profile"] == "HYBRID")
        previous = next(ack for ack in reversed(acks) if ack["profile"] == "CLASSIC")
        require(first == experiment["first_hybrid_ack"] and previous == experiment["last_classic_ack"]
                and first["source"] == "policy" and len(opens) == 2, "Cambio TLS non confermato.")
        require(all(first[key] == decision[key] for key in IDENTITY)
                and decision["event_received_monotonic_ns"] == alarm
                and first["connection_id"] != previous["connection_id"]
                and decision["outcome"] == "HYBRID_ACTIVE" and decision["sdn"] == "RULE_VERIFIED",
                "Allarme, policy e primo ACK non corrispondono.")
        reaction = (first["monotonic_ns"] - alarm) / 1e6
        gap = (first["monotonic_ns"] - previous["monotonic_ns"]) / 1e6
        require(reaction >= 0 and gap >= 0 and math.isclose(reaction, experiment["event_to_first_hybrid_ack_ms"])
                and math.isclose(gap, experiment["ack_gap_ms"]), "Tempi del cambio non coerenti.")
    else:
        require(len(opens) == 1 and len({ack["connection_id"] for ack in acks}) == 1
                and len({ack["profile"] for ack in acks}) == 1
                and experiment["event_to_first_hybrid_ack_ms"] is None and experiment["ack_gap_ms"] is None,
                "Profilo fisso non confermato.")

    return {"conformant": conformant, "first_open_ms": initial_ms, "reaction_ms": reaction,
            "ack_gap_ms": gap, "pre_alarm_acks": len(before), "post_alarm_acks": len(after),
            "classic_acks_after_alarm": classic_count, "unconfirmed": len(unconfirmed)}


def read_trials(archive):
    names = archive.getnames()
    require(len(set(names)) == len(names), "L'archivio contiene nomi duplicati.")
    summary = json.loads(get_record(archive, "summary.json"))
    require(summary["status"] == "complete", "La raccolta non ha raggiunto la fine prevista.")
    attempts = summary["attempts"]
    require(len(attempts) == len(summary["order"]) == summary["planned"], "Tentativi incompleti.")
    rows = []
    sources = None
    for cell, planned in zip(attempts, summary["order"]):
        require(all(cell[key] == planned[key] for key in ("repetition", "strategy", "target", "profile")),
                "Ordine dei tentativi incoerente.")
        require((cell["strategy"], cell["target"], cell["profile"]) in CONDITIONS, "Condizione inattesa.")
        directory = cell["directory"]
        require(re.fullmatch(r"[a-z0-9-]+", directory), "Nome di prova non valido.")
        status = cell["status"]
        require(status in ("passed", "failed"), "Tentativo senza esito.")
        row = {key: cell[key] for key in ("repetition", "strategy", "target", "profile", "status")}
        row.update(directory=directory, run_id=cell.get("run_id"), error=cell.get("error"))
        raw = get_record(archive, directory + "/report.json", optional=status == "failed")
        if raw is not None:
            report = json.loads(raw)
            require(report["strategy"] == row["strategy"] and report["target_id"] == row["target"]
                    and report["mode"] == summary["mode"], "Rapporto in condizione diversa dal piano.")
            if summary["mode"] == "mininet":
                require(report["sdn"] == "ryu_openflow" and report["network_profile"] == row["profile"],
                        "Esecuzione Mininet non confermata.")
            revision = {key: report.get(key) for key in
                        ("source_sha256", "logic_commit", "network_commit", "openssl")}
            if sources is None:
                sources = revision
            require(revision == sources, "Revisioni diverse fra i rapporti.")
            if status == "passed":
                require(report["status"] == "complete" and report["run_id"] == row["run_id"],
                        "Rapporto di un caso riuscito incompleto.")
                require(all(report["experiment"][key] == summary[key] for key in CONFIGURATION_FIELDS[1:]),
                        "Configurazione della prova diversa dal riepilogo.")
                payload = get_record(archive, directory + "/" + row["target"] + "-events.jsonl")
                row.update(analyze_trial(report, [json.loads(line) for line in payload.splitlines()]))
            else:
                require(report["status"] == "failed", "Esito del tentativo inconciliabile.")
                row["error"] = report["error"]
        rows.append(row)
    require(sum(row["status"] == "passed" for row in rows) == summary["passed"], "Riepilogo inatteso.")
    return summary, sources, rows


def condition_rows(rows):
    for strategy, target, profile in CONDITIONS:
        attempts = [r for r in rows if (r["strategy"], r["target"], r["profile"]) == (strategy, target, profile)]
        valid = [r for r in attempts if r["status"] == "passed"]
        result = {"strategy": strategy, "target": target, "profile": profile, "attempts": len(attempts),
                  "passed": len(valid), "failed": len(attempts) - len(valid),
                  "conformant": sum(r["conformant"] for r in valid)}
        for key in ("first_open_ms", "reaction_ms", "ack_gap_ms"):
            times = [r[key] for r in valid if r[key] is not None]
            quartiles = statistics.quantiles(times, n=4, method="inclusive") if len(times) > 1 else None
            result.update({key + "_n": len(times),
                           key + "_median": statistics.median(times) if times else None,
                           key + "_q1": quartiles[0] if quartiles else None,
                           key + "_q3": quartiles[2] if quartiles else None})
        yield result


def read_campaigns(paths):
    rows = []
    blocks = []
    run_ids = set()
    seeds = set()
    configuration = None
    sources = None
    multiple = len(paths) > 1
    for path in paths:
        with tarfile.open(path, "r:gz") as archive:
            summary, revision, trials = read_trials(archive)
        settings = {key: summary[key] for key in CONFIGURATION_FIELDS}
        seed = summary["seed"]
        if configuration is None:
            configuration, sources = settings, revision
        if multiple:
            require(revision is not None and revision == sources, "Sorgenti diversi fra i blocchi.")
            require(settings == configuration, "Configurazione diversa fra i blocchi.")
            require(seed not in seeds, "Seed ripetuto fra i blocchi.")
            current_ids = [trial["run_id"] for trial in trials if trial["run_id"]]
            require(len(set(current_ids)) == len(current_ids) and run_ids.isdisjoint(current_ids),
                    "Un identificativo di prova compare più volte.")
            run_ids.update(current_ids)
            for trial in trials:
                trial["block_seed"] = seed
        seeds.add(seed)
        blocks.append({"archive": "/".join(path.parts[-2:]), "seed": seed, "attempts": len(trials),
                       "passed": summary["passed"], "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        rows.extend(trials)

    metadata = {"attempts": len(rows), "passed": sum(block["passed"] for block in blocks),
                "mode": configuration["mode"], "software": sources}
    if multiple:
        metadata.update(configuration=configuration, blocks=blocks)
    else:
        metadata["seed"] = blocks[0]["seed"]
    return metadata, rows


def write_csv(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="+")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        metadata, rows = read_campaigns(args.archive)
        conditions = list(condition_rows(rows))
        args.output.mkdir(parents=True)
        write_csv(args.output / "trials.csv", rows)
        write_csv(args.output / "by_condition.csv", conditions)
        (args.output / "analysis.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        print("Verificati {} tentativi, {} riusciti. {}".format(len(rows), metadata["passed"], args.output))
    except (OSError, KeyError, ValueError, StopIteration, IndexError, tarfile.TarError) as error:
        parser.exit(1, "Analisi non riuscita: {}\n".format(error))


if __name__ == "__main__":
    sys.exit(main())
