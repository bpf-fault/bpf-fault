#!/usr/bin/env python3
# Generate the LaTeX table of Redis snapshot modes (main-thread pause per
# dataset size; total time, worst request latency and extra memory at the
# largest size) from the Redis snapshot benchmark results. Reads the
# runs.csv that redis/tests/bpf-fault-bench/analyze.py writes.
#
# Usage:
#   ./print_redis_snapshot_table.py
#   ./print_redis_snapshot_table.py -w writes -o ../figures/redis_table.tex

import argparse
import csv
import os
import statistics
import sys
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RESULTS = os.path.join(SCRIPT_DIR, "../results/db-snapshot")
DEFAULT_OUTPUT = os.path.join(SCRIPT_DIR,
                              "../figures/redis_snapshot_table.tex")

MODE_ORDER = ["rdb", "fork", "uffd", "bpf", "bpf1", "uffdpre8", "bpfpre8",
              "uffdpre", "bpfpre"]
MODE_LABELS = {
    "rdb":      r"\texttt{BGSAVE} (fork + RDB)",
    "fork":     "fork (raw image)",
    "uffd":     r"\uffd",
    "bpf":      r"\name",
    "bpf1":     r"\name, 1-thread freeze",
    "uffdpre8": r"\uffd, pre-protect (8 thr.)",
    "bpfpre8":  r"\name, pre-protect (8 thr.)",
    "uffdpre":  r"\uffd, pre-protect",
    "bpfpre":   r"\name, pre-protect",
}
TEXT_LABELS = {
    "rdb": "BGSAVE", "fork": "fork", "uffd": "uffd", "bpf": "bpf_fault",
    "bpf1": "bpf_fault 1-thr", "uffdpre8": "uffd pre (8 thr)",
    "bpfpre8": "bpf_fault pre (8 thr)", "uffdpre": "uffd pre",
    "bpfpre": "bpf_fault pre",
}


def fmt_ms(ms):
    """Seconds above 1 s; one decimal below 10 ms; else whole ms."""
    if ms is None:
        return "--"
    if ms >= 1000:
        return f"{ms / 1000:.1f}\\,s"
    if ms < 10:
        return f"{ms:.1f}\\,ms"
    return f"{ms:.0f}\\,ms"


def main():
    ap = argparse.ArgumentParser(
        description="Generate the Redis snapshot-mode LaTeX table")
    ap.add_argument("-r", "--results-dir", default=DEFAULT_RESULTS)
    ap.add_argument("-w", "--workload", default="uniform")
    ap.add_argument("-o", "--output", default=DEFAULT_OUTPUT)
    args = ap.parse_args()

    path = os.path.join(args.results_dir, "perf", "runs.csv")
    if not os.path.isfile(path):
        print(f"error: {path} not found (run analyze.py first)",
              file=sys.stderr)
        sys.exit(1)

    groups = defaultdict(list)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["workload"] == args.workload:
                groups[(row["mode"], int(row["size"]))].append(row)
    if not groups:
        print(f"error: no runs for workload {args.workload}", file=sys.stderr)
        sys.exit(1)

    sizes = sorted({s for _, s in groups})
    big = sizes[-1]
    modes = [m for m in MODE_ORDER if any((m, s) in groups for s in sizes)]

    def mean(mode, size, key):
        vals = []
        for r in groups.get((mode, size), []):
            try:
                vals.append(float(r[key]))
            except (KeyError, ValueError):
                pass
        return statistics.mean(vals) if vals else None

    rows = []
    for m in modes:
        rows.append({
            "mode": m,
            "pause": {s: mean(m, s, "pause_ms") for s in sizes},
            "total": mean(m, big, "total_s"),
            "worst": mean(m, big, "max_lat"),
            "mem": mean(m, big, "extra_anon_mb"),
            "n": len(groups.get((m, big), [])),
        })

    # Plain-text summary to stderr
    hdr = f"{'Mode':<22s}" + "".join(f" {f'pause {s}G':>11s}" for s in sizes) \
        + f" {f'total {big}G':>10s} {'worst lat':>10s} {'extra mem':>10s}"
    print(hdr, file=sys.stderr)
    print("─" * len(hdr), file=sys.stderr)

    def txt(v, fmt):
        return fmt.format(v) if v is not None else "--"
    for r in rows:
        print(f"{TEXT_LABELS[r['mode']]:<22s}"
              + "".join(f" {txt(r['pause'][s], '{:.2f}ms'):>11s}"
                        for s in sizes)
              + f" {txt(r['total'], '{:.1f}s'):>10s}"
              + f" {txt(r['worst'], '{:.1f}ms'):>10s}"
              + f" {txt(r['mem'] and max(0.0, r['mem']), '{:.0f}MB'):>10s}",
              file=sys.stderr)

    ncol = len(sizes)
    lines = []
    lines.append(r"\begin{table}[t]")
    lines.append(r"\centering")
    lines.append(r"\footnotesize")
    lines.append(r"\begin{tabular}{l " + "r" * ncol + " rrr}")
    lines.append(r"\toprule")
    lines.append(r" & \multicolumn{" + str(ncol) + r"}{c}{\textbf{Pause}}"
                 r" & \multicolumn{3}{c}{\textbf{" + str(big) +
                 r"\,GiB}} \\")
    lines.append(r"\cmidrule(lr){2-" + str(1 + ncol) + r"}"
                 r"\cmidrule(lr){" + str(2 + ncol) + "-" + str(4 + ncol) + "}")
    lines.append(r"\textbf{Mode} & " +
                 " & ".join(rf"\textbf{{{s}\,GiB}}" for s in sizes) +
                 r" & \textbf{Total} & \textbf{Worst lat.} & \textbf{Extra mem.} \\")
    lines.append(r"\midrule")
    for r in rows:
        total = f"{r['total']:.1f}\\,s" if r["total"] is not None else "--"
        mem = f"{r['mem']:.0f}\\,MB" if r["mem"] is not None else "--"
        mem = "0\\,MB" if r["mem"] is not None and r["mem"] < 1 else mem
        lines.append(f"{MODE_LABELS[r['mode']]} & " +
                     " & ".join(fmt_ms(r["pause"][s]) for s in sizes) +
                     f" & {total} & {fmt_ms(r['worst'])} & {mem} \\\\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    lines.append(r"\caption{Redis snapshot modes (" + args.workload +
                 r" load). Pause: main-thread stall; worst lat.: slowest "
                 r"request during the snapshot; extra mem.: peak anonymous "
                 r"memory above the baseline.}")
    lines.append(r"\label{tab:redis-snapshots}")
    lines.append(r"\end{table}")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"LaTeX table written to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
