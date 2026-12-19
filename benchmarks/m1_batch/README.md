# Reusing a checked F++ process on Apple M5

[繁體中文](../../docs/m1.zh-TW.md) · [Example](reuse.fplus) · [Driver](measure.py) · [Round 1](../results/m1/batch/round1.json) · [Round 2](../results/m1/batch/round2.json) · [Round 3](../results/m1/batch/round3.json)

How much time can one application save by keeping the process and its buffers alive? The two paths execute the same F++ binary. Each job has its own signed inputs and result. The single-job path starts that binary once per product. The batch path starts one process and reuses its three preallocated lists. Both regenerate the inputs, zero the output, compute the product, and return an ID and checksum for each job.

```sh
./fpp build benchmarks/m1_batch/reuse.fplus --std=m1 --cpu --deny-unsafe -o /tmp/fpp-reuse
/tmp/fpp-reuse 128 0 16 0
python3 -B benchmarks/m1_batch/measure.py --json benchmarks/results/m1/batch/round1.json
```

The executable takes a side length, initial job number, number of jobs and a flag to print every cell. The final flag is used for correctness checks, outside timed calls. The side length is limited to 512. Both inputs range from −999 to 999. The bound `512 × 999² < 2³¹` covers every intermediate sum. The compiler verifies its own bounds at runtime. The driver checks that the emitted program contains the guarded i32 specialization.

| Square size | Sequential jobs per comparison | Round 1 | Round 2 | Round 3 | Pairs favoring reuse | Median peak child RSS for either path |
|---:|---:|---:|---:|---:|---:|---:|
| 32 | 24 | 17.21× | 16.90× | 16.64× | 45 / 45 | 2.08 MiB |
| 128 | 16 | 4.06× | 4.04× | 4.09× | 45 / 45 | 2.27 MiB |
| 256 | 8 | 1.76× | 1.81× | 1.80× | 44 / 45 | 2.83 MiB |
| 512 | 4 | 1.17× | 1.18× | 1.18× | 43 / 45 | 5.08 MiB |

Ratios are paired median wall time for separate launches divided by batch wall time. The driver measures process launch, allocation, generation, checked computation, output transfer and wait. It excludes compilation, complete-cell output, checksum verification by the parent and the untimed warm-up. Each RSS figure is the maximum among sequential children within one measurement, summarized across measurements. Python parent storage is excluded. A 512-side pair favored separate launches by nearly 2×. All observations are retained.

For each round and both invocation patterns the driver compares the complete output for 1,859,584 cells. The reference uses NumPy int64 matrix products and independently generated inputs. Every timed invocation has to match the reference job IDs and sums. This is a test of process and allocation reuse on one Apple M5. The job count and matrix size both change across rows. No cross-language or GPU speed ratio follows from these measurements.

## Repeating the experiment

Run with Python 3.12 or newer and NumPy on Apple M5. The recorded compiler sources are at [fc34f03](https://github.com/bally65/FPlusPlus/commit/fc34f030a862827c96f7d446da2453d1b32ac9a8). Each record contains the input manifest, program and emitted Fortran digests. The benchmark was developed outside that measured source tree and added with the results.

```sh
python3 -B benchmarks/m1_batch/measure.py --source . --json local-m5.json
```

Each round uses the same 15 shuffled pairs at each of the four sizes. The order within each pair is randomized with a fixed seed. The rounds share one machine and workload. Replaying a JSON file checks the recorded schedule and recomputes the summaries. Full numerical revalidation requires the live command above. The [separate Rattle benchmark](../results/m1/README.md) uses different input ranges, hosts, warm-up and timing rules.
