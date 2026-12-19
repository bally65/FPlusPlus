# Apple M5 效能報告

[首頁](../README.zh-TW.md) · [English](README.md) · [第一次原始資料](results) · [第二次原始資料](results/repeat) · [驗收](../VALIDATION.zh-TW.md)

**2026-12-18**　Apple M5、32 GiB、macOS 27.2.1、GNU Fortran 16.2、Apple Clang 21、Flang 23.1.7、coremltools 9.0。兩次皆使用 F++ 1.3.0。目錄 `v12` 沿用這套基準測試首次加入時的版本號。

## 分清楚裝置分工與語言效能

[首頁](../README.zh-TW.md)把可跨裝置執行的 F++ 與四執行緒 C++ CPU 比較。若要看 CPU 核心實作的差距，`cpp_same` 保留排程器選出的裝置分工，僅替換 CPU 核心。部分排程可能分給 CPU 零列。

以下為**第一次／第二次**的中位時間，單位是毫秒，越低越好。

| 形狀 | F++ 自動排程 | 同排程換 C++ 核心 | 純 Metal | 強制三段分工 |
| --- | ---: | ---: | ---: | ---: |
| 1024³ | 3.752 / 4.268 | 4.451 / 4.729 | 5.698 / 6.050 | 5.256 / 5.165 |
| 512³ | 1.289 / 1.268 | 1.199 / 1.259 | 1.350 / 1.270 | 1.202 / 1.230 |
| 768 × 512 × 1024 | 3.036 / 3.173 | 2.869 / 3.270 | 4.150 / 4.140 | 2.586 / 2.599 |
| 1024 × 512 × 2048，限值 | 1.999 / 1.943 | 2.036 / 2.035 | 9.496 / 9.460 | 2.203 / 2.069 |

受限數值那一組對純 CPU 的加速最大。固定裝置分工後，差距縮小，領先者也可能改變。Accelerate 四組都最快，一般 FP32 三組每次計時都出現至少一個位元不相同的輸出。加總順序改變會影響捨入，不能據此判定數學精度較差。

## 如何計時與驗算

1. [資料產生器](../compiler/fxx/bench/v12/data.f90)以種子 27911 在本機建立合成陣列。輸入為 M × K，固定矩陣為 K × N。限值組的輸入是 −0.5 到 0.5 之間的 0.25 整數倍，係數取 −0.25、0、0.25。一般組使用約在 −1 到 1 之間的 FP32。
2. [測速程式](../compiler/fxx/bench/v12/measure.f90)每種形狀各啟動三個獨立程序，各自校準、暖機兩次、計時 21 輪。每輪更新輸入，七種方法共用相同輸入並輪換執行順序。先各取 21 輪中位數，再取三次啟動的中位數。每次完整測試每種方法共 252 筆計時。
3. 計時包含派工、裝置同步與必要修正。建置、調校、檔案讀寫、產生輸入與獨立驗算另計。[C++ 核心](../compiler/fxx/bench/v12/compare.cpp)採 8 × 8 分塊與相同的矩陣排列方式。固定順序的兩種 CPU 實作都關閉 fast math 和乘加收縮。BLAS 對照呼叫 Accelerate SGEMM。
4. 以固定順序的 CPU 結果逐位元比對。除 BLAS 外，各方法必須全數相符。每次自動排程核對 264,241,152 個 FP32 輸出值。一般 Core ML 分段可能需要 CPU 重算整段並替換不同值。實際裝置由系統決定，這兩次沒有另錄 ANE 硬體追蹤。

## 重用排程

每次測試使用三對獨立程序驗算 1024 方陣。每對都從新建的空排程目錄開始。[計時器](../compiler/fxx/tests/v13/cache/time.sh)確認首次未命中、重用時通過驗算，且輸出檔逐位元相同。第一次的**啟動到退出中位時間**從 633.133 降到 138.895 ms，第二次從 628.774 降到 141.069 ms。時間含裝置初始化與驗算。系統與 Core ML 快取仍然保留。[快取原理](../compiler/fxx/CACHE.zh-TW.md) · [第一次](results/cache.csv) · [第二次](results/repeat/cache.csv)

## 自己重跑

從專案根目錄執行，重算已附的 CSV 僅需 Python 3。

```sh
./fpp run benchmarks/summarize.fplus --std=m1 --cache --deny-unsafe
./fpp run benchmarks/summarize.fplus --std=m1 --cache --deny-unsafe -- benchmarks/results/repeat
```

硬體測試需要[選用工具鏈](../CLI.zh-TW.md)及 Xcode Metal 工具。先前的測量使用 coremltools 9.0 和 NumPy 2.5.5。主分支已改用 F++ 投影封裝器、Xcode Core ML 編譯器與 Clang。腳本會在 `build/` 建立新目錄，保留原先公布的結果。

```sh
./fpp doctor
./test.sh --m5
./benchmarks/run.sh
```

自備資料應使用無標頭、小端序、列優先的 FP32。固定矩陣變更時，請重建整個目錄。自動排程支援 `X @ W`，M 至少 256 且為 64 倍數，K 至多 2048 且為 16 倍數，N 為 128 倍數。

```sh
./fpp adaptive compiler/fxx/samples/dense1024.fplus --weights W.f32 -o mymodel
./mymodel/fxauto X.f32 Y.f32 1
```

[1.2 歷史報告](../compiler/fxx/M5-v12.zh-TW.md) · [1.3 排程器](../compiler/fxx/src/auto/engine.f90) · [測速腳本](run.sh)
