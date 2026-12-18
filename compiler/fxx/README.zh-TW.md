# F++ 0.1 · 給 fgpu 的 Fortran 模板前端

**用一份程式產生多個經過型別和尺寸特化的實作。** 這裡把 F++ 當作 fgpu 專案內的實驗名稱。前端使用 Fortran 2018 撰寫，輸出一般自由格式 Fortran。執行時不用載入模板引擎。C++ 只參加效能對照。

## 先看一個例子

假設要計算 128 個元素的內積，單精度、雙精度及整數運算的迴圈相同。先把型別 T 和長度 N 留在模板參數裡，再明列要產生的版本。

```fortran
!$fxx template dot_fixed<number T, int N>
  pure function @name(x,y) result(s)
    @T, intent(in) :: x(@N), y(@N)
    @T :: s
    integer :: j
    s = 0
    do j=1,@N
      s = s + x(j)*y(j)
    end do
  end function @name
!$fxx end
!$fxx instantiate dot_fixed<f32, 128> as dot32
!$fxx instantiate dot_fixed<f64, 128> as dot64
!$fxx instantiate dot_fixed<i32, 128> as dot_int
```

以上片段放在有 `use iso_c_binding` 的模組內。完整的 [dot.fxx](examples/dot.fxx) 使用 Fortran 原有的 `interface dot`，讓編譯器依實參型別選擇版本。呼叫端寫 `s = dot(x,y)` 即可。**相同型別、相同秩的陣列不能單靠長度區分多載**，所以 64 個元素的版本另取名 `dot32x64`，呼叫者須提供足夠的元素。

[vector.fxx](examples/vector.fxx) 展示自訂型別。從一個模板產生三維浮點向量與四維整數向量，再共用一個向量加法模板，透過原生 `operator(+)` 寫成 `z=x+y`。這兩個例子都可以直接跑測試。

## 在本機重現

在包含本說明的資料夾內執行。CPU 只需要 gfortran 與基本 shell 工具。首度執行自動把前端編到本資料夾下的 build。正式專案建置請先輸出到暫存檔，確認成功後再替換已存在的原始碼。

```sh
./tests/cpu.sh
./fxx examples/dot.fxx > build/demo.f90
gfortran -O3 -J build build/demo.f90 tests/check_dot.f90 -o build/demo
./build/demo
```

Apple GPU 測試需要 Xcode Metal Toolchain、Flang、gfortran 和 Apple Silicon。測試腳本會在 xcrun 找不到 Metal 時尋找唯一已掛載的工具鏈。可自行設定 METAL_BIN。原生 .f90 仍走原路徑。

```sh
./tests/gpu.sh
# 在已設定好 Metal 環境的 shell 也可以直接使用
../fgpu examples/saxpy.fxx
```

[saxpy.fxx](examples/saxpy.fxx) 一次編出三個可獨立呼叫的 Metal 核心。每個執行緒分別更新 1、4、8 個元素。範例採整除長度，呼叫端必須分派 n / W 個執行緒。不能用原本的 n 個執行緒分派寬度大於 1 的核心。實際陣列長度無法整除時，需要額外的末尾邊界處理。

## M5 實測

Apple M5，gfortran 與 g++ 16.2，Flang 23.1。以下是單執行緒 CPU 計算一個 4,096 × 128 的矩陣乘向量所需時間，每輪 80 次取平均，交替執行 15 輪取中位數。三者都使用相同資料排列與迴圈順序，-O3、關閉快速數學與乘加融合。計時不含編譯、配置、驗證和磁碟輸入。

|精度|手寫 Fortran|F++ 展開|C++ 模板|輸出逐位元相符|
|---|---:|---:|---:|---:|
|FP32|90.8000 µs|90.9000 µs|90.6625 µs|4,096 / 4,096|
|FP64|184.4625 µs|183.8250 µs|183.9875 µs|4,096 / 4,096|

兩個 Fortran 版本移除來源檔名、統一函式名稱後的組合語言完全相同。此例能省去重複撰寫迴圈，沒有觀察到額外的執行負擔。不到 0.4% 的時間差不能用來宣稱哪個語言整體較快。模板生成會增加建置步驟，實例越多，程式碼體積也可能增加。測試只涵蓋這個 CPU 算例。GPU 只做正確性檢查，沒有測量 GPU 加速比。

```sh
CXX=g++-16 ./bench/run.sh
```

[原始逐輪時間](results/timing.csv) · [組合語言雜湊](results/assembly.sha256) · [效能測試摘要](results/perf.log) · [CPU 測試](results/cpu.log) · [GPU 測試](results/gpu.log) · [既有測試](results/regression-27.2.log)

GPU 各核心與 CPU 比對 1,000,000 個元素，三組全部一致。既有測試第一次以工具鏈預設 27.3 目標執行，NAX 發生 Metal 相容性錯誤。依專案 M5 設定，將 MACOSX_DEPLOYMENT_TARGET 設為 27.2 並使用乾淨的建置目錄，所有既有測試通過。切換目標時應另用新的建置目錄，以免重用不同版本的 NAX 快取。

## 語法範圍

|寫法|作用|
|---|---|
|`real T`|接受 f32 或 f64|
|`integer T`|接受 i32 或 i64|
|`number T`|接受上述四種數值型別|
|`type T`|也接受自訂型別的識別字，產生 type(識別字)|
|`int N`|正整數編譯期常數，須能存入前端的預設整數|
|`@name`|這個實例的名稱，來自 as 後的識別字|
|`@T`、`@kind_T`|完整型別宣告、對應的 iso_c_binding 數值 kind|
|`@N`|已檢查的正整數常數|

模板先定義再實例化。每個指令獨占一行，最多 16 個參數，識別字最長 63 字元，不分大小寫。name 和 kind_ 開頭的參數名稱保留。模板內字串與註解不展開，字串要在同一行結束。來源和展開後的每行上限都是 4,096 位元組，後端編譯器仍有自己的行長規則。出錯會附輸入行號，失敗時不向標準輸出寫入半套原始碼。

前端只檢查模板參數及展開結構。型別名稱是否存在、運算子是否可用、介面是否衝突，由後端 Fortran 編譯器檢查。沒有 C++ 的自動模板參數推導、偏特化、concepts 或完整語法樹。沒有開放巢狀模板或任意運算式求值。GPU 仍受 fgpu 型別與內建函式限制，CPU 的 f64 實例不代表 Metal 可用雙精度。

## 為什麼採這條路

現有 Fortran 已能做泛型介面、運算子多載和衍生型別。要讓同一個函式本體依型別與尺寸重用，還得考慮現有編譯器是否接受提案語法。[J3 泛型工作組](https://github.com/j3-fortran/generics)追蹤語言設計，[LFortran 的泛型文件](https://docs.lfortran.org/en/asr/programming_generics/)展示了原生模板方向。[Fortran 標準函式庫專案](https://github.com/fortran-lang/stdlib)也使用 Fypp 等預處理工具。這裡的指令為本專案自訂，並未宣稱與未來標準相容。

[本機試編片段](results/probe.f90.txt)、[gfortran 訊息](results/gfortran.log)和 [Flang 訊息](results/flang.log)只說明兩套本機編譯器拒絕該寫法。日後可保留呼叫端的泛型介面，把底下的實例生成改為原生泛型。現階段應先用在重複最多的數值核心，不必改寫既有普通 Fortran。
