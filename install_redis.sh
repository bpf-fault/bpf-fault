#!/bin/bash
# Builds Redis with the livesnap snapshot module (bpf_fault and
# userfaultfd) and its tests, and checks that the running kernel supports
# them. Arguments are forwarded to setup_experiment.sh (e.g. --skip-deps,
# --skip-build, --no-smoke-test).
#
# Requires install_kernel.sh (a kernel with fault_ops.handle_remove, plus
# its libbpf and bpftool); the benchmark also needs install_memtier.sh.
set -eu -o pipefail

SCRIPT_PATH=$(realpath $0)
BASE_DIR=$(dirname $SCRIPT_PATH)
REDIS_PATH="$BASE_DIR/redis"

. "$BASE_DIR/eval/lib.sh"

if ! uname -r | grep -q "bpf-fault"; then
	die "This script is intended to be run on a bpf_fault kernel."$'\n'"Please switch to the bpf_fault kernel and try again."
fi

# Prime sudo credentials before output is redirected to the log
sudo -v

checklist_init "install_redis" 7 "$BASE_DIR/results/logs/install-redis.log"

if [[ -e "$REDIS_PATH/src/server.c" ]]; then
	checklist_skip "initialize redis submodule" "already checked out"
else
	checklist_step "initialize redis submodule" \
		git -C "$BASE_DIR" submodule update --init redis
fi

# setup_experiment.sh announces each phase; map announcements onto the
# remaining checklist steps.
cd "$REDIS_PATH"
./tests/bpf-fault-bench/setup_experiment.sh "$@" 2>&1 | checklist_filter \
	-M '^error:' 's/^error: */error: /' \
	'^(Installing build dependencies|Skipping build dependencies|Building Redis|Skipping Redis build|Building the livesnap|Skipping livesnap|Building kernel tests|Skipping kernel test|Verifying kernel support|Running smoke|Skipping smoke test)' \
	's/^(Installing|Skipping) build dependencies.*/install build dependencies/;
	 s/^(Building Redis|Skipping Redis build).*/build redis-server/;
	 s/^(Building the livesnap|Skipping livesnap).*/build the livesnap module/;
	 s/^(Building kernel tests|Skipping kernel test).*/build kernel tests and microbenchmarks/;
	 s/^Verifying kernel support.*/verify kernel support (rmtest)/;
	 s/^(Running smoke|Skipping smoke) test.*/run snapshot smoke test/'

checklist_done
