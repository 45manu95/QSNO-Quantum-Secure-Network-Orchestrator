#!/usr/bin/env python3
"""Render the experiment figures from a verified QSNO campaign archive."""

import argparse
import tarfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from analyze_qsno_campaign import condition_rows, read_trials


TARGETS = {"iot": "Sensore IoT", "drone": "Drone"}
PROFILES = {"nominal": "Nominale", "degraded": "Degradata"}
STRATEGIES = {"fixed-classic": "Classico fisso", "fixed-hybrid": "Ibrido fisso", "adaptive": "Adattivo"}
CONDITION = ("strategy", "target", "profile")
TEAL = "#007669"
BLUE = "#254d78"
ORANGE = "#a84b17"
INK = "#182c42"
GRID = "#d8e2ed"


def timings(ax, trials, conditions, metric, labels, colors):
    samples = {}
    for row in trials:
        value = row.get(metric)
        if value is not None:
            key = tuple(row[field] for field in CONDITION)
            samples.setdefault(key, []).append(value)

    for index, (row, color) in enumerate(zip(conditions, colors)):
        key = tuple(row[field] for field in CONDITION)
        points = sorted(samples.get(key, ()))
        if not points:
            continue
        offsets = [index + ((i % 5) - 2) * 0.075 for i in range(len(points))]
        ax.scatter(points, offsets, color=color, alpha=0.36, s=19, linewidths=0, zorder=3)
        median = row[metric + "_median"]
        if row[metric + "_q1"] is not None:
            ax.hlines(index, row[metric + "_q1"], row[metric + "_q3"], color=color, linewidth=4, zorder=4)
        ax.scatter(median, index, marker="D", s=43, color=color, edgecolor="white", linewidth=0.8, zorder=5)

    ticks = [f"{label}  (n={row[metric + '_n']})" for label, row in zip(labels, conditions)]
    ax.set_yticks(range(len(ticks)), ticks)
    ax.set_ylim(len(ticks) - 0.55, -0.55)
    ax.set_xlabel("Tempo (ms)")
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.grid(axis="x", color=GRID)


def save_timings(fig, output, filename):
    guides = [Line2D([], [], marker="o", linestyle="none", color=BLUE, alpha=0.45, label="Singola prova"),
              Line2D([], [], linewidth=4, color=BLUE, label="Dal 1° al 3° quartile"),
              Line2D([], [], marker="D", linestyle="none", color=BLUE, label="Mediana")]
    fig.legend(handles=guides, loc="lower center", bbox_to_anchor=(0.5, 0), ncols=3, frameon=False)
    fig.tight_layout(rect=(0.01, 0.10, 0.99, 0.93), w_pad=3)
    fig.savefig(output / filename, dpi=200)
    plt.close(fig)


def plot_openings(trials, conditions, output):
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.1), sharex=True, sharey=True)
    fig.suptitle("Apertura iniziale della connessione TLS · Strategie fisse", weight="bold")
    fixed = ("fixed-classic", "fixed-hybrid")
    for (target, title), ax in zip(TARGETS.items(), axes):
        keys = [(strategy, target, profile) for profile in PROFILES for strategy in fixed]
        labels = [f"{PROFILES[profile]} · {STRATEGIES[strategy].split()[0]}" for strategy, _, profile in keys]
        timings(ax, trials, [conditions[key] for key in keys], "first_open_ms", labels, [BLUE, TEAL] * 2)
        ax.set_title(title, loc="left", weight="bold")
    axes[1].tick_params(labelleft=False)
    axes[0].set_xlim(left=0)
    save_timings(fig, output, "apertura-tls.png")


def plot_transition(trials, conditions, output):
    keys = [("adaptive", target, profile) for target in TARGETS for profile in PROFILES]
    labels = [f"{TARGETS[target]} · {PROFILES[profile].lower()}" for _, target, profile in keys]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.1), sharex=True, sharey=True)
    fig.suptitle("Tempi del passaggio alla nuova connessione ibrida", weight="bold")
    for ax, metric, title in zip(axes, ("reaction_ms", "ack_gap_ms"),
                                 ("Allarme → primo ACK ibrido", "Ultimo ACK classico → primo ibrido")):
        timings(ax, trials, [conditions[key] for key in keys], metric, labels, [TEAL, ORANGE] * 2)
        ax.set_title(title, loc="left", weight="bold")
    axes[1].tick_params(labelleft=False)
    axes[0].set_xlim(left=0)
    save_timings(fig, output, "cambio-ibrido.png")


def plot_outcomes(conditions, output):
    counts = [{field: sum(row[field] for row in conditions.values() if row["strategy"] == strategy)
               for field in ("attempts", "passed", "conformant")} for strategy in STRATEGIES]
    total = max(row["attempts"] for row in counts)
    colors = [BLUE, TEAL, ORANGE]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), sharex=True)
    fig.suptitle("Esito sperimentale e requisito ibrido", weight="bold")
    for ax, metric, title in zip(axes, ("passed", "conformant"),
                                 ("Prove con l’esito previsto", "Prove con ultimo ACK ibrido")):
        values = [row[metric] for row in counts]
        ax.barh(list(STRATEGIES.values()), [row["attempts"] for row in counts], color="#e9eef4", height=0.55)
        ax.barh(list(STRATEGIES.values()), values, color=colors, height=0.55)
        for index, (value, row) in enumerate(zip(values, counts)):
            ax.text(value + total * 0.025, index, f"{value}/{row['attempts']}", va="center", color=INK)
        ax.invert_yaxis()
        ax.set_title(title, loc="left", weight="bold")
        ax.set_xlim(0, total * 1.18)
        ax.set_xlabel("Numero di prove")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    fig.tight_layout(rect=(0.01, 0.02, 0.99, 0.90), w_pad=3)
    fig.savefig(output / "esiti-strategie.png", dpi=200)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plt.rcParams.update({"font.size": 10.5, "text.color": INK, "axes.labelcolor": INK, "axes.titlecolor": INK,
                        "axes.spines.right": False, "axes.spines.top": False, "axes.edgecolor": "#adbecf",
                        "xtick.color": INK, "ytick.color": INK, "ytick.major.size": 0})
    with tarfile.open(args.archive, "r:gz") as archive:
        _, _, trials = read_trials(archive)
    conditions = {tuple(row[field] for field in CONDITION): row for row in condition_rows(trials)}
    args.output.mkdir(parents=True)
    plot_openings(trials, conditions, args.output)
    plot_transition(trials, conditions, args.output)
    plot_outcomes(conditions, args.output)


if __name__ == "__main__":
    main()
