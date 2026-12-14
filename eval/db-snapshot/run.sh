#!/bin/bash
# Database snapshot run script: Redis snapshots with fork/RDB, userfaultfd
# and bpf_fault; correctness checks first, then performance
set -eu -o pipefail

SCRIPT_PATH=$(realpath $0)
BASE_DIR=$(realpath "$(dirname $SCRIPT_PATH)/../../")
BENCH_PATH="$BASE_DIR/redis/tests/bpf-fault-bench"

. "$BASE_DIR/eval/lib.sh"

if ! uname -r | grep -q "bpf-fault"; then
	die "This script is intended to be run on a bpf_fault kernel."$'\n'"Please switch to the bpf_fault kernel and try again."
fi

if [[ ! -e "$BASE_DIR/redis/src/modules/livesnap/livesnap.so" ||
      ! -x "$BENCH_PATH/kernel/rmtest" ]]; then
	die "livesnap module not built. Run ./install_redis.sh first."
fi

# Modes: rdb fork uffd bpf bpf1 uffdpre bpfpre uffdpre8 bpfpre8
# Workloads: uniform gauss writes resize
SIZES="${SIZES:-4 16 32}"
MODES="${MODES:-rdb fork uffd bpf uffdpre bpfpre}"
WORKLOADS="${WORKLOADS:-uniform}"
ITERATIONS="${ITERATIONS:-3}"
RACE_RUNS="${RACE_RUNS:-2}"
RESULTS="$BASE_DIR/results/db-snapshot"
SCRATCH="$BASE_DIR/results/.redis-scratch"

set -- $SIZES;     NS=$#
set -- $MODES;     NMO=$#
set -- $WORKLOADS; NW=$#
# rmtest + racetest runs + 15 snapshot cases + 3 microbenchmarks + one
# snapshot per configuration
TOTAL=$((1 + 2 * RACE_RUNS + 15 + 3 + NS * NMO * NW * ITERATIONS))
progress_init "db-snapshot" "$TOTAL" "$BASE_DIR/results/logs/run-db-snapshot.log"

# Run every part even if one fails; report at the end. The scripts skip
# configurations whose results already exist.
FAILED=""
RESULTS_DIR="$RESULTS/kernel" RACE_RUNS="$RACE_RUNS" \
	"$BENCH_PATH/run_kernel_tests.sh" 2>&1 \
	| filter_progress '^Running kernel test: ' 's/^Running kernel test: //' \
	|| FAILED="$FAILED kernel-tests"

RESULTS_DIR="$RESULTS/correctness" SCRATCH_DIR="$SCRATCH" \
	"$BENCH_PATH/run_correctness.sh" 2>&1 \
	| filter_progress '^Running case: ' 's/^Running case: //' \
	|| FAILED="$FAILED correctness"

RESULTS_DIR="$RESULTS/micro" "$BENCH_PATH/run_microbench.sh" 2>&1 \
	| filter_progress '^Running microbenchmark: ' 's/^Running //' \
	|| FAILED="$FAILED microbenchmarks"

RESULTS_DIR="$RESULTS/perf" SCRATCH_DIR="$SCRATCH" \
SIZES="$SIZES" MODES="$MODES" WORKLOADS="$WORKLOADS" ITERATIONS="$ITERATIONS" \
	"$BENCH_PATH/run_snapshot_bench.sh" 2>&1 \
	| filter_progress -M '^Populating ' 's/^Populating /populating /' \
		'^Running config: ' 's/^Running config: //' \
	|| FAILED="$FAILED performance"

progress_done "$(tail -1 "$RESULTS/kernel/rmtest.txt" 2>/dev/null); $(grep -c "VIOLATIONS 0$" "$RESULTS/kernel/racetest.txt" 2>/dev/null || echo 0) clean racetest runs; $(grep -c ^PASS "$RESULTS/correctness/summary.txt" 2>/dev/null || echo 0)/15 snapshot cases passed"

[ -z "$FAILED" ] || die "failed:$FAILED; see $BASE_DIR/results/logs/run-db-snapshot.log"
