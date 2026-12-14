# Database Snapshot Benchmark

Snapshots a running Redis with the livesnap module in our Redis fork and
compares six modes:

- `rdb` — stock `BGSAVE` (fork + RDB serialization)
- `fork` — fork, child writes a raw memory image
- `uffd` — live snapshot using userfaultfd write protection
- `bpf` — live snapshot using `bpf_fault`
- `uffdpre`, `bpfpre` — the same, with the heap write-protected before the
  freeze

It first checks correctness: kernel tests for `handle_remove` and the
`wp_seq` fix, then 15 live snapshots of a 3 GB dataset compared page by page
with a stop-the-world image (including negative controls that must differ).
It then measures pause, total snapshot time, latency, memory and CPU under
a memtier_benchmark load at 4, 16 and 32 GiB.

Requires `install_kernel.sh`, `install_memtier.sh` and `install_redis.sh`
to have been run, the system booted into the `bpf-fault` kernel, and about
50 GB of free memory.

## Usage

```sh
./run.sh    # correctness checks, then 6 modes, 3 iterations, 4/16/32 GiB
./plot.sh   # redis_snapshot_table.tex + redis_correctness_table.tex
```

`run.sh` accepts `SIZES`, `MODES`, `WORKLOADS`, `ITERATIONS` and
`RACE_RUNS` environment variables.

Expected runtime: 1.5 hours.
