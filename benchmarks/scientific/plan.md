# FP64 comparison protocol for Apple Silicon

Use one process at a time. Set `VECLIB_MAXIMUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS` to 1. Use the same FP64 data and fixed release flags with FMA contraction disabled in compiled scalar code. Linked libraries may use FMA internally. Report error relative to SciPy, timed native implementations, planning and first call separately. Measure the entire process as a second quantity. Include the time spent checking the requested residual in solver timings.

Inputs are those of [the earlier test](../../examples/science/compare.py), seed 927461, with an additional pair of 256 × 256 matrices. Keep the first dataset for development. Reserve seeds 927460 through 927499 for development. Complete the full test with different data from independent seeds starting at 930001. Run at least ten separate processes per implementation and alternate the order. Time an initial call, then use repeated calls to the same plan. Recreate the plan on each process launch. Preserve the individual samples.

| Group | Input | F++ production candidate | Independent references |
|---|---|---|---|
| Matrix | General 256 × 256 | Accelerate through F++ | Accelerate DGEMM and SciPy |
| FFT | Complex 1024 | Apple vDSP with F++ shape and data conversion | vDSP and FFTW, plus SciPy |
| FFT | Complex 1009 | Bluestein, vDSP, F++ plan | FFTW and SciPy |
| Sparse | 4095 × 4095 Poisson tridiagonal supplied as CSR | Checked band extraction, matrix-vector product | Native CSR, Accelerate Sparse and SciPy |
| Solvers | 127 × 127 Poisson, tolerance 10⁻¹⁰ | Band CG with a final true residual | Native CSR CG and SciPy CG |
| Solvers | Same SPD system with reusable factor | LDLᵀ preparation and solve | LAPACK DPTTRF/DPTTRS and native factored solve |
| Solvers | Dense 80 × 80 with row interchange | Row-oriented partial pivoting, also expose LAPACK | LAPACK DGESV, native general partial pivoting and SciPy |
| Simulation | 31 interior nodes, 2048 steps of size 1/64 | Velocity Verlet, center trace, reference displacement, energy, peak frequency | Native Fortran loop and FFT, plus SciPy |

At each problem and trial take the fastest verified native or SciPy reference. Take the geometric mean within each group, then give each of the five groups equal weight. Require a median paired ratio of at least 0.90 and two group medians of at least 1.10 for B03. Also report the stricter comparison with code that knows the Poisson stencil in advance and with the FFT of the real trace. A direct solve cannot replace the CG benchmark. Require every selected method to pass all correctness checks. Never use a timing from a failed method. Keep every failed row and every slower method. Do not remove setup from first-use figures.

Links identify [FFTW's planning modes](https://fftw.org/fftw3_doc/Planner-Flags.html), [vDSP FFT](https://developer.apple.com/documentation/accelerate/vdsp_fft_zipd) and [LAPACK](https://www.netlib.org/lapack/). FFTW is a separate benchmark dependency. No FFTW code or binaries are bundled. Library speed measures the cost of using those libraries through the language.
