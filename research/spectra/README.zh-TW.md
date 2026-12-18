# 黎曼零點和重原子能階

[首頁](../../README.zh-TW.md) · [English](README.md) · [F++ 核心](native) · [資料來源](sources.csv) · [統計結果](reference)

**能不能調整一組能階，讓間距分布接近黎曼零點？** 在這個模型裡，磁場方向會改變結果。測試網格中，鈰與釷共同最接近的設定需要 1,600 T 等效場，低場對照沒有重現。

![鈰與釷在兩種磁場方向下的累積分布與零點樣本之差](../../assets/gap-ratios.svg)

縱軸是模擬中「間距比小於或等於 r」的比例，減去零點樣本的相同比例。曲線越靠近零線，在該門檻的比例就越接近。上方兩條曲線的磁場位於 xz 平面。磁場傾斜離開平面後，兩條曲線都往零線移動。

| 保留驗證 | 0° 的平均 r | 20° 的平均 r | 20° 的 95% 重抽樣區間 | 20° 的分布距離分數 |
| --- | ---: | ---: | ---: | ---: |
| 鈰 Ce I | 0.530467 | 0.596561 | 0.591725～0.601145 | 0.003693 |
| 釷 Th I | 0.528514 | 0.601367 | 0.596147～0.606622 | 0.002389 |

目標值 **0.601933** 來自序號 10²² 之後連續 10,000 個零點的 9,998 個相鄰間距比。區間以 96 次獨立隨機耦合實現為單位重抽樣 5,000 次，只反映這個模擬內部的波動。[全部結果](reference/validation.csv) · [同種子配對差異](reference/paired.csv) · [經驗累積分布](reference/cdfs.csv)

## 兩種試跑方式

**離線體驗**　在專案根目錄執行兩個小程式。第一個使用最前面三個正虛部的零點，第二個用線性塞曼近似計算 1 T 下鈰原子基態的九個磁次能階。

```sh
./fpp examples/spacing.fplus
./fpp examples/zeeman.fplus -- 1
```

預期間距比約 0.57915432，位移介於 −1.76555 與 +1.76555 cm⁻¹。這兩個入門範例和上方高序號零點的比較使用不同樣本。

**完整研究**　需 Apple Silicon、[LLVM 工具鏈](../../CLI.zh-TW.md)、Clang、curl 和 Python 3.12。從專案根目錄建立獨立環境。

```sh
python3.12 -m venv .venv-spectra
source .venv-spectra/bin/activate
python -m pip install -r research/spectra/requirements.txt
PYTHON="$(command -v python)" ./research/spectra/run.sh --fetch
python assets/plots.py
```

首次下載 NIST 與明尼蘇達大學的五份資料，依 [sources.csv](sources.csv) 核對 SHA-256。若來源更新造成雜湊不同，請先確認上游修訂內容。資料備妥後，移除 `--fetch` 即可離線重跑。資料表留在 `data/`，輸出寫入 `build/results/`。[發行版結果](reference)只附統計摘要。數值函式庫版本不同可能影響末位數字。

## 計算流程

1. **算間距比。** 將能量排序，定義 `d[i] = E[i+k] − E[i]`。取 `d[i]` 與 `d[i+k]` 中較小者除以較大者，分別計算 k = 1、2。整體平移或等比例縮放都不會改變這個比值。[F++ 核心](native/gap.fplus)逐一與 NumPy 核對。相鄰間距比可參考 [Atas 等人的論文](https://arxiv.org/abs/1212.5611)。
2. **分開建立兩種模型。** [孤立原子對照](physics.py)用能階表的朗德因子計算[線性塞曼位移](native/zeeman.fplus)，依 J、宇稱與磁量子數分組。[混合模型](model.py)選取具有朗德因子且 J = 2 的中央 48 個能階，鈰取偶宇稱、釷取奇宇稱。每個能階分成五個次能階，形成 240 × 240 矩陣。兩組隨機實對稱矩陣分別耦合到正規化的四極矩算符。F++ 建構[實部](native/field.fplus)與[虛部](native/phase.fplus)，SciPy／LAPACK 求特徵值，取中央 60% 計算間距比。
3. **獨立挑選參數。** [參數掃描](sweep.py)涵蓋 5 個耦合尺度、12 個場強、7 個角度、16 組種子和 2 種原子，共 13,440 個模擬光譜。以序號 10²¹ 之後的零點為挑選樣本，計算兩種間距比分布的 Wasserstein 距離，先取平均，再對兩種原子取平均。網格中的[最佳組合](reference/locked.csv)為 W = 300 cm⁻¹、B = 1,600 T、傾角 20°。
4. **驗證。** [保留測試](validate.py)在 48 個能階下改用 1000～1095 號種子，另檢查 32 與 64 個能階，並使用序號 10¹² 和 10²² 後的零點。[驗算](verify.py)檢查種子分離、間距比、分數與方向。[對稱性檢查](reference/symmetry.csv)涵蓋厄米性、磁場反轉和指定的反么正對稱。固定平面內磁場仍可保留實矩陣表示。一般傾斜方向會在此模型中打破受測的殘餘對稱。

## 物理限制

10 T 時，[孤立原子的線性計算](reference/isolated.csv)得到鈰 0.518154、釷 0.514007。混合模型若限制 B ≤ 10 T，所選參數在保留驗證中得到 0.414242、0.405702。1,600 T 已遠超過單一 J = 2 近似可信的範圍，[鄰近的其他 J 能階](reference/validity.csv)可能出現混合。隨機耦合屬於假設。這個系綜從接近 GOE 到接近 GUE 的統計變化，無法證明真實原子重現了零點，也無法證明黎曼猜想。

**資料來源**　[NIST 原子光譜資料庫](https://physics.nist.gov/asd) · [NIST 塞曼效應](https://physics.nist.gov/Pubs/AtSpec/node12.html) · [A. M. Odlyzko 黎曼零點表](https://www-users.cse.umn.edu/~odlyzko/zeta_tables/)。原始表格另行下載，適用各來源的使用條款。
