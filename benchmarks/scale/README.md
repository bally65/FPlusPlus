# 在 M5 建置 20 萬行科學程式

## 預覽版 12 複測

[測量方法](../verification12.md) · [最終設定](../results/scale/paired12/setup.json) · [逐次結果](../results/scale/paired12/trials.csv) · [配對統計](../results/scale/paired12/summary.csv)

調整建置路徑與張量步長宣告後，沿用下方的兩種核對流程重新做十組配對。以同一個工具版本、同一份原始碼和同一份初始快取進行。下表採中位數。每次都比對合計 2,115 個函式的 28,444 筆結果，40 次建置對應的 C++ 數值相同，20 對 F++ 執行檔內容也相同。

| 工作 | 逐檔 | 批次 | 配對速度比 | 批次較快 |
|---|---:|---:|---:|---:|
| 未修改 | 6.264 秒 | 5.996 秒 | 1.047 倍 | 10／10 |
| 單檔編輯 | 9.618 秒 | 9.331 秒 | 1.033 倍 | 10／10 |

[準備建置](../results/scale/paired12/initial.json)為 120.601 秒，這是單次紀錄。下方保留最初的 C++ 建置對照及上一批試驗。批次核對只減少模組處理成本，完整前端轉譯和編譯時間仍是限制。

<!-- /preview12 -->

[轉換工具](port.py) · [核對數值](validate.py) · [比較建置](build.py) · [來源級除錯](debug.py) · [結果](../results/scale)

這份工程把 [Libxc 7.2.1](https://gitlab.com/libxc/libxc/-/tree/7.2.1) 產生的密度泛函數學運算和導數翻成 F++。每次建置一個完整的命令列程式，接受一張 2,115 列的參數表，依序執行所有納入的函式，輸出 28,444 個 FP64 值。C++ 對照保留上游 C 公式和運算次序，改接相同的平面欄位與測試輸入。這是從真實科學軟體抽出的自動轉譯工程。它沒有包含 Libxc 的完整 API、所有泛函、排程及電子結構計算功能。

資料來源為[固定版本壓縮檔](https://gitlab.com/libxc/libxc/-/archive/7.2.1/libxc-7.2.1.tar.bz2)，SHA-256 為 `fc85672f1bc617152075732e64590fc5120526d726a4aa9b6b8489a341783455`。預設只解出所需的公式、標頭和來源資訊。產生的樹另附原作授權、署名及引用資訊，請依該樹中的 MPL-2.0 條款使用。F++ 原始碼包只附轉換程式與量測資料。

## 怎麼計算規模

| 項目 | 數量 |
|---|---:|
| 來源中出現的函式實作次數 | 4,443 |
| 同時按實作及所呼叫函式去除重複後 | 2,397 |
| 通過轉換器檢查、納入專案 | 2,115 |
| 未支援算子、輸出格式或相依函式 | 282 |
| 排除框架和輸出寫入後的數學指派 | 157,326 |
| F++ 非空、非註解程式行 | 203,584 |
| C++ 非空、非註解及不含純括號程式行 | 200,973 |
| F++ 公式模組、主程式、鎖定的純量運算模組 | 111 + 1 + 1 |

`project.json` 保存排除原因。`provenance.tsv` 為每次來源出現位置記錄檔名、行號、函式、雜湊與去重後識別碼。`functions.tsv` 列出函式所屬模組、呼叫的其他函式、輸入和輸出數。程式碼行數沒有加入未使用的原始材料、重複版本、空白或註解。兩種語言都由程式轉譯，不能用這組資料推估人手撰寫的工作量或開發效率。

## 重跑

在原始碼包根目錄執行。需要 Python 3.10 以上、GNU Fortran、Clang++、zsh 和足夠的暫存空間。以下指令產生新目錄，不會清除其他專案的建置快取。準備時可在 `--archive` 指定已下載的檔案並省去 `--download`。下載與轉換不計入建置時間。

```sh
work=$(mktemp -d)
base=benchmarks/scale
python3 "$base/port.py" "$work/src" --archive "$work/libxc-7.2.1.tar.bz2" --download
python3 "$base/cases.py" "$work/src" "$work/stress"
python3 "$base/cases.py" "$work/src" "$work/domain" --domain --start 101
python3 "$base/build.py" "$work/src" "$work/trials" "$work/stress" --jobs 4 --trials 10
for data in stress domain
do
  python3 "$base/validate.py" "$work/src" "$work/$data" "$work/trials/cpp-1-full" "$work/trials/fpp-1-full" "$work/trials/$data"
done
python3 "$base/summarize.py" "$work/src" "$work/trials" "$work/results"
python3 "$base/debug.py" "$work/src" "$work/trials" "$work/stress" "$work/trials/stress" "$work/debug-cache" "$work/debug"
"$base/compare-front.sh" "$work/src" "$work/front"
```

- 要先快速檢查工具鏈，可給 `port.py` 加 `--first 25 --unit-size 440`，給 `build.py` 加 `--trials 1`。小規模測試無法通過要求十次和至少十萬行公式的 `summarize.py`。
- 要分批執行，可先用 `--trials 3`，完成後用同一組目錄及設定加 `--start 4 --trials 7`。中途失敗的試次保留工作目錄與錯誤紀錄，不會自動計入。
- 來源先建置和鎖定本機套件 `xc_primitives 1.0.0`，再把 registry 移開。全部 F++ 建置加上 `--incremental --locked --offline --jobs 4 --stats`。這次測試沒有使用額外的完整專案快取。不同於原生物件重用，這條路徑每次重讀和檢查所有模組。
- 每輪有一套全新的物件快取，依次測完整建置、無變更、再把 `unit000` 的第一個輸出加上 `試次 × 0.125`。核對輸出後還原來源。奇數輪 F++ 先執行，偶數輪 C++ 先執行。兩邊都允許 4 個原生編譯工作。F++ 的介面先建置一次，之後子模組才可並行。C++ 比對來源、標頭、設定和原生物件雜湊，只重編受影響的單元。
- 兩邊皆關閉快速數學和浮點縮約，最佳化等級為 `-O3`。執行時間包含來源雜湊、快取檢查、需要的原生編譯與連結及產物複製。安裝工具鏈、初次建置編譯器本身、套件庫準備、建置後的驗證執行與整理數據不計時。保留作業系統檔案快取。
- F++ 的原生物件包含共用介面、111 個公式子模組、純量模組和主程式，共 114 個。C++ 為 111 個公式檔案和主程式共 112 個，純量操作在標頭中。兩邊都按列以 FP64 處理輸入。F++ 在執行期保留張量及索引檢查。兩邊的記憶體管理和除錯訊息不同。

## 數值與除錯

壓力組用種子 1～10，讓不同泛函共用部分隨機係數。兩邊同時產生的非有限值單獨記錄，沒有當成驗證成功。第二組另用種子 101～110，對需要正數底數的運算、短程關聯能參數與 EEL 係數調整輸入範圍。EEL 係數取自[上游實作](https://gitlab.com/libxc/libxc/-/blob/7.2.1/src/mgga_x_eel.c)。兩組都檢查每個函式及每個輸出位置。容許誤差為 `1e-12 + 1e-10 × max(abs(x), abs(y))`，精確比較另對重讀的 FP64 位元進行。輸入是數值驗證用途的合成資料，不能據此推斷特定材料性質。

除錯時只在 `unit000.fplus` 第 10 行捕捉區域變數，避免大型函式每行都列舉所有區域名稱。要求看到 `xc_0000`、`verify_0`、`main` 三層，檢查原始輸入、`vf` 和輸出形狀，再比較全部標準輸出。開啟除錯後的時間不計入一般建置。GNU Fortran 曾提示一個常數乘積下溢，保留警告並額外確認兩種編譯模式的結果。

## 名稱查找前後

由線性查找改成可擴展的 Fortran 索引。名稱和模組仍需完整相等。結束分支、迴圈和呼叫時復原可見名稱。以前端的 `units` 模式讀取同一套工程並產出 114 份 Fortran 原始碼。輪流交換兩個版本的執行順序，計時含程序啟動、分析、檢查和產生原始碼。另行比對檔名與所有生成檔案的內容，不含後方 GNU Fortran 編譯和連結。

[十輪時間及最高常駐記憶體](../results/scale/front/front.csv)與[統計](../results/scale/front/front.json)顯示，中位數由 6.877 秒降至 4.699 秒。配對速度中位數為 1.468 倍，最慢 1.432 倍。兩邊的最高 RSS 都約 1.87 GiB。所有生成內容相同。`compare-front.sh` 在私有暫存目錄還原原先的線性查找以重跑此測試。

## M5 的 10 輪正式比較

| 每輪操作 | F++ 秒 | C++ 秒 | F++ 耗時倍數 |
|---|---:|---:|---:|
| 全量建置 | 121.188（119.640～121.362） | 12.774（12.617～12.955） | 9.53 |
| 無修改再建置 | 6.083（6.017～6.159） | 0.058（0.057～0.060） | 104.89 |
| 單一函式修改 | 9.531（9.448～9.595） | 0.478（0.476～0.497） | 19.91 |

每一欄為十次獨立建置的中位數，括號為排序後第 2 到第 9 筆，倍數使用同一輪的配對比值。每次變更只重編一個單元，F++ 重用 113 個，C++ 重用 111 個。F++ 為 22.91 MiB，C++ 為 7.07 MiB。十次全量建置的執行檔在每一種語言中分別逐位元組相同。 完整建置和單檔修改都慢於這裡的 Clang++。較快的名稱查找只改善前端的一部分。每次仍需原生編譯或驗證快取，不能把查找改善直接視為整體加速。

[60 筆建置明細](../results/scale/official/builds.csv) · [統計區間](../results/scale/official/summary.csv) · [建置設定](../results/scale/official/environment.json) · [套件鎖定檔](../results/scale/official/fpp.lock)

| 檢查內容 | 結果 |
|---|---|
| [壓力輸入](../results/scale/official/stress/verification.json) | 281,174 個有限輸出逐位元相同。另有 3,266 個兩邊都是非有限值，集中在 14 個函式，另列[位置](../results/scale/official/stress/issues.csv)。 |
| [調整定義域後的新種子](../results/scale/official/domain/verification.json) | 284,440 個輸出皆有限且逐位元相同，覆蓋全部 2,115 個已轉換函式。 |
| [程式中斷點](../results/scale/official/debug/trace.txt) | [十次除錯](../results/scale/official/debug/debug.csv)都核對堆疊、輸入和中間值。每次 2,115 行輸出與對應的一般建置結果相同。 |

第一次小規模試跑成功，接著大型試跑時驅動檔正在更新，導致啟動程式報錯。重新在凍結副本驗證，正式十輪全部使用固定版本。正式計時時同機仍有一般編輯及背景工作，沒有同時啟動另一組大型計算。

## 選用完整專案快取

在上述建置與驗證完成後，可再測試 `--incremental --cache` 的重新執行。

```sh
python3 "$base/cache.py" "$work/src" "$work/trials" "$work/stress" "$work/whole" "$work/program-cache"
```

[另一次追加測量](../results/scale/official/whole-project.csv)中，第一次建置 138.707 秒。其後十次完整命中的中位數為 0.173 秒，第 2 到第 9 筆為 0.170～0.183 秒。這次量測包含其他本機測試，且只量一次未命中。十次使用不同輸入執行，程式輸出與未開快取時相同。11 份執行檔與正式量測的 F++ 完整建置逐位元組相同。這條路徑對完全相同的輸入原始碼才生效。修改任何相關檔案後仍須重新做前端分析。

## 計時版本識別

正式十輪建置使用加入完整專案快取之前的固定副本。其後才新增完整專案快取測量。兩組前端使用相同的 Fortran 原始碼。要完全還原十輪測試時的驅動檔，請只在第八份預覽版的獨立副本中，從 `compiler/fxx` 目錄套用 [原測試版本差異](preview8-driver.patch)。新加的 `project_cache.sh` 仍會存在，但舊驅動程式不會載入。已核對三個還原檔案和原測試輸入完全相同。

```sh
git apply --unidiff-zero --whitespace=error ../../benchmarks/scale/preview8-driver.patch
shasum -a 256 fpp
```

驅動程式的 SHA-256 應與 [environment.json](../results/scale/official/environment.json) 的 `driver_sha256` 相同。

## 預覽版 12 調整建置路徑前的批次核對

[測試程式](batch.py) · [設定與輸入雜湊](../results/scale/paired12/before-path-update/setup.json) · [準備建置](../results/scale/paired12/before-path-update/initial.json) · [逐輪數據](../results/scale/paired12/before-path-update/trials.csv) · [統計](../results/scale/paired12/before-path-update/summary.csv)

這輪固定使用 F++ 新驅動，改變的是模組讀取策略。`FPP_BATCH_UNITS=0` 代表逐檔，`1` 代表由 Fortran 批次運算索引及核對還原內容。各次使用四個平行工作、`--locked --offline --incremental`，不加完整專案快取。先以同一份應用建出 114 個單元。接下來每次試驗都在計時前取得相同的快取副本，完整保留檔案系統的快取狀態。每一輪分別測未修改和單一模組編輯，兩種方法交替先後順序。時間包含產生前端結果、模組核對、必要的重編與連結，以及複製最後的程式。編譯器本身、準備的單次建置、參考程式和輸出比對都不在配對計時內。

| 操作 | 逐檔中位數 | 批次中位數 | 配對速度比中位數 | 批次較快輪數 |
|---|---:|---:|---:|---:|
| 未修改 | 6.299 秒 | 6.007 秒 | 1.048 | 10／10 |
| 編輯一個模組 | 9.664 秒 | 9.373 秒 | 1.031 | 9／10 |

單一編輯有一輪速度比 0.988。全部結果有 20 對，各對的可執行檔、模組鍵及輸出文字都相同。全量建置的 119.372 秒只量一次，仍有先前的極小常數下溢警告。完整程式快取適用於沒有改動的情況，不能把兩組時間視作相同工作。

[最初測試](../results/scale/paired12/initial-attempt/failure.log)改動 `unit000.fplus` 第一個函式的第一個輸出後，要求其他結果不變，第一輪就失敗。原測試的[程式](../results/scale/paired12/initial-attempt/batch.py.source)和[前兩筆結果](../results/scale/paired12/initial-attempt/trials.csv)仍保留。修訂後，在 C++ 的同一位置也加上本輪序號除以 8。這個函式的回傳值會被其他公式讀取。十次改動分別影響了 162 個函式的 5,254 個值。全部 40 次都以函式編號和輸出位置對齊，再比較 28,444 個雙精度位元表示，共 1,137,760 次相同比對。

從已驗證的 `FPlusPlus-Libxc-7.2.1.zip` 解壓後執行以下命令。最後一個引數是新的輸出目錄。

```sh
python3 -B benchmarks/scale/batch.py /path/to/FPlusPlus-Libxc-7.2.1 /tmp/fpp-new-batch-results
```
