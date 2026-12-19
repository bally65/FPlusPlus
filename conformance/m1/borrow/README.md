# Checked ownership of native buffers

The experimental `--borrow-check` option includes `--system`. The `--std=m1` profile enforces the check as well. Use `--system` to link a program that imports `memory` or `threads`. Plain 1.4 retains generation-checked runtime handles. `--deny-unsafe` takes precedence and rejects any native declaration, including those inside trusted library modules.

```sh
./fpp check conformance/m1/borrow/valid.fplus --borrow-check
./fpp run conformance/m1/borrow/valid.fplus --std=m1 --system
./fpp check conformance/m1/borrow/escaped.fplus --borrow-check --diagnostics=json
FPP_FRONT_CHECKS=1 python3 conformance/m1/borrow/verify.py --modes cpu debug
python3 conformance/m1/language/verify_cleanup.py --modes cpu debug
```

The third command must exit 1 with FPP1601. The same source under `--system` alone checks that stale views cannot access a recycled allocation at runtime. Extend `--modes` with `llvm incremental lto` on a suitable Apple Silicon host.

## Scope of the guarantee

The [Fortran checker](../../../compiler/fxx/src/borrow_check.inc) runs on the typed graph after procedure instantiation. It recognizes the installed `memory` module by source identity, resolves calls by procedure index and follows owners through arguments, field projections, `Result` and `try`. Native declarations outside the installed `memory`, `threads` and `system_status` modules, shadowed trusted modules, additional native link inputs, raw storage functions and resource captures are outside this profile. The installed compiler, standard library, runtime and native build environment must be trusted. This option does not isolate arbitrary programs from files or operating system resources.

- A fresh buffer or matrix needs a release, a cleanup or a direct ownership transfer on each supported exit. Typed parameters are borrowed and cannot be released or returned. Owners may be passed to checked helpers. A view cannot escape its owner. A stored handle or a value copied through a `Result` has the same origin and lifetime.
- Views can be written. Concurrently live views of the same allocation require provably disjoint ranges. A subview suspends conflicting uses of its parent until the last use. A loop back-edge extends the lifetime of a view created outside it. An unknown interval can be used alone. Dynamic offsets, lengths, handles, generation, allocation budgets and element bounds still undergo runtime checks.
- Unproven control-flow merges, conditional destruction of outer owners, storage captured in arbitrary aggregates, indirect storage calls and cross-task storage transfers are rejected. Prefer a helper with an explicit signature or `with_buffer`. Rejections can include safe programs. This first profile covers `Buffer`, `View` and `MatrixStorage`. Tasks, channels, atomics, files and non-memory handles retain separate runtime rules.
- Under `--std=m1`, `defer` inside a typed function belongs to the current lexical block. Arguments are evaluated at registration. Exit runs registered calls in reverse order on fall-through, `try` failure, return and crossed loop scopes. Cooperative cancellation is a returned error. The first failed cleanup returning `Result` is attached to the enclosing result after pending cleanups, or reported as fatal for a non-Result function. Nested cleanup failure is recorded until function exit. The default 1.4 grammar accepts only outer-block `defer` and ignores cleanup results. Fatal assertions, invalid unwraps, external termination and failures inside a cleanup that abort execution have no unwind guarantee.

| Code | Diagnostic class |
| --- | --- |
| FPP1601 | Storage escape, aggregate or capture |
| FPP1602 | Use after release or transfer |
| FPP1603 | Release of a parameter, a deferred owner or a released owner |
| FPP1604 | Untrusted storage constructor, raw access, module or handle |
| FPP1605 | Missing cleanup or propagation before release |
| FPP1606 | Unproven origin, control flow or analysis limit |
| FPP1607 | Constant borrow outside parent bounds |
| FPP1608 | Writable ranges overlap or disjointness cannot be proved |
| FPP1609 | Unsupported deferred argument, indirect call or task transfer |
