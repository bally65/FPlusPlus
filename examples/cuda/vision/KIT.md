# F++ 1.4 · NVIDIA Linux 驗證工具

這是獨立的三層 FP32 分類器測試。輸入由 Fortran 依固定規則產生，沒有下載、連線、帳號、私人資料集或已訓練的模型。請先核對外部發行紀錄。`MANIFEST.sha256` 用來確認展開後的內容，不能單獨證明發行者的身分。

需要 Python 3.11 以上和 GNU Fortran。先在解壓目錄執行以下命令。

```sh
python3 -B run.py --check
```

此步會檢查整包雜湊、24 個 PTX 的目標和入口，並在暫存目錄編譯三個 Fortran 單元。無需 NVIDIA 驅動，不能算作實卡驗收。

在 64 位元 Linux 上，需要相容的 NVIDIA 顯示卡和可供連結及執行的 CUDA Driver API 函式庫。程式使用目前程序可見的第 0 張卡。要自行指定時，請先設定 `CUDA_VISIBLE_DEVICES`。使用一個新目錄儲存結果。

```sh
python3 -B run.py --device ./device-results
```

程式從驅動讀取裝置名稱、支援的 CUDA API 版本和運算能力，只接受與內附 PTX 完全相符的目標。內附 sm_70、75、80、86、89、90、100、120。無相符裝置、找不到驅動、初始化失敗、運算結果不合或輸出目錄已存在時，測試會失敗。沒有 CPU 模擬的替代路徑。保留失敗的目錄以便檢查。

每次程序處理相同的 1,000 組合成輸入，每 100 組為一批。十個程序輪換十種區塊大小。每個執行緒依序做乘法及加法。前兩層使用 ReLU。每次都檢查兩層隱藏輸出和分類分數，合計 7,780,000 個 FP32 元素，要求與 CPU 有序計算逐位元一致，並比對整份類別序列的 SHA-256。合成資料不測預測正確率。

成功會保留 `device.log`、`run-01.log` 至 `run-10.log`、`calls.csv` 及 `result.json`。主機時鐘涵蓋一次 `infer_mnist` 的建立、參數與輸入搬移、執行、同步、分數與隱藏層讀回及清理。另列每個程序第一次呼叫和後續的分布。這份數據只描述完整驗證呼叫，不能作為純核心速度、實際功耗或跨框架排名。驅動資訊和文字紀錄也無法取代獨立的硬體追蹤。

## English quick start

Use Python 3.11+ and GNU Fortran in this extracted directory. `python3 -B run.py --check` validates the source checksums, 24 PTX files and three Fortran compilation units without a GPU. On a supported Linux NVIDIA machine with linkable `libcuda`, `python3 -B run.py --device ./device-results` selects the exact architecture of visible device zero and runs ten synthetic trials. The output directory must be new. The driver path has no host fallback. All 7,780,000 FP32 comparisons and the class digest must match. Call timings include driver setup, copies, computations, synchronization and cleanup. Keep failed attempts with the other results. No model weights or private inputs are required or included.

[Device queries](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__DEVICE.html) · [Compute capability attributes](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__TYPES.html) · [Driver API version](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__VERSION.html)
