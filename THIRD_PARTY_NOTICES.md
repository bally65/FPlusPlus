# Third-party notices

## fgpu

F++ is distributed as a standalone toolchain derived from [fgpu](https://github.com/bally65/fgpu).
The MIT copyright and permission notice for the contributing authors is preserved in [LICENSE](LICENSE).
The package contains the compiler, runtimes, tests and examples. The optional
Core ML tests generate synthetic input arrays locally.

## MLX (Apple Inc.)

The Metal 4 helpers in [compiler/fgnax.metal](compiler/fgnax.metal) use the per-thread
matrix-fragment layout, online softmax and transposed descriptor techniques adapted
from MLX. See [MLX Metal kernels](https://github.com/ml-explore/mlx/tree/main/mlx/backend/metal/kernels).
The parent project identifies steel/gemm/nax.h, steel/attn/kernels/steel_attention_nax.h
and quantized_nax.h as references.

MLX is distributed under the MIT License.

```
MIT License

Copyright © 2023 Apple Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
