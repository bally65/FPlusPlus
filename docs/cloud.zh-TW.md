# F++ 1.4 跨平台、NVIDIA 與發行驗證

[English](cloud.md) · [原版下載](https://github.com/bally65/FPlusPlus/releases/tag/v1.4.0-preview.12) · [六組雲端測試](https://github.com/bally65/FPlusPlus/actions/runs/50449305759) · [T4 原始數據](results/t4.json) · [GitHub 簽署工作](https://github.com/bally65/FPlusPlus/actions/runs/50449564463)

[第 12 版原始紀錄](https://github.com/bally65/FPlusPlus/tree/326962b32749bbc56e4c2d032d5de0240fd8590a)有 45 項符合當時的測試範圍。2026 年 12 月 19 日補上 S07 平台與 A05 裝置測試後，[48 項清單](acceptance.tsv)中 **47 項在所列範圍達標**，E04 仍部分完成。

## 從公開原始碼重新建置

[1a59f21 的完整測試紀錄](results/m5-1a59f21.json) · [六個雲端工作](https://github.com/bally65/FPlusPlus/actions/runs/50451870171) · [受測原始碼 ZIP](https://github.com/bally65/FPlusPlus/archive/1a59f2197210691ce689554ce4e6864a8e873607.zip)

從 GitHub HTTPS 重新下載乾淨的 [1a59f21](https://github.com/bally65/FPlusPlus/tree/1a59f2197210691ce689554ce4e6864a8e873607)，核對完整清單後，在 M5 執行 `ci/verify.sh m5`。12 個階段均通過，含 38 組核心測試、10,000 個語法輸入、兩條後端的差分、數值與清理檢查。前端覆蓋率為執行行 92.48%、函式 89.64%、分支 53.24%。同一版本在雲端六組主機重跑成功，兩組 Linux 另編譯 CUDA 主機端並通過 200,698 個捨入判斷控制案例。這次沒有重新訓練模型或重測舊的功耗數據。

## S07　六個主機環境

三種作業系統各兩種架構，全部在 [2340d07](https://github.com/bally65/FPlusPlus/tree/2340d07a2716a94ff91e56f6a7dc41ecc83b732d) 從原始碼建置與執行。這次使用 GitHub 託管的虛擬機，在對應系統與 CPU 架構上原生執行。它能驗證這些 CPU 工具的功能，尚無法證明所有實體機種的效能、驅動和全部語法均相容。

| 作業系統 | CPU | 編譯器 | 驗證紀錄 |
|---|---|---|---|
| Windows Server 2025 | x86-64 | GNU Fortran 16.2 | [10 個程式，5 個 PE 標頭 8664](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553012) |
| Windows 11 | ARM64 | LLVM Flang 23.1.8 | [10 個程式，5 個 PE 標頭 AA64](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663552680) |
| Ubuntu 24.04 | x86-64 | GNU Fortran 13.3 | [CPU、自舉、離線驗算](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553009) |
| Ubuntu 24.04 | ARM64 | GNU Fortran 13.3 | [CPU、自舉、離線驗算](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553066) |
| macOS 15.8.3 | x86-64 | GNU Fortran 15.3 | [12 個程式與三代自舉](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663553085) |
| macOS 15.8.3 | ARM64 | GNU Fortran 15.3 | [中文資料、自舉、編譯器快取](https://github.com/bally65/FPlusPlus/actions/runs/50449305759/job/155663552960) |

[工作紀錄摘錄](results/platforms.json)保留各組編號、系統、編譯器與通過訊息。兩個 Windows 環境均檢查中文站名、大於 2⁵³ 的整數、錯誤診斷、重複轉譯和純量編譯器自舉。[第一次測試](https://github.com/bally65/FPlusPlus/actions/runs/50448119906)卡在 Intel Mac 安裝 GCC。改用預先安裝的版本後，六組重跑均成功，才取消第一次工作。

## A05　NVIDIA Tesla T4

[用 Colab 重跑](https://colab.research.google.com/github/bally65/FPlusPlus/blob/dd8973a05565a2871593d03384160dc36ba2bb6e/ci/accelerator/FPlusPlus_CUDA.ipynb) · [量測程式](../ci/accelerator/check.py) · [完整輸出與時間戳](results/t4.json) · [三個 F++ 核心](../examples/cuda/vision/README.md)

第一輪編譯時，Colab 的 GNU Fortran 13 不接受以 `c_sizeof` 讀取假設形狀陣列的大小。[修正](https://github.com/bally65/FPlusPlus/commit/192b86e1d48b5cedea739c4c45bbde27f8bf8799)以各陣列的元素數乘以單一元素大小。筆記本先驗原始 ZIP，再套用已鎖定雜湊的 Fortran 主機檔。三個 sm_75 PTX、參考運算與逐位元驗收保持原樣。GNU Fortran 13 請使用筆記本或主分支。

Tesla T4 使用 580.82.07 驅動，CUDA Driver API 13.0，Linux x86-64。十個獨立程序輪替十種區塊大小，重用同一組 1,000 筆合成影像。每次處理 100 筆，每筆比對 512 與 256 個隱藏值及 10 個分數。**共 7,780,000 次 FP32 逐位元比對，差異 0 個**，十輪均得到預期的類別雜湊。

| 測項 | 次數 | 中位數 |
|---|---:|---:|
| 每個程序的第一次主機完整呼叫 | 10 | 232.803 毫秒 |
| 各程序後續完整呼叫 | 90 | 183.073 毫秒 |
| CUPTI 記錄三層核心執行時間合計 | 11 | 203.132 微秒 |
| CUDA 事件量得三層間隔合計 | 11 | 192.992 微秒 |

完整呼叫包含建立環境、載入模組、配置緩衝區、傳輸參數與輸入、執行、同步、讀回三層和清理。每個程序另測一次只讀回分數，未計入 100 次完整計時。CUDA 事件與 CUPTI 各用一次獨立執行，分別錄到 33 次核心啟動，包括額外的只讀分數測試。上表分別計算三層時間之和，再取 11 組中位數。CUPTI 的核心時間排除工作間隔和主機傳輸，CUDA 事件則另有同步成本。

這組資料驗證固定網路能在 T4 上執行，無法推算真實影像的正確率，也不能直接和 M5 比速度。[M5 三裝置追蹤](../benchmarks/results/ai/heterogeneous/wide/trace/cpu_summary.csv)及 [M5 以主機執行緒中間碼驗算 MNIST](../compiler/fxx/results/ai/ptx/vision/mnist/result.json)是另外兩項實驗。

Colab 筆記本只使用公開程式和合成資料。請使用**全新的專用 GPU 執行階段**，程式於完成或失敗後會釋放這台虛擬機。主分支可執行 `python3 -B ci/verify_cloud.py` 離線核對輸出雜湊、十輪逐筆結果、計時、區塊幾何與六組主機摘錄。離線檢查本身無法證明遠端硬體身分。

## 重用 CUDA 環境能省多少時間

[用 Colab 重跑](https://colab.research.google.com/github/bally65/FPlusPlus/blob/81247e47f7797e635827512a1efb229209fb3499/ci/accelerator/FPlusPlus_Reuse.ipynb) · [原始計數](results/t4-reuse.json) · [Fortran 範例](../examples/cuda/vision/reuse.F90) · [驗算與執行](../ci/accelerator/reuse.py)

同一張 Tesla T4，30 個獨立程序各跑三種方法。每種方法都處理同樣的 1,000 筆合成影像，以相同的 PTX 啟動 30 次，完整讀回兩層隱藏值和分數。每輪固定區塊大小，跨輪測十種大小，每種方法在每種大小的三個順序各出現一次。90 個工作負載共比對 **70,020,000 個 FP32 值，差異為零**，類別雜湊均符合預期。

| 1,000 筆工作量 | 完整時間中位數 | 對原方式的配對加速中位數 | 配對範圍 |
|---|---:|---:|---:|
| 每次 100 筆，分開呼叫十次 | 1,869.396 毫秒 | 1.00× | 基準 |
| 用 `with_primary_context` 共用 CUDA 環境，仍呼叫十次 | 208.835 毫秒 | 9.12× | 6.04～10.80× |
| 一次傳入 1,000 筆，在裝置分十批 | 209.476 毫秒 | 9.31× | 6.82～11.02× |

每個加速倍數先在同一程序內配對相除，再取 30 組中位數，因此兩個時間中位數直接相除會不同。兩種做法均在 30/30 組較快。完整計時包括建立和釋放環境。使用共用環境時，僅計內部十次呼叫的中位時間為 17.102 毫秒，未計外層建立及釋放，不能當成整體延遲。

批次呼叫使用既有的 `infer_mnist`，一次載入模組與參數。新增的 [Fortran 函式](../examples/cuda/driver.f90)則在多個同步請求之間保留一份 CUDA 主要環境參照，原始函式仍逐次設定與還原呼叫端的環境。這次加速來自避免重複建立環境，沒有改寫三個 GPU 核心，也沒有對照 MLX 或 Rattle。主機測試額外檢查 53 個錯誤位置與清理順序。

## E04　發布檔的來源

[GitHub 工作流程](../.github/workflows/verify-preview.yml)核對 10 個下載檔、1,772 個標籤版本檔案的內容與可執行屬性、兩份來源、Ed25519 預覽簽章、含 69 個套件的 SPDX 2.3 清單與離線結果。小型原始碼 ZIP 中的 PostgreSQL 報表為 0600，Git 與整合包為 0644，內容一致。

另一個獨立工作以 [78b59b7 的工作流程身分](https://github.com/bally65/FPlusPlus/commit/78b59b768305f1042d29ed27ceda676a2491fccf)簽署兩份聲明，一份涵蓋十個檔案的**發布後驗證**，另一份將 SPDX 清單綁定原始碼 ZIP。原始 M5 實測來自本機，原始預覽簽章使用一次性金鑰。GitHub 簽署的範圍不含維護者個人背書、第三方程式碼審查或 GitHub 推薦。

在可信任的主分支副本中，使用已登入的 GitHub CLI 執行下列命令，[核對程式](../ci/release/verify-github.sh)會指定儲存庫、工作流程與精確提交版本，逐檔檢查十份成品及一份來源物料清單。

```sh
downloads=$(mktemp -d)
gh release download v1.4.0-preview.12 --repo bally65/FPlusPlus --dir "$downloads"
ci/release/verify-github.sh "$downloads"
```

[離線檢查](../tools/release/README.md) · [安全通報政策](../SECURITY.md) · [第三方套件範例](../examples/libxc_package/README.md)

[外部 Fortran 目錄的追蹤單](https://github.com/Beliavsky/Fortran-code-on-GitHub/issues/169)說明維護者考慮於穩定後收錄。實際採用、獨立安全審查及長期維護紀錄仍待證明。
