# F++ 1.4 language preview

[Home](../../README.md) · [繁體中文](LANGUAGE.zh-TW.md) · [Executable tests](tests/v14) · [M5 measurements](../../benchmarks/language/README.md)

F++ compiles an indentation-based language to native programs. The front end, host lowering, runtime, and direct LLVM emitter are written in Fortran. Use UTF-8 source, four spaces per level and case-sensitive ASCII identifiers. A `#` starts a comment outside quotes.

```python
def gcd(a: i64, b: i64) -> i64:
    if b == 0:
        return a
    return gcd(b, a % b)

seen = set[str]()
for letter in "台灣🙂台灣":
    seen.add(letter)
assert len(seen) == 3
print("gcd", gcd(54,24))
```

## Experimental M1 profile

The [normative CPU specification](../../spec/m1/LANGUAGE.md) covers expressions, integer domains, cleanup, lifetimes, errors and the supported tensor subset. `--std=m1` enables the profile. `--std=1.4` preserves the preview default. Use `--stable-output` for consistent decimal printing alone. `--borrow-check` checks the supported native storage types and implies `--system`. These are explicit opt-ins. A successful compile cannot certify arbitrary foreign code.

For `solve_dense` read the return's `.ok` before `.x`. The result also has `.residual`, `.steps` and `.message`. Unknown fields produce a short list of available members. `int_arg` returns i64. Write `for i: i64 in range(n)` when comparing the index against another typed integer. [Rebuilt regression cases](../../conformance/m1/feedback/README.md) include both problems.

With `--std=m1`, real tensors accept an empty shape tuple, zero axes, negative subscripts and empty slices. One `-1` can infer an unambiguous reshape dimension. The [layout library](stdlib/layout.fplus) builds reusable row-major offset maps from `list[i64]` shapes. Its `apply64` checks each source index before gathering a flat binary64 payload. [Executable examples](../../conformance/m1/arrays/layout_contract.fplus) cover signed axes and invalid dimensions.

The optional `security` module uses OpenSSL on the `--services` boundary. Check the returned `Result` for `secure_random(n)`. `equal_bytes(a,b)` exposes length equality and uses the provider for the same-length content comparison. These ordinary byte arrays do not provide a key vault, secure erasure or end-to-end timing guarantees.

## Run and inspect

Run these commands from the repository root. The CPU route uses zsh and GNU Fortran. The LLVM route also requires Flang, opt and llc.

```sh
./fpp check compiler/fxx/stdlib/json.fplus
./fpp run examples/json_inspect.fplus --cpu -- examples/profile.json
./fpp run compiler/fxx/tests/v14/recursive.fplus --debug
./fpp build examples/json_inspect.fplus --cpu --stats --cache -o inspect
./inspect examples/profile.json
./fpp run compiler/fxx/tests/v14/tensors.fplus --llvm
```

`--debug` selects GNU runtime checks with `-O0 -g -fcheck=all -ftrapv`. `--stats` reports source and graph sizes and a sum of static array temporaries. This sum excludes dynamic storage and does not estimate peak RSS. `--cache` reuses local CPU executables after regenerating and hashing the host source, including the result of module expansion. The key includes tool identities, build scripts and selected environment settings. Every launch still executes the program. Metal bundles bypass the cache. Use only a trusted `FPLUS_BUILD_DIR`. Checksums detect accidental changes. Use a fresh directory when changing SDKs, libraries or toolchain configuration.

## Values and functions

| Syntax | Contract |
|---|---|
| `f32(x)`, `f64(x)` | Ordinary decimal literals default to FP32. Explicit `f64(-0.995)` parses the signed decimal as FP64. Converting an FP32 expression cannot recover discarded bits. |
| `i8(x)`, `i16(x)`, `i32(x)`, `i64(x)` | Signed fixed-width values. Direct decimal integer literals avoid floating-point intermediaries. Narrowing, nonfinite and fractional conversions are checked. Untyped integer constants for shapes are limited to ±2147483647. |
| `+ - * / // %` | Checked fixed-width arithmetic, widening to the larger signed width. Use explicit casts between integers and reals. Fixed-width `/` yields FP64. Floor division and modulo follow the sign of the divisor. |
| `bit_and`, `bit_or`, `bit_xor`, `bit_not`, `popcount` | `shl` discards high bits, `shr` zero-fills, `ashr` sign-extends. Shift counts must be nonnegative and less than the left operand's width. |
| `isfinite`, `isnan`, `isinf`, `signbit` | Numeric predicates. `trunc`, `floor`, `ceil` and `round` return floating-point values. Ties round away from zero. |
| `def f(x):` | Ordinary generic functions specialize at each call. Direct self-recursion with a base return uses a scalar FP64 signature. |
| `def f(x: i64) -> i64:` | Typed program functions are checked even when unused. They become native procedures with explicit arguments. Direct and mutual recursion are supported. Parameters can be scalars, strings, collections and records. Pass external state explicitly. |
| `struct Span:` and `enum Kind:` | Indent fields or named variants. Construct records positionally, read fields with `p.field` and compare named variants of the same enum. See [records](tests/v14/records.fplus). |
| `from module import f, Span` | Search beside the entry file and then in the standard library. Modules may contain declarations and imports only. Cyclic imports and duplicate names are rejected. |

## Control flow

`if`, `elif`, `else`, `while`, short-circuit `and` and `or`, and `not` are available in programs. A new name must be defined on each path reaching its use. Initialize loop-carried state before the loop. Preserve its shape. Use an explicit integer accumulator for checked counting.

`range` takes one to three arguments, excludes the stop value and supports negative steps. Small constant loops can be expanded. Larger loops and dynamic bounds become native loops. Runtime bounds must be integers in the exact range ±(2⁵³−1). The induction value uses FP64. If a range might be empty, initialize its variable before the loop to use that name afterwards. `break` and `continue` affect the nearest loop in the current function. A loop may return a value early.

In program mode specify `for i: i64 in range(...)` for exact signed 64-bit iteration. Supply one to three integer arguments, using `int_arg` for command line values. Each expression is evaluated once and converted to i64 with range checks. A zero step fails. The general form uses an explicit wider cursor and an exclusive stop test. The compiler may retain a narrow cursor when all intermediate values and the final increment fit. Initialize a pre-existing counter to i64 to keep it after a possibly empty range.

```python
a=i64(9007199254740993)
b=i64(9007199254741002)
for i: i64 in range(a,b,3):
    print(i)
```

The values are 9007199254740993, 9007199254740996 and 9007199254740999. The unannotated range retains its existing semantics. [Boundary tests](tests/v14/range64.py) cover both signs, empty intervals and exits near the endpoints.

## Text, collections and files

- `str` contains valid UTF-8. `len` counts Unicode scalar values. `byte_len` counts bytes. Grapheme clusters can contain several scalars. `s[i]` and `s[a:b:k]` support negative positions. `bytes(s)` preserves encoded bytes and `str(b)` validates before decoding. See [text](tests/v14/text.fplus) for `ord`, `chr`, `find` and `hex`.
- Double a quote inside a matching pair of quotes. A backslash is literal. Use `chr(10)` for a newline. Concatenation and repetition use `+` and `*`.
- `list[i64]()`, `dict[str, f64]()` and `set[str]()` have value semantics. Lists and dictionaries accept all four integer widths, both real widths, strings and bytes as elements. Keys are strings. Iterating over a collection takes a snapshot. Sets and dictionaries iterate in insertion order. Copies cost time and memory.
- Use `xs.append(value)`, `xs[i] = value`, `d[key] = value`, `s.add(key)`, `remove`, `discard`, `clear`, `reserve`, `len`, `capacity`, `has` and `key_at`. An absent key or invalid index fails on access. See [collections](tests/v14/containers.fplus).
- `arg(1)`, `int_arg(1)` and `text_arg(1)` accept optional defaults. `argc()` returns the argument count. `read_text` and `read_bytes` read local files. `write_text` and `write_bytes` create new files only. Treat programs as trusted local code.
- `from json import json_parse, json_quote` provides a strict JSON parser written in F++. Check `doc.ok`, then use `doc.kinds` and `doc.values` with JSON Pointer paths. The root key is empty. Container values give child counts. Number tokens retain the original spelling. The parser reports a zero-based UTF-8 byte offset with an error message. It rejects duplicate keys, unmatched surrogates and nesting beyond 256 containers.

## Tensors and kernels

`ones`, `zeros`, `arange`, nested literals and `reshape` have static extents and row-major storage. `a[:,1::2]`, `a[::-1]` and `a[i]` allow signed strides and omitted axes. A tensor slice needs static bounds and a nonempty result. Individual tensor indices must be nonnegative integral values. Elementwise operations align trailing dimensions and broadcast singleton axes.

```python
x = reshape(arange(24), 2, 1, 3, 4)
w = reshape(arange(40), 1, 2, 4, 5)
y = x @ w
assert rank(y) == 4 and size(y) == 60
assert y[1,1,2,4] == 2734
print(y[0,0,:,1::2])
```

`@` multiplies the last two axes and broadcasts leading batch dimensions. Vector-vector multiplication gives a scalar dot product. `transpose` swaps the last two axes. `sum` on signed integers checks an i64 accumulator. Other operations are described in the [math guide](MATH.md).

`kernel` and `object` use a fixed real C ABI. Pass disjoint contiguous buffers in input declaration order followed by an output buffer. `ir` targets a subset of elementwise operations, repeated suffixes and ordered reductions. Use `object` for general lowering. Metal handles eligible FP32 elementwise graphs. Batched multiplication and general language features run on the host. `adaptive` remains a separate static two-dimensional matrix route.

## Resource budgets

| Build setting | Default |
|---|---:|
| `FPP_MAX_NODES` and `FPP_MAX_STEPS` | 2,000,000 each |
| `FPP_MAX_LINES` and `FPP_MAX_LINE_BYTES` | 1,000,000 lines and 1,048,576 bytes per line |
| `FPP_MAX_RANK` and `FPP_MAX_ELEMENTS` | 256 logical axes and 268,435,456 elements per tensor |
| `FPP_MAX_NESTING` and `FPP_MAX_RECURSION` | 128 levels of syntactic nesting and 256 native calls |
| `FPP_MAX_MODULES` and `FPP_UNROLL` | 256 source files and 32 ordinary program iterations |
| `FPP_MAX_TEXT_BYTES` and `FPP_MAX_ITEMS` | 67,108,864 bytes and 16,777,216 collection entries |

These limits do not reserve memory. `FPP_MAX_PARAMS` defaults to 128, `FPP_MAX_FIELDS` to 256, `FPP_MAX_IDENTIFIER` to 255, `FPP_MAX_POWER` to 16, and `FPP_MAX_SPECIALIZATIONS` to 128.

## Preview 2 additions

### Runtime tensor extents

```python
def project(x: tensor[f32, 2], w: tensor[f32, 2]) -> tensor[f32, 2]:
    return relu(x @ w + 0.25)

rows = int_arg(1, 3)
x = arange(rows, 4)
x[0,1] = 7
w = ones(4, 2)
y = project(x, w)
print("rows", len(y))
print(y[::-1, :])
```

A runtime dimension in `arange`, `ones`, `zeros` or `reshape` produces a runtime tensor. `dynamic(x)` wraps a static real array. A `tensor[f32,2]` parameter fixes precision and logical rank while allowing different axis lengths. Constant shapes still use the specialized graph. See [runtime tensor tests](tests/v14/dynamic.fplus).

Fixed real arrays support reads and slicing. For indexed writes, wrap the initializer in `dynamic(...)`. For example, `x = dynamic(f64(zeros(2)))` permits `x[0] = 7` with bounds checking. A rejected fixed-array write points at the opening bracket.

- FP32 and FP64 runtime tensors support element updates, runtime strides, broadcasting, batched products, transposes and reductions. They own their data and can incur additional allocation and copy costs. All dimensions and slice lengths must be positive. A single tensor index must be nonnegative.
- `csv(path)` and `csv64(path)` scan the shape, then read the numeric data in a second pass. The path may be a string or a one-based command-line position. An explicit row count and column count can also be supplied. Only rectangular numeric CSV without a header is supported. `save_csv` creates a new file. See [CSV tests](tests/v14/runtime_csv.fplus).
- `monotime()` returns FP64 seconds from the system clock. Use the difference between two readings. Measure setup, conversion and I/O separately.

### Matrix algorithms

The ordinary `@` operator preserves reduction order. `strassen` and `winograd` use a single level of seven products, handling odd fringes separately. `scaled_strassen` and `scaled_winograd` first balance the inner axis. The inputs must be two-dimensional real matrices of the same precision. Reassociation can amplify round-off.

```sh
./fpp run examples/tensor_certificate.fplus --cpu
./fpp run compiler/fxx/tests/v14/sme_host.fplus --sme --stats
./fpp run compiler/fxx/tests/v14/seven_sme.fplus --sme
```

`--sme` opts into fused FP32 instructions on compatible Apple Silicon with LLVM tools. Static M and N must be multiples of 32, K a multiple of 16. A stack of left matrices can share a single right operand. The same constraints apply to each quadrant in a seven-product decomposition. Other host calculations retain the ordinary CPU path. The command reports an error if there are no eligible operations. It cannot be combined with `--gpu`, `--llvm`, `--cache` or `--debug`. Generated machine code requires an SME processor. [Measurements and calling convention](../../benchmarks/matrix/README.md).

### Interactive state

`./fpp repl` keeps snapshots of successful updates within the private session directory. It still checks prior source and compiles the next cell. Previously executed file operations are skipped. A failed cell retains the old variable state. `:undo` restores the previous snapshot and `:reset` clears state. Neither undoes external effects. `:list` shows stored statements. `:q` ends the session and removes temporary state.

## Serialization and scientific workloads

`json_encode(doc)` checks the pointer tree and returns a record with `ok`, `error` and `text`. Preserve the depth-first order and child counts when constructing a JsonDoc manually. Numeric lexemes remain unrounded. `json_array` takes a list of strings and `json_object` takes a dictionary of strings. See [the round trip](../../examples/json_roundtrip.fplus).

`fourier` supplies FFT, inverse FFT and reusable plans for positive complex FP64 lengths (n by 2). `linalg` includes partial pivoting, CSR and conjugate gradients. See [the wave example](../../examples/science/README.md) and [XOR-structured products](../../benchmarks/xor/README.md). A checked dispatch `xor_or_ordered64(A,B)` uses the transform only when both FP64 inputs meet the conservative exactness bound. `xor_matmul64(first,B)` assumes a matrix defined by the first row and permits different rounding. The default `@` keeps its existing order.

## Typed functions, checked propagation and modules

```python
interface HasCount:
    count: i64

struct Batch:
    name: str
    count: i64

def same[T](x: T) -> T:
    return x

def count_of[T: HasCount](x: T) -> i64:
    return x.count

def twice(f: fn[i64,i64], x: i64) -> i64:
    return f(f(x))

def inc(x: i64) -> i64:
    return x+1

assert count_of(Batch("messages",40))==40
assert twice(inc,40)==42
assert same("OK")=="OK"
```

- Imports support `import foo as bar` and `from foo import f as g`. Each typed body is lowered to a separate procedure. Generic type parameters are inferred from inputs. Constraints include `Any`, `Number`, `Integer`, `Real`, `Text` and named structural interfaces. `list[T]` and `tensor[T,2]` infer their element type. A concrete parameter list is reused for identical calls. Limit growth with `FPP_MAX_SPECIALIZATIONS`. Checking an unused template uses a representative type. An unannotated function still needs a concrete call for a full type check.
- Use a named, concretely typed function as a value. In `fn[A,B,R]` the last type is the result. `bind(f,env)` captures the first parameter of f by value. Type `closure[E,A,R]` denotes an E capture and one A argument. Closures can store whole typed records. The environment is immutable. See [working examples](tests/v14/callable.fplus).
- A function returning `Result[T]` may return `ok(x)` or `err("message")`. `try(operation())` extracts a successful payload or propagates an error. Accessing `.value` on failure is a fatal check. `defer release(resource)` snapshots arguments at the outer scope of a typed function. Direct typed calls are executed in reverse order on returns and propagated errors. A fatal check or process termination skips cleanup. Use explicit cleanup for operations that can fail and whose results are needed.
- `u8`, `u16`, `u32` and `u64` have checked, non-wrapping arithmetic. The internal carrier is a signed 128-bit Fortran integer. Left shifts discard bits above the declared width. Right shifts zero-fill. A shift count must fit the operand width. Arithmetic between signed and unsigned values requires explicit conversion. Integer sums use checked i64 or u64. There is no unsigned C representation in this preview.
- Run `./fpp build main.fplus --incremental --stats -o app` to use GNU submodules with per-unit cache validation. `--lto` also enables link-time optimization. ABI edits rebuild dependents. The front end still reads the whole graph. Keep the cache under your control. Compile imported native objects with `--link FILE`. See [C integration](../../examples/interop/README.md), [versioning](../../docs/compatibility.md) and [target coverage](../../docs/platforms.zh-TW.md).
- The interactive prompt supports `:vars`, `:type expression`, `:time`, `:list`, `:undo`, `:reset` and `:quit`. Many scalar, text and collection operations execute directly from the typed graph. Other cells are compiled. Set `FPP_REPL_ENGINE=native` to force the compiled route for comparison. No prior file writes are replayed.
- `./fpp check file.fplus --diagnostics=json` returns a JSON array on success or a front-end failure. Errors are written to stderr with one-based lines and UTF-8 byte columns. Native tool failures may still be plain text. Migrate direct signed FP64 literals with `./fpp migrate INPUT -o NEW` or add `--preserve-1.3` to retain the old intermediate FP32 rounding.

## Optional system modules

Pass `--system` for the POSIX worker, allocation, stream and IPC modules. Add `--services` for OpenSSL, SQLite and libpq. The [runtime guide](../../docs/runtime.md) includes resource limits and ownership rules. `unsafe_bytes(p,n)` immediately copies n bytes from a native pointer. The caller must guarantee valid, readable storage for the duration of that operation.

## Packed tensors and reverse mode

Use `pack_f16`, `pack_bf16` or `pack_f32` and their `unpack_` counterparts for low-precision storage. `quantize_i4` and `quantize_i8` pack groups along the last axis. `qlinear_i4` and `qlinear_i8` project directly from these packets. `--autodiff` links the single-owner FP32 tape. `--portable-ad` uses Fortran MATMUL. See [packet format and examples](../../docs/ai.zh-TW.md).

## Native tensor results and scientific modules

An imported C function that produces a tensor must designate a tensor input of the same rank and precision with `like PARAMETER`. Its dimensions determine the output. Every input tensor is still a read-only pointer followed by an element count. The call appends a separate zeroed output buffer and a `size_t` element count. The C return type is `int`. Status 0 publishes the result. Any nonzero status produces a runtime diagnostic. Inputs, outputs and callbacks are borrowed for the duration of the call only. See the [Fortran implementation](../../examples/interop/native_tensor.f90) and [calling program](../../examples/interop/use_tensor.fplus).

A tensor returned directly from a function can be written into an independent caller-owned buffer. A loop can transfer a result created by a call in that iteration after all reads are complete. Loop invariants, snapshots of deferred arguments and second consumers keep separate storage. The single-column matrix product groups eight output rows without changing the reduction order within a dot product.

- `--science` links the optional portable Fortran kernels for `banded` and `stringsim`. `banded.prepare` checks a square CSR operator with increasing, unique column indices inside the central three diagonals. It returns `Result[Tridiagonal]`. Call `linalg.multiply_csr` for wider or repeated columns. `banded.factor_spd` requires symmetry and positive pivots. Use it once, then apply `banded.solve` to each new right-hand side. `banded.conjugate` requires a positive-definite operator and tests its true residual. `banded.dense` uses four-column panels with partial pivoting. Use `linalg.solve_dense` or `linalg.solve_cg` if you need recoverable failures.
- `--accelerate` selects extra macOS BLAS, LAPACK and vDSP entry points. This flag does not silently replace `@` in existing programs. Use `accelerate.matmul`, `dense` or `solve_spd`, or call `accelerate.transform` with a `fourier.FourierPlan`. The FFT implementation uses a bounded, process-wide workspace cache, protected by a mutex. Call `release_fft()` to release it. Its return value counts the plans destroyed. Large lengths beyond the cached range fall back to the portable implementation.
- The [comparison](../../benchmarks/scientific/README.md) reports portable and Apple-specific measurements separately, including first-call cost and the slower cases. External library calls require a trusted ABI. They run in the same address space as the calling program.

## Strings, iteration and JSON access

```python
freq=counts("north south north".split())
assert freq.get("north",0)==2
assert freq.get("west",0)==0
for i,city in enumerate(freq):
    print(i,city,freq[city])
assert "::".join("a::b::::".split("::"))=="a::b::::"
```

`words(s)` and `s.split()` collapse runs of Unicode whitespace and omit boundary empties. An explicit separator must be nonempty and retains empty fields, including trailing ones. Text methods include `strip`, `splitlines`, `startswith` and `endswith`. `read_lines(path)` reads UTF-8 and returns a string list. String indexing counts Unicode scalar values without normalization. `join(parts, sep)` is also available as `sep.join(parts)`. `counts` returns `dict[str,i64]`. Dictionary `get` takes an eagerly evaluated, typed default without inserting a missing key.

`for i,value in enumerate(collection)` uses a zero-based `i64` index. The loop reads a snapshot. Use a list, dictionary keys, a set, text, bytes or a real vector. For nested data, `json_load(path)` parses a file. `json_children(doc,parent)` returns `Result[list[str]]` with immediate child pointers in document order. A scalar or missing parent produces a recoverable error. See the [JSON example](tests/v14/document.fplus).

## Axis selection and summation order

```python
n=int_arg(1,3)
x=reshape(f64(arange(n*4)),n,4)
y=x-mean(x,axis=-1,keepdims=1)
print(sum(y,axis=1))
print(sum(x*f64(0.5)+f64(1),lanes=8))
```

`sum`, `mean`, `min`, `max`, `argmin`, `argmax`, `variance`, `stddev` and `norm` accept a zero-based axis. Negative axes count back from the final dimension. Axis values may be chosen at run time. The optional `keepdims` argument must be the constant 0 or 1. With the default 0, a vector reduces to a scalar. With 1, the reduced dimension has length one. Extrema return the first index on ties. Indices use FP64 storage. Variance uses the population denominator.

Whole-array `sum` and `mean` accept `lanes=1`, `2`, `4`, `8`, `16` or `32` in program mode. They do not accept `axis` and `lanes` together. Each complete group adds into independent accumulators in row-major order. Combine the accumulators in increasing lane order, append remaining elements in input order, then divide for a mean. This is a numerical contract, independent of the size of machine vectors. The default is sequential. For `[1e16,1,-1e16,1]` a sequential sum gives 1 and two lanes give 2.

The CPU compiler can fuse up to six single-use, same-precision scalar broadcasts into a whole-array sum or mean in the same statement. Ordered additions remain ordered. Reuse, intervening effects or incompatible shapes and precisions preserve the required intermediates. `--stats` counts eliminated maps and explicit parallel reductions. [Rounding oracle](tests/v14/lanes.py) · [NumPy comparisons](tests/v14/axis.py) · [Build and runtime measurements](../../benchmarks/tradeoffs/README.md)

**Large FP32 reductions** can lose every 0.5 increment once the running sum reaches 2²³. Widen before accumulation with `sum(f64(x))`. A final `f64(sum(x))` cannot recover discarded increments. `sum(x,lanes=32)` can help on some inputs, with no general accuracy guarantee. See the [16,777,216-term example](../../conformance/m1/feedback/sum32.fplus).

## Denying native declarations

`./fpp check SOURCE --deny-unsafe` diagnoses `unsafe extern`, `unsafe export` and `unsafe_bytes` with FPP1404, including in imported dependencies and unused bodies. The CLI also rejects explicit `--link`. System modules that need native declarations are affected. File I/O remains possible. Use OS isolation when working with untrusted programs.

## Checked numerical operations

`banded.residual(a,x,rhs)` returns the FP64 Euclidean norm of `a*x-rhs` using the original tridiagonal coefficients, ordered accumulation and a binary scale. Use `--science`. The function checks shape and finite results. It can reuse a fixed-size workspace for lengths up to 512.

`accelerate.peak_bin(table,column)` takes successive signal samples in the rows of a real FP64 table. It returns a `Result[i64]` with the first maximum among computed nonnegative-frequency powers, including DC and the Nyquist bin when present. It uses the vDSP complex transform on supported powers of two and a complete spectrum at other lengths. Convert the index to frequency by dividing it by the sample count and the time interval. Use `--accelerate` on a supported Apple host. [Accuracy tests](tests/v14/peak.fplus) · [Detailed benchmarks](../../benchmarks/scientific/README.md)
