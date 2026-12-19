# Fixed-shape FP32 OpenCL experiment

[Fortran emitter](../../compiler/fxx/src/opencl.inc) · [Native host](validate.f90) · [Measurements](../../docs/results/m1/opencl-engine.json) · [CUDA comparison inputs](../cuda/vision/reuse.F90)

The Unix compiler command emits OpenCL C 1.2 from the checked F++ kernel graph. The same three source layers also feed the NVIDIA experiment. The supported form is a rank-two FP32 product of two distinct inputs, optionally followed by a separate bias vector or one-row bias, optionally wrapped in `relu`. Inputs use declaration order. The host supplies a final disjoint output buffer. Unsupported precision, reductions and pointwise maps are diagnostic FPP1801.

```sh
./fpp opencl examples/cuda/vision/layer1.fplus --deny-unsafe -o layer1.cl
python3 -B examples/opencl/run.py --gpu --out my-opencl.json
python3 -B examples/opencl/run.py --out docs/results/m1/opencl-engine.json
```

One GPU work item computes one row-major element in increasing reduction order. The generated source disables implicit contraction with the [OpenCL C pragma](https://registry.khronos.org/OpenCL/specs/unified/html/OpenCL_C.html). The launch rounds the global size up to the group size. Each work item exits before touching memory when the linear index exceeds the logical output.

## Test boundary

The host uses ISO C binding to the installed OpenCL implementation. On macOS it links the system framework. A Linux GPU run requires an OpenCL ICD, loader and supporting device. It asks for GPU devices only and stops if none is available. The synthetic input generator, ordered CPU reference and bit comparator are extracted from the pinned Fortran CUDA fixture. The test never mounts user storage or downloads a model.

The schedule interleaves blocking and queued transfers in ten paired blocks with seed 421575. Each run starts a new process. A program processes 1,000 synthetic samples as ten groups of 100. Each process must reproduce all 778,000 binary32 values from the two hidden layers and ten scores, plus the fixed 1,000-class digest. The queue is in order. In queued mode, transfers point to retained, disjoint host buffers until `clFinish`. On an error all submitted work is drained before releasing the queue.

The original M5 pilot rejected local size 512 with OpenCL error −55. The host now queries the device's first-dimension limit, its work group limit and all three kernel limits. It records both requested and actual size. M5 returned five limits of 256. Both requests for 512 in the twenty-process experiment used 256.

## Time accounting

- `setup_ticks` includes platform and device lookup, program build, buffer creation and argument binding. The device implementation may cache prior builds.
- `parameters_ticks` measures submission of the parameter transfers. In blocking mode it includes completion. In queued mode completion can occur later.
- `end_to_end_ticks` starts at setup and ends after output copies, event queries, synchronization and cleanup. The CPU reference is excluded. `process_ns` includes process startup, the CPU reference, validation and output.
- `events_ns` records [device start and stop timestamps](https://registry.khronos.org/OpenCL/specs/unified/refpages/man/html/clGetEventProfilingInfo.html) relative to the first start in each process. Summed kernel intervals do not include the complete host cost.

| M5 run | Blocking median | Queued median | Median paired ratio |
|---|---:|---:|---:|
| [Pilot](../../docs/results/m1/opencl-paired1.json) | 71.41 ms | 50.00 ms | 1.385× |
| [Repeat](../../docs/results/m1/opencl-recheck.json) | 59.41 ms | 42.71 ms | 1.392× |
| [Compiler candidate](../../docs/results/m1/opencl-engine.json) | 59.05 ms | 50.41 ms | 1.263× |

These describe the host's end-to-end interval on one M5. They compare submission policies within this OpenCL host. The data do not establish an advantage over Metal, CUDA, MLX or a tuned GPU library.

## Additional targets

`--compile-targets` requires LLVM with AMDGPU and SPIR-V support and SPIRV-Tools on PATH. It generates and validates the SPIR-V kernel entries. The local AMD object deliberately uses `-nogpulib` to inspect unresolved references. The separate [Linux job](../../ci/opencl-cross.sh) links ROCm device bitcode into a GFX1100 HSA code object with undefined symbols forbidden. It also runs the Intel DG2 offline compiler. Neither artifact establishes execution, accuracy, loadability or power on an AMD or Intel GPU. There is no device fallback to a CPU measurement.
