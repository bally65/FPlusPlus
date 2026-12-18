# F++ 1.3.0 · 用接近 Python 的語法寫原生數值程式

[1.2 一般 FP32 與自動排程](M5-v12.zh-TW.md) ｜ [1.3 新功能與限制](../../GUIDE.zh-TW.md) ｜ [函式庫](MATH.zh-TW.md) ｜ [入門範例](samples/hello.fplus) ｜ [1.1 三路實測](M5-v11.zh-TW.md) ｜ [1.0 測速](M5.zh-TW.md) ｜ [0.1 模板指南](README.zh-TW.md) ｜ [測試記錄](results/v1/test.log)

從矩陣開始。將下列程式存成 `demo.fplus`，在解壓後的根目錄執行 `./fpp demo.fplus`。編譯器依資料推導型別與形狀，不需宣告迴圈變數或配置陣列。

```python
def layer(x, weight, bias):
    return relu(x @ weight + bias)

x = [[1, 0, 2], [-1, 1, 0]]
w = [[1, -1], [0, 2], [3, 1]]
print(layer(x, w, -1))
```

輸出的第一列為 6、0，第二列為 0、2。`@` 做矩陣乘法，加法將 −1 套用至每個元素，最後由 ReLU 將負數截成零。完整範例見 [network.fplus](samples/network.fplus)。

## 馬上執行

在已測試的 Mac 上，從 Finder 開啟 FPlusPlus-M5.command 可以依次看見矩陣、神經網路單層及自動分派範例。也可以在終端機使用下列命令。

```sh
./fpp --version
./fpp compiler/fxx/samples/quick.fplus
./fpp run compiler/fxx/samples/tensor.fplus --cpu
./fpp run compiler/fxx/samples/gpu.fplus --auto
./fpp build compiler/fxx/samples/hello.fplus -o ./hello
./hello
```

第一次啟動以 gfortran 建置前端。需 zsh、gfortran 和可寫入的專案目錄。CPU 程式不用 Python 或 C++ 執行環境。GPU 需 Apple Silicon、Flang、Metal Toolchain 及 Apple 系統框架。若 Xcode 找不到 Metal，啟動器會找已掛載的唯一工具鏈，或接受環境變數 METAL_BIN。編譯後若同時產生 `.metallib` 檔案，請將它與執行檔一起保留，並以含路徑的命令啟動。檔案預設以輸入檔的主檔名建置，-o 可指定輸出位置。

## 語言速查

|寫法|語意|
|---|---|
|`n = 1024 * 1024 + 3`|整數常數於編譯期運算，可作為形狀與索引|
|`x = [1, 2, 3]`|一維 FP32 陣列，巢狀串列可建二、三維陣列|
|`zeros(2, 3)`、`ones(4)`、`arange(6)`|固定形狀，以零、一或從零開始的遞增值填滿|
|`reshape(x, 2, 3)`|保留元素數量，最後一維連續|
|`x[0]`、`a[1, 2]`、`t[1, 2, 3]`|零起算，必須給齊維度。一般程式也支援帶邊界檢查的執行期整數值|
|`+ - * / **`|逐元素運算。標量可與陣列運算，兩個陣列須同形。正整數次方支援 1 至 16|
|`a @ b`、`matmul(a, b)`|矩陣乘向量或矩陣，不含批次乘法|
|`sum(x)`、`mean(x)`、`dot(x, y)`|全陣列歸約或同形數組對應元素乘積的總和|
|`sqrt`、`abs`、`exp`、`tanh`、`relu`|逐元素函式|
|`f32(x)`、`f64(x)`、`size(x)`|轉換精度或取得元素總數。一般小數預設 FP32，對高精度小數直接寫 f64(0.123456789)|
|`def f(x):` 和 `return`|縮排四格，呼叫時依參數展開及推導。可用同一個函式計算不同形狀和精度|
|`for i in range(3):`|編譯期展開 0、1、2。範例見 [loop.fplus](samples/loop.fplus)|
|`print(x)`|依最後一維逐列輸出結果|
|`#`|行尾註解|

名稱區分大小寫，數值陣列支援 FP32 和 FP64。整數是編譯期常數，不是任意精度數字。以一般除法產生浮點數。函式在呼叫時展開，未使用的函式本體不會完整檢查。支援單維固定範圍切片、文字輸出、F++ 模組、條件分支和 while。尚無遞迴、通用字串變數、動態形狀、Python 匯入或例外處理。每行最多 2,048 位元組，每個串列層級最多 64 項。編譯期迴圈最多 256 次，另受展開後節點數 16,384 及表達式深度 128 的限制。大陣列請用建構函式。這個版本定位為靜態數值語言，無法直接執行任意 Python 程式。

## 編譯與檢查

```sh
./fpp check compiler/fxx/samples/matrix.fplus
./fpp emit compiler/fxx/samples/matrix.fplus -o matrix.f90
./fpp llvm compiler/fxx/samples/matrix.fplus -o matrix.ll
./fpp kernel compiler/fxx/samples/map.fplus -o map.f90
./fpp ir compiler/fxx/samples/map.fplus -o map.ll
```

- `check` 檢查一般程式及其 CPU 端 Fortran 語法。`emit` 輸出 Fortran。`llvm` 經 Flang 產生完整 CPU 程式的 LLVM IR。
- `kernel` 接受輸入陣列 `input(...)` 或 `input64(...)`，以一個 `export(expr)` 代替 print。輸出名為 fplus 的 C ABI Fortran 副程式。輸入指標依出現順序排列，最後一個指標是輸出，呼叫者負責傳入足量、連續、互不重疊的儲存區。
- `ir` 由 Fortran 程式直接寫出 LLVM IR。支援同形同精度的 FP32 或 FP64 輸入的逐元素加減乘除、常數、零、一、ReLU 及最外層的 sum、mean、dot。每次運算四個 FP32 或兩個 FP64 元素，剩餘元素獨立處理。其他算式可走 kernel 或完整程式的 llvm 路徑。1.1 另可用 object 指令自動選擇適合的後端。運算驗證限有限數值，不保證 NaN、無窮大與正負零在各後端一致。
- 舊版 `.fxx` 模板可繼續使用 `compiler/fxx/fxx` 或 `compiler/fgpu`，與新的 `.fplus` 語法分開處理。

## 後端如何工作

```text
.fplus
  └─ Fortran 解析器 → 帶型別與形狀的運算圖 → 常數折疊、展開、移除未使用節點
      ├─ CPU → Fortran 迴圈與矩陣分塊 → gfortran → 原生程式
      ├─ GPU → 逐元素融合核心 → fgpu / Flang / Metal → M5 GPU
      └─ IR  → Fortran 直接產生向量 LLVM IR，或交由 Flang 轉換完整程式
```

[解析器](src/parser.f90)、[型別與形狀](src/tree.f90)、[運算融合與程式產生](src/lower.f90)、[直接 LLVM 後端](src/llvm.f90)、[Metal 主機端](src/metal.f90)與[正式測速器](bench/v1/driver.f90)均使用 Fortran。Shell 只處理建置、檔案及啟動。仍依賴外部原生編譯器與 Apple 工具鏈。

自動模式採靜態規則。至少 1,048,576 個元素、至少四個融合運算而且可以生成 FP32 核心時才嘗試 GPU。其他運算走 CPU。必要時會先將資料上傳、同步再取回。這個門檻尚未針對每種算式校準。若 Metal 無法建置或裝置不可用，auto 可回退到 CPU。`--gpu` 要求至少一個符合的 GPU 核心，其他工作可留在 CPU。矩陣乘法、歸約與 FP64 目前使用 CPU。1.1 的獨立 hybrid 模式可分派特定三值矩陣運算到 ANE，詳見 [M5 三路實測](M5-v11.zh-TW.md)。

更完整的 adaptive 後端支援特定固定權重的矩陣乘法。詳見 [1.2 自動調校](M5-v12.zh-TW.md) 與 [1.3 跨程序快取](CACHE.zh-TW.md)。

## 重跑測試

```sh
cd compiler/fxx
./tests/v1/test.sh --m5
./tests/cpu.sh
./tests/gpu.sh
./bench/v1/run.sh
```

單測 CPU 可省去 --m5。M5 測試使用 Homebrew LLVM，可用 LLVM_BIN 指定 bin 目錄。C++ 對照需要 Apple Clang++ 和 g++-16，可用 GXX 指定。正式測速會在 build/v1/bench 寫入新的 CSV，保留 results/v1 原始資料。
