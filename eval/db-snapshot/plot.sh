#!/bin/bash
# Database snapshot plot script: summary and LaTeX tables
set -eu -o pipefail

SCRIPT_PATH=$(realpath $0)
BASE_DIR=$(realpath "$(dirname $SCRIPT_PATH)/../../")
RESULTS_PATH="$BASE_DIR/results/db-snapshot"
FIGURES_PATH="$BASE_DIR/figures"

. "$BASE_DIR/eval/lib.sh"

if ! ls "$RESULTS_PATH"/perf/*.meta > /dev/null 2>&1; then
	die "No snapshot results in $RESULTS_PATH/perf"
fi
if ! ls "$RESULTS_PATH"/correctness/*.result > /dev/null 2>&1; then
	die "No correctness results in $RESULTS_PATH/correctness"
fi

mkdir -p "$FIGURES_PATH"

progress_init "db-snapshot plots" 3 "$BASE_DIR/results/logs/plot-db-snapshot.log"

progress_step "summarize runs"
quiet python3 "$BASE_DIR/redis/tests/bpf-fault-bench/analyze.py" \
	"$RESULTS_PATH/perf"

progress_step "snapshot table"
quiet python3 "$BASE_DIR/bench/print_redis_snapshot_table.py" \
	-r "$RESULTS_PATH" -o "$FIGURES_PATH/redis_snapshot_table.tex"

progress_step "correctness table"
quiet python3 "$BASE_DIR/bench/print_redis_correctness_table.py" \
	-r "$RESULTS_PATH" -o "$FIGURES_PATH/redis_correctness_table.tex"

progress_done "tables: redis_snapshot_table.tex, redis_correctness_table.tex (per-run data: results/db-snapshot/perf/summary.md)"
