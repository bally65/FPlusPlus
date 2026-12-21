# 弦振動實驗室 · WebAssembly

**[在瀏覽器開啟弦振動實驗室](https://bally65.github.io/FPlusPlus/waves/?lang=zh)** · **[Open the Wave Lab in English](https://bally65.github.io/FPlusPlus/waves/?lang=en)**

線上版預設為二次諧波。按「播放」，把橘色測點從 ¼ 移到 ½ 觀察節點，再切換到「基頻」。用手機也可操作，不需安裝或登入。按「匯出 CSV」可下載當下 257 筆位置和位移。

The hosted lab starts in the second mode. Press **Play**, move the probe from **¼** to **½**, then try **1st mode**. Choose **Export CSV** to save all 257 positions and displacements at that instant. The [hosted interface](https://github.com/bally65/FPlusPlus/blob/gh-pages/waves/index.html) adds English and Traditional Chinese controls to the same FP64 WebAssembly kernels as the offline example below.

[離線應用](index.html) · [F++ 計算核心](step.fplus) · [五種環境的輸出雜湊](../../compiler/fxx/results/platform/trials.csv) · [物理性質測試](../../compiler/fxx/results/platform/physics.log)

在電腦或手機上用支援 WebAssembly 的瀏覽器打開 `index.html` 即可使用。檔案內含普通與 SIMD 兩種 Wasm 模組。無需安裝套件、啟動伺服器或使用外部網路。瀏覽器負責畫圖、操作介面、輸出 CSV 和呼叫計算核心。每個時間步的位移更新由 F++ 程式產生的 FP64 核心執行。

## 先做三個實驗

1. 選「基頻」，把阻尼設為 0，按播放。觀察測點位移上下震盪，對照剩餘能量。
2. 選「二次諧波」，將測點移至 0.500 m。弦的中央是節點，位移會接近零。移到 0.250 m 可看到波腹。
3. 選「撥弦」，提高阻尼。按暫停，逐次前進 1/64 秒再匯出 CSV。每份檔案包含同一時間的 257 個位置，兩端是固定點。

格距為 1/256 m，時間步長 1/8192 s，波速等於兩倍基頻乘以弦長。Courant 數最高 0.75。對照測試從三種初始狀態、四種頻率和三種阻尼組合各跑兩秒，檢查離散能量、固定端點，以及無阻尼單一振型的解析解。兩種 Wasm 核心共比對 4,608 個對應樣本。測試結果只對這組網格和參數成立。

## 重建、檢查與更新

編譯需要 zsh、GNU Fortran、LLVM 的 opt 和 llc 以及 wasm-ld。若 Rust 工具鏈內有 rust-lld 也可用於連結。可設定 `LLVM_BIN` 和 `WASM_LD`。[F++ 封裝程式](embed.fplus)可以由日常版或自舉版建置。兩種方式都用完整版編譯 WebAssembly 核心，Node.js 用於獨立驗證。從套件根目錄執行。

```sh
./fpp wasm examples/waves/step.fplus -o step.wasm
./fpp wasm examples/waves/step.fplus --target wasm32-simd -o step-simd.wasm
examples/waves/build.sh
examples/waves/build.sh --self self-built.html
cmp examples/waves/index.html self-built.html
node examples/waves/physics.mjs
node examples/waves/verify.mjs step.wasm 1
```

每次升級先把新版放在新目錄，在瀏覽器打開新版 HTML 並試跑，確認後再替換舊捷徑。若需要回復，打開先前保存的 HTML。網頁沒有帳號或永久儲存的狀態，已匯出的 CSV 不受影響。

## Method

`step.fplus` implements a centered update for a damped unit string with fixed boundaries. Buffer order is the current 257-node displacement, previous 255 interior values, 255 squared Courant numbers, 255 damping coefficients times the step size and 255 output values. All five buffers must be disjoint. Step the initial data with zero initial velocity. The relative energy uses the squared half-step velocities and the cross product of the adjacent spatial differences. Smaller playback speed changes the presentation clock only.

The standalone page is built from `index.template.html`, `engine.js`, `view.js` and the compiled kernel. To distribute it, copy only the generated `index.html`. No network requests or installation are needed. Keep the previous HTML as a rollback copy.
