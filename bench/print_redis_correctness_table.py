#!/usr/bin/env python3
# Generate the LaTeX table of Redis snapshot correctness cases (pages that
# differ from the stop-the-world oracle, pages saved on write and before
# discard) from the Redis snapshot correctness results, plus the kernel
# test results.
#
# Usage:
#   ./print_redis_correctness_table.py
#   ./print_redis_correctness_table.py -o ../figures/redis_correctness.tex

import argparse
import glob
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RESULTS = os.path.join(SCRIPT_DIR, "../results/db-snapshot")
DEFAULT_OUTPUT = os.path.join(SCRIPT_DIR,
                              "../figures/redis_correctness_table.tex")

# The order run_correctness.sh runs them in
CASE_ORDER = ["bpf-set", "bpf-churn", "bpf-holes", "bpf-holes-churn",
              "uffd-set", "uffd-holes", "bpf-pre-set", "bpf-pre-churn",
              "bpf-pre-holes-churn", "uffd-pre-set", "ctl-bpf-noremove",
              "ctl-bpf-nounpop", "ctl-uffd-churn", "ctl-uffd-nounpop",
              "ctl-bpf-pre-nounpop"]

LINE = re.compile(r"^(?P<verdict>\S+) (?P<name>\S+) \((?P<mode>\w+) ?"
                  r"(?P<opts>[^,]*), expect (?P<expect>\w+)\)")


def field(line, key):
    m = re.search(rf"\b{key}=(\d+)", line)
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser(
        description="Generate the Redis snapshot correctness LaTeX table")
    ap.add_argument("-r", "--results-dir", default=DEFAULT_RESULTS)
    ap.add_argument("-o", "--output", default=DEFAULT_OUTPUT)
    args = ap.parse_args()

    cases = {}
    for path in glob.glob(os.path.join(args.results_dir, "correctness",
                                       "*.result")):
        line = open(path).read().strip()
        m = LINE.match(line)
        if not m:
            print(f"warning: cannot parse {path}", file=sys.stderr)
            continue
        c = m.groupdict()
        c["diff"] = field(line, "diff")
        c["rec_wp"] = field(line, "rec_wp")
        c["rec_remove"] = field(line, "rec_remove")
        c["remove_events"] = field(line, "uffd_remove_events")
        cases[c["name"]] = c
    if not cases:
        print("error: no correctness results found", file=sys.stderr)
        sys.exit(1)
    names = [n for n in CASE_ORDER if n in cases] + \
        sorted(n for n in cases if n not in CASE_ORDER)

    rm = os.path.join(args.results_dir, "kernel", "rmtest.txt")
    rm_line = open(rm).read().strip().splitlines()[-1] if \
        os.path.isfile(rm) else "not run"
    race = os.path.join(args.results_dir, "kernel", "racetest.txt")
    race_runs = race_viol = race_faults = 0
    if os.path.isfile(race):
        for line in open(race):
            if "VIOLATIONS" in line:
                race_runs += 1
                race_viol += field(line, "VIOLATIONS") or 0
                race_faults += field(line, "faults") or 0

    def n(v):
        return f"{v:,}" if v is not None else "--"

    hdr = (f"{'Case':<22s} {'mode':<10s} {'differ':>8s} {'on write':>9s}"
           f" {'discard':>8s} {'expect':>7s} result")
    print(hdr, file=sys.stderr)
    print("─" * len(hdr), file=sys.stderr)
    for name in names:
        c = cases[name]
        mode = (c["mode"] + (" " + c["opts"] if c["opts"] else "")).strip()
        print(f"{name:<22s} {mode:<10.10s} {n(c['diff']):>8s}"
              f" {n(c['rec_wp']):>9s} {n(c['rec_remove']):>8s}"
              f" {c['expect']:>7s} {c['verdict']}", file=sys.stderr)
    print(f"rmtest: {rm_line}", file=sys.stderr)
    print(f"racetest: {race_viol} pages left writable in {race_runs} runs"
          f" ({race_faults:,} faults)", file=sys.stderr)

    words = {"PRE": "pre-protect",
             "NOREMOVE": r"no \texttt{handle\_remove}",
             "NOUNPOP": "unpopulated unprotected"}

    def tex_mode(c):
        base = r"\name" if c["mode"] == "bpf" else r"\uffd"
        return ", ".join([base] + [words.get(o, o) for o in c["opts"].split()])

    lines = []
    lines.append(r"\begin{table}[t]")
    lines.append(r"\centering")
    lines.append(r"\footnotesize")
    lines.append(r"\begin{tabular}{l l rrr l}")
    lines.append(r"\toprule")
    lines.append(r" & & & \multicolumn{2}{c}{\textbf{Pages saved}} & \\")
    lines.append(r"\cmidrule(lr){4-5}")
    lines.append(r"\textbf{Case} & \textbf{Mode} & \textbf{Differ}"
                 r" & \textbf{On write} & \textbf{Before discard}"
                 r" & \textbf{Result} \\")
    lines.append(r"\midrule")
    for name in names:
        c = cases[name]
        verdict = {"PASS": r"\checkmark", "FAIL": "FAIL",
                   "UFFD-LOSS": "lost pages"}.get(c["verdict"], c["verdict"])
        if c["expect"] == "diff" and c["verdict"] == "PASS":
            verdict = r"\checkmark{} (control)"
        lines.append(f"{name.replace('_', chr(92) + '_')} & {tex_mode(c)}"
                     f" & {n(c['diff']).replace(',', '{,}')}"
                     f" & {n(c['rec_wp']).replace(',', '{,}')}"
                     f" & {n(c['rec_remove']).replace(',', '{,}')}"
                     f" & {verdict} \\\\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    lines.append(r"\caption{Redis snapshot correctness: pages that differ "
                 r"from a stop-the-world oracle taken at the same freeze "
                 r"point (3\,GB dataset under load). Controls must differ. "
                 r"Kernel tests: \texttt{rmtest} " +
                 rm_line.strip("= ").replace("_", r"\_") +
                 rf"; \texttt{{racetest}} {race_viol} pages left writable in "
                 rf"{race_faults:,}".replace(",", "{,}") + r" faults.}")
    lines.append(r"\label{tab:redis-correctness}")
    lines.append(r"\end{table}")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"LaTeX table written to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
