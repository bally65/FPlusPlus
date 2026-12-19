# 在 M5 執行 Qwen3

## 預覽版 12 複測

[新一輪的配對](../../benchmarks/results/ai/qwen12/cases.csv) · [摘要與區間](../../benchmarks/results/ai/qwen12/summary.csv) · [逐次輸出](../../benchmarks/results/ai/qwen12/measurements.jsonl) · [程序](../../benchmarks/verification12.md)

重新建置後執行 540 個程序，沿用同一份模型、輸入和順序。BF16 仍共用 MLX，180／180 組輸出與對照一致。提示和解碼幾何平均速度比分別為 1.1007、1.0026。獨立的 Fortran／Metal 混合精度有 80／180 組相同。不能把混合精度產生不同序列的速度列入等品質比較。這批按原規則的 B04 判定為**通過**。各組 footprint 和 RSS 峰值比分別最大 1.0212、0.9496，逐次配對的最大 RSS 比為 0.9496。

提示處理的 95% 配對重抽樣區間為 1.0995～1.1029，橫跨 1.10 的挑戰線。解碼為 1.0015～1.0032。這份資料不足以證實穩定快 10%，也無法將共同呼叫 MLX 的結果推論為獨立後端的速度。

### 完整序列一致性

每格取十次中**第一個出現分歧的位置**，從 1 起算。「全同」代表這個模型和題目的十次輸出都和 mlx-lm 一致。表中只列獨立的混合精度實作，BF16 的每組結果另見[完整表格](../../benchmarks/results/ai/qwen12/cases.csv)。

| 模型 | 天空 | 河流 | 程式 | 計數 | 抄寫 | 觀測 | 完整序列相同 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.6B | 全同 | 45 | 29 | 10 | 全同 | 5 | 20／60 |
| 1.7B | 11 | 58 | 57 | 全同 | 全同 | 67 | 20／60 |
| 8B | 50 | 17 | 全同 | 全同 | 全同 | 全同 | 40／60 |

若只檢查第一個生成 token，會有 180／180 組相符。改比完整序列後只剩 80／180 組，最早從第 5 個 token 分歧。六種題目各重複十次，用於評估可重現性，不能視作 180 個不同的自然語言任務。

## 原先的設計與量測

<!-- /preview12 -->

[主程式](main.fplus) · [BF16 模型](mlx/model.fplus) · [量測程式](run.py) · [逐案例](../../benchmarks/results/ai/qwen/cases.csv) · [完整配對資料](../../benchmarks/results/ai/qwen/measurements.jsonl)

兩個執行檔使用相同的本機權重和分詞表。標準語法、分詞和模型執行分開測試。執行檔本身不需要 Python，也不會下載模型。請只使用來源可信且在執行期間保持不變的檔案。發行包不含權重。

| 路徑 | 負責的工作 | 精度與依賴 |
|---|---|---|
| `build/qwen` | [F++](main.fplus) 負責排程、生成迴圈和停止條件。[Fortran](bridge.f90) 持有工作單與 KV 快取，透過 Objective-C runtime 對 Metal 設定 35 個 GPU 核心 | 4 位元權重和 BF16 分組參數，FP16 KV、混合 FP16／FP32。主機和 [GPU 核心](metal/qwen_kernels.f90) 來自 fgpu，另用 Metal 4 矩陣輔助函式、ICU 和 CommonCrypto |
| `build/qwen-bf16` | [F++](mlx/model.fplus) 描述每層的正規化、注意力、RoPE、前饋、殘差、快取更新與貪婪生成。經 [C++ 介面](mlx/ops.cpp) 呼叫已安裝的 MLX 陣列運算 | 相同 4 位元權重，MLX BF16 啟動值與 KV。共用 [Fortran 分詞](metal/tokenizer.f90) 和模型檔頭檢查。依賴 libmlx，無法藉此推論原生 Fortran 核心的相對速度 |
| `reference.py` | [mlx-lm](https://github.com/ml-explore/mlx-lm) 的 `generate_step`，最後一個提示 token 獨立執行 | 同一份 MLX、BF16、貪婪 argmax，未使用草稿、猜測解碼或量化 KV |

## 建置及重跑

從本目錄開始。執行環境為 M5、macOS 27.2.1、Apple Metal 工具鏈、GNU Fortran 16.2、Flang 23、Python 3.12.15、mlx 0.31.2、mlx-lm 0.29.1、transformers 4.53.3。MLX 建置腳本從 Python 套件找出標頭與動態庫，也接受 `MLX_PATH`。Metal 編譯器和輔助函式使用相同的部署目標。執行時請保留同目錄的動態庫和 metallib。這是單程序、單使用者訊息的示範。

```sh
./build.sh
PYTHON=python3 ./mlx/build.sh
model=$(python3 -c 'from cases import snapshot; print(snapshot("0.6"))')
./build/qwen "$model" '請用三句話解釋為什麼天空是藍色的。' 96 0 1
./build/qwen-bf16 "$model" '請用三句話解釋為什麼天空是藍色的。' 96 1 1
python3 run.py build/paired --methods mlx bf16 native --trials 10 --limit 96
python3 summarize.py build/paired
```

模型來自本機 Hugging Face 快取的 mlx-community [0.6B](https://huggingface.co/mlx-community/Qwen3-0.6B-4bit)、[1.7B](https://huggingface.co/mlx-community/Qwen3-1.7B-4bit) 和 [8B](https://huggingface.co/mlx-community/Qwen3-8B-4bit)。[指定修訂和完整 SHA-256](cases.py) 寫在比對程式裡，計時前先檢查。執行檔會檢查設定、檔頭和分詞資料的摘要與大小，並不每次重算整個權重檔的雜湊。這個讀取器只適用於指定的三份單檔配置，沒有一般化到任意 safetensors。請勿使用可被其他程序同時更改的資料夾。

第三個參數限制新 token，第四個參數選預填方式。原生 0 代表整批，1 把最後一個 token 分離，2 只測分詞。BF16 用 1。第五個參數 1 顯示文字，0 印出輸入與輸出 token 及四個奈秒時間。輸入和輸出分別最多 4,096 個 token。拒絕空白長度、內嵌 NUL、控制標記和超出容量的輸入。生成的文字取決於模型，測到輸出相同不代表答案在事實上正確。

## 這輪看到了什麼

用 [六個公開提示](cases.py) 和三種模型，每組每個方法各起 10 個新程序，採固定種子逐輪隨機排列。批次 1，單次最多生成 96 個 token，關閉思考模式。提示長度 23～1,485 個 token。540 次完整記錄見 [原始資料](../../benchmarks/results/ai/qwen/measurements.jsonl)。過程有低負載背景服務壓測，部分時段同機編譯或做 CPU 功能測試。正式視覺 MPS 跑分另行進行。

- 用同一提示的輸入 ID、每個輸出 ID 和停止位置比對，不做事後替換。BF16 對照通過 180／180，原生通過 80／180。小模型數數題從第 10 個 token 起分岔，8B 天空題從第 50 個開始。試跑把最後一個提示 token 拆開仍有分歧。有多項算術和執行順序差異，未找出唯一原因。
- 提示速度從已編碼的輸入至第一個可用 token，解碼速度從此到最後一個要求的 token，包括排空待完成指令，分子採輸出數減一。含結束符號，不含顯示文字。兩條實作都先暖身，從空的邏輯 KV 開始。MLX-LM 懶執行與預取行為會影響分段時間。另列整個程序牆鐘時間，含初始化和離開，不代表冷磁碟。模型檔可能已在系統快取中。
- 每組採配對速度比中位數，18 組取等權幾何平均。以整輪為單位重抽 4,000 次，95% 區間涵蓋同台機器的輪間變動，沒有涵蓋新題目或新機器。BF16 提示為 1.1039 倍，區間 1.1010～1.1077。解碼為 1.0034 倍，區間 1.0015～1.0059。最慢組中位數分別為 1.0085 倍與 0.9806 倍。提示優勢在 1,485 個 token 的長題降到約 1%～2%。原生路徑有分歧，保留所有計時供檢查，排除在等品質速度結論之外。
- `/usr/bin/time -l` 按每組十輪各取最大值再相比，BF16 對照最差的 peak memory footprint 比為 1.0216，最大 RSS 比為 0.9495。若逐輪相除，最差單輪分別是 1.0341 和 1.4363。後者出現在 8B 抄寫題第一輪，MLX RSS 約 3.25 GB，其後九輪約 4.91 GB。這組的峰值占用約 5.08 GB 與 5.12 GB。以每輪 RSS 都要通過為條件時有一例未過。
- [計算程式](summarize.py) 把同品質、每組中位數至少 90%、有一階段整體至少 110%，以及每組最高實體占用和最高 RSS 比各不超過 110% 視為本機 B04 條件。這項測試只支持這個版本、題組和執行方式，無法支持一般自然語言生成達到兩倍。

### 使用範圍

原生後端直接呼叫系統 GPU。BF16 版本共用相同 MLX GPU 運算，差異涵蓋圖的建立方式、快取配置、執行次序、介面開銷與預取。前者是獨立實作，後者可作相容性參考。這份測量沒有將 Metal 的矩陣指令當作獨立 ANE 運作的證據。
