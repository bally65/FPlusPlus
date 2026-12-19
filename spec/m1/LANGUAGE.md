# F++ core language · m1.0-experimental

[Grammar](grammar.ebnf) · [Positive and negative programs](../../conformance/m1/language/productions.json) · [Numeric contract](NUMERICS.md) · [Ownership and concurrency](EXECUTION.md) · [Query the compiler](../../compiler/fxx/features.json)

This document defines the experimental CPU program profile. **Must** denotes required behavior. A constraint can reject a syntactically well-formed program. The normative syntax is the labeled grammar with the lexical and contextual restrictions below. The kernel and raw native entries are separate surface forms in the compatibility profile. Backends and library functions have additional availability constraints.

## L01 · Selection and compatibility

`./fpp --features` returns the language profiles, target families and limits in JSON. `doctor` probes the local machine. The default and `--std=1.4` select preview behavior. `--std=m1` opts into checked memory imports, experimental real tensor shapes, explicit IEEE operations, deterministic numeric print formats and block-scoped cleanup. For a program importing native storage or threads, add `--system` to link the runtime. `--borrow-check` enables checked storage separately, including the system boundary. `--stable-output` changes only the printed numeric format. `--array-preview` enables the real tensor extension on the Unix launcher. A source or flag change must invalidate the relevant cache result.

The capability document reports the language contract. A device listed there can be unavailable on a given installation. Unsupported native libraries, a GPU in this CPU profile, unknown switches or multiple standard selections must be rejected. The standalone bootstrap, REPL, compiler kernels, low-level libraries and ordinary CPU program entry points have distinct feature sets.

## L02 · Source and names

Each statement occupies one logical line. LF and CRLF terminate lines. Blank and comment-only lines are ignored. Indentation increases by four ASCII spaces per block. The first unquoted `#` starts a comment. Do not use tabs in a statement. In the grammar, `NL` is a line boundary, `INDENT` and `DEDENT` mark changes of indentation, `letter` is ASCII A–Z or a–z, `digit` is 0–9, and `SQ` and `DQ` are the two quote characters. `nonSQ` and `nonDQ` exclude their delimiter and line endings. `nonNL` excludes line endings. Strings double the matching delimiter to quote it. Backslash has no escape semantics. Source strings must be valid UTF-8. String indices count Unicode scalar values. `byte_len` counts encoded bytes. No normalization is implicit.

Names are case-sensitive. Aliases and user symbols resolve before ordinary built-in functions where allowed. Keywords in statement position are contextual. A program needs observable work such as printing or an assertion. `check` can inspect declarations without an executable entry. Imported modules contain declarations and imports only. Cyclic imports are errors. Normal resolution searches the local tree, explicitly supplied package directory and installed library. Checked native modules cannot be shadowed. A module alias reserves its name.

## L03 · Grouping and evaluation

| From tightest binding | Rule |
|---|---|
| Grouping, indexing, members, calls | Consume postfix operations left to right. Array literals have at least one element and uniform shape. |
| `**` then prefix `+` and `-` | Powers consume a factor on the right. The exponent must be a positive compile-time integer within the power budget. Repeated multiplication follows increasing power. `-2**2` is −4. |
| `* / // % @`, then `+ -` | Left associative within each level. `@` means a supported vector or matrix contraction. |
| `== != < <= > >=` | At most one unparenthesized comparison per comparison expression. |
| `not`, then `and`, then `or` | Scalar conditions use zero as false. Boolean connectors short-circuit and produce numeric truth values. |

Evaluate operands, call arguments and print arguments in source order. Only the selected branch executes. All print arguments finish before the first part of the line is written. Observable checks, native calls, mutations and ordered reductions must retain their effects. Optimizers can elide representation changes or group independent cells only when these effects and the applicable precision contract are preserved. Arithmetic after a failed operation must not repair that failure. The [integer contract](NUMERICS.md) specifies per-operation checking.

## L04 · Values and scope

Assignment binds a value. A rebinding does not mutate a previous binding held elsewhere. A mutable tensor or collection assignment has value semantics. Data can be shared until a write becomes observable. Iterating a collection takes a snapshot. Lists preserve order. Sets and dictionaries use UTF-8 string keys and insertion order. Dictionary lookup of a missing key fails unless an explicit default is requested. User records are constructed positionally with checked types. Enumeration members are qualified and comparable only for equality or inequality. A type parameter must be declared, inferred consistently and satisfy its constraint. Interfaces constrain fields and do not construct values.

An untyped function specializes at a call site. Concrete typed procedures have a declared result and typed parameters. A call must satisfy the complete signature. A function value carries its signature. `bind` freezes an environment value and produces a closure. There is no implicit native storage capture in the borrow profile. An escaping closure cannot contain an owner or view. The normal checker also tries representative template instantiations. Only actual instantiations are covered by the storage proof. Representative inputs do not prove every possible generic instantiation.

## L05 · Flow and exits

A name introduced in a conditional may be used afterwards only when initialized on every continuing path. A loop can be empty. Initialize any post-loop binding in advance unless non-emptiness and binding are established statically. Iterations evaluate range arguments once, use an exclusive stop, and reject zero steps. `break` and `continue` affect the nearest loop of the current function. `for i: i64 in range(n)` is the exact integer form. Two variables require `enumerate`. Untyped dynamic range indices are real64 for compatibility.

`ok(x)` and `err(message)` produce the current procedure's `Result[T]`. `try` extracts the value on success or propagates the error immediately. Reading a failed `.value` is fatal. `defer` requires a direct typed call. Argument evaluation is immediate. The [cleanup contract](EXECUTION.md) defines its scope, order and failure behavior.

## L06 · Ambiguity and invalid inputs

| Form | Required resolution |
|---|---|
| `2**3**2` | Evaluate the exponent first. Reject a value beyond the configured budget. |
| `-2**2` and `(-2)**2` | Distinct grouping, with results −4 and 4. |
| `a < b < c` | Reject. Write two comparisons connected by `and`. |
| `i64(9007199254740993)` | Parse digits directly as an integer. An existing floating value cannot recover lost bits. |
| `ones(())`, `ones(0)` and `ones()` | Rank-zero scalar, zero-length vector, and an invalid call respectively under M1. |
| `a[::-1]` and `a[:-1:-1]` | Omitted and explicit negative stops differ. |
| `f64(sum(x))` and `sum(f64(x))` | Widen the rounded result or widen each input before accumulation. |
| Invalid shift in a skipped right operand | Do not execute its runtime check. Both operands must still type-check. |
| Outside proven storage lifetimes | Reject at compile time or use specified runtime guards. |
| Invalid foreign pointer, untrusted native code, unsynchronized foreign data race | Outside the safe profile. No behavior guarantee. |

## L07 · Diagnostics and budgets

The structured `check --diagnostics=json` record has a one-based source line, a one-based UTF-8 byte column and a stable class code. Text output positions the caret at the operator for arithmetic and comparison type errors. Common CJK characters, emoji and combining marks receive an approximate terminal width. Terminal fonts and grapheme clusters can differ. A checked program failure exits 1 with the source line and available F++ call frames. An invalid CLI invocation has its own status.

| Class | Meaning |
|---|---|
| FPP1000 | General syntax or semantic diagnostic |
| FPP1101–1102 | Unresolved names |
| FPP1201–1203 | Scalar, generic or tensor parameter type mismatch |
| FPP1301–1302 | Cyclic or missing import |
| FPP1401, FPP1402, FPP1404 | Invalid foreign symbol or ABI, or unsafe access denied |
| FPP1501 | Existing node limit or unsupported PTX operation. Consult the message. |
| FPP1601–1609 | [Storage diagnostics](../../conformance/m1/borrow/README.md) |
| FPP1701 | IEEE intrinsic type or arity |
| FPP1801 | Unsupported OpenCL kernel form, shape or precision |

The [budget initializer](../../compiler/fxx/src/storage.inc) supplies hard minima, maxima and defaults. Default limits include 2,000,000 nodes and expansion steps, 1,000,000 lines, 1,048,576 bytes per line, 256 modules and axes, 268,435,456 elements per tensor, 16,777,216 collection entries and 67,108,864 text bytes. Default syntactic depth is 128 and the call depth limit is 256. Resource exhaustion produces a diagnostic where checked. These limits do not reserve memory or guarantee successful operating-system allocation.
