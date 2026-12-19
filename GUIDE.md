> **1.4 development preview** · See the [current syntax and limits](compiler/fxx/LANGUAGE.md) and [new benchmark](benchmarks/language/README.md). The material below documents 1.3.

# From a table to a native executable

[Home](README.md) · [繁體中文](GUIDE.zh-TW.md) · [CLI](CLI.md) · [Language](compiler/fxx/LANGUAGE.md) · [Math](compiler/fxx/MATH.md)

## Fit a line offline

Start in the repository root. The example ships with eight synthetic measurements.

```sh
cd examples/regression
../../fpp test
../../fpp run -- 4.5
../../fpp build
./build/main 9
./build/main 4.5 predictions.csv
```

[main.fplus](examples/regression/main.fplus) reads the table and calls [fit.fplus](examples/regression/fit.fplus). The expected slope is 2, the intercept is 1 and the root mean square error is about 0.1. Querying 9 predicts about 19 and warns about extrapolation. The optional second argument writes eight fitted values to a new file. Use a fresh filename on each run.

Change the data while keeping its shape and reuse the executable. For a different row count, change the dimensions and slices in the source and rebuild. [test_fit.fplus](examples/regression/test_fit.fplus) checks the fit against a known line.

## Write your own module-based program

Save the following as `count.fplus` at the repository root.

```python
from stats import center
x = [1, 2, 3, 4, 5]
y = center(x)
assert sum(y) == 0
limit = arg(1, 1.0)
i = 0
count = 0
while i < len(y):
    if abs(y[i]) > limit:
        count = count + 1
    i = i + 1
print("Count", count)
```

`./fpp count.fplus` gives 2. `./fpp count.fplus -- 0` gives 4. The argument number starts at 1, while array indices start at 0. The compiler searches beside the entry file first and then in the standard library. Modules contain imports and function definitions. Import only the names you need. Cycles and duplicate names are rejected.

## Read and write arrays

Run this from the checkout root. The [source](compiler/fxx/samples/full/data.fplus) reads three rows of two FP64 values, subtracts the mean and writes a new CSV.

```sh
./fpp compiler/fxx/samples/full/data.fplus -- compiler/fxx/samples/full/data.csv centered.csv
```

`csv64(1, 3, 2)` reads the path in argument 1. A quoted path is also valid. `csv` uses FP32. Relative paths resolve from the working directory. Use finite decimal numbers separated by commas, with optional exponents. Omit headers, quotes and empty fields. Each line may contain up to 65,535 bytes. `save_csv` writes vectors or matrices, up to 2,520 columns per row.

## Interactive session

Run `./fpp repl`, then enter each line. End a block with an empty line.

```text
x = [3, 4]
norm(x)
from nn import silu
silu(x)
:list
:undo
:reset
:q
```

The REPL compiles and runs CPU programs. Successful assignments, imports and function definitions are replayed, so a file read may see changed contents. Output and top-level control blocks run once. Use [project mode](CLI.md) to build a reusable executable.
