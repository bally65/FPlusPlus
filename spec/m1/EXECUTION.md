# Execution and lifetime contract · m1.0-experimental

[Core language](LANGUAGE.md) · [Borrow profile](../../conformance/m1/borrow/README.md) · [Thread library](../../compiler/fxx/stdlib/threads.fplus) · [Native operations](../../compiler/fxx/src/system/threads.inc)

## E01 · CPU memory ordering

The program is a set of tasks with per-task evaluation order. **Happens-before** is the transitive closure of per-task order and the synchronization edges below. A read ordered after a write observes that write or a later allowed write to the same location. A conflicting unsynchronized ordinary foreign access in different tasks is outside this contract.

| Event | Guaranteed edge |
|---|---|
| Successful spawn | Initialization of the copied `Work` argument precedes entry to the worker. A copied integer handle does not duplicate an owner. |
| Successful join | Completion of all worker actions precedes return from join. A timeout leaves the join obligation outstanding. |
| Channel | Successful publication precedes the corresponding successful receive. A bounded queue preserves FIFO order. A failed operation publishes no new message. Closing wakes waiters. Dropping invalidates the handle. |
| Mutex | Unlock by the owner precedes the next successful acquisition. Failed lock attempts and wrong-owner unlocks confer no ownership. |
| Atomic | `current`, successful `fetch_add` and `compare_exchange` participate in a sequentially consistent total order respecting happens-before. A failed comparison observes the prior value without writing. Overflow fails before the update. |

Sequential consistency is the only exposed atomic order. The [Fortran interleaving model](../../conformance/m1/system/orders.f90) represents each operation as a step in a total order. It starts with two zero-valued locations. It checks three finite programs exhaustively. The [runtime tests](../../conformance/m1/system/litmus.fplus) use fresh handles, assignments to one, reads, channel barriers, join results and mutex publication. A run fails on a disallowed observation, missing iteration or handle leak.

| Program | Schedules | Observation order | Forbidden observations |
|---|---:|---|---|
| Store buffering | 6 | A stores x then reads y, B stores y then reads x | Both read 0 |
| Message passing | 6 | Writer sets data then flag, reader reads flag then data | 1, 0 |
| Independent reads of independent writes | 180 | Writers set x and y. First reader observes x then y. Second observes y then x. | 1, 0, 1, 0 |

Observation frequencies depend on scheduling. The model makes no fairness, timing, or minimum-frequency assertion. Passing these cases and ThreadSanitizer is finite evidence. The complete native program has further states and schedules.

## E02 · Owners and writable loans

The [typed graph pass](../../compiler/fxx/src/borrow_check.inc) checks the installed memory library's `Buffer`, `View` and `MatrixStorage` types. Their identity is resolved from the declaring module and record number. User spelling alone never grants a native capability. A fresh owner stays live until direct consumption or transfer. A guarded owner remains usable until its registered cleanup. A typed parameter is borrowed. It may be passed to a checked callee, but may neither be consumed nor returned as a new owner.

A view has its owner's generation, an offset and a length. A subview cannot widen its parent's interval. Disjoint, statically known half-open ranges may coexist. A writable child temporarily suspends conflicting uses of an ancestor. The front end accounts for uses through argument lists and extends outer loans across loop back-edges. An unresolved join, aggregate capture, unsupported alias or unproven transfer is rejected. A single dynamic borrow still checks its range at runtime. Storage handles cannot be passed to worker tasks through raw extraction or a captured record.

The native registry pins a live resource during each operation. Release invalidates its generation. Reuse requires the last pin to be gone. The [legacy control](../../conformance/m1/borrow/escaped.fplus) verifies stale-handle rejection after memory is recycled and also serves as a compile-time rejection case in the checked profile. Native storage safety does not extend to arbitrary foreign code. External pointers and raw calls require the explicit compatibility boundary. `--deny-unsafe` rejects native declarations even when the module would otherwise be trusted.

## E03 · Recoverable and fatal exits

A lexical cleanup registers when control reaches it. Its arguments are captured then. A sequence of active cleanups unwinds last-in, first-out once per crossed scope. Fall-through closes the current nested block. `break` and `continue` close scopes through the target loop body. Successful returns and propagated `Result` failures close all active scopes of the current typed procedure. Unentered branches register no work. Each iteration creates a new scope. See the [exact trace tests](../../conformance/m1/language/verify_cleanup.py).

Cancellation is cooperative. A request marks the task and cancellable waits can return a failure. User code must observe the token or the failed result and leave through ordinary control flow. A failed deferred `Result` is recorded, other pending cleanup runs and a returning `Result` carries the first cleanup error. An existing primary error is preserved. A non-Result procedure reports a failed cleanup as fatal at its return. A nested cleanup error is retained until function exit. Code can still execute after nested fall-through. An assertion, invalid unwrap, arithmetic trap, aborting foreign call, fatal failure inside cleanup or external process termination provides no general unwind guarantee.

## E04 · ABI, accelerators and portability

The native profile requires caller and callee agreement on target, representation, lifetime, calling convention, extent and alignment. Test C callbacks in both directions. On AArch64 use `emit --llvm` for generated sources compiled by Flang. It selects the same ABI lowering as a normal LLVM build. The GNU and Flang aggregate conventions for large arguments may differ. An external operation cannot silently gain checked status.

`--std=m1` selects CPU program mode. Existing kernel and accelerator paths retain separate contracts. Actual hardware, translated execution, simulator execution and compile-only coverage have separate status fields. Report host time including allocation, transfer, synchronization and cleanup in addition to device events. The T4 experiment records *board* energy deltas for timed requests. It excludes host and data-center costs. A Core ML execution preference does not establish ANE execution. Require a device trace when claiming overlap. See [hardware evidence](../../docs/cloud.md) for the historical controls.
