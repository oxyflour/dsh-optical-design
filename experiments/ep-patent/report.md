# EP4148478B1（Largan Precision）全部实施例解析与 7P 种子搜索报告

实验目录：`experiments/ep-patent/`  
目标（固定，不改）：7P，EFL 5.52 mm，F/1.85，IH 5.16 mm，FOV 85 deg，TTL ≤ 7.0 mm，
MTF ≥ 0.83/0.79/0.72/0.66 @ 归一化视场 0/0.3/0.5/0.8（125 lp/mm，pixel pitch 1.0 µm），
设计波长 0.486/0.588/0.656 µm，参考波长 587.6 nm。

## 0. 结论摘要

1. 已解析 EP4148478B1 的 1–8 号实施例（8 个 7P 设计，每个 14 个非球面、A4–A30）。
   Emb4 与 Emb7 只有一个内部 Stop（S1，表面 6），没有 S2；其余 6 个实施例有 S1、S2 两个内部 Stop。
2. 用“专利条件比值 + 非球面临界点（d sag/dr = 0）”反推了四个绝对口径锚点
   Y11、Y61、Y62、Y72（f=5.52 mm 缩放后约 1.42–1.64 / 2.64–2.91 / 3.00–3.31 / 3.93–4.41 mm）。
   这是当前最有价值的附加信息：它使“合理口径”的种子重建成为可能，而原来的 Emb2 种子把最后一片
   半口径取成约 0.24 mm，明显偏小。
3. **没有任何实施例在目标 EPD（2.9838 mm，半径 1.4919 mm）下可以无 vignetting 地覆盖 0.8 视场。**
   在精确三光阑 + 锚点口径模型、16-ring hexapolar 采样下，0.8 场的 live-ray 比例最高仅
   Emb6 10.9%、Emb5 7.1%，其余 ≤3.1%；strict no-NaN 比例最高也只有 11.6%。
   0.5 场已开始出现 NaN；1.0 场全部为 0 finite。详见 §4 表 C/D/E。
4. 共享引擎 v0.1 的 off-axis spot/MTF 当前不可信：Optiland 的 `RadialAperture.clip()` 只把 intensity
   置 0，被裁掉的 ray 仍继续传播；`RayOperand.rms_spot_size` 只用 x/y、不看 intensity；`SampledMTF`
   的 Zernike 拟合也不按 intensity 加权。实测 Emb2 候选 0.3 场 engine-style RMS 66.4 µm，而 live-ray
   RMS 仅 3.9 µm（5-ring）；0.5 场 142.1 vs 7.5 µm。即使绕过 NaN，指标也被 vignetted rays 污染。
   因此本报告把 **strict no-NaN** 与 **live-ray (intensity > 0)** 两套指标分开给，
   并且**不把重 vignetting 场下的 SampledMTF 数值当作可信 MTF**。
5. 轴上 MTF@125 lp/mm（d-line，可信）：
   - 共享引擎 IR（单光阑近似）：Emb2 0.7366，Emb3 0.7507，Emb5 0.7158（目标 0.83，均不达标）。
   - 精确三光阑 + 锚点口径：Emb1 0.7286，Emb2 0.7782，Emb3 0.7189，Emb4 0.8305，
     Emb5 0.7440，Emb6 0.7737，Emb7 0.8113，Emb8 0.7812。仅 Emb4 轴上有 0.8305（边缘达标），
     但 Emb4 的 Y11=1.331 mm 小于目标 EPD 半径 1.4919 mm，且专利 Fno=1.97，不能在目标 F/1.85
     下保持其公布的有效口径；因此不作为优先候选。
6. 目标 F/# 兼容性最好的 Emb2/3/5：Emb2 轴上最好（精确 0.7782 / IR 0.7366）；
   Emb5 的专利 Fno=1.84、HFOV=43.0°，最接近目标 F/1.85 与 FOV 85°（但自然 FOV=86.0°）；
   Emb3 居中。Emb4/6/8 的 Y11 < 目标 EPD 半径，前口径不足以支持目标 F/1.85（Emb6 差 0.007 mm，
   属边界），如强行适配必须放宽专利前口径。
7. 已按 lead 指示导入两份 anchor 种子（不是“严格通过目标”的设计）：
   - Emb2 anchor：ID `b3b9335b73484137`，tag `search-ep-anchor-emb2`
   - Emb5 anchor：ID `e8761bc3121f4bef`，tag `search-ep-anchor-emb5`
   两者 validate/geometry 通过，engine first_order 正常，spot 仍在 off-axis 报 non-finite。
   source.description 已写明：三光阑/锚点口径为适配近似，未严格满足全视场/MTF 目标，仅作为种子候选。
8. 有界优化：Emb2/Emb5 各做了一轮 A4 非球面系数坐标搜索（预算 80 次评估/候选），
   随后 Emb2/Emb5 又做了 conic 第二轮（各 80 次）；Emb3 只做了 A4 轮。
   最好的是 Emb2 opt2 的 0.5876 µm 轴上 0.8213（仍 <0.83），off-axis 仍未解决。
   这些结果后来被 §10 的 live-pupil MTF 优化取代；它们只作为 EP2/EP5 opt2 的起点。
9. **550 nm live-pupil MTF 延伸**（§10）：用 modeling 团队的 `live_mtf.py`（32×32 uniform
   pupil、robust aiming、chief-ray、intensity 加权 Zernike）在 0/0.3/0.5 视场评估；
   EP5 opt2 在 550 nm 为 0.821/0.718/0.654（S），优于 EP2 opt2 的 0.838/0.539/0.408（off-axis），
   但 0.8F chief-ray fill=0，暂不计分。固定口径/EPD、只改面型做了一轮 550 nm live-pupil MTF
   优化（预算 80/起点）：EP5 liveopt 达到 0.835/0.735/0.688（S，0/0.3/0.5），0.3F 仍低于
   目标 0.79；0.588 nm 轴上由 0.784 降到 0.774（trade-off）。已导入
   **ID `03974795be9a4935`**，tag `search-ep-emb5-liveopt-v2`；0.8F 仍未计分，未严格通过。
   （更早的同光学设计 ID `d9b7db1f589d42f8`/tag `search-ep-emb5-liveopt` 在 source.description 中
   把 0.55/0.588 µm 误写成 "nm"，已被 v2 取代；两者镜头数据相同。）

## 1. 数据解析

- 源文件：本地 Google Patents HTML `C:\Users\oxyfl\AppData\Local\Temp\EP4148478B1.html`。
- 表映射（本地 HTML table index）：表面表 0/4/9/14/19/24/29/34，后接每个实施例的 3 个非球面表。
- 解析输出：`patent_examples.json`（每个实施例的表面半径/厚度/材料/nd/vd/焦距、非球面
  conic 与 A4–A30、Stop 有效半径、条件比值、OCR 修复记录）。
- OCR 修复（`build_data.py` 记录到 `repairs`）：
  - Emb1 表面 2 A6：`-B.994233758E-03` → `-8.994233758E-03`。
  - Emb7 表面 3 A12：`-1.33374440BE-03` → `-1.333744408E-03`。
  - 另外处理了空白/`AB = A8`/指数内空格等，`build_data.py` 会对无法解析的数值直接报错而不是静默置零。
- 缩放律：长度（半径/厚度/有效口径/Stop 位置）乘 s；曲率乘 1/s；conic 不变；
  A_(2i) 乘 1/s^(2i-1)（A4 是 1/s^3，A6 是 1/s^5）。s = 5.52 / f_patent。
- 材料：所有透镜面均记录下标称 nd/vd；除 Emb3 的 L1 标注为 Glass（nd=1.542，vd=62.9）外，
  其余 7P 透镜均为 Plastic（nd/vd 见 `patent_examples.json`）；filter 为 Glass 1.517/64.2。
  7P 材料组合在各实施例间略有差异（例如 L2 的 nd 1.650–1.686、L4 的 nd 1.669–1.705），
  精确模型用 Optiland AbbeMaterial 重建，未做其他色散模型拟合。
- 光阑结构：
  - 前孔径 Stop ST（表面 1）位于 L1 前，专利只给轴向偏移（厚度列 -0.586 mm 等），**不给前 Stop 半径**；
    本实验按目标 F/1.85 取 EPD/2 = 1.4919 mm（缩放后）。
  - 内部 Stop S1（专利表面 6，L2 后/L3 前）有效半径 1.285–1.330 mm。
  - 内部 Stop S2（专利表面 11，L4 后/L5 前）有效半径 2.000–2.010 mm；Emb4/Emb7 无 S2。
  - **注意**：多数实施例中 L4 后表面 → S2 的厚度列为负值（如 Emb2 为 -0.118 mm），按表面表
    累加后 S2 的轴向位置落在 L4 玻璃的轴向区间内（Emb2：S2 z=2.502，L4 后表面 z=2.620）。
    精确模型中我们按 z 重新排序（S2 在 L4 前/后表面之间，材料为 L4 玻璃），这是专利表格符号
    带来的一个适配假设；Emb5 的对应厚度为 +0.007 mm，S2 在 L4 后空气中。该符号/放置歧义
    会影响 off-axis 光线和 MTF，建议后续对照专利图或原始 Zemax 文件确认。

## 2. 适配约定

### 2.1 共享引擎 IR（`candidates/*.json`）

- 7 片 = 14 个非球面；`stop_surface=1`（L1 前表面）；EPD=2.9837837838 mm；fov=85；
  IH=5.16；filter 用空气等效厚度（与现有 Emb2 种子一致）。
- 前 Stop 按引擎约定近似到 L1 前表面（专利的 0.586 mm 前移只存在于 standalone 模型）。
- 两个内部 Stop 近似为下一片透镜前表面的 clear semi-diameter：S1 → L3 前（IR S5），
  S2 → L5 前（IR S9）；Emb4/7 只有 S1。
- 缩放后 EFL/Fno/TTL 见表 B；所有 8 份 anchor 候选 validate 与 geometry 都通过。
  geometry guard 需要的最小间隙阈值 0.02 mm；Emb2 的 L5 后口径因此从 2.814 缩到 2.702 mm，
  Emb4 从 2.760 缩到 2.705 mm（详细见 `candidate_engine_summary.json` 的 `geometry_log`）。
- Emb4/6/8 的 Y11 < 目标 EPD 半径，为保持 IR schema 合法，把 S1 clear semi 放大到 EPD/2。
  这是“放宽专利前口径”的适配，不是专利原状；已在 source.description 中标注。

### 2.2 精确三光阑模型（`lenslab.py` / `eval_exact.py`）

- 包含专利公布的前 Stop 轴向偏移、S1、S2 平面 Stop（按 z 排序）、filter 真实玻璃（目录中
  的精确模型运行）。
- 指标分两套：
  - strict no-NaN：image 面 finite ray / total；
  - live-ray：finite 且 intensity > 0 的 ray（受 Stop/clear aperture 限制，但不再被引擎的
    “继续传播”污染）。
- 轴上 MTF 用 SampledMTF 单色 d-line（0.5876 µm，125 lp/mm），轴上无 vignetting，数值较可信。
- off-axis 不使用 SampledMTF 作为可信 MTF；改用 live-ray RMS（并附 live/total 比例）。

### 2.3 有效口径（Y）来源与估计

专利只给出 **比值**：Y72/Y11、Yc61/Y61、Yc62/Y62、Yc72/Y72。我们做了如下重建：

- 由非球面公式求 d(sag)/dr = 0 的临界点半径（Yc61 在 L6 前，Yc62 在 L6 后，Yc72 在 L7 后），
  再除以对应比值，得到 Y61、Y62、Y72；Y11 = Y72 / (Y72/Y11)。
- 这是**由专利数据反推的估计值**，不是专利直接公布的绝对毫米数；条件比值只取到小数点后 2 位
  （Emb7 的 Yc61/Y61=0.54 等），因此绝对口径有约 1–2% 的舍入不确定性。
- 其余 10 个非球面的 clear semi 采用“在精确三光阑模型中、视场 0–1.0、live ray 最大高度 × 1.02”
  估计，再做 geometry guard。这些是**估计口径**，不是专利公布值。需要提醒：1.0 场大量光线在
  非球面折叠区产生 NaN，因此这些最大值可能偏低；可靠程度低于四个 Y 锚点，Emb2/Emb4 的
  L5 后表面还因 geometry guard 被进一步缩小。
- 前 Stop 半径按目标 EPD 设定（专利不公布）；内部 Stop 半径来自专利公布的有效半径；
  S1/S2 的轴向位置来自专利表格厚度列。三者要区分开。

`anchors.json` 保存了每个实施例的 Yc 临界点、条件比值、缩放/未缩放绝对 Y 锚点。

## 3. 实施例对比

### A. 专利元数据与有效口径锚点（除特别说明外为 f=5.52 mm 缩放后）

| Emb | f (mm) | Fno | HFOV (deg) | FOV (deg) | S1 r (mm) | S2 r (mm) | scale | Y11 | Y61 | Y62 | Y72 | Y11 vs target EPD/2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5.45 | 1.75 | 42.6 | 85.2 | 1.295 | 2.010 | 1.0128 | 1.581 | 2.845 | 3.189 | 4.128 | Y11 ≥ 1.4919 |
| 2 | 5.47 | 1.78 | 42.5 | 85.0 | 1.290 | 2.005 | 1.0091 | 1.543 | 2.828 | 3.174 | 4.074 | Y11 ≥ 1.4919 |
| 3 | 5.45 | 1.8 | 42.7 | 85.4 | 1.290 | 2.010 | 1.0128 | 1.540 | 2.844 | 3.192 | 4.158 | Y11 ≥ 1.4919 |
| 4 | 8.71 | 1.97 | 42.6 | 85.2 | 2.060 | — | 0.6338 | 1.331 | 2.839 | 3.239 | 3.993 | Y11 < 1.4919 |
| 5 | 5.39 | 1.84 | 43.0 | 86.0 | 1.285 | 2.000 | 1.0241 | 1.522 | 2.842 | 3.211 | 4.231 | Y11 ≥ 1.4919 |
| 6 | 5.34 | 1.89 | 43.8 | 87.6 | 1.290 | 2.000 | 1.0337 | 1.485 | 2.907 | 3.306 | 4.409 | Y11 < 1.4919 |
| 7 | 5.44 | 1.69 | 40.5 | 81.0 | 1.330 | — | 1.0147 | 1.643 | 2.642 | 3.004 | 3.927 | Y11 ≥ 1.4919 |
| 8 | 5.41 | 1.94 | 42.9 | 85.8 | 1.300 | 2.000 | 1.0203 | 1.422 | 2.830 | 3.202 | 4.222 | Y11 < 1.4919 |

注：S1/S2 为专利公布有效半径（未缩放时表格中的 1.29/2.005 等），表中已乘 scale；
“Y11 vs target EPD/2”比较的是缩放后的 Y11 与目标前 Stop 半径 1.4919 mm。

### B. 缩放后一阶与几何（共享引擎 IR 候选）

| Emb | EFL (mm) | Fno | TTL (mm) | geometry valid | min gap (mm) | S1 clear semi enlarged? | engine first_order | engine spot |
|---|---|---|---|---|---|---|---|---|
| 1 | 5.5205 | 1.8502 | 6.5677 | True | 0.0567 | no | ok | ERROR |
| 2 | 5.5196 | 1.8499 | 6.5286 | True | 0.0569 | no | ok | ERROR |
| 3 | 5.5263 | 1.8521 | 6.5728 | True | 0.0587 | no | ok | ERROR |
| 4 | 5.5183 | 1.8494 | 6.5793 | True | 0.0305 | yes | ok | ERROR |
| 5 | 5.5141 | 1.8480 | 6.6338 | True | 0.0640 | no | ok | ERROR |
| 6 | 5.5195 | 1.8498 | 6.6431 | True | 0.0928 | yes | ok | ERROR |
| 7 | 5.5121 | 1.8474 | 6.6062 | True | 0.0684 | no | ok | ERROR |
| 8 | 5.5150 | 1.8483 | 6.6051 | True | 0.0642 | yes | ok | ERROR |

### C. 精确三光阑 + 锚点口径，16-ring hexapolar

| Emb | EFL | Fno | TTL | axis MTF@125 | axis RMS (µm) | 0.3 live/total | 0.3 RMS (µm) | 0.5 live/total | 0.5 RMS (µm) | 0.7 live/total | 0.7 RMS (µm) | 0.8 live/total | 0.8 RMS (µm) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5.5205 | 1.8502 | 6.6402 | 0.7286 | 1.38 | 707/817 | 1.79 | 620/817 | 2.16 | 531/817 | 1.71 | 1/817 | 0.00 |
| 2 | 5.5196 | 1.8499 | 6.6008 | 0.7782 | 0.95 | 699/817 | 1.91 | 620/817 | 2.17 | 536/817 | 1.92 | 0/817 | — |
| 3 | 5.5263 | 1.8521 | 6.6453 | 0.7189 | 1.58 | 699/817 | 2.11 | 620/817 | 1.72 | 531/817 | 1.87 | 4/817 | 0.12 |
| 4 | 5.5183 | 1.8494 | 6.6246 | 0.8305 | 0.88 | 611/817 | 1.21 | 575/817 | 6.26 | 0/817 | — | 0/817 | — |
| 5 | 5.5141 | 1.8480 | 6.6844 | 0.7440 | 1.20 | 709/817 | 2.13 | 634/817 | 2.40 | 554/817 | 2.44 | 58/817 | 1.33 |
| 6 | 5.5195 | 1.8498 | 6.7170 | 0.7737 | 1.03 | 697/817 | 3.29 | 623/817 | 2.37 | 551/817 | 1.92 | 89/817 | 1.41 |
| 7 | 5.5121 | 1.8474 | 6.6788 | 0.8113 | 1.21 | 719/817 | 1.99 | 632/817 | 2.72 | 537/817 | 2.30 | 0/817 | — |
| 8 | 5.5150 | 1.8483 | 6.6781 | 0.7812 | 1.09 | 664/817 | 1.19 | 613/817 | 1.48 | 546/817 | 1.61 | 25/817 | 0.90 |

16-ring hexapolar 总光线数 817。live = finite 且 intensity > 0。轴上 MTF 用 d-line、125 lp/mm；
off-axis SampledMTF 数值因 vignetting 污染不列入本表（见 §4）。

### D. 共享引擎 IR 5-ring 可追迹性（91 条；image 处 finite/unvignetted）

| Emb | 0.0 | 0.3 | 0.5 | 0.7 | 0.8 | 1.0 | 首个失败的 engine-spot 场 |
|---|---|---|---|---|---|---|---|
| 1 | 91/91 | 91/79 | 81/77 | 74/70 | 11/11 | 0/0 | 0.5 |
| 2 | 91/91 | 91/79 | 83/76 | 74/68 | 13/11 | 0/0 | 0.5 |
| 3 | 91/91 | 91/79 | 81/76 | 74/68 | 11/11 | 0/0 | 0.5 |
| 4 | 91/61 | 85/73 | 79/72 | 72/66 | 9/9 | 0/0 | 0.3 |
| 5 | 91/91 | 91/77 | 83/77 | 76/68 | 22/19 | 0/0 | 0.5 |
| 6 | 91/85 | 91/75 | 81/75 | 72/68 | 23/21 | 0/0 | 0.5 |
| 7 | 91/91 | 91/81 | 85/79 | 78/70 | 11/11 | 0/0 | 0.5 |
| 8 | 91/85 | 83/75 | 79/75 | 75/68 | 15/13 | 0/0 | 0.3 |

### E. 精确锚点模型：live-ray / strict-no-NaN 比例（16-ring）

括号外为 live%，括号内为 image 处 finite%（strict no-NaN）。

| Emb | 0.0 | 0.3 | 0.5 | 0.7 | 0.8 |
|---|---|---|---|---|---|
| 1 | 98.0% (100.0%) | 86.5% (94.2%) | 75.9% (84.6%) | 65.0% (71.1%) | 0.1% (0.6%) |
| 2 | 98.0% (100.0%) | 85.6% (96.7%) | 75.9% (87.1%) | 65.6% (72.6%) | 0.0% (0.5%) |
| 3 | 98.0% (100.0%) | 85.6% (94.0%) | 75.9% (85.6%) | 65.0% (71.8%) | 0.5% (1.3%) |
| 4 | 77.2% (100.0%) | 74.8% (93.3%) | 70.4% (83.2%) | 0.0% (71.8%) | 0.0% (0.6%) |
| 5 | 98.0% (100.0%) | 86.8% (96.2%) | 77.6% (87.5%) | 67.8% (76.7%) | 7.1% (8.3%) |
| 6 | 88.2% (100.0%) | 85.3% (95.5%) | 76.3% (85.7%) | 67.4% (74.3%) | 10.9% (11.6%) |
| 7 | 98.0% (100.0%) | 88.0% (96.9%) | 77.4% (85.2%) | 65.7% (71.4%) | 0.0% (0.2%) |
| 8 | 88.2% (100.0%) | 81.3% (92.8%) | 75.0% (84.6%) | 66.8% (73.8%) | 3.1% (4.9%) |

**没有实施例能在目标 EPD 下无 vignetting 覆盖 0.8 视场**；strict no-NaN 只在轴上（0.0）
全部成立，off-axis 全部存在 NaN，且 0.8 场的失败主要是光线越过非球面多项式定义域/折叠区
（Numerical failure），不是单纯 clear-aperture 裁切。引擎 IR 5-ring 下首个失败场为 0.5
（Emb4/8 为 0.3），1.0 场全部 0 finite。

### F. 轴上 MTF@125 lp/mm（d-line）对比：共享引擎 IR vs 精确三光阑锚点模型

| Design | IR EFL | IR Fno | IR axis MTF | exact anchor axis MTF |
|---|---|---|---|---|
| existing seed Emb2 | 5.5196 | 1.8499 | 0.7366 | — (same IR as anchor_emb2 on axis) |
| anchor_emb1 | 5.5205 | 1.8502 | 0.6964 | 0.7286 |
| anchor_emb2 | 5.5196 | 1.8499 | 0.7366 | 0.7782 |
| anchor_emb3 | 5.5263 | 1.8521 | 0.7507 | 0.7189 |
| anchor_emb4 | 5.5183 | 1.8494 | 0.7657 | 0.8305 |
| anchor_emb5 | 5.5141 | 1.8480 | 0.7158 | 0.7440 |
| anchor_emb6 | 5.5195 | 1.8498 | 0.7235 | 0.7737 |
| anchor_emb7 | 5.5121 | 1.8474 | 0.7775 | 0.8113 |
| anchor_emb8 | 5.5150 | 1.8483 | 0.7144 | 0.7812 |

观察：前 Stop 从专利位置（L1 前 0.586 mm）近似到 L1 前表面后，Emb2 轴上 MTF 从 0.778 降到 0.737，
Emb5 从 0.744 降到 0.716。即共享引擎的“单光阑、Stop 在 S1”近似本身就会让轴上表现变差约 0.03–0.04，
并且会改变候选排序；不能把 IR 的轴上结果当成专利真实表现。

## 4. 指标可信度：引擎 vignetting 约定问题（关键发现）

现象（`vignetting_evidence.json`）：

| Emb | field | finite | live | engine-style RMS (µm) | live-ray RMS (µm) |
|---|---|---|---|---|---|
| 2 | 0.0 | 91 | 91 | 0.96 | 0.96 |
| 2 | 0.3 | 91 | 79 | 66.36 | 3.90 |
| 2 | 0.5 | 83 | 76 | 142.10 | 7.50 |
| 2 | 0.7 | 74 | 68 | 20.92 | 7.08 |
| 2 | 0.8 | 13 | 11 | 329.61 | 3.83 |
| 2 | 1.0 | 0 | 0 | — | — |
| 5 | 0.0 | 91 | 91 | 1.36 | 1.36 |
| 5 | 0.3 | 91 | 77 | 39.74 | 3.68 |
| 5 | 0.5 | 83 | 77 | 237.89 | 5.82 |
| 5 | 0.7 | 76 | 68 | 28.70 | 5.46 |
| 5 | 0.8 | 22 | 19 | 955.99 | 4.29 |
| 5 | 1.0 | 0 | 0 | — | — |

原因（已读 Optiland 0.6.3 源码）：

- `BaseAperture.clip()` 只执行 `rays.i = where(cond, 0, rays.i)`，不终止 ray。
- `RayOperand.rms_spot_size` 只取 surface 的 x/y 并检查 NaN，不检查 intensity，因此被 clear aperture
  裁掉的射线仍进入 RMS。
- `SampledMTF` 的 `ZernikeFit` 使用所有 pupil sample 的 (x,y,OPD) 拟合，不做 intensity 加权；
  被裁掉但仍有 finite OPD 的光线会污染低阶像差拟合。轴上没有裁切时（intensity=91/91）MTF 可信；
  重 vignetting 场（0.3/0.5/0.8）的 SampledMTF **不作为可信 MTF 使用**。
- 这解释了为什么现有 Emb2 种子在 off-axis 报 `non-finite optical result`，以及为什么不能只靠
  调整 clear semi-diameter 来“修好”引擎指标：clear aperture 裁切本身并不能阻止被裁光线继续传播并
  在远处非球面折叠区产生 NaN。

建议：若要继续使用共享引擎，必须新增“ray termination at clear aperture”或至少让 spot/MTF 只使用
live rays / 带 intensity 权重的 pupil；否则宽视场多光阑设计的 off-axis 指标没有物理意义。
本次实验没有修改 `engine/`、`ui/` 或 seed 文件。

## 5. 有界优化记录

方法：从 anchor IR 候选出发，固定几何/口径，仅改变 **IR S2、S4、S6、S8、S10、S12（各透镜后表面）
的 A4**（A4 不影响近轴 EFL/Fno/TTL，因此一阶目标保持不动）。A4 搜索范围 = 当前值 ±20%；
坐标搜索，步长初始为范围 25%，无改进则减半；每次候选都检查 validate 和 geometry
（min gap ≥ 0.02 mm）。预算 80 次评估/候选。merit = -axis MTF@125 lp/mm（d-line）
+ 0.0015 × (live RMS@0.3² + live RMS@0.5²)（µm²）；off-axis 使用 IR 模型 live-ray RMS（12-ring，
过滤 finite 且 intensity>0）。12-ring 总光线数 469；各候选 live 数：Emb2 0.3/0.5 = 430/401、
Emb5 0.3/0.5 = 434/401（其余为 vignetted 或 NaN）。该比例在优化前后不变（A4/conic 不改变 apertures）。

| Emb | initial axis MTF | best axis MTF | initial live RMS 0.3/0.5 (µm) | best live RMS 0.3/0.5 (µm) | evals | accepted |
|---|---|---|---|---|---|---|
| 2 | 0.7366 | 0.8147 | 4.20/6.56 | 2.78/4.32 | 80 | 5 |
| 5 | 0.7158 | 0.7871 | 3.28/4.88 | 2.32/1.99 | 80 | 3 |
| 3 | 0.7507 | 0.7558 | 2.43/4.33 | 2.45/4.47 | 80 | 2 |

- 输出：`candidates/ep4148478b1-emb2-optimized.json`、`candidates/ep4148478b1-emb5-optimized.json`、
  `candidates/ep4148478b1-emb3-optimized.json` 以及 `optimization_emb2.json`、`optimization_emb5.json`、
  `optimization_emb3.json`（变量上下限、每次评估、接受记录）。
- Emb3 的改善很小（axis MTF 0.7507→0.7558），live RMS 0.5 场反而略差（4.33→4.47 µm），
  但 merit 略降故保留；它不是有意义的提升。Emb3 的 source 目标 Fno 略低（1.852），可后续归一化。
- 第一轮后 axis MTF 仍未到 0.83（Emb2 0.8147、Emb5 0.7871、Emb3 0.7558），off-axis 的
  strict no-NaN / live-ray 限制未解决；因此**没有严格通过目标的设计，也没有导入优化候选**。
  三份优化 JSON 只是比 anchor 更好的种子候选，供 lead 决定是否另作导入/继续优化。

**第二轮（conic，仅 Emb2/Emb5）**：从第一轮优化结果出发，固定 A4 与几何，只改变
IR S2/S4/S6/S8/S10/S12 的 conic（每面 ±10% 当前值，最小 ±0.05），同样不再改变近轴 EFL/Fno/TTL。
预算 80 次评估/候选，merit 同上。结果：

| Emb | initial axis MTF | best axis MTF | initial live RMS 0.3/0.5 (µm) | best live RMS 0.3/0.5 (µm) | evals | accepted |
|---|---|---|---|---|---|---|
| 2 | 0.8147 | 0.8213 | 2.78/4.32 | 2.83/4.10 | 80 | 15 |
| 5 | 0.7871 | 0.7893 | 2.32/1.99 | 2.31/1.89 | 80 | 8 |

输出为 `candidates/ep4148478b1-emb2-opt2.json`、`candidates/ep4148478b1-emb5-opt2.json`
以及 `optimization_conic_emb2.json`、`optimization_conic_emb5.json`。
第二轮改善有限（Emb2 0.8213、Emb5 0.7893），轴向上仍低于 0.83；Emb2 的 0.3 场 live RMS 还略有上升
（2.78→2.83 µm），0.5 场略好（4.32→4.10 µm）。这说明仅调后表面 A4/conic 不能把轴上 MTF 推到目标，
并且不解决 off-axis 可追迹性问题；不应把 opt2 当作达标设计。
对所有优化候选做了 schema/geometry/5-ring 复检（`optimized_check.json`）：geometry 均有效，
EFL/Fno/TTL 与各自 anchor 相同；但 0.5 场仍有 finite < 91，0.8 场仅 6–24/91 finite，
1.0 场全部 0 finite，与 anchor 相同，未解决可追迹性。

## 6. 导入记录

| 设计 | ID | tag | 说明 |
|---|---|---|---|
| EP4148478B1 Emb2 anchor | `b3b9335b73484137` | `search-ep-anchor-emb2` | validate/geometry 通过；source 已写明适配近似、未严格达标、仅种子候选 |
| EP4148478B1 Emb5 anchor | `e8761bc3121f4bef` | `search-ep-anchor-emb5` | 同上 |
| EP4148478B1 Emb5 live-MTF opt | `03974795be9a4935` | `search-ep-emb5-liveopt-v2` | validate/geometry 通过；550 nm live-pupil MTF 优化种子；0.3F 未达目标、0.588 轴上 trade-off、0.8F 未计分；source 已写限制。更早的 `d9b7db1f589d42f8` 是同一镜头但 description 波长单位笔误，已被本行取代 |

导入命令（可复现）：

```
C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe experiments\import_candidate.py ^
  experiments\ep-patent\candidates\ep4148478b1-emb2-anchor.json search-ep-anchor-emb2
C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe experiments\import_candidate.py ^
  experiments\ep-patent\candidates\ep4148478b1-emb5-anchor.json search-ep-anchor-emb5
```

导入后用共享服务的 `analyze(mode=first_order, wavelength=0.588)` 复测（未重启服务）：
- `b3b9335b73484137`：EFL 5.519713 mm，Fno 1.849904，TTL 6.528567 mm。
- `e8761bc3121f4bef`：EFL 5.514252 mm，Fno 1.848073，TTL 6.633815 mm。
（与离线 0.5876 µm 值的 1e-4 差异来自 Abbe 材料在 0.588 与 0.5876 的色散索引差。）
spot 在 Emb2/Emb5 上仍于 0.5 场报 non-finite（Emb4/8 更早在 0.3 场失败）。
导入的两份候选**不满足**全视场可追迹或 MTF 目标，只是比现有 `843bae...` 种子（末片半口径约 0.24 mm）
更合理的口径基准种子。

## 7. 剩余限制与建议

1. **引擎/分析方法限制**：需要 vignetting-aware 的 ray termination 与 masked-pupil OTF；
   当前 off-axis spot/MTF 不可信。建议把 `live-ray` / `strict no-NaN` 作为正式双指标之一，
   或在后端把 intensity=0 的光线剔除后再拟合 Zernike。
2. **口径数据不足**：专利只给 Y 比值与 Stop 有效半径，其他表面绝对 clear semi 是估计；
   本次用临界点反推 Y11/Y61/Y62/Y72 是目前可复现的最佳近似，但仍建议从专利附图/原始设计文件
   核对，尤其是 L5 后表面这类会导致 geometry guard 的薄空气隙。
3. **Stop 建模歧义**：前 Stop 的 0.586 mm 偏移在共享引擎 IR 中无法表达，导致轴上 MTF 约 0.03–0.04
   的差异；S2 的负厚度使 Stop 落在 L4 轴向区间内，需确认物理意图。建议在引擎 schema 中支持
   多光阑和带轴向偏移的 Stop，而不是用下一片透镜口径代替。
4. **F/# 兼容性**：Emb4/6/8 的 Y11 < 目标 EPD 半径，不能在不放宽前口径的情况下达到目标 F/1.85；
   Emb6 差值仅 0.007 mm，属边界。目标兼容性排序建议 Emb5（F/1.84，FOV 86.0°）≈ Emb2/Emb3
   （F/1.78/1.80，FOV 85.0/85.4°）优先；Emb7 虽轴上较好（0.8113）但 HFOV 40.5°、F/1.69，
   自然视场只有 81°，与目标 85° 不符。
5. **FOV/IH 目标本身有轻微不一致**：f=5.52、半视场 42.5° 时 paraxial image height ≈ f tan(42.5°)
   = 5.06 mm，而目标 IH=5.16 mm；本报告按目标定义用 85° 归一化视场评估，并把 IH 当作
   目标元数据。任何后续“严格通过”的判定应先明确这一 2% 差异如何处理。
6. **未做**：制造公差、三波长/多色权重 MTF、畸变/相对照度、杂散光、鬼像、温度等；本报告的
   “通过/不通过”仅针对上述单色轴上 MTF 与 live-ray spot，不是生产验收。

## 8. 复现脚本与文件

按顺序（在当前工作目录下）：

```
python experiments\ep-patent\build_data.py        # HTML -> patent_examples.json
python experiments\ep-patent\anchors.py           # 条件比值+临界点 -> anchors.json
python experiments\ep-patent\eval_exact.py        # 三光阑+锚点精确模型 -> exact_results.json
python experiments\ep-patent\make_candidates.py   # 8 份 IR 候选 + 校验 -> candidates/, candidate_engine_summary.json
python experiments\ep-patent\trace_matrix.py      # 5-ring 可追迹性 -> trace_matrix.json
python experiments\ep-patent\vignetting_evidence.py # engine-style vs live RMS -> vignetting_evidence.json
python experiments\ep-patent\onaxis_ir.py         # IR/精确轴上 MTF -> onaxis_ir.json
python experiments\ep-patent\optimize_round.py    # Emb2/Emb5（可选参数 2 3 5） -> optimization_*.json
python experiments\ep-patent\optimize_conic_round.py 2 5  # 第二轮 conic -> optimization_conic_*.json
python experiments\ep-patent\optimized_check.py   # 优化后复检 -> optimized_check.json
python experiments\ep-patent\report_tables.py     # 本文表格 -> tables.md
python experiments\ep-patent\wavelength_comparison.py  # 0.55/0.588 轴上 MTF/through-focus -> wavelength_comparison.json
python experiments\ep-patent\wavelength_opd.py         # 轴上 OPD RMS -> wavelength_opd.json
python experiments\ep-patent\report_wavelength_tables.py # -> wavelength_tables.md
python experiments\ep-patent\optimize_livemtf.py ep2_opt2 ep5_opt2  # -> optimization_livemtf_*.json
python experiments\ep-patent\livemtf_check.py          # 独立复检 -> livemtf_check.json
python experiments\ep-patent\report_livemtf_tables.py  # -> livemtf_tables.md
python experiments\ep-patent\annotate_liveopt.py       # 将最终复检写入候选 description
```

文件清单：

- 数据：`patent_examples.json`、`raw_tables.txt`、`anchors.json`
- 模型与结果：`lenslab.py`（精确多 Stop 实验代码）、`ir_lab.py`（引擎兼容 IR）、
  `eval_exact.py`、`trace_matrix.py`、`exact_results.json`、`trace_matrix.json`、
  `vignetting_evidence.py/.json`、`onaxis_ir.py/.json`、`optimized_check.py/.json`、`tables.md`
- 候选：`candidates/ep4148478b1-emb{1..8}-anchor.json`、
  `candidates/ep4148478b1-emb{2,5}-optimized.json`、`candidates/ep4148478b1-emb3-optimized.json`、
  `candidates/ep4148478b1-emb{2,5}-opt2.json`、
  `candidates/ep4148478b1-emb{2,5}-liveopt.json`、
  `candidates/ep4148478b1-emb5-liveopt-hf.json`
- 优化：`optimize_round.py`、`optimize_conic_round.py`、`optimization_emb2.json`、
  `optimization_emb5.json`、`optimization_emb3.json`、`optimization_conic_emb2.json`、
  `optimization_conic_emb5.json`、`optimization_results.json`、`optimization_conic_results.json`、
  `optimize_livemtf.py`、`optimization_livemtf*.json`
- 延伸数据：`wavelength_comparison.json`、`wavelength_opd.json`、`wavelength_tables.md`、
  `livemtf_check.json`、`livemtf_tables.md`、`report_wavelength_tables.py`、
  `report_livemtf_tables.py`、`livemtf_check.py`、`annotate_liveopt.py`
- 说明：本报告、`candidate_engine_summary.json`、`report_tables.py`

## 10. 延伸：550/588 nm 轴上 MTF、live-pupil MTF 与 EP5/EP2 优化

### 10.1 550 / 588 nm 轴上 MTF 的系统比较

| Candidate | MTF 0.55 (32) | MTF 0.5876 (32) | MTF 0.588 (32) | OPD RMS 0.55 (waves) | OPD RMS 0.588 (waves) | F2 0.55 (mm) | F2 0.588 (mm) |
|---|---|---|---|---|---|---|---|
| Emb2 anchor | 0.7146 | 0.7288 | 0.7293 | 0.1054 | 0.0796 | -0.02356 | -0.01869 |
| Emb2 opt2 | 0.8385 | 0.8165 | 0.8163 | 0.0161 | 0.0327 | -0.02356 | -0.01869 |
| Emb5 anchor | 0.6837 | 0.7081 | 0.7085 | 0.1191 | 0.0803 | -0.02487 | -0.01527 |
| Emb5 opt2 | 0.8207 | 0.7846 | 0.7841 | 0.0325 | 0.0542 | -0.02487 | -0.01527 |

说明：

- 目标文件列出的设计波长是 F/d/C = 0.486/0.588/0.656 µm，但**没有指定 MTF 的评估波长**；
  原始 demo 使用 550 nm。0.55 µm 不在上述设计波长集合内。上表中 0.55 与 0.588 的结果都给出，
  由评审/lead 决定采用哪一个；不能用 0.55 的结果宣称 d-line 通过。
- 差异来自 AbbeMaterial 色散导致的折射率变化和**球色差（spherochromatism）**，不是简单离焦。
  轴上波前 OPD RMS 与轴上 MTF 单调对应：
  - opt2 候选在 0.55 的 OPD RMS 更小（Emb2 0.0161 vs 0.0327 waves；Emb5 0.0325 vs 0.0542），
    所以 0.55 轴上 MTF 更高（Emb2 0.8385 vs 0.8163；Emb5 0.8207 vs 0.7841）。
  - anchor 候选相反：0.55 的 OPD RMS 更大（Emb2 0.1054 vs 0.0796；Emb5 0.1191 vs 0.0803），
    所以 0.55 轴上 MTF 更低（Emb2 0.7146 vs 0.7293；Emb5 0.6837 vs 0.7085）。
  这说明“550 nm 一定比 588 nm 高/低”并不成立；方向取决于具体设计的色差/球差平衡。
  前几轮 A4/conic 优化改变了球色差平衡，使 opt2 的 0.55 表现变好，但 0.588 轴上反而略差。
- 近轴 F2 在 0.55 与 0.588 之间移动约 4.9 µm（Emb2）和 9.6 µm（Emb5）。以 0.02 mm 步长做
  through-focus 扫描时，四个候选的最优 MTF 都在 image offset ≈ 0.0 处，说明当前像面已经接近
  最佳像面；0.55/0.588 的差别主要是色散改变像差平衡，而不是粗调焦差异。非常细的 µm 级
  best-focus 差异仍需更高网格/更细步长复核。
- 因此，**MTF 评估波长必须明确**。若采用 0.55，EP2 opt2 轴上 0.838 刚好过 0.83；若采用
  0.588，同一候选只有 0.816，不达标。这是本延伸最关键的指标口径问题。
- 详细数据：`wavelength_comparison.json`、`wavelength_opd.json`、`wavelength_tables.md`。

### 10.2 live-pupil MTF（modeling 团队模块，550/588 nm）

`experiments/modeling/live_mtf.py` 使用 32×32 uniform pupil、robust aiming、live mask
(image-plane intensity>0)、chief-ray/centroid 参考、intensity 加权的 Zernike 拟合和
live-pupil OTF。它是**effective-pupil MTF**，必须与 `pupil_fill`/`NA_eff` 一起读，不是
full-NA MTF。下表的 S/T 是 chief_ray 策略；fill 为 0.3F/0.5F 的 pupil fill（两侧均为
1.000 / 0.973）。

| Candidate | 550 axis | 550 0.3F S/T | 550 0.5F S/T | 588 axis | 588 0.3F S/T | 588 0.5F S/T |
|---|---|---|---|---|---|---|
| EP2 opt2 | 0.838 | 0.539/0.509 | 0.408/0.420 | 0.816 | 0.555/0.507 | 0.426/0.432 |
| EP5 opt2 | 0.821 | 0.718/0.619 | 0.654/0.727 | 0.784 | 0.724/0.622 | 0.660/0.710 |
| EP2 liveopt | 0.840 | 0.538/0.507 | 0.417/0.454 | 0.816 | 0.552/0.497 | 0.434/0.454 |
| EP5 liveopt | 0.835 | 0.735/0.658 | 0.688/0.740 | 0.774 | 0.747/0.661 | 0.721/0.722 |

- 与 lead 复算的值一致：550 nm EP2 opt2 = 0.838/0.539/0.408（0/0.3/0.5F S），
  EP5 opt2 = 0.821/0.718/0.654（S）。EP5 的 off-axis 明显优于 EP2，EP2 的轴上更好。
- **0.8F**：chief_ray 在这些 opt2/liveopt 上无有效样本（fill=0），未计分。centroid 策略
  给出 EP5 opt2 0.8F fill=0.262、EP5 liveopt fill=0.292（仅信息用途；掩模很窄、MTF 不可信）。
  0.8F 需要 stop/aperture 修复，由 stop-aperture agent 处理；本延伸不改口径/Stop。
- “588 nm 更低”只对轴上普遍成立；0.3/0.5 的 live-pupil MTF 在 588 nm 有时略高于 550 nm
  （例如 EP2 opt2 0.3F S 0.555 vs 0.539），不是所有场/所有分量都单调。
- 目标 min 0.83/0.79/0.72/0.66 在 0.3/0.5F 仍未满足；两个 opt2 都只是种子候选。
- 完整表：`livemtf_tables.md`；独立复检：`livemtf_check.json`。

### 10.3 以 550 nm live-pupil MTF 为目标的有界优化

方法：

- 起点：EP2 opt2、EP5 opt2（及一个 EP5 hard-588-floor 变体）。预算各 80 次候选评估。
- **固定 clear semi-diameters 和 EPD**（不改 Stop/口径）；只改面型参数：
  curvature S3/S7/S11/S13、thickness S4/S8/S12/S14、conic S2/S8/S12/S14、A6 S2/S12。
  曲率 ±20%、厚度 ±15%、conic ±15%、A6 ±50%（以起点为基准）；每次候选后把光学表面
  （曲率/厚度/非球面系数）整体缩放到 0.588 µm EFL=5.52 mm，semi/EPD 保持不变。
- merit：550 nm 的 live-pupil MTF 在 0/0.3/0.5F 的 S 和 T 分别对 0.83/0.79/0.72 的
  归一化平方 deficit；另加 588 nm 轴上软 floor、0.3/0.5F fill 不低于起点 0.01 的硬约束；
  0.8F 不计分（stop/aperture 修复未做）。robust aiming；geometry gap ≥0.02 mm、TTL≤7.0。
- 输出：`optimize_livemtf.py`、`optimization_livemtf_ep2_opt2.json`、
  `optimization_livemtf_ep5_opt2.json`、`optimization_livemtf_ep5_opt2-hf.json`。

| Candidate | 550 axis | 550 0.3F S/T | 550 0.5F S/T | 588 axis | 0.3/0.5F fill | 结论 |
|---|---|---|---|---|---|---|
| EP2 opt2 (start) | 0.838 | 0.539/0.509 | 0.408/0.420 | 0.816 | 1.000/0.973 | 参考 |
| EP2 liveopt | 0.840 | 0.538/0.507 | 0.417/0.454 | 0.816 | 1.000/0.973 | 0.3F 略退，0.5F 略进；不是明显更均衡，未导入 |
| EP5 opt2 (start) | 0.821 | 0.718/0.619 | 0.654/0.727 | 0.784 | 1.000/0.973 | 参考；off-axis 最好 |
| EP5 liveopt | 0.835 | 0.735/0.658 | 0.688/0.740 | 0.774 | 1.000/0.973 | 550 目标下明显改善；已导入 |
| EP5 liveopt hard-588-floor | 0.821 | 0.718/0.619 | 0.654/0.727 | 0.784 | 1.000/0.973 | 80 次评估 0 接受；就是归一化 EP5 opt2，未导入 |

- **EP5 liveopt** 是当前最佳 550 nm 候选：轴上 0.835 过 0.83；0.3F S/T 0.735/0.658
  （目标 0.79，仍差）；0.5F S/T 0.688/0.740（T 过 0.72，S 差 0.032）。0.588 nm 轴上
  0.774（比起点 0.784 低 0.010），0.3F S/T 0.747/0.661、0.5F S/T 0.721/0.722。
  0.8F chief_ray fill=0（centroid fill 0.292），未计分。
- EP2 liveopt 的轴上 0.55 提高到 0.840、0.5F 改善，但 0.3F 略退（0.539/0.509 →
  0.538/0.507），且同样远未达到 0.3/0.5F 目标，因此不是明显更均衡的候选，未导入。
- hard-588-floor 变体接受 0 个单变量移动，说明“维持 588 轴上不退化”与当前单变量搜索
  步长下的 550 改进有冲突；需要多变量/多波长联合优化才能更好兼顾。
- **导入**：EP5 liveopt 已用 `import_candidate.py` 导入，ID `03974795be9a4935`，
  tag `search-ep-emb5-liveopt-v2`；服务 first_order(0.588) 复测 EFL 5.520000 mm、
  Fno 1.850000、TTL 6.640730 mm。source.description 已写明：0.8F 未计分、0.3/0.5F
  目标未全达、588 轴上 trade-off、仅种子候选。EP2 liveopt 文件保留在
  `candidates/ep4148478b1-emb2-liveopt.json` 但未导入。
- 之前基于 live-ray RMS 的 round3 中间结果（`*-round3-*.json`）已被本节的 live-pupil MTF
  目标取代，不用于结论；它们仍留在目录中作为过程记录。

## 11. 最终判断（含 §10 延伸）

- **没有严格通过目标的设计**。0.8F 在当前 Stop/口径下 chief_ray fill=0，明确未计分；
  0.3/0.5F 的 live-pupil MTF 在 550 nm 也仍未全部达到 0.79/0.72。
- 当前最佳 550 nm 种子是 **EP5 liveopt**（ID `03974795be9a4935`，tag
  `search-ep-emb5-liveopt-v2`）：550 nm 轴上 0.835 达标，0.3F S/T 0.735/0.658，
  0.5F S/T 0.688/0.740；代价是 588 nm 轴上 0.774（起点 0.784）。它不是达标设计，
  只是目前最均衡的 550 nm 研究种子。
- EP2 家族中 EP2 opt2 的轴上最好（550 nm 0.838），但 0.3/0.5F live-pupil MTF 远低于
  EP5；EP2 liveopt 没有明显更均衡，未导入。之前导入的 Emb2/Emb5 anchor 仍保留。
- **MTF 波长口径仍需 lead 决策**：若目标实际使用原始 demo 的 550 nm，则 EP5 liveopt
  的轴上已过 0.83；若按 F/d/C 的 d-line 0.588，则 0.774 不达标。建议在目标文件中明确
  MTF 评估波长，或采用 F/d/C 加权指标，否则候选排序和“通过”结论不可复现。
- 0.8F 的修复应由 stop/aperture agent 完成；本延伸固定了 semi/EPD，只改面型，
  没有用“延长 asphere 定义域”来让 0.8F 跑完。若口径/Stop 修复后重新打开 0.8F，
  需要重跑 live-pupil MTF 并更新结论。
- live-pupil MTF 模块是当前 far-field 评价的首选方法；共享引擎在重 vignetting 场的
  SampledMTF/spot 仍不可信（见 §4）。所有带“达标”字样的结论都必须说明波长、fill、
  field 和是否使用 live-pupil 口径。
