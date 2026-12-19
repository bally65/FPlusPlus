# Checked integer matrices on three CPU hosts

[Registered procedure](../../../conformance/m1/matmul/PROTOCOL.md) · [Raw comparison code](../../matrix_i32/run.py) · [Replay](../../../conformance/m1/matmul/replay.py) · [Earlier result](../../matrix_i32/README.md) · [中文](../../../docs/m1.zh-TW.md)

![Median paired speed and RSS ratios of F++ and Rattle on three CPU hosts](../../../assets/m1-matrix.svg)

Each job used the same logical CPU for the two programs, ten randomized process pairs per size and loop order, and the same 32-bit inputs. We show separate within-host ratios. The jobs used different physical CPU models. The public [Rattle Rust-dialect matrix program](https://github.com/CS21B043/rattle-bench/blob/9e8d0dd7d82031bd4d204019895c7ab64fb5a189/matmul/rattle/rust-dialect/src/main.rt) ran without changes under the proof-enabled O3 rule at [Rattle 3237c149](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Compiler bytes came from two matching community distributions. Anthropic did not authenticate those packages. See the [trust boundary and selection rules](../../matrix_i32/PROTOCOL.md).

The matched F++ command uses GNU Fortran O3 and forbids raw native declarations. For inputs that pass the shape and magnitude checks the compiler selects a native i32 implementation. The dot path groups independent columns. Reordered accumulation keeps the i-k-j order. The preflight is timed. Unsupported shapes, aliases, observable intermediates and inconclusive arithmetic bounds retain the checked original loops. The original timed source and the 1.4 control records remain available. In the [earlier run](../matrix_i32/summary.csv), F++ took **2.91–23.43 times as long** as Rattle.

## Measured range across eight configurations in each job

| Host and evidence | F++ revision | Kernel time ratio | Process time ratio | F++ RSS / Rattle RSS |
|---|---|---:|---:|---:|
| [EPYC 9V74](https://github.com/bally65/FPlusPlus/actions/runs/50464668914) · [records](round1/epyc.jsonl) · [table](round1/summary.csv) | `2b14785` | 2.76–6.65× | 1.005–4.338× | 1.18–1.81× |
| [EPYC 7763](https://github.com/bally65/FPlusPlus/actions/runs/50470919288) · [records](round2/epyc.jsonl) · [table](round2/summary.csv) | `d83f066` | 3.65–7.14× | 1.007–4.655× | 1.17–1.97× |
| [EPYC 9V45](https://github.com/bally65/FPlusPlus/actions/runs/50474350112) · [records](round3/epyc.jsonl) · [table](round3/summary.csv) | `5466913` | 3.58–11.72× | 1.004–5.681× | 1.18–1.86× |

Both time ratios are paired **Rattle time / F++ time**. Above 1× favors F++. The memory ratio uses the opposite direction, so above 1× means higher F++ peak resident memory. Each summary is a range of medians. The original registered interval uses the second and ninth ordered pair ratios. Across 24 matched rows the smallest kernel lower bound was 2.738×. All were above 1.25×. Whole-process records include initialization, at least one second of warm-up, all repetitions and output. This substantially reduces small-size ratios. Neither these ratios nor a separate packed FP64 path measures general language speed.

Each round has 160 matched and 40 additional F++ packing processes. **600 processes completed, zero failed.** Independent untimed output builds compared 5,571,716 cells per round against a Fortran 64-bit oracle. The three [first](round1/cells.json), [second](round2/cells.json) and [third](round3/cells.json) records are byte-identical, including the odd size 17. Those checks repeat the same deterministic input, so the count of distinct problems is much smaller. The [rectangular differential test](../../../conformance/m1/matmul/differential.py) adds mixed signs, tails, overflow before cancellation, invalid lengths and off-path controls.

## Reproduce

```sh
python3 -B conformance/m1/matmul/replay.py
./fpp run tools/report/m1_chart.fplus --std=m1 --cpu --deny-unsafe
python3 -B conformance/m1/matmul/differential.py --modes cpu debug
python3 -B conformance/m1/feedback/time_cases.py --json benchmarks/results/m1/scalar3/times.json
```

The first two commands check stored observations without downloading the Rattle toolchain. The third recompiles both checked F++ paths and uses an independent Python integer reference. The fourth replays the separate [M5 scalar protocol](../../../conformance/m1/feedback/README.md). The [first](scalar1/times.json), [second](scalar2/times.json) and [third](scalar3/times.json) scalar series compare F++ to C on the M5 and must be kept separate from the Linux Rattle results.
