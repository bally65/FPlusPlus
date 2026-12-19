# Repeat the FP64 comparison after adding the compiler features

Keep the original [eight workloads and decision rules](plan.md), the same references, tolerances, problem sizes and data construction. Version 11 first re-ran the [original full-spectrum program](driver_full.fplus) on seeds 961501–961510. A subsequent development pass investigated slice arithmetic, equal-shape maps, reusable factors, the true residual and the spectral peak. The old result and its LLVM shortfall remain visible.

The [updated program](driver.fplus) still advances all 31 interior nodes for 2,048 steps, records the complete four-column history, transforms the center displacement and finds the maximum among all nonnegative frequency bins, including DC and Nyquist. Avoid copying the full spectrum back to F++ when only the peak is needed. Use the same Accelerate complex forward transform as before. For both factored SPD methods, form the true residual from the original coefficients and the final solution every time. Use power-of-two scaling and ordered accumulation as in the language norm. Keep factor setup separate.

1. Replay seeds 961501–961510 with reduced inner repetition counts solely for correctness. Compare all candidate array hashes for both compiler modes to the original recorded values. Exclude these abbreviated timings from all speed claims.
2. Use seeds 970001–970010 and 970101–970110 for two new independent series. Use 96 as the base repetition count in each, one process at a time. Record both runs, including any failures. Run the unchanged native comparison with Rust and C++ at the beginning of each series. Only use results from verified runs.
3. For each independent series and mode require the same group medians as in the original protocol. Also report how many individual trials clear both gates. Keep the structure-aware comparison primary.

Cold process times, input hashes, output hashes and slower alternatives stay in the output. These are in-process engineering repeats on one M5. Repeated measurements cannot establish performance portability to other systems.
