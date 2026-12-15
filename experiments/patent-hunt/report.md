# Patent-hunt report — US20200363611A1 (Sunny) 7P and US10222585B2

日期：2026-12-15（Asia/Shanghai）  
范围：继续查找比现有 EP4148478B1 / US11635587B2 / CN114721126A 种子更接近固定目标的公开 7P 处方。  
约束：未修改 `examples/7p-target.json`、`engine/`、`ui/`、`examples/` 现有种子；未重启光学服务；未运行 `plugin_manager`。所有实验代码和结果在 `experiments/patent-hunt/`。目标：EFL 5.52 mm、F/1.85、IH 5.16、HFOV 42.5°、TTL ≤ 7.0、7P、MTF@125 lp/mm = 0.83/0.79/0.72/0.66（0/0.3/0.5/0.8 场，设计波长 486/588/656 nm）。

---

## 0. 结论（TL;DR）

1. **US10222585B2 不是 7P**：全文为 **5 片**透镜，Example 1 为 f=1.29 mm、Fno=1.85、HFOV=42.0°。Fno/HFOV 相似只是巧合，已排除。
2. **US20200363611A1（授权 US11543627B2，浙江舜宇）是真正的 7P 候选来源**，Embodiment 2 / 6 的结构参数与目标最接近：
   - Emb2：f=6.64 mm、Fno=1.87、HFOV=42.44°、TTL=7.54 mm、ImgH=6.25 mm；
   - Emb6：f=6.44 mm、Fno=1.88、HFOV=42.54°、TTL=7.93 mm、ImgH=6.25 mm。
   但两例均存在**专利表格内部不一致/明显排印错误**（材料 nd 与多个非球面系数），且即使在修正后、按目标标准 F/1.85 评估，**轴上 MTF 远低于目标，也低于现有 EP/US/CN 种子**。
3. **关键发现（数据裁定）**：
   - 56.11 阿贝材料的折射率表值 `1.68` 与专利自述 f、各片焦距不自洽；改用 **nd=1.545** 后 Emb2 EFL 从 4.124→6.705 mm（自述 6.64），Emb6 从 4.206→6.473 mm（自述 6.44），各片焦距与专利表基本一致（见 §2）。
   - Emb2 表 4 的 `S7 A4`、`S7 A14`、`S10 A12`、`S11 A16` 几乎确定是表格 typo；Emb6 的 `S8 A20` 同理。用打印值模型完全不可用；修正后轴上 RMS 从约 465 µm 降到约 1.35 µm（EPD=2.0 的原始模型）。
4. **评估结果（目标标准 EPD=5.52/1.85=2.9838 mm；robust aiming + robust intersection；live-pupil MTF@125 lp/mm）**：
   - Emb2 轴上 550/555/588 nm：**0.395/0.397/0.427**（centroid），hex live 3169/3169，fill=1.0，live RMS≈59–60 µm；目标 0.83。
   - Emb6 轴上 550/555/588 nm：**0.639/0.630/0.561**；目标仍 0.83。Emb6 轴上比 Emb2 好，但 0.3 场 MTF 灾难性下降（550 nm 0.019/0.043，588 nm 0.097/0.047；hex live RMS≈297 µm）。
   - 0.8 场：Emb2 fill≈0.41、588 nm 有效瞳 MTF 0.276/0.449；Emb6 fill≈0.78、MTF 0.058/0.071。两者均不是“明显优于现有种子”的候选，且 0.8 场是 vignetted-pupil MTF，不能直接与 full-NA 目标 0.66 比较。
5. **FNO 约定异常（与 CN114721126A 同型）**：Emb2 在标准 EPD=3.5508 mm 时全孔径像差很大；把 EPD 降到 1.90 mm（目标尺度，标准 F/2.905，仅诊断）后轴上 MTF 升到 0.561/0.637 @550/588，但仍远低于 0.83。报告只把 EPD=1.90 作为**诊断证据**，不当作目标 F/1.85 候选。
6. **未导入任何新种子**。没有候选达到“比现有 EP/US/CN 更好”的门槛；没有新的 import ID。IR/结果保留在 `experiments/patent-hunt/candidates/`，供 lead 后续决定是否作为研究种子。

---

## 1. 候选与检索处置

### 1.1 US10222585B2 — 5P，排除

- 标题：Imaging optical system, image capturing device and mobile terminal；受让人 Largan Precision；授权 2019-03-05。
- 来源：[Google Patents](https://patents.google.com/patent/US10222585B2/en)、[PDF](https://patentimages.storage.googleapis.com/e1/71/88/a6b95de2e08aa5/US10222585.pdf)。
- PDF 文本核对：`The imaging optical system has a total of five lens elements ...`；Example 1：`f = 1.29 mm; Fno = 1.85; HFOV = 42.0 degrees`（12 个实施例均为 5 片）。
- 处置：**不是 7P，不是目标焦距量级（f≈1.29 mm）**；未适配。

### 1.2 US20200363611A1 / US11543627B2 — 7P，完整解析 Emb2 与 Emb6

- 标题：Optical imaging lens assembly；申请人 Zhejiang Sunny Optics Co., Ltd.；A1 公开 2020-11-19，B2 授权 2023-01-03；优先权 CN201910406719.8。
- 来源：[A1 Google Patents](https://patents.google.com/patent/US20200363611A1/en)、[A1 PDF](https://patentimages.storage.googleapis.com/4b/61/e9/11843c9f2aa26e/US20200363611A1.pdf)、[B2 Google Patents](https://patents.google.com/patent/US11543627B2/en)、[B2 PDF](https://patentimages.storage.googleapis.com/b1/c2/06/a62f2e79e3378f/US11543627.pdf)。
- 该专利 8 个实施例均为 7P（7 片塑料非球面 + 0.110 mm 平板 IR-cut 滤光片），A4–A20 非球面；光阑 STO 在 S1 之前，表中间距为负值。
- 表/页：Emb2 Table 3/4（PDF 0-based 页 18/19），Emb6 Table 11/12（页 24/25）。两个实施例都完整转录；原始 JSON 见 `raw/us20200363611a1-emb2.json`、`raw/us20200363611a1-emb6.json`。

#### 原始自述参数

| 实施例 | f (mm) | Fno | HFOV (°) | TTL (mm) | ImgH (mm) | 光阑前移 (mm) | 参考波长 |
|---|---:|---:|---:|---:|---:|---:|---|
| Emb2 | 6.64 | 1.87 | 42.44 | 7.54 | 6.25 | 0.7615 | 587.56 nm |
| Emb6 | 6.44 | 1.88 | 42.54 | 7.93 | 6.25 | 0.5048 | 587.56 nm |

#### 结构/一阶核验（按修正后的数据，原始尺度）

| 项目 | Emb2 | Emb6 |
|---|---:|---:|
| 原始引擎 paraxial nd EFL (mm) | 6.705052 | 6.473348 |
| 相对自述 f 的差 | +0.98% | +0.52% |
| 按自述 EPD=f/Fno 的 Optiland Fno @587.56 | 1.8877 | 1.8891 |
| 专利 SAG 锚点 S9 有效半径 (mm) | 1.8354 | 2.8279 |
| 专利 SAG 锚点 S14 有效半径 (mm) | 4.6146 | 4.8599 |

- 自述 f/Fno 下，Emb2 原始模型的 f=6.7028 mm、Fno=1.8877；Emb6 f=6.4713 mm、Fno=1.8891。与表值在 1% 内，说明半径/厚度/材料主体转录正确。
- 目标适配缩放（引擎 d-line EFL 精确 5.52）：Emb2 s=0.8232598，Emb6 s=0.8527272。

### 1.3 其它线索的处置

- **CN110703412A**（优先权 CN201910406719.8，浙江舜宇）：用于交叉核对，但它是另一组实施例（例如其中 Emb2 f=4.75 mm、TTL=5.55 mm、ImgH=3.96 mm、HFOV=39.6°），与 US A1 的 Emb2（f=6.64、TTL=7.54、ImgH=6.25、HFOV=42.44）不是同一设计。不能拿来修正 US 表。PDF：[CN110703412A.pdf](https://patentimages.storage.googleapis.com/35/b4/c5/b5f896a41a6904/CN110703412A.pdf)。
- US11487088、US20220035135A1、US20250060567A1、US11106011B2、US11366294B2、EP4177658A1、US20210333513A1 等：web-seeds 已筛过（焦距/FOV 或镜片数不符）；本次未重复完整解析。US20210333513A1 为 6P（web-seeds 记录）。
- 未发现另一个“f≈5.5、Fno≈1.85、HFOV≈42.5、完整 7P 处方”的独立新专利；目前最接近的仍是 Sunny 这一族。
- US20200363611A1 的其它实施例（Emb1/3/4/5/7/8）未再逐个完整解析：Emb4 自述 f=6.76 mm、HFOV=40.18°、TTL=8.12 mm、ImgH=6.00 mm，视场比目标窄约 2.3°；Emb2/Emb6 已覆盖该族 f≈6.4–6.6、HFOV≈42.5° 的代表，且两例都出现相同的材料/FNO 异常。按 lead 的“若没有快速明显改善就收尾”的指示，未继续追 Emb4。

---

## 2. 数据修正与敏感性（本报告的关键）

### 2.1 材料折射率 nd=1.68 → 1.545

专利表 3/11 把 Arbbe 56.11 的玻璃写成 nd=1.68（E1/E4/E6；Emb6 还包括 E5）。这与专利自述 f 和各片焦距列严重矛盾：

- Emb2：用打印 1.68 时引擎 paraxial EFL=**4.1237 mm**；用 1.545 时为 **6.7051 mm**（自述 6.64，差 0.98%）。各片焦距（1.545）与表中 Focal length 列对照：E1 5.07 vs 5.06、E2 -9.48 vs -9.49、E3 37.26 vs 37.29、E4 397.6 vs 396.5、E5 -31.59 vs -31.68、E6 8.37 vs 8.35、E7 -5.23 vs -5.25。
- Emb6：打印 1.68 时 EFL=**4.2057 mm**；1.545 时 **6.4733 mm**（自述 6.44，差 0.52%）。
- 打印 1.68 还与图像面失焦同时出现；1.545 时图像面接近焦点（Emb2 paraxial focus offset ≈ -0.014 mm，目标 IR 尺度）。

**假设**：表格的“1.68”对 56.11 玻璃是排印/取整错误；真实材料更接近 1.545/56.11（与 CN114721126A 中常见 1.545/55.99 同类）。所有候选和评估都用 1.545，原始 JSON 保留 `nd_printed=1.68`。这不影响 paraxial 之外的手性结论，但会影响真实色差；报告中的 F/C 单色 MTF 只能作为趋势。

### 2.2 Emb2 非球面排印错误

表 4 打印值与采用的修正值：

| 表面 | 打印值 | 采用值 | 说明 |
|---|---:|---:|---|
| S7 A4 | -2.7775E-01 | **-2.7775E-02** | 量级与相邻 A4 不一致；打印值会在有效口径内产生不可接受的矢高 |
| S7 A14 | -1.5886E-07 | **-1.5886E-02** | 与 A12/A16 的 ~1e-2 量级不连续 |
| S10 A12 | -4.1680E-02 | **-4.1680E-04** | 与 A10/A14 不连续 |
| S11 A16 | -1.5073E-00 | **-1.5073E-06** | 打印值在口径内会让 sag 发散到数十 mm |

敏感性（原始模型 EPD=2.0 mm、axes 轴上 live RMS，robust aiming/robust intersection）：

| 配置 | 轴上 live RMS (µm) |
|---|---:|
| 4 处均用打印值 | ≈465 |
| 采用上述 4 处修正 | ≈1.35 |

在目标全孔径（原始 EPD=3.5508）下，即使采用全部修正，轴上最佳焦点的 live RMS 仍有约 **54.8 µm**（名义像面 71 µm），hex live 仅 817/1801。这和 §6 的 FNO 约定问题一致：该处方在全标准孔径下并不“衍射受限”。

补充：S7 A6 打印为 7.3165E-04；试改为 7.3165E-03 后全孔径和中等孔径的 RMS 都明显变差，故保留打印值。未能从 CN 优先权文献交叉核对 Emb2（有效实施例不同）。

### 2.3 Emb6 的 S8 A20

- 表 12 打印 `S8 A20=-2.9123E-05`；与同面 A18=3.1503E-05、A20 应约 ~1e-6 的量级不一致。采用 **-2.9123E-06**，并保留打印值。
- 敏感性（目标适配 IR，550/588 nm，centroid MTF@125 lp/mm）：
  - 采用修正值：轴上 0.639/0.561，0.3 场 0.019/0.043、0.097/0.047；
  - 用打印值：轴上 0.014/0.019，0.3 场 0.027/0.054、0.049/0.058。
- 打印值会彻底破坏轴上性能，确认应修正。Emb6 的 0.3 场低 MTF 不是该 typo 造成（修正后 0.3 场仍≈0.02–0.10），而是该设计在本模型下的真实离轴像差。

### 2.4 核验与风险

- 已检查 A1 与 B2 两份 PDF：上述打印值在授权文本中同样存在，不是 OCR/下载错误。
- 仍无法排除还有其它未发现的表格排印错误；当前修正以“自述 f/各片焦距自洽 + 轴上 RMS 显著改善”为依据，属于**有证据的工程裁定**，不是专利原文的权威更正。
- 光学表面非球面系数高度交替（sag 项在有效口径内有大幅抵消），所以个别系数的微小错误会被放大；这也是为什么轴上全孔径仍不理想，建议只在 lead 明确需要时继续追查剩余系数或向专利来源核实。

---

## 3. 适配到目标 IR 的假设

### 3.1 统一适配

- 均匀缩放 s：Emb2 0.8232598，Emb6 0.8527272；半径、厚度、半口径和 A_i 按 s 及 s^(1−order) 缩放，使引擎 d-line paraxial EFL=5.52 mm。
- EPD 固定为目标标准值 **5.52/1.85 = 2.9837838 mm**（不是专利自述 EPD 缩放值；Emb2 专利 EPD 缩放为 2.9232，Emb6 为 2.9210）。这正是目标标准 F/1.85 的含义。
- 14 个折射面（S1–S14），7 对材料/空气交替；A4–A20；conic ±1000 内；IR schema_version=1。
- IR 中 `fov_deg=85.0`、`image_height_mm=5.16`（目标配置值）。实际缩放后 ImgH：Emb2=5.145 mm，Emb6=5.330 mm；HFOV 分别为 42.44°/42.54°。因此 Emb2 的 IH 更接近目标，Emb6 的 HFOV 更接近但 IH 偏大约 3.3%。

### 3.2 光阑与滤光片

- 专利光阑在 S1 之前（Emb2 0.7615 mm、Emb6 0.5048 mm；缩放后 0.627/0.430 mm）。v0.1 IR 只支持 `stop_surface=1`，故**把光阑近似放在 S1**，这将改变离轴 chief ray 高度、实际渐晕和像差；本报告所有 live 结果都是这个 IR 近似下的结果，不是“光阑正确前移”的严格专利模型。
- IR-cut filter（0.110 mm, nd=1.52, vd=64.17）折叠进最后一面到像面的空气等效厚度；因此 IR 的 TTL（Emb2 6.176 mm、Emb6 6.748 mm）比专利物理 TTL（7.54/7.93 mm）短，差值来自玻璃/空气等效和缩放。两者均 <7.0 目标上限。
- 未建立真实玻璃滤光片面（无色散/像差）；这是一个建模限制。

### 3.3 通光口径（Clear semi-diameters）

专利只给出有效半径/最大有效口径的条件，不给全部逐面 clear semi。采用：

- **S9 与 S14**：由专利条件 SAG51/SAG72 反解有效半径（原始尺度）：
  - Emb2：SAG51=-0.26 → r=1.8354 mm；SAG72=-1.42 → r=4.6146 mm。
  - Emb6：SAG51=-0.46 → r=2.8279 mm；SAG72=-1.34 → r=4.8599 mm。
- **其余面**：用 faithful 模型（光阑前移、含滤光片、专利 EPD）在 **0.9 视场**、robust aiming + robust intersection 下的 live-ray 包络 +2%。与该专利 DT31/DT71 条件的量级核对：
  - Emb2：专利 DT31/DT71=0.44；0.9F 包络 S5/S13≈0.417，0.8F≈0.497（专利值落在两者之间）。
  - Emb6：专利 DT31/DT71=0.46；0.9F 包络 S5/S13≈0.320，0.8F≈0.501（专利值同样落在两者之间）。
  - 因此专利的“最大有效口径”大致对应 0.8–0.9 视场光束，而不是轴上或 1.0 视场；这解释了边缘视场（1.0）的渐晕。采用 0.9F 包络是偏保守/偏大的估计，Emb6 的 S13 尤其可能在 0.8–0.9F 之间被高估；这不影响轴上/0.3F 的结论（0.3F fill=1）。
- **几何限制**：若相邻面在共用半口径处边缘间隙为负，自动缩小两面的 semi（`cap_semis_by_geometry`）。
  - Emb2：S10/S11 被限到缩放后 ≈2.4072 mm（原始 EPD/0.9 包络想要更大）；目标 IR 最小间隙 **0.00281 mm**（S4→S5），几何 valid。
  - Emb6：S11/S12 被限到缩放后 ≈3.0182 mm；最小间隙 **0.01282 mm**，几何 valid。
- 这些口径仍是估计值；精确的专利机械口径未知。不同口径会改变 0.8/1.0 的 fill 和 MTF，尤其 S9 的锚点对 0.8 场有直接裁剪。

适配后的目标 IR 摘要：

| 项目 | Emb2 | Emb6 |
|---|---:|---:|
| EFL (engine paraxial) | 5.5200 | 5.5200 |
| F/# (engine) | 1.8500 | 1.8500 |
| TTL (IR, folded) | 6.1765 | 6.7485 |
| EPD (mm) | 2.98378 | 2.98378 |
| 最小采样间隙 (mm) | 0.00281 | 0.01282 |
| paraxial focus offset (mm) | -0.01407 | +0.00334 |
| geometry valid | true | true |
| 缩放后 ImgH | 5.145 | 5.330 |

---

## 4. 评估方法

- 用 `experiments/patent-hunt/evaluate_sunny.py`：
  - OptilandBackend 建 IR（stop_surface=1，F/1.85 目标 EPD）；
  - 在进程内安装 `experiments/optimizer/robust_intersection.py` 的 first-root bracketing fallback（避免 EvenAsphere Newton 假 NaN；不修改 engine/或 Optiland）；
  - `ray_aiming='robust'`；
  - 每个波长单独建 optic；32×32 uniform pupil 网格做 live-pupil MTF（`experiments/modeling/live_mtf.py`）：`strategy='centroid'` 为主，`chief_ray` 同时报；亮度加权 Zernike 拟合；
  - 同时报 32-ring hexapolar 的 live 计数和 live RMS（强度>0 且有限交点）。
- 指标定义：
  - `fill`：32×32 均匀 pupil 网格中 image-plane intensity>0 的比例；
  - `NA_eff = NA_nom * sqrt(fill)`；
  - `mtf_live`：effective-pupil MTF；`mtf_live_diffraction` 是同 live mask 的零像差上限；
  - 当 fill 很低或 chief-ray 无效时，该场的 MTF 不应当作 full-NA 目标值（本报告标 not scored / effective-pupil）。
- MTF 波长：按 lead 要求，轴上同时报 550/555/588 nm，并附 F/C（486/656 nm）；离轴报 550/588 nm。参考/设计谱线：专利材料 nd/vd 为 587.56 nm，题目目标 MTF 参考为 486/588/656 或原 demo 550 nm；因此 550 和 588 都给出，避免单一波长误判。
- 目标 MTF 是 **full-NA** 目标；vignettes 场（0.8、1.0）的 live-pupil MTF 不能直接宣称达标。好在轴上 fill=1.0，轴上结论不受此限制。

---

## 5. 结果（目标 IR，EPD=2.98378 mm，robust aiming/intersection）

### 5.1 轴上（fill=1.000，hex live 3169/3169）

| 波长 (nm) | Emb2 MTF125 S/T (centroid) | Emb2 MTF125 S/T (chief_ray) | Emb2 衍射上限 | Emb6 MTF125 S/T (centroid) | Emb6 衍射上限 |
|---:|---:|---:|---:|---:|---:|
| 486 | 0.315 / 0.315 | 0.338 / 0.338 | 0.868 | 0.542 / 0.542 | 0.868 |
| 550 | **0.395 / 0.395** | 0.376 / 0.376 | 0.846 | **0.639 / 0.639** | 0.846 |
| 555 | **0.397 / 0.397** | 0.374 / 0.374 | 0.838 | **0.630 / 0.630** | 0.846 |
| 588 | **0.427 / 0.427** | 0.380 / 0.380 | 0.832 | **0.561 / 0.561** | 0.832 |
| 656 | 0.436 / 0.436 | 0.394 / 0.394 | 0.819 | 0.329 / 0.329 | 0.819 |

- 轴上 live RMS（hexapolar）：Emb2 59.8/59.7/59.3 µm @550/555/588；Emb6 25.0/25.0/25.0 µm。
- 目标轴上 0.83。Emb2 最好 0.427（588），Emb6 最好 0.639（550），**两者都远未达标**。

### 5.2 离轴（centroid effective-pupil MTF@125 lp/mm；fill/NA_eff 同 32×32 网格）

**Emb2：**

| 场 | λ (nm) | fill | live | NA_eff | MTF S/T | 衍射上限 S/T | hex live | hex live RMS (µm) |
|---:|---:|---:|---:|---:|---|---|---:|---:|
| 0.3 | 550 | 0.9027 | 668/740 | 0.2571 | 0.323 / 0.289 | 0.817 / 0.820 | 2917/3169 | 67.4 |
| 0.3 | 588 | 0.9027 | 668/740 | 0.2569 | 0.367 / 0.350 | 0.814 / 0.817 | 2917/3169 | 66.6 |
| 0.5 | 550 | 0.7568 | 560/740 | 0.2354 | 0.318 / 0.235 | 0.811 / 0.786 | 2388/3169 | 88.8 |
| 0.5 | 588 | 0.7568 | 560/740 | 0.2352 | 0.337 / 0.266 | 0.807 / 0.786 | 2386/3169 | 76.9 |
| 0.8 | 550 | 0.4135 | 306/740 | 0.1740 | 0.048 / 0.018 | 0.628 / 0.582 | 1356/3169 | 162.4 |
| 0.8 | 588 | 0.4108 | 304/740 | 0.1733 | 0.276 / 0.449 | 0.632 / 0.579 | 1352/3169 | 144.0 |
| 1.0 | 550 | 0.0108 | 8/740 | 0.0281 | 0.000 / 0.000 | 0.000 / 0.000 | 55/3169 | 414.7 |
| 1.0 | 588 | 0.0135 | 10/740 | 0.0314 | 0.000 / 0.000 | 0.000 / 0.000 | 57/3169 | 444.0 |

- 0.8 场 S/T 不对称（588 为 0.276/0.449）是重渐晕下 pupil mask 与 reference 策略差异；fill 只有 0.41，不能当 full-NA 目标 0.66。
- 1.0 场 fill<0.02，MTF=0；按 effective-pupil 规则**not scored**（chief_ray 仍能数值返回，但有效样本极少）。

**Emb6：**

| 场 | λ (nm) | fill | live | NA_eff | MTF S/T | 衍射上限 S/T | hex live | hex live RMS (µm) |
|---:|---:|---:|---:|---:|---|---|---:|---:|
| 0.3 | 550 | 1.0000 | 740/740 | 0.2705 | 0.019 / 0.043 | 0.846 / 0.846 | 3169/3169 | 296.2 |
| 0.3 | 588 | 1.0000 | 740/740 | 0.2704 | 0.097 / 0.047 | 0.832 / 0.832 | 3169/3169 | 296.7 |
| 0.5 | 550 | 0.9486 | 702/740 | 0.2635 | 0.043 / 0.054 | 0.838 / 0.829 | 2966/3169 | 467.9 |
| 0.5 | 588 | 0.9459 | 700/740 | 0.2629 | 0.049 / 0.077 | 0.836 / 0.823 | 2964/3169 | 460.9 |
| 0.8 | 550 | 0.7784 | 576/740 | 0.2387 | 0.041 / 0.034 | 0.812 / 0.760 | 2405/3169 | 784.7 |
| 0.8 | 588 | 0.7811 | 578/740 | 0.2389 | 0.058 / 0.071 | 0.810 / 0.758 | 2405/3169 | 781.5 |
| 1.0 | 550 | 0.1892 | 140/740 | 0.1177 | 0.034 / 0.036 | 0.629 / 0.229 | 609/3169 | 1056.2 |
| 1.0 | 588 | 0.1838 | 136/740 | 0.1159 | 0.078 / 0.043 | 0.618 / 0.235 | 603/3169 | 1052.8 |

- Emb6 轴上比 Emb2 好（0.639 vs 0.395 @550），但 0.3 场从轴上到离轴迅速恶化（约 0.019–0.097），0.5/0.8 场更低；fill 较高但像差极差。1.0 fill≈0.18，仍 not scored。

### 5.3 与目标和现有种子的比较

目标 MTF：0F 0.83、0.3F 0.79、0.5F 0.72、0.8F 0.66（full-NA，125 lp/mm）。

| 设计 | 轴上 550/555/588 MTF | 离轴 live fill (0.3/0.5/0.8) | 结论 |
|---|---|---|---|
| EP4148478B1 Emb2（已有） | 0.715/0.710/0.729 | 0/0/0（库中当前状态） | 轴上接近但仍低于 0.83；离轴无 live |
| US11635587B2 Ex1（已有） | 0.740/0.723/0.692 | 0/0/0 | 同上 |
| CN114721126A Emb2（已导入） | 0.609/0.609/0.594 | 0.995/0.972/0.868 | 有离轴 live，但轴上更低、MTF 仍低 |
| **Sunny Emb2（本报告）** | **0.395/0.397/0.427** | 0.903/0.757/0.411 | 轴上明显更差；离轴 fill 不及 CN；0.8 fill 仅 0.41 |
| **Sunny Emb6（本报告）** | **0.639/0.630/0.561** | 1.000/0.946/0.781 | 轴上比 Emb2 好但 0.3F 已崩溃，仍远低于目标 |
| EP5 liveopt（lead 提供，当前最佳） | 0.835/0.774 | — | 现最佳，Sunny 没有超过 |

- 目标 0.8 场在 0.3/0.5/0.8 的最低位是 0.79/0.72/0.66；Sunny 两例在 0.3/0.5 都远低于这些值。
- Sunny 离轴 fill 优于 EP/US 当前库中状态（EP/US 0.3–1.0 为 0），但轴上 MTF 明显更差；与 CN 相比，Sunny Emb2 只在 0.5F 的 S 向 MTF 略好，却 fill 更低；总体不是“明确改进”。
- 因此**没有导入**。这也与 lead 对 Emb2 的快速判断一致。

---

## 6. FNO 约定异常（诊断，不是目标候选）

- 如果按标准 F/EPD 解释专利 Fno=1.87，Emb2 的 EPD=6.64/1.87=3.5508 mm（目标尺度缩放 2.9232，目标要求 2.9838）。在该口径下：
  - 原始模型轴上最佳焦点 live RMS≈54.8 µm，名义像面 71 µm；
  - 目标 IR 轴上 MTF@125 lp/mm = 0.395/0.397/0.427（550/555/588），远低于目标；
  - 标准 F/# 下这个处方像差明显过大，不像“良好成像品质”的商业设计。
- 把目标 IR 的 EPD 降到 **1.90 mm（标准 F/2.905）** 做诊断：
  - 轴上 MTF = 0.561/0.571/0.637 @550/555/588；
  - 轴上 hex live RMS=1.50/1.46/1.09 µm（fill=1.0）；
  - 0.3F 轴上/离轴 MTF=0.486/0.415（550）、0.572/0.519（588）；0.8F fill≈0.85；
  - 但仍低于目标 0.83，且此时 F/# 已经不是 F/1.85。
- 数值巧合：1.8877 × 1.54（L7 的 nd）= **2.907**，正好等于 EPD=1.90 mm 时的标准 F/#。这与 CN114721126A 的观察同型：**专利可能用了“像方/最后介质内的 NA”来定义 FNO，导致标称 FNO 约等于标准 F/# 除以 n_last**。这只是强假设，专利文本（以及条件表 `1.87<f/EPD<1.90`）并未明确说明这种定义；不能作为把 Emb2 当成 F/1.85 设计的依据。
- 本报告明确：**目标使用标准 f/EPD，所以 Sunny 不能按 F/1.85 候选处理**。EPD=1.90 的 IR 仅保存在 `candidates/...-epd190.json` 作诊断，不得导入。若 lead 未来要研究该家族，应先向专利来源确认 FNO 定义。
- 对 Emb6 未单独做 EPD 诊断；它在目标 F/1.85 下已经 0.3 场失效，诊断不会改变“不导入”的结论。

---

## 7. 交付物与复现

工作目录：`experiments/patent-hunt/`

- 报告：`report.md`（本文件）。
- 原始转录/证据：
  - `raw/us20200363611a1-emb2.json`、`raw/us20200363611a1-emb6.json`（曲面、nd/vd、A4–A20、光阑、滤光片、SAG 锚点、打印值/采用值）。
  - `raw/US20200363611A1.pdf`、`raw/US20200363611A1.txt`、`raw/US11543627B2.pdf`、`raw/US11543627B2.txt`、`raw/US10222585B2.pdf`、`raw/US10222585B2.txt`（来源）。
  - `raw/CN110703412A.pdf`、`raw/CN110703412A.txt`（优先权交叉核对）。
  - `raw/sunny_p17.png`、`sunny_p18.png`、`sunny_p19.png`、`sunny_p24.png`、`sunny_p25.png`、`sunny_table3_zoom.png`、`sunny_table4_zoom.png`、`sunny_material_zoom.png`（表格渲染核对；打印 1.68 和各项 typo 的可见证据）。
- 适配与评估脚本：
  - `probe_sunny.py`（原始转录的 first-order、SAG 锚点、初始包络）。
  - `adapt_sunny.py`（对任意 Emb2/Emb6 raw JSON 适配：修正材料、缩放、SAG/包络口径、几何 cap、生成 IR）。
  - `evaluate_sunny.py`（robust aiming + robust intersection + live-pupil MTF，输出 550/555/588 及离轴表）。
- 候选 IR/结果（均在 `candidates/`）：
  - `us20200363611a1-emb2-adapted.json` + `.meta.json` + `.live.json`
  - `us20200363611a1-emb6-adapted.json` + `.meta.json` + `.live.json`
  - `us20200363611a1-emb2-adapted-epd190.json` + `.live.json`（**DIAGNOSTIC ONLY**，不得导入）
- 未导入：没有新的 import ID；共享库/服务未改变。

复现命令（PowerShell，工作目录 = workspace）：

```powershell
$py = 'C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe'
& $py -W ignore experiments\patent-hunt\probe_sunny.py
& $py -W ignore experiments\patent-hunt\adapt_sunny.py experiments\patent-hunt\raw\us20200363611a1-emb2.json
& $py -W ignore experiments\patent-hunt\adapt_sunny.py experiments\patent-hunt\raw\us20200363611a1-emb6.json
& $py -W ignore experiments\patent-hunt\evaluate_sunny.py experiments\patent-hunt\candidates\us20200363611a1-emb2-adapted.json "sunny-emb2-adapted"
& $py -W ignore experiments\patent-hunt\evaluate_sunny.py experiments\patent-hunt\candidates\us20200363611a1-emb6-adapted.json "sunny-emb6-adapted"
```

（`probe_sunny.py` 默认读取 Emb2；其它 raw 可通过其函数复用。`adapt_sunny.py` 不带参数时默认 Emb2。）

---

## 8. 限制

1. **IR v0.1 限制**：光阑只能放在 S1，无法表示专利的前光阑偏移；滤光片只能折叠为空气等效。所有 live/MTF 都是这个近似 IR 的结果。
2. **Clear apertures 是估计值**：S9/S14 有 SAG 条件锚定，其余为 0.9F 包络 +2%；相邻面几何 cap 是必要的，但会限制边缘场。真正的专利机械口径未知。
3. **表格 typo 的修正不是权威更正**：以 patent 自述 f/各片焦距和轴上 RMS 为依据；可能仍有其它错误系数。对残差大的原因（全孔径像差 vs 剩余 typo）无法 100% 区分。
4. **FNO 定义未获专利文字确认**：EPD 诊断支持“标准 F/# 被 n_last 除”的假设，但目标使用标准 F/#，故不采用该假设来放宽匹配。
5. **单色、标量、无公差/无多色加权**：SampledMTF 为单色标量；没有 CRA、相对照度、杂散光、热、制造/装配容差、多色 OTF；任何数值都不是生产认证。
6. **0.8/1.0 场的 MTF 是 effective-pupil**：fill<1 时不能直接与 full-NA 目标比较。目标 0.3/0.5/0.8 的 0.79/0.72/0.66 在 Sunny 这里均未达到；轴上 fill=1 的对比结论（0.395/0.427 与 0.639/0.561 < 0.83）不受此限制。
7. **其它候选**：未逐一重新解析所有 web-seeds 已筛过的专利（US11487088、US11106011B2、US11366294B2、EP4177658A1 等）；它们的焦距/FOV/镜片结构在 web-seeds 记录中已明显不符。如 lead 需要，可另开完整转录。

---

### 引用链接

- [US20200363611A1 — Google Patents](https://patents.google.com/patent/US20200363611A1/en)
- [US20200363611A1 — PDF](https://patentimages.storage.googleapis.com/4b/61/e9/11843c9f2aa26e/US20200363611A1.pdf)
- [US11543627B2 — Google Patents](https://patents.google.com/patent/US11543627B2/en)
- [US11543627B2 — PDF](https://patentimages.storage.googleapis.com/b1/c2/06/a62f2e79e3378f/US11543627.pdf)
- [US10222585B2 — Google Patents](https://patents.google.com/patent/US10222585B2/en)
- [US10222585B2 — PDF](https://patentimages.storage.googleapis.com/e1/71/88/a6b95de2e08aa5/US10222585.pdf)
- [CN110703412A — PDF](https://patentimages.storage.googleapis.com/35/b4/c5/b5f896a41a6904/CN110703412A.pdf)
- [US11635587B2 — 已有种子](https://patents.google.com/patent/US11635587B2/en)
- [EP4148478B1 — 已有种子](https://patents.google.com/patent/EP4148478B1/en)
- [CN114721126A — 已导入种子](https://patents.google.com/patent/CN114721126A/en)
