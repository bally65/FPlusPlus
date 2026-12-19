# 低精度與自動微分

[低精度實作](../compiler/fxx/src/runtime/packed.inc) · [微分標準庫](../compiler/fxx/stdlib/autodiff.fplus) · [MNIST](../examples/vision/README.md) · [Qwen3](../examples/qwen/README.md)

## 先跑一個量化投影

```fplus
w = arange(7,11)-18
x = arange(2,3,11)*0.125
packet = quantize_i4(w,5)
result = qlinear_i4(x,packet)
assert result == x @ transpose(dequantize_i4(packet,2))
assert unpack_f16(pack_f16(x),3)==x
print("payload and header in bytes",byte_len(packet))
```

`pack_f32`、`pack_f16`、`pack_bf16` 把非純量 FP32 張量變成持有資料的 `bytes`。`unpack_f32`、`unpack_f16`、`unpack_bf16` 接受封包及編譯期已知的秩，還原 FP32。FP32 保留位元。兩種 16 位元格式採最接近且正中取偶數，保留有號零、無限值與次正規數，超出表示範圍可捨入至無限值。封裝 NaN 時保留正負號且採標準安靜 NaN。這是低精度資料儲存與轉換介面，語言的一般運算仍使用 FP32 或 FP64。

`quantize_i4(x,g)` 和 `quantize_i8(x,g)` 沿最後一軸將每列分組。g 為 1～4096，容許不滿一組的尾端。每組浮點尺度為最大絕對值除以 7 或 127，下限為 FP32 最小正常數，全零組用 1。若尺度乘最大碼會溢位，向下取相鄰數。先除以尺度，正中取遠離零的整數，再限於對稱範圍。拒絕非有限輸入。`dequantize_i4(packet,rank)` 和 `dequantize_i8(packet,rank)` 還原 FP32。`qlinear_i4` 和 `qlinear_i8` 接受最後一軸為輸入寬度的張量，以及形狀為 `[輸出寬度,輸入寬度]` 的量化權重。每次展開一組並按原順序以 FP32 累加。

### FPT1 位元組格式

所有多位元組欄位為低位在前。張量的最後一軸連續。解碼檢查形狀、元素總數、型別、尾端填充位元、尺度、保留碼及長度。封包大小同時受 `FPP_MAX_TEXT_BYTES` 和 `FPP_MAX_ELEMENTS` 限制。

| 偏移 | 欄位 |
|---|---|
| 0～3 | ASCII `FPT1` |
| 4 | 1 為 FP16、2 為 BF16、3 為 FP32、4 為 INT4、8 為 INT8 |
| 5 | 必須為 0 |
| 6～7 | 秩，正整數 |
| 8～11 | 分組長度，浮點為 0 |
| 12 起 | 每軸長度各 4 位元組，接著是資料 |

浮點資料連續排列。每個整數組前有 4 位元組的 FP32 尺度，之後按二補數編碼。INT4 的第一個數放低半位元組，單數長度時最後一個高半位元組為 0。這和 Qwen3 在 MLX 使用的 4 位元仿射量化格式不同。後者讀取檢查過的 safetensors，包含每組偏置。

## 反向傳播

```fplus
import autodiff as ad
assert ad.start(64,1048576)==0
x=ad.parameter(dynamic([[1.0,2.0],[3.0,4.0]]))
target=ad.input_var(2,2)
assert ad.set_value(target,dynamic(zeros(2,2)))==0
loss=ad.mse(x,target)
before=ad.forward(loss)
assert ad.backward(loss)==0
assert ad.grad(x,0,1)==1.0
assert ad.sgd(0.05,0.9,0)==0
assert ad.forward(loss)<before
assert ad.close()==0
```

將這段放在 `demo.fplus`，可用 `./fpp run demo.fplus --autodiff`。macOS 上的這個選項用 Accelerate 的 SGEMM。`--portable-ad` 用 Fortran MATMUL，其他系統的 `--autodiff` 也會選這條路。程式碼在 [Fortran 計算圖](../compiler/fxx/src/ml/autodiff.F90)。每個程序擁有一張單執行緒計算圖，不能同時使用 `--system`。重啟計算圖後，舊代號失效。

- `start(節點數,資料位元組上限)` 預留節點，最多 65,536 個。額度包含值、梯度、動量、第二動差、資料與主要工作陣列，排除節點中繼資料、原生函式庫、暫存副本和呼叫端資料。`storage_bytes()` 回報計入的資料量，`close()` 釋放整張圖。
- 節點是 FP32 二維矩陣。支援 `matmul`、`linear`、相加與單列偏置、逐元素乘法、轉置、ReLU、tanh、sigmoid、SiLU、MSE 及分類交叉熵。分類標籤用零起算的整數值。只計算目標的祖先，分支共用的節點累加所有梯度。ReLU 在 0 取導數 0。
- `forward` 回傳結果左上角數值，矩陣元素可用 `value` 讀取。`backward` 需要剛計算完成、依賴參數的純量損失。`grad` 可在更新前讀取。輸入改變、讀檔或更新後須重跑前向。`sgd` 使用傳統 L2 與動量。`adamw` 分開處理衰減，逐參數記錄步數。
- `save` 只建立新檔，`load` 先驗證整個檔案再換入。成功回傳 0，I/O 失敗為 1，內容驗證錯誤為 2。圖形和批次形狀必須相同。FAD1 含小端序版本欄、拓撲、參數、更新次數、最佳化器種類與狀態、CRC32。不保存學習率排程、資料排列、讀到哪一列或 Python 物件。續訓需由呼叫端恢復這些設定。CRC32 只能偵測部分損壞，沒有來源認證功能。
- `dataset` 接收 8 位元像素、類別和小端序 32 位元索引順序。`batch` 取資料時才把選中的像素轉為 FP32。各步檢查尺寸、索引及失效的代號。不允許對已更新的參數直接重新指定初值。程式設計錯誤或非有限更新會終止目前程序。

## 已核對的範圍

[低精度測試](../compiler/fxx/results/ai/packed.log)涵蓋 5 種建置模式，每種對兩個格式各比 226,314 組 FP32 位元模式，並窮舉各 65,536 種解碼。另逐位元組檢查 86,760 個量化值、45 個錯誤封包或群組及 6 個不合法呼叫。[微分與續訓測試](../compiler/fxx/results/ai/autodiff.log)涵蓋 6 種路徑，獨立 FP64 中心差分與 15 個偏導數的最大絕對誤差為 5.31 × 10⁻⁸。SGD 與 AdamW 共 120 次存檔重放逐位元組一致，108 次損壞檔測試均未改動原本模型。這些結果適用於列出的算子與樣本，尚未實作任意 F++ 控制流的自動微分。
