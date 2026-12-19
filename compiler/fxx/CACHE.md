> **F++ 1.4 preview** · For host tools and CPU build caches, see [verified compiler selection](../../docs/toolchain.md) and [reproducible builds](../../docs/reproducible.zh-TW.md).

# Cross-process schedule cache

[Home](../../README.md) · [繁體中文](CACHE.zh-TW.md) · [New M5 timings](../../benchmarks/README.md)

The standalone `fxauto` executable normally tunes once per process. Set `FPP_CACHE_DIR` to reuse a validated partition across launches. This opt-in cache stores a 160-byte plan. Inputs and output tensors stay outside the plan. Batch mode also reuses plans within one process.

After [building an adaptive bundle](../../benchmarks/README.md), run the following with a matching input.

```sh
mkdir -p -m 700 "$PWD/.fpp-plans"
export FPP_CACHE_DIR="$PWD/.fpp-plans"
./mymodel/fxauto X.f32 first.f32 1
./mymodel/fxauto X.f32 second.f32 1
cmp first.f32 second.f32
unset FPP_CACHE_DIR
```

A new directory normally produces `cache MISS` followed by `cache HIT (bitwise validated)`. The final 1 asks for one independent check of the real output. Use a new empty directory to force tuning.

The [Fortran cache implementation](src/auto/cache.inc) keys the plan on the executable, model manifest and contents, device, runtime, dimensions, numerical class and scheduling environment. It replaces the record atomically. A hit must still be an available candidate and pass an independent bitwise calibration check. Stale or corrupt records cause retuning. A missing or unwritable directory leaves normal execution available. Forced triple diagnostics bypass the cache.

Hashes detect corruption. Use a trusted bundle and a directory you control. Device load and power settings may change which candidate is fastest. To check recovery and time fresh launches, run `./compiler/fxx/tests/v13/cache/check.sh` and `./compiler/fxx/tests/v13/cache/time.sh mymodel X.f32 cache-timing`. Choose a new output directory for the latter.
