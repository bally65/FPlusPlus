## 1.4 預覽版驗收

[38 組 M5 回歸](compiler/fxx/results/v14/acceptance.log)包含 31 組基礎測試及 7 組額外 M5 測試。請用 [48 項驗收報告](docs/FPlusPlus_General_Language_Review.md)核對適用範圍。完整模型、硬體追蹤和長測另跑，不在 38 組裡。

> **1.4 開發預覽版**　以下保留 1.3 操作紀錄。新版請看[語法與相容性](compiler/fxx/LANGUAGE.zh-TW.md)和[實測及驗收結果](docs/FPlusPlus_General_Language_Review.md)。

# F++ 1.3.0 驗收

2026-12-18 獨立發行版已在 Apple M5、32 GiB、macOS 27.2.1 重跑 [11 組驗收](benchmarks/results/acceptance.log)，全部通過。[最新兩次 M5 效能實測](benchmarks/README.zh-TW.md)與[能階模擬驗證](research/spectra/README.zh-TW.md)另列。以下保留前一次整合的分項紀錄。

2026-12-17　Apple M5、32 GiB、macOS 27.2.1。本次在 1.2 來源包的獨立副本整合 1.3，保留舊版。驗收腳本為 [test.sh](test.sh)，[結果](compiler/fxx/results/v13/summary.log)共 11 組通過，0 組失敗。附錄中的 1.0 到 1.2 效能紀錄是歷史結果，這一版沒有重新宣稱跨工作負載勝過 C++。

|驗收組|內容|
|---|---|
|[編譯器](compiler/fxx/results/v13/compiler.log)|原始範例、除錯與最佳化輸出、18 種錯誤、LLVM、CPU 與 GPU 迴歸|
|[程式流程](compiler/fxx/results/v13/control.log)|分支、迴圈、短路邏輯、索引、模組範圍、CSV 及互動模式|
|[數學](compiler/fxx/results/v13/math.log)|67 個內建數值及 21 個模組輸出各以 CPU 和 LLVM 驗證，另驗 21 個 GPU 值與 11 種錯誤|
|[專案與安裝](compiler/fxx/results/v13/cli.log)|中文路徑、空格、命令列、測試探索、保護其他檔案、解除安裝後執行建好的程式|
|[實作範例](compiler/fxx/results/v13/project.log)|從 CSV 擬合直線，產生並執行原生程式|
|[模板](compiler/fxx/results/v13/templates.log)|舊版 .fxx 型別、寬度與多載、18 種錯誤|
|[向量](compiler/fxx/results/v13/vector.log)|FP32、FP64 及陣列尾端處理|
|[歸約](compiler/fxx/results/v13/reductions.log)|42 組長度、運算、精度的累加順序與越界檢查|
|[Metal](compiler/fxx/results/v13/metal.log)|三種工作寬度各比對一百萬個元素|
|[跨程序快取](compiler/fxx/results/v13/cache.log)|驗證命中、損壞、截短、變更環境與缺少目錄的行為|
|[裝置分工](compiler/fxx/results/v13/adaptive.log)|混合排程、指定三段、批次與逐筆驗證、錯誤檔案大小|

一般 CPU 驗收用 `./test.sh`，完整 M5 驗收用 `./test.sh --m5`。需要 gfortran、Flang、LLVM、Xcode Metal Toolchain 及可匯入 coremltools 和 NumPy 的 Python。測試目錄在 compiler/fxx/build 下，首次建置及模型匯出需等待。模型檢驗通過不等於 ANE 必定執行每一輪。1.3 未重新錄製 Instruments 硬體追蹤。

每個後端的數值精度規格見 [MATH.zh-TW.md](compiler/fxx/MATH.zh-TW.md) 與 [M5-v12.zh-TW.md](compiler/fxx/M5-v12.zh-TW.md)。本版另以 1.3 前端和新版執行器實測三次獨立的排程快取重用，[原始時間](compiler/fxx/results/v13/m5-wall.csv)以程序開始到退出為範圍，詳見[快取說明](compiler/fxx/CACHE.zh-TW.md)。

原始碼包可在根目錄用 `shasum -a 256 -c MANIFEST.sha256` 核對。雜湊用於辨識檔案是否改變，不是第三方的軟體簽章。
