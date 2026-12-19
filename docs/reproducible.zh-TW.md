# 同一個 F++ 專案能否建出完全相同的程式

[測試程式](../compiler/fxx/tests/quality/reproducible.py) · [多輪檢查](../compiler/fxx/tests/quality/repro_sweep.py) · [快取工作方式](cache.zh-TW.md) · [平台範圍](platforms.zh-TW.md)

這份驗收分開回答三個問題。輸入相同時，計算結果是否相同。兩次編譯的機器碼是否相同。換一個建置資料夾後，整份可執行檔是否相同。數值相同的程式仍然可能包含不同的診斷路徑、識別碼或指令排列。

## 哪裡曾經不一致

1. **暫存路徑。** GNU Fortran 與 Flang 會將部分執行期錯誤位置寫進程式。早期兩份輸出可以含有各自的隨機 `job.*` 目錄。新流程讓 GNU 使用穩定的主程式檔名，改善可攜式矩陣運算的配置診斷，並讓選定的數值支援程式和 Flang 產碼使用 `/FPlusPlus/` 開頭的邏輯名稱。此名稱只供診斷，不會在磁碟根目錄建立資料夾。
2. **張量的維度與步長。** 對同一份[資料處理程式](../examples/observations.fplus)連續編譯十次，Flang 產生四種中間碼和兩種機器碼。切片的輸入描述由 `reshape` 建立，步長來自區域陣列。把這兩個參數標成 `contiguous` 後，十二次都建出相同的物件檔和可執行檔。仍看得到兩種等價的 LLVM 判斷順序。此宣告只適用於描述切片的陣列，使用者仍然可以反向或跨步取值。
3. **科學程式。** [中間版的十對結果](../compiler/fxx/results/quality/reproducible/intermediate-pairs.csv)中，LLVM 科學程式仍有差異。分段比較後，發現 `science.o`、`accelerate.o` 和 `apple.o` 固定，差異在主程式的 `tensor_pick` 和 `tensor_layout`。關閉步長特化的試驗仍有差異。因維度向量與傳入的前段都是連續的，[明確指定 Fortran 的配置](../compiler/fxx/src/runtime/tensor.inc)後，十二次的物件檔和執行檔均相同。沒有全域停用向量化或放寬浮點精度。

| 程式 | 獨立建置次數 | 觀察到的執行檔種類 | 紀錄 |
|---|---:|---:|---|
| 觀測資料，初版 | 10 | 2 | [雜湊](../compiler/fxx/results/quality/reproducible/observations-original.csv) |
| 觀測資料，指定切片資訊連續 | 12 | 1 | [雜湊](../compiler/fxx/results/quality/reproducible/observations-contiguous.csv) |
| 科學程式，第一次定位 | 5 | 2 | [雜湊](../compiler/fxx/results/quality/reproducible/science-first.csv) |
| 科學程式，另試 `-fno-version-loops-for-stride` | 5 | 2 | [雜湊](../compiler/fxx/results/quality/reproducible/science-flag.csv) |
| 科學程式，指定維度和步長連續 | 12 | 1 | [雜湊](../compiler/fxx/results/quality/reproducible/science-contiguous.csv) |

表中的 `.ll` 只移除第一行由暫存目錄決定的 `ModuleID` 註解再計算雜湊。物件和執行檔均比較原始完整位元組，包括連結器寫入的識別碼和本機簽章。

## 獨立資料夾測試

每組在兩個不同的根目錄複製來源，其中一個目錄含中文與空格。各自使用獨立編譯器目錄，不沿用前一組的應用程式。除了比較大小和 SHA-256，同時檢查是否含有測試根目錄、隨機建置路徑和本機使用者路徑。觀測資料應用還會讀取指定的 JSON 檔並核對中文站名和大整數。

```sh
python3 -B compiler/fxx/tests/quality/reproducible.py
python3 -B compiler/fxx/tests/quality/reproducible.py --m5
```

第一個指令測試 GNU CPU、可攜式自動微分與科學程式。第二個指令在 M5 上測試 GNU、Flang 與 Apple Accelerate。若已經從可信來源建好 [Qwen3 的兩個函式庫](../examples/qwen/README.md)和[裝置分工程式庫](../examples/heterogeneous/README.md)，可再加上兩個推論程式、裝置分工和能耗程式。測試只讀取四個指定的動態程式庫，沒有載入權重或個人訓練資料。

```sh
work=$(mktemp -d)
python3 -B compiler/fxx/tests/quality/reproducible.py --m5 --bridges "$PWD/examples" --csv "$work/pair.csv"
python3 -B compiler/fxx/tests/quality/repro_sweep.py "$PWD/examples" "$work/series" --jobs 2
```

這是相同原始碼、相同本機工具鏈、相同連結函式庫的測試。未聲稱第三方函式庫本身從原始碼重建時相同。更換作業系統、工具鏈、CPU 目標、框架、原生連結物件或除錯選項後，仍需另外確認。保留完整除錯路徑的產物不列入本項驗收。

## M5 的完整測試

[十輪逐項摘要](../compiler/fxx/results/quality/reproducible/trials.csv) · [編譯器和四個函式庫的雜湊](../compiler/fxx/results/quality/reproducible/setup.json) · [完整日誌](../compiler/fxx/results/quality/reproducible/rebuild.log) · [可攜式 CPU 對照](../compiler/fxx/results/quality/reproducible/portable.csv)

在 M5 以兩個工作同時建置。每輪重新建立兩個不同的目錄，每個目錄建置十個應用。十輪共取得 200 份執行檔，100 對檔案內容完全相同。每個程式在 20 個目錄中都只有一個 SHA-256。這一次沒有把產物複製成兩份來比較。

| 工作 | 程式 | 每輪配對 |
|---|---|---:|
| 讀取中文觀測、張量和整數 | GNU、LLVM | 2 |
| MNIST 訓練 | GNU、LLVM | 2 |
| 科學運算 | GNU、LLVM | 2 |
| Qwen3 推論 | 原生混合精度、共用 MLX 的 BF16 | 2 |
| 異質運算 | 分類和能耗紀錄 | 2 |

較早兩批測試在全部建置完畢後，因統計腳本誤將路徑物件當陣列下標，未完成來源一致性檢核。兩批均另外比對輸入檔案、函式庫與每列摘要。修正後從新的目錄再跑完整十輪。上表和日誌只計最後一次完整通過的資料。可攜式版本另在 GNU 不連結 Accelerate 的情況下檢查三對檔案，特別涵蓋 `MATMUL` 失敗時使用的檔名。

使用 `python3 -B tools/report/verify.py` 可以離線重算表格並比對受測原始碼的摘要。要重建產物，請執行上一節的指令。
