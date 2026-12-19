# 用 F++ 訓練手寫數字分類器

## 預覽版 12 複測

[新一輪的配對](../../benchmarks/results/ai/vision12/pairs.csv) · [摘要](../../benchmarks/results/ai/vision12/summary.csv) · [原始紀錄](../../benchmarks/results/ai/vision12/measurements.jsonl) · [測量程序](../../benchmarks/verification12.md)

從相同的十個起點重新訓練，八個方法共 80 次。GNU 和 LLVM 的步速對照中位數為 1.4513 和 1.3117 倍。正確率中位數為 97.89% 和 97.89%，品質判定通過 10／10 和 10／10。以相同參數交由 PyTorch 重播，合計 20 萬筆分類均相同。不同框架獨立訓練時的差異另列於配對表。

## 原先的設計與量測

<!-- /preview12 -->

[訓練程式](train.fplus) · [量測規則](protocol.md) · [自動微分 API](../../docs/ai.zh-TW.md) · [逐次配對](../../benchmarks/results/ai/vision/pairs.csv) · [原始數值](../../benchmarks/results/ai/vision/measurements.jsonl)

F++ 定義三個全連接層、兩次 ReLU、交叉熵和訓練迴圈。Fortran 建立反向計算圖並更新權重。CPU 矩陣乘法使用 Accelerate，另有不依賴外部 BLAS 的 Fortran MATMUL 路徑。資料備妥後，F++ 訓練執行檔可以獨立運行。驗收採 Apple M5、32 GiB、macOS 27.2.1、PyTorch 2.16.0、NumPy 2.5.5 和 Python 3.12.15。

## M5 實測

固定 FP32、批次 250、8 輪、使用相同初始權重和索引。10 組種子，8 個方法，每組每個方法在新程序執行。訓練和推論各自選當組最快的 PyTorch 設定為對照。表內是各自的中位數。速度比來自配對，無法直接用表內兩個中位數相除得到。

| 方法 | 訓練步／秒 | 相對最快 PyTorch | 推論影像／秒 | 測試正確率 |
|---|---:|---:|---:|---:|
| F++ GNU | 6,083 | 1.447 倍 | 4,010,829 | 97.890% |
| F++ LLVM | 5,528 | 1.313 倍 | 3,433,718 | 97.890% |
| PyTorch 單執行緒 | 3,522 | 0.838 倍 | 3,310,704 | 97.885% |
| PyTorch 四執行緒 | 3,057 | 0.727 倍 | 3,018,302 | 97.885% |
| PyTorch 保留 8 位元影像 | 3,791 | 0.900 倍 | 2,687,906 | 97.885% |
| PyTorch 融合 SGD 和 8 位元影像 | 4,207 | 1.000 倍 | 2,724,684 | 97.840% |
| PyTorch 編譯模式 | 3,247 | 0.772 倍 | 3,070,405 | 97.865% |
| PyTorch MPS | 3,466 | 0.824 倍 | 3,399,980 | 97.885% |

[完整統計](../../benchmarks/results/ai/vision/summary.csv)列出各方法峰值記憶體和 95% 重抽樣區間。表格以 CSV 為準。10 組速度比的中位數，GNU 區間為 1.436～1.459 倍，LLVM 為 1.307～1.320 倍。最慢一組分別為 1.420 和 1.304 倍。兩者對最快 PyTorch 訓練方法的正確率最大降幅為 0.06 個百分點。這組數字只描述此小型模型和這套輸入處理，無法外推到其他影像模型、語言模型或硬體。

### 輸出一致性

- 每個種子的 GNU 和 LLVM 存檔完全一致，包含參數、動量和步數。PyTorch 獨立讀取 FAD1，把每份 F++ 權重重算 10,000 張影像，20 次共 200,000 筆分類皆相同。這裡對照的是分類標籤，未要求各層 FP32 位元完全相同。
- 各框架各自從頭訓練，對當組訓練最快的 PyTorch 版本共 100,000 筆預測，228 筆分類有差異。F++ 的測試正確率落在 97.60%～97.97%。B05 以收斂和品質比較，不能把相近的準確率當成相同模型。
- 調校在第 0 組進行。固定批次的三次診斷執行中，八輪訓練時間為 0.670、0.434、0.338 秒，先把 ReLU 梯度與偏置累加向量化，再合併 SGD 的資料存取和逐批轉換像素。三份 FAD1 檔的雜湊一致。這是單次診斷，沒有混入正式試驗。

## 重跑

使用新的輸出目錄和檔名。下列第一步會從 [torchvision 的 MNIST 鏡像](https://github.com/pytorch/vision/blob/main/torchvision/datasets/mnist.py) 取回四個資料檔並核對 SHA-256。已有壓縮檔即可去掉 `--download`。套件內沒有影像或權重。從本目錄執行。

```sh
mkdir -p build
python3 prepare.py build/raw build/data --download
../../fpp build train.fplus --autodiff --cpu -o build/train-cpu
../../fpp build train.fplus --autodiff --llvm -o build/train-llvm
build/train-cpu build/data 0 8 250 build/example.fad
python3 checkpoint.py build/data build/example.fad
TORCHINDUCTOR_COMPILE_THREADS=1 python3 compare.py build/data build/trials --built build
python3 summarize.py build/trials
```

`compare.py` 需要支援 MPS 的 PyTorch，會在暫存目錄裡建立短期模型並於測試後清除。基準使用 `torch.compile` 的本機磁碟快取，納入每次新程序執行的時間另見 `process_s`。若要改變對照方法，指定 `--methods cpu llvm pt1 pt4 pt-packed pt-fused`，報告會保留方法名。正式表格須使用完整方法清單。另見 [固定速率 CPU 能量測試](energy/README.md)。
