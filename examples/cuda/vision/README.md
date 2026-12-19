# 三層手寫數字分類器的 NVIDIA 後端

[第一層](layer1.fplus) · [第二層](layer2.fplus) · [分類輸出](layer3.fplus) · [Fortran 主機端](network.inc) · [逐層檢查器](compare.F90) · [執行紀錄](../../../compiler/fxx/results/ai/ptx/vision/mnist/result.json)

**[Tesla T4 實卡驗證](../../../docs/cloud.zh-TW.md)通過。** 另以 1,000 筆合成影像、十個程序，完成 7,780,000 次 FP32 比對，差異 0 個。下方 MNIST 正確率來自早期 M5 主機驗算，和實卡測試使用不同資料。

```text
輸入     100 × 784
            ↓  FP32 矩陣乘法、偏置、ReLU
第一層   100 × 512
            ↓  FP32 矩陣乘法、偏置、ReLU
第二層   100 × 256
            ↓  FP32 矩陣乘法、偏置
分數     100 × 10  →  逐列取最大分數的類別
```

每個執行緒計算一個輸出，K 軸依序加總，最後才加入該欄偏置和需要的 ReLU。產生的程式碼不啟用近似數學和融合乘加。三次相依的呼叫按同一串流的順序提交，只在讀回時同步。每次 `infer_mnist` 載入三個模組、配置十塊緩衝區、上傳六份參數。每批只上傳新輸入，預設只讀回十類分數。驗算模式另外讀回兩層隱藏值。

## 哪些結果已核對

- 使用與[寬模型的 M5 實驗](../../heterogeneous/README.md)相同的 784 → 512 → 256 → 10 權重和 10,000 張 MNIST 測試影像。輸入先轉成 FP32 再乘以 FP32 的 1/255。按順序分為十組，每組 1,000 張。每輪換一個區塊尺寸，十個獨立程序輪換後每組都用過 32、48、64、96、128、160、192、224、256 和 512 個執行緒。
- [主機測試](../../../compiler/fxx/tests/ptx/vision.py)將 NVVM 的三個執行緒索引改為明確參數，使用 Clang 在 M5 編譯。檢查器實際走 [Driver API 呼叫](../driver.f90)，測試連結時提供[獨立的 Fortran 測試程式](../../../compiler/fxx/tests/ptx/host_driver.f90)處理模組、配置、複製與呼叫。它只轉送明確座標和緩衝區，不替代網路運算。每次呼叫還額外測一個極大區塊編號，確認輸出界線。
- 每輪檢查 7,780,000 個 FP32 元素，十輪合計 77,800,000 次與手寫循序 Fortran 逐位元比對，[差異為零](../../../compiler/fxx/results/ai/ptx/vision/mnist/trials.csv)。每輪 9,816 張分類正確。每一輪的 10,000 個類別合併後，雜湊皆為 `13881249c34bdd5f727d7694a5f91381ce6e8ae367db9189230e046fc0c64b41`，與[原 M5 追蹤](../../../benchmarks/results/ai/heterogeneous/wide/trace/runs.csv)的分類相同。重跑沒有增加不同影像的數量，分類一致也無法證明先前 Metal 和 ANE 的中間結果逐位元相等。
- 另以合成資料檢查 778,000 個結果和 49 個錯誤位置，驗證錯誤碼、資源釋放、區塊次序、分數讀回和暫存區範圍。原生 `device.sh` 不會連入測試程式。
- 三層網路和八個小型案例共 11 份 F++ 程式。八種架構共生成 [88 份 PTX](../../../compiler/fxx/results/ai/ptx/vision/modules.sha256)。NVIDIA ptxas 12.9.86 於隔離 Linux x86-64 客體完成兩輪組譯，[第一輪](../../../compiler/fxx/results/ai/ptx/vision/cubin1.log)和[第二輪](../../../compiler/fxx/results/ai/ptx/vision/cubin2.log)的 CUBIN 雜湊全部一致。另以附帶的 `assemble.sh` 重驗。

## 本機重跑與獨立的裝置測試

從專案根目錄執行。`VISION_MODEL` 指向[由檢查點匯出](../../heterogeneous/export.py)且含 `vision.bin` 的資料夾。`VISION_DATA` 是先前準備的 70,000 筆原始位元組影像和標籤所在資料夾，測試只使用最後 10,000 筆。公開來源包不含權重、圖片、標籤或個人路徑。

```sh
d=$(mktemp -d)
python3 compiler/fxx/tests/ptx/verify.py --directory "$d/kernels"
python3 compiler/fxx/tests/ptx/vision.py --ptx "$d/layers" --results "$d/synthetic"
python3 compiler/fxx/tests/ptx/vision.py --model "$VISION_MODEL" --data "$VISION_DATA" --runs 10 --results "$d/mnist"
# 在備有 ptxas 和 sha256sum 的機器，使用相同兩個資料夾
compiler/fxx/tests/ptx/assemble.sh "$d/kernels" "$d/layers" "$d/assembled"
```

有 NVIDIA GPU 的 Linux 主機可用[裝置腳本](device.sh)。指定可產生該架構的 LLVM 和對應的驅動，並確認 GNU Fortran 能連結 `libcuda`。腳本只處理自己建置的 PTX。正式比較需保留十輪結果及機器環境。不提供模型和資料路徑時只跑合成資料。

```sh
FPP_CUDA_SM=sm_80 examples/cuda/vision/device.sh "$d/native"
FPP_CUDA_SM=sm_80 examples/cuda/vision/device.sh "$d/device-mnist" "$VISION_MODEL" "$VISION_DATA"
```

裝置測試要求每一層逐位元相等，與主機採相同精度，不會在找不到硬體時偷偷改成主機模擬。若真實硬體在次正規數、捨入或其他情況產生差異，測試會保留失敗並以非零狀態結束。

## 不含權重的獨立 Linux 驗證包

[獨立說明](KIT.md) · [封裝工具](make_kit.py) · [執行器](portable.py) · [實體裝置查詢](device_info.f90) · [主機檢核](../../../compiler/fxx/tests/ptx/kit.py)

`FPlusPlus-CUDA-1.4.0.zip` 只需 Python、GNU Fortran 和測試裝置時的 NVIDIA 驅動。沒有完整 F++ 工具鏈也能測試。附有三層分類器的 F++ 來源，八種目標各三個 PTX 的雜湊須與正式組譯紀錄一致。未附 CPU 驅動替身、實際圖像或私人模型。

```sh
work=$(mktemp -d)
python3 -B compiler/fxx/tests/ptx/vision.py --runs 10 --ptx "$work/ptx" --results "$work/synthetic"
python3 -B examples/cuda/vision/make_kit.py "$work/ptx" "$work/kit"
```

- [M5 封裝測試](../../../compiler/fxx/results/ai/ptx/vision/kit/m5.log)兩份 ZIP 雜湊相同，含十個反例。執行器會拒絕將主機驗算結果認作原生 GPU 輸出。額外用[十輪合成輸入](../../../compiler/fxx/results/ai/ptx/vision/kit/trials.csv)重驗 7,780,000 個主機 FP32 值。
- [x86-64 Linux](../../../compiler/fxx/results/ai/ptx/vision/kit/linux-x86_64.log)和 [ARM64 Linux](../../../compiler/fxx/results/ai/ptx/vision/kit/linux-aarch64.log)均使用隔離的 QEMU 客體。以 Python 3.14、GNU Fortran 15.2 驗過全部原始碼，並確認沒有 `libcuda` 時會失敗且不產生成績。
- 真正的 `--device` 需要另備 Linux NVIDIA 實卡。每次記錄的是主機端完整呼叫時間，包含建立、傳輸、同步、讀回和清理。第 12 版發布後已另存 [T4 完整呼叫與核心時間](../../../docs/results/t4.json)。

## 多次請求

對已經備妥的影像，一次傳入 100 的倍數筆資料，`infer_mnist` 就能共用模組和參數。若請求逐次到達，可由外層 Fortran 呼叫 `rc=with_primary_context(0_c_int,run_requests)`。傳入不接收參數、回傳 `integer(c_int)` 狀態的同步函式。它必須正常回傳錯誤狀態，避免直接中止程序。外層只保留對指定 GPU 的參照，不切換呼叫端目前的環境。內層每次啟動仍會自行設定與還原環境。函式完成後釋放參照，若工作和清理同時失敗，優先回傳工作的錯誤。

[實作範例](reuse.F90) · [30 次配對的完整時間與限制](../../../docs/cloud.zh-TW.md) · [測試執行器](../../../ci/accelerator/reuse.py)

```sh
# 主機測試需要 F++、GNU Fortran、Clang 和 NVPTX 工具鏈
python3 -B ci/accelerator/reuse.py --host
# NVIDIA Linux 機器，會讀取已鎖定雜湊的公開 PTX 包
python3 -B ci/accelerator/reuse.py --device
# 離線重算已存的計時結果
python3 -B ci/accelerator/reuse.py --verify docs/results/t4-reuse.json
```
