# Reproduce experimental M1

[CPU specification](../../spec/m1/LANGUAGE.md) · [Contract matrix](../../spec/m1/standards-matrix.tsv) · [Known limitations](../../spec/m1/ISSUES.md) · [Measurements](../../docs/m1.md) · [中文](../../docs/m1.zh-TW.md)

## Check existing records

Use Python 3.11 or later for independent reference checks, zsh and GNU Fortran for native report generators. These two commands verify the saved observations offline without a GPU or external models. They cover the older reports and the separately identified M1 experiments.

```sh
python3 -B tools/report/verify.py
python3 -B tools/report/verify_m1.py
```

The verification script checks source digests, counts, failed controls, numeric results, schedules, intervals, figure data, device records and scope labels. It does not run the workloads or establish publisher identity. See [build verification](../../docs/m1-provenance.md) for the independent artifact step.

## Rerun the compiler tests

Run `conformance/m1/native/verify.sh cpu` for the byte, table, wire, report and standalone compiler controls. The [M5 projection test](native/apple.sh) is separate and requires the Apple toolchain. The [native tool guide](../../docs/native-tools.md) lists the exact boundaries.

Use a clean Git checkout, zsh, a C compiler, GNU Fortran and Python with assertions enabled. Give every run a new output directory. The driver builds in temporary directories and preserves each stage's own log. A failed stage is recorded and the remaining independent stages still run. Timed benchmarks are deliberately separate.

```sh
python3 -B conformance/m1/verify.py ../fpp-cpu-checks
ci/verify.sh quick ../fpp-general-checks
```

The extended M5 tier includes Flang, LLVM tools with a matching clang and sanitizer runtime, Apple Accelerate, OpenSSL, SQLite, libpq, pkg-config and the two pinned external test suites. The measurement run used gmpy2 2.3.2 with MPFR 4.2.2, NumPy 2.5.5, Hypothesis 6.177.1, ndindex 1.10.1, pytest 9.2.0 and pytest-json-report 1.5.0. For the hydrogen reference, see the versions in [feedback.json](../../docs/results/m1/checks/feedback.json). Use separate Python environments if needed.

```sh
git clone https://github.com/data-apis/array-api-tests ../array-api-tests
git -C ../array-api-tests checkout --detach ef5b39f1190d54dca0d9a12646033d2d123afdd5
git -C ../array-api-tests submodule update --init --depth 1
git clone https://github.com/nst/JSONTestSuite ../JSONTestSuite
git -C ../JSONTestSuite checkout --detach 1ef36fa01286573e846ac449e8683f8833c5b26a
python3 -B conformance/m1/verify.py ../fpp-m5-checks --m5 \
  --api ../array-api-tests --json-suite ../JSONTestSuite \
  --api-python /path/to/array/bin/python --mpfr-python /path/to/mpfr/bin/python \
  --science-python /path/to/scipy/bin/python
ci/verify.sh m5 ../fpp-full-regression
```

`ci/verify.sh m5` also requires the existing Metal, Core ML tooling and local service dependencies documented in [CI](../../ci/README.md). The optional `CORE_PY` environment variable selects that suite's Python. Keep unrelated builds and thermal stress separate from timing runs.

## Boundary of each experiment

| Test | What it checks |
|---|---|
| [Grammar](language/grammar.py) | One positive and one negative witness for each numbered grammar rule |
| [Rebuilt scientific examples](feedback/README.md) | Ten independent reconstructions, SciPy, exact C comparisons, field names, diagnostics and output streams |
| [Integer edges](language/integer_edges.py) | Signed and unsigned widths, explicit conversion limits and invalid shifts |
| [Ownership](borrow/README.md) | Static rejection, positive scopes, dynamic offsets and stale-handle controls |
| [Nested cleanup](language/verify_cleanup.py) | Exact cleanup order, failure precedence and cooperative cancellation |
| [Memory ordering](system/check.py) | Three small models and real task histograms, complemented by [TSan](system/sanitize.sh) |
| [IEEE operations](numeric/mpfr_check.py) | Binary32 and binary64 bits, four rounding directions, five exception flags, ordinary expressions and restored state |
| [Real tensor shapes](arrays/verify.py) | Rank zero, empty axes, negative subscripts, shape failures and compatibility transitions |
| [Index proof](arrays/index_proof.py) | Dynamic positive and negative steps, zero steps and extreme endpoints |
| [Official structural tests](arrays/official.py) | 23 selected upstream node IDs. The [inventory](../../docs/results/m1/checks/official-array/cpu-coverage.tsv) lists every other collected node as unrun |
| [Module contracts](library/contracts.json) | One functional and one rejection or failure example per standard module per backend |
| [JSONTestSuite](library/json_suite.py) | Syntax recognition and the stricter object mapping. Without `--strict-object` a full-syntax comparison intentionally fails on the two duplicate-key cases |
| [Checked products](matmul/PROTOCOL.md) | Proof guards, exact output twins, overflow despite cancellation and original-loop fallback |

The array adapter uses NumPy for test payload creation, dtype storage and independent assertions. F++ constructs fill values, shapes and index maps. NumPy materializes the corresponding host payloads. The adapter is a structural test bridge. The recorded Hypothesis warning reflects this restricted namespace. Only the selected test IDs are scored. A node can make several F++ calls and a single call can produce many values.

Use the [OpenCL GPU host](../../examples/opencl/README.md) and [T4 notebook](../../ci/accelerator/FPlusPlus_Energy.ipynb) for separate device runs. The ordinary verification driver cannot start a remote runtime. Never upload private datasets, model parameters, credentials or unredacted personal logs for a report.

## Independent review

A useful report names the exact revision, provider versions, OS and architecture, expected and observed behavior, and a small redistributable reproducer. Report deployment evidence separately from a test of this repository's own examples. Follow the [security policy](../../SECURITY.md) for private reports.
