# 用 F++ 建置工具

[English](native-tools.md) · [M1 實測與限制](m1.zh-TW.md) · [獨立工具包](../compiler/fxx/tools/bootstrap/KIT.md) · [驗收程式](../conformance/m1/native/verify.sh)

請使用主分支原始碼。已發布的 1.4 預覽壓縮檔還沒有這批修改。完整版的編譯器和原生程式碼產生器仍以 Fortran 為主。獨立純量版由 F++ 實作編譯器，最終的機器碼交給 GNU Fortran 產生。

## 從專案根目錄試跑

```sh
./fpp run benchmarks/summarize.fplus --std=m1 --cpu --deny-unsafe
tools/report/build.sh --check
./fpp run tools/report/m1_chart.fplus --std=m1 --cpu --deny-unsafe
tools/report/core.sh
tools/report/core.sh --self
conformance/m1/native/verify.sh cpu
conformance/m1/native/reports.sh cpu
```

| 工作 | 實作 | 如何核對 |
|---|---|---|
| 重算 M5 配對實測 | [摘要](../benchmarks/summarize.fplus) | 兩批資料分別核對原版完整文字輸出。缺少試次或重複列必須失敗。 |
| 產生原生計時報表 | [語言](../benchmarks/language/summarize.fplus)、[矩陣](../benchmarks/matrix/summarize.fplus)、[XOR](../benchmarks/xor/summarize.fplus) | 重建十批語言、兩批矩陣與三批 XOR 的量測表。 |
| 產生 48 項審查表 | [網頁產生器](../tools/report/build.fplus) | 發布前檢查連結。使用 `--check` 時僅比對成品。 |
| 繪製矩陣比較圖 | [SVG 產生器](../tools/report/m1_chart.fplus) | 從三台主機重建 24 個配對點，離線驗證再核對區間。 |
| 封裝瀏覽器範例 | [弦振動實驗室](../examples/waves/embed.fplus) | 同一支程式交給日常版及自舉版分別建置，逐位元組比對。 |
| 封裝 Apple 投影模型 | [Core ML 寫入器](../compiler/fxx/src/tri/pack.fplus) | 在 Apple Silicon 比對舊版 FP16 資料、配置和每個輸出。 |

各平台仍需要對應的[工具鏈](../CLI.zh-TW.md)。獨立的數值對照、歷史實驗和部分測試保留 Python。過去用來重算的輸入存放在 [preview12](../benchmarks/results/preview12/README.md)，新工具不會呼叫這些舊檔。

## 自己編譯自己，現在做到哪裡

[以 F++ 寫的純量編譯器](../compiler/fxx/tools/bootstrap/seed.fplus)現在會用位元組位置掃描自身的程式碼。辨認換行後再逐行轉回 UTF-8，可避免反覆複製整個剩餘檔案。每一代都要和[啟動用原始碼](../compiler/fxx/tools/bootstrap/stage0.f90)逐位元組相符。獨立工具包翻譯程式時會清空外部工具搜尋路徑。裝好 [WebAssembly 工具](../examples/waves/README.md)後可這樣重跑。

```sh
./fpp self verify
./fpp bootstrap
examples/waves/build.sh --self wave-from-seed.html
examples/waves/build.sh wave-from-full.html
cmp wave-from-seed.html wave-from-full.html
```

兩個版本都用完整版產生一般與 SIMD 兩份 WebAssembly 核心。自舉版可以編譯負責封裝網頁的應用程式。完整張量、遞迴匯入、外部介面與裝置後端仍由日常版負責。

## 資料格式和裝置限制

- `byte_chr(n)` 將 0 至 255 之間的整數值轉成單一原始位元組。`base64_encode(b)` 使用標準字母表及等號補齊，不插入換行。M1 程式和自舉版都能使用。
- 日常版 M1 的 `format_fixed(x,d)` 接受有限實數和 0 至 18 位小數，四捨至最近可表示的十進位值，正中間時取偶數。需要雙精度請明寫 `f64`。
- `format_shortest(x)` 依原始精度產生可以還原同一組位元的最短數字。`format_general(x,d)` 取 1 至 17 位有效數字。兩者保留負零、拒絕非有限值。[Fortran 轉換程式](../compiler/fxx/src/runtime/shortest.inc)用整數比較兩側捨入邊界。[18,416 個測例](../conformance/m1/native/decimal.fplus)涵蓋兩種精度、正負號及所有有限指數。
- [CSV 與 TSV](../compiler/fxx/stdlib/delimited.fplus)要求標頭不重複、各列欄數相同。可處理引號內的分隔符號、連續雙引號和多行文字。[二進位欄位](../compiler/fxx/stdlib/wire.fplus)支援可用 i64 表示的非負整數，供固定投影圖使用。涵蓋的是 [Apple 模型格式](https://apple.github.io/coremltools/mlmodel/index.html)的一部分。
- Apple 路徑用同一份權重快照封裝與推論，保留原先的 FP16 准入條件。[Objective-C 介面](../compiler/fxx/src/tri/plan.m)透過公開的 [MLComputePlan](https://developer.apple.com/documentation/coreml/mlcomputeplan) 查詢偏好裝置。這個欄位無法證明當次真的同時動用多個裝置。實際重疊情形要用硬體追蹤確認。先用 `CORE_PY` 指定舊版的 Python 環境，再用 `conformance/m1/native/apple.sh 舊版專案目錄` 重跑。新路徑會刻意改用 `CORE_PY=/no-python`。

## M5 實測

[六支報表工具的配對實測](../benchmarks/results/native/reports.md)包含讀寫檔案及程序啟動，另列首次編譯的時間。

[原始紀錄與計算方式](../benchmarks/results/native/README.md)分開列出建置、程序啟動和重複推論。兩種尺寸最終產生的 FP16 權重與 MIL 運算指令一致。2,013,265,920 個 FP32 值全數相符。四個配置暖機後的配對速度比在 0.9963～1.0034 倍之間。較早的六組冷建置後首次執行測試包含啟動、校準及驗證，配對中位數慢 3.5%。少數樣本無法證明任何情況都不會變慢。

## 占比的算法

[核心計算程式](../tools/report/core.fplus)納入 `compiler/fxx/src/` 整個目錄及 `compiler/fxx/fxx.f90` 的所有 Git 檔案，包含 C 介面、Shell、Objective-C、F++ 和設定檔。[起始版本](https://github.com/bally65/FPlusPlus/tree/de34483591ed230c8d0744715021cc51b5f1f366)有 717,613 位元組，其中 Fortran 為 605,183。GitHub 側欄統計整個儲存庫。[語言設定](../.gitattributes)依實際用途辨識容易誤判的副檔名，保留 F++ 與 Fortran 的區別。
