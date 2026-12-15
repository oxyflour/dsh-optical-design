# 7P 专利种子建模与可追迹性核查报告

> **2026-12-15 更新（robust intersection，覆盖本报告中的 0.8F 旧结论）：**
> 本报告中关于“EP2/EP5 anchor 0.8F chief ray 被裁、live 面积 ~15%、MTF 不可评分/不可靠”的陈述基于标准 EvenAsphere base-conic Newton solver，现已被证明是强非球面高视场的数值假 NaN；**该 0.8F 结论已撤回**。使用 optimizer 的向量化 robust intersection + stop-surface aimer 后，EP2/EP5 anchor/opt2 的 0.8F trace-valid ≈0.82–0.95、live fill ≈0.29–0.30，chief_ray live MTF 可计算但仍远低于目标 0.66（EP2-opt2 0.355/0.321 @550 nm 为与 optimizer 报告一致的验证值）。完整更新见 `experiments/modeling/mtf_report.md` 第 4 节及 `live_mtf_robust_0p8.json`。候选不达标/未导入的总体结论不变。

范围：EP4148478B1 Embodiment 2、US11635587B2 Example 1、现有 seed IR，以及 EP agent 的 `ep4148478b1-emb2-anchor.json`。
约束：未修改 `engine/`、`examples/`、`ui/`、目标文件；未重启 optical service；所有实验代码在 `experiments/modeling/`。未导入任何新候选。

## 1. 结论摘要

1. **不是 asphere 公式/索引/缩放错误。** 我用独立 Optiland 模型按专利原始数据重建了 EP Emb2 和 US Ex1；`z = c r²/(1+sqrt(1-(1+k)c²r²)) + Σ A_{2n} r^{2n}`、conic 符号、A4–A30 索引和 `s^(1−n)` 缩放均与 seed 逐项吻合。Optiland `EvenAsphere` 的 coefficients 从 r² 开始，所以 engine 的 `[0.0] + asphere` 是正确的，**不要改**。
2. **NaN 的主因是被裁剪的 ray 仍继续传播，随后在强非球面处“无交点”。** Optiland `RadialAperture.clip()` 只把 intensity 置 0；`RayOperand.rms_spot_size` 不看 intensity；`nan_policy='raise'` 因此被“已经应该被孔径挡住”的死 ray 触发。原 EP seed 的离轴 clear semi-diameter 是 1.1×轴上边缘光线高度，在 0.3F 上已经 **0 条 live ray**，engine-style RMS 66.36 µm 完全由死 ray 产生。
3. **`nan_policy='omit'` 不是 vignetting-aware 指标。** 它只忽略 NaN 交点，仍包含 intensity=0 的被裁 ray。正确区分：
   - `strict`：所有发射 ray 都必须有有限交点且 image 处 intensity>0；
   - `valid_pupil`：只取 live ray（image 处 intensity>0），并报告 live 面积占比 / 有效 NA；
   - `tolerant / omit`：只有限交点，不滤 intensity，**只能做诊断，不能用于筛选**。
4. **现有 EP/US seed 在目标视场上不能作为 strict full-pupil 候选。** 只有轴上能严格通过（91/91 live）。EP seed 在 0.3F–0.8F 的 live ray 数为 0；US seed 也有同样的离轴.clear-aperture 问题。EP 的 0.8F 在 anchor 上也只剩 ~15% 有效 pupil 面积，0.8F MTF 无法计算。
5. **默认 paraxial aiming 不可靠。** 在 EP anchor 上，0.3F engine-style RMS 从 66.36 µm（paraxial）降到 3.71 µm（robust）；0.5F 从 142.10 降到 7.51；live 面积占比从 0.955→0.997（0.3F）、0.885→0.974（0.5F）、0.070→0.150（0.8F）。`iterative` aiming 在 0.5F/0.8F 直接报 `Initial ray aiming guess produced NaNs`，不能用。**real-ray spot/MTF 应默认 `robust` aiming。**
6. **EP anchor 仍然远离目标 MTF。** robust aiming 下 125 lp/mm：轴上 S/T=0.729（目标 0.83），0.3F=0.407/0.316（目标 0.79），0.5F=0.197/0.197（目标 0.72），0.7F=0.123/0.110，0.8F 因 chief ray wavefront 无有效样本而抛错（目标 0.66）。因此 anchor 是 search seed，不是达标候选；live-ray RMS 3.4 µm 不能替代 MTF 筛选。
7. **需要引擎侧修改（建议见第 8 节）：** 增加 `ray_aiming`（默认 robust）、`vignetting_policy`/`allow_vignetting`、live-ray spot + 有效 NA、MTF 的 pupil fill/qualified 标记与加权/有效 pupil 处理；IR 需要能表示前光阑偏移、多个 STOP 平面、滤光片和真实的离轴 clear apertures。

## 2. 交付物与复现

Python：`C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe`，Optiland 0.6.3。

| 文件 | 用途 |
|---|---|
| `experiments/modeling/report.md` | 本报告 |
| `experiments/modeling/ep_model.py` | 独立 EP Emb2 模型：ST、S1/S2、filter、负间距、可选 lens apertures |
| `experiments/modeling/us_model.py` | 独立 US Ex1 模型：ST、filter、可选 lens apertures |
| `experiments/modeling/robust_trace.py` | EvenAsphere first-root bracketing 交点 fallback（不修改 engine） |
| `experiments/modeling/meridional_trace.py` | 2D 子午 first-root Snell tracer，用于判断“真的无交点”还是 base-conic 求解失败 |
| `experiments/modeling/diag_seed.py` | 原 seed 每个 field/每面的 NaN 计数 |
| `experiments/modeling/diag_seed_tir.py` | L5 back 入射角/TIR 与近似 stop 通过率 |
| `experiments/modeling/diag_valid_pupil.py` | faithful EP 的 stop-pass/finite/live 统计 |
| `experiments/modeling/vignette_metrics.py` | engine-style RMS vs live RMS、aiming、有效 NA |
| `experiments/modeling/mtf_vignette.py` | SampledMTF 在 anchor 各 field 的数值与 pupil fill |
| `experiments/modeling/anchor_metrics.py` | 生成 `anchor_metrics.json`（paraxial/robust） |
| `experiments/modeling/anchor_metrics.json` | EP anchor 的 spot/live/面积/NA/MTF 数据 |
| `experiments/modeling/vignette_metrics_out.txt` | seed/faithful 对比的原始输出 |
| `experiments/modeling/verify_transcription.py`, `verify_us.py` | seed vs 专利逐项核对 |

主要复现命令（工作目录 = workspace）：

```powershell
$py = 'C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe'
& $py -W ignore experiments\modeling\diag_seed.py                 # seed NaN 定位
& $py -W ignore experiments\modeling\diag_seed_tir.py             # L5 back TIR / dead rays
& $py -W ignore experiments\modeling\verify_transcription.py      # EP 数据核对
& $py -W ignore experiments\modeling\verify_us.py                 # US 数据核对
& $py -W ignore experiments\modeling\vignette_metrics.py          # engine vs live RMS + aiming
& $py -W ignore experiments\modeling\mtf_vignette.py              # SampledMTF 探测
& $py -W ignore experiments\modeling\anchor_metrics.py            # 生成 anchor_metrics.json
```

## 3. 处方、公式与 seed 结构核对

### 3.1 Asphere 公式/索引/缩放

专利公式（EP 第 1 实施例定义，Emb2 沿用）：

```
z(r) = c r² / (1 + sqrt(1 - (1+k) c² r²)) + A4 r⁴ + A6 r⁶ + ... + A30 r³⁰,   c = 1/R
```

独立模型按专利表值重建，并与两个 seed 的 14 个透镜面逐项比较（`verify_transcription.py` / `verify_us.py`）：

- 曲率：`seed curvature = (1/R_patent) / s`，`s = 5.52/f_patent`；差异 ~1e−17。
- 厚度：`seed thickness = t_patent * s`（除被合并的 stop/filter 段）；差异 0。
- conic：不变；差异 0。
- asphere：`seed A_n = A_n_patent * s^(1−n)`。EP 除 `S11(L6 front) A18` 约为 2e−5 相对误差（6e−9 绝对值）外全部 ~1e−17；US 全部 ~1e−16（L6 front 的 A4 约 3e−10，可忽略）。该差异远小于模型误差，不是 NaN 原因。
- Optiland `EvenAsphere` 的 `coefficients[0]` 乘 r²，因此 IR 的 `asphere[0]=A4` 必须映射为 `coefficients=[0.0]+asphere`；engine 现实现正确。

**结论：asphere 数学不是问题。**

### 3.2 两个 seed 的 IR 结构偏差

EP Emb2 的完整光学顺序是：`ST → L1f/L1b → L2f/L2b → S1 → L3f/L3b → L4f/L4b → S2 → L5f/L5b → L6f/L6b → L7f/L7b → Filter(0.210/0.262) → Image`。现有 seed 只保留 L1…L7 的 14 个折射面。

| 项目 | 专利 | 现有 EP seed |
|---|---|---|
| ST 前光阑 | 在 L1 front 前 0.586 mm（负厚度 `t1=-0.586`；下一面 L1 front） | 固定为 `stop_surface=1`（L1 front 面），0.586 mm 偏移丢失 |
| 内部 stop S1 | patent surface 6，半径 1.290 mm；在 L2b 后 0.177 mm、L3f 前 0.104 mm | 被当作 L3 front 的 clear semi-diameter（seed S5=1.3018 mm），不是独立 stop 平面 |
| 内部 stop S2 | patent surface 11，半径 2.005 mm；在 L4b 前 0.118 mm（负间距），L5f 前 0.575 mm | 被当作 L5 front 的 clear semi-diameter（seed S9=2.0233 mm） |
| L4b→S2→L5f gap | `-0.118` 到 S2，再 `+0.575` 到 L5f；总计 0.457 | 直接合并为 L4b→L5f = 0.457（S2 平面丢失） |
| Filter | 0.210 mm nd=1.517/vd=64.2 + 0.262 mm air，image 在 L7b 后 0.872 mm | 省略 filter；L7b 后厚度为 air-equivalent `0.400+0.210/1.517+0.262=0.8004`（×s=0.8077） |
| EPD | 专利 Fno=1.78，f=5.47 → f/1.78=3.073；目标尺度 ×s → 3.101 | seed `epd_mm=2.98378 = 5.52/1.85`，即按目标 F/1.85 缩小 |
| 非 stop clear semi-diameter | 专利不公布，只给 stop 有效半径和 Y 比例 | 1.1×轴上边缘光线高度；后端面严重偏小（见 3.3） |
| 面 ID | patent surface 2..17 对应 L1..L7 | seed S1..S14 对应 patent 2..17；映射正确 |

US Ex1：`ST` 在 L1 前 0.746 mm，无内部 stop；专利 Fno=1.85、f=5.99、ih=5.60、TTL=6.64。seed 同样把 ST 放到 L1、省略 0.21 mm filter 并用 air-equivalent back focus，EPD 2.9838 恰好等于目标 F/1.85（US 与目标 Fno 一致，无缩小问题）。US seed 的 14 个透镜面与专利一致（`verify_us.py`）。

### 3.3 clear semi-diameter 的错误幅度

EP seed 的 S5/S9 确实是 stop 有效半径 1.290/2.005 mm（×s），但它们被放在 L3f/L5f 透镜面，而不是 stop 平面；其余面是 1.1×轴上边缘高度。EP anchor 用专利条件给出的 Y 锚点（Y11=1.543、Y61=2.828、Y62=3.174、Y72=4.074 mm）得到更合理的离轴 clear apertures。对比：

| 面（seed ID） | original seed semi | anchor semi | 说明 |
|---|---:|---:|---|
| S1 L1f | 1.641 | 1.543 | 前表面接近 |
| S5 L3f | 1.302 | 1.302 | stop S1 半径被放在 L3f |
| S9 L5f | 2.023 | 2.023 | stop S2 半径被放在 L5f |
| S10 L5b | 0.973 | 2.702 | 轴上估计严重偏小 |
| S11 L6f | 0.859 | 2.828 | 离轴光束足迹大 |
| S12 L6b | 0.718 | 3.174 | 同上 |
| S13 L7f | 0.358 | 2.245 | 同上 |
| S14 L7b | 0.244 | 4.074 | 离轴像高约 5 mm，0.244 必然把全部离轴 ray 裁掉 |

**这正是原 seed 离轴 live=0、而 anchor live>0 的原因。** 原 seed 的 clear apertures 不是“孔径太小一点点”，而是后端面小了一个数量级。EP/Y 锚点本身也表明边缘视场存在大量 vignetting（见第 6 节）。

## 4. NaN 根因（证据）

### 4.1 死 ray 继续传播 + RMS 不看 intensity

`RadialAperture.clip()` 的实现（Optiland 0.6.3）：`rays.i = where(~inside, 0, rays.i)`，**不清除 ray 的 x/y/L/M/N**；后续 surface 继续追。`RayOperand.rms_spot_size` 只读 `surfaces.x/y`，不乘 intensity，且 `nan_policy='raise'` 遇到任一 NaN 即抛错。

EP seed 在 `num_rays=5` hexapolar、d-line、目标 EPD 下：

| field | finite image rays | image intensity>0 (live) | engine-style RMS (µm) | 说明 |
|---|---:|---:|---:|---|
| 0.0 | 91/91 | 91 | 0.956 | 轴上正常 |
| 0.3 | 91/91 | **0** | 66.363 | 全部被小 clear aperture 裁掉，但 RMS 仍算它们 |
| 0.5 | 83/91 | **0** | 142.099 | 8 条已 NaN（前面死 ray 引发），RMS 只省略 NaN、仍算 intensity=0 |
| 0.8 | 13/91 | **0** | 329.607 | 同上 |
| 1.0 | 0/91 | 0 | — | 全部 NaN |

`diag_seed.py` 显示原 EP seed 的 NaN 是逐步扩散的：0.5F/0.7F 最早在 L1 front（seed surface 1）先出现部分 NaN；1.0F 时最早仍在 L1 front 出现 21/91 条 NaN，到 L6 front（seed surface 11）时 91/91 已全部 NaN（0.3F 在 5/16 环采样下 all-finite，但仍全部被 clear aperture 裁掉、live=0）。`diag_seed_tir.py` 进一步显示：

- 0.3F–0.7F：L5 back 无 TIR（sin(i) max 0.40 < sin(crit)=1/1.544=0.648）；
- 1.0F：L5 back 有 7/91 条 TIR，且这 7 条全部属于已经被近似 stop 裁掉的组（r@S5/S9 超限）；通过近似 stop 的 55 条在 L5 back 没有 TIR。
- 因此 TIR 只是死 ray 的一个次生现象，不是所有 NaN 的根因。主因是死 ray 继续走到强非球面/域外，随后 `nan_policy='raise'`。

**纠正一个容易混淆的点：** EP agent 的 `live_rms_um = 3.896/7.495/3.832`（0.3/0.5/0.8F）对应的是 **EP anchor**（Y 锚点 clear apertures），不是原 seed。原 seed 在这些 field 的 live 数都是 0，live RMS 未定义。anchor 与 seed 的 all-finite RMS 完全相同（66.363/142.099/329.607），因为 clear apertures 只影响 intensity，不影响被继续传播的几何轨迹。这一对应关系我用 `anchor_metrics.py` 逐项复现，精确到 1e−12 级别。

### 4.2 EvenAsphere 交点：base-conic 初值失败与分支选择

Optiland 的 `NewtonRaphsonGeometry` 用 base conic 交点作为 Newton 初值。对强非球面（尤其 EP L1 front、US L1 back/L2 front），base conic 可能**没有实交点**，即使真实 even-asphere 有交点。例：

- EP Emb2，目标尺度，F/1.78 全 stop，field=1.0，pupil Py=0.3（y_stop=0.465 mm）：真实 L1 front 交点 `y=1.658 mm, z=1.302 mm`；base conic 与该 ray 没有实交点（或初值落在错误 branch），Optiland 返回 NaN。`diag_l1_roots.py`/`diag_l1_slope.py` 给出了这个根和残差证据。
- `robust_trace.py` 的 first-root bracketing fallback 能修复 EP L1 front 的这类 NaN，消除“有根但 base-conic 求解失败”。
- 但修复后 EP 在 0.3F+ 首先仍在 L2 front（patent surface 4）出现 8–53/91 NaN；US 在 L1 back（surface 3）出现 14–78/91 NaN。`meridional_trace.py` 的 2D first-root tracer 验证：US L1 back 对 full-field 上边缘 pupil ray 确实**无第一个正根**（“no first root at surface 3”），并非单纯初值问题。这些 ray 的 L1/L2 高度已超过对应非球面有效域/透镜 clear aperture，物理上应被 lens clear aperture 裁掉。
- 把 full stop 从 F/1.85 缩小到 F/4.0，1.0F 仍有 70–89/91 NaN（`scan_fno.py`）；说明 **full-field 失败是 field-dependent 的 clear-aperture/有效域问题，不是 F/# 问题**；不要再靠缩 stop 求 strict no-NaN。
- EP L2 front 的 base conic `k=94.7611`，域半径 `R/sqrt(1+k) ≈ 1.80 mm`；full-field 上边缘 ray 超过该域后 even-asphere sag 为复数/无定义。这也说明“不拦截时为何失败”。

### 4.3 真实 vignetting

专利没有公布除 S1/S2 以外的 clear semi-diameter；但它给了 (`Y72/Y11`, `Yc61/Y61`, `Yc62/Y62`, `Yc72/Y72`)。EP Emb2 的 `Y11≈1.543 mm`、`Y61≈2.828`、`Y62≈3.174`、`Y72≈4.074`（目标尺度）由 anchor 采用。即便用这些 Y-based clear apertures，0.8F 的 live 面积占比也只有 **15%**（robust aiming；paraxial 只有 7%），0.8F 的 chief-ray wavefront 无有效样本、MTF 抛错。因此 0.8F 的 target MTF 0.66 在该 anchor 模型下**不可评分**。

结论：**vignetting 真实存在**，主要来自前 stop 偏移 + 透镜 clear apertures（尤其后端面），内部 stop S1/S2 进一步裁剪；不是只有 NaN 假象。原 seed 把 clear apertures 设成轴上边际高度，在离轴时是“过度裁剪”，其 NaN 是死 ray 的次生结果；修正 clear apertures 后仍存在 0.8F 的显著 vignetting，但至少 live-ray 指标可以定义。

## 5. Aiming 对比：paraxial vs robust/iterative

EP anchor（engine IR 形态：stop@L1，Y-based clear apertures），125 lp/mm MTF、目标 EPD、d-line、`num_rays=5` hexapolar；uniform 21×21 用于面积占比：

| field | aimer | live/launched | area fraction | NA_eff | live RMS (µm) | all-finite RMS (µm) | MTF S/T | MTF fill |
|---|---|---:|---:|---:|---:|---:|---|---:|
| 0.0 | paraxial | 91/91 | 1.000 | 0.2703 | 0.956 | 0.956 | 0.729/0.729 | 1.000 |
| 0.0 | robust | 91/91 | 1.000 | 0.2703 | 0.956 | 0.956 | 0.729/0.729 | 1.000 |
| 0.3 | paraxial | 79/91 | 0.955 | 0.2642 | 3.896 | 66.363 | 0.450/0.290 | 0.957 |
| 0.3 | robust | 85/91 | 0.997 | 0.2699 | 3.390 | 3.714 | 0.407/0.316 | 0.997 |
| 0.5 | paraxial | 76/91 | 0.885 | 0.2543 | 7.495 | 142.099 | 0.0285/0.0201 | 0.892 |
| 0.5 | robust | 81/91 | 0.974 | 0.2668 | 7.162 | 7.507 | 0.197/0.197 | 0.973 |
| 0.7 | paraxial | 68/91 | 0.818 | 0.2444 | 7.079 | 20.917 | 0.162/0.0206 | 0.827 |
| 0.7 | robust | 79/91 | 0.933 | 0.2611 | 8.865 | 9.072 | 0.123/0.110 | 0.930 |
| 0.8 | paraxial | 11/91 | 0.070 | 0.0717 | 3.832 | 329.607 | ERROR | — |
| 0.8 | robust | 15/91 | 0.150 | 0.1047 | 9.138 | 9.138 | ERROR | — |
| 1.0 | paraxial/robust | 0/91 | 0.000 | 0 | — | — | — | — |

- **paraxial aiming 的典型症状**：ray 按旁轴入瞳投射，但在强非球面/曲率 stop 下没有真正打到物理 stop 的同一 pupil 坐标，导致大量 ray 被裁；engine-style RMS 被这些死 ray 放大（0.3F 66.36、0.5F 142.10）。robust aiming 把它们正确瞄准，engine-style RMS 降到 3.71/7.51，live 面积也提高。
- **live RMS 不是 aimer 的单调判据**：0.7F/0.8F 的 live RMS 在 robust 下反而变差（7.08→8.87、3.83→9.14），因为 robust 让更多外圈 pupil 通过，带入了更大的离轴像差；有效 pupil 面积也不同（0.818→0.933、0.070→0.150）。这正说明必须同时报告 area/NA。
- **iterative aiming**：0.3F 与 robust 结果相同，但 0.5F/0.8F 直接 `ValueError: Initial ray aiming guess produced NaNs. Consider using the 'robust' method instead.` 因此不能作为默认。
- **结论：spot/MTF 默认用 `robust`。** paraxial 只适合 first-order，或在显式 `ray_aiming='paraxial'` 的快速预览使用，并标明结果不可与 robust 混用。

## 6. 三种指标口径与 EP anchor 的数值

定义（建议在引擎结果中显式返回）：

- **strict**：所有发射 ray 在 image 面坐标有限且 intensity>0；任何 NaN 或 intensity=0 都视为失败/抛错。适用于 certification / “该场是否完整可追迹”。
- **valid_pupil**：只用 image 面 intensity>0 的 live ray 计算 spot/MTF；同时返回 live ray 数、uniform-pupil 面积占比、`NA_eff = NA_nominal * sqrt(live_area_fraction)`；这是 seed search 最诚实的口径。
- **tolerant / omit**：只用有限交点、包含 intensity=0 的 ray；等价于当前 engine-style RMS / `nan_policy='omit'`。**不能当物理 spot**，会严重高估像差（EP anchor 0.3F 66.36 vs live 3.39 µm）。

EP anchor 的 strict 结果：轴上 91/91 live、可严格追迹；0.3F 85/91、0.5F 81/91、0.7F 79/91、0.8F 15/91、1.0F 0/91（robust aiming）。**所有离轴目标场的 strict full-stop 都不通过。**

EP anchor 的 valid-pupil 结果（robust aiming，125 lp/mm）见第 5 节表。对目标 MTF [0.83, 0.79, 0.72, 0.66]：

- 轴上 0.729 < 0.83；
- 0.3F 0.407/0.316 < 0.79；
- 0.5F 0.197/0.197 < 0.72；
- 0.7F 0.123/0.110（低于相邻目标）；
- 0.8F 峰/相切 MTF **不可计算**：`SampledMTF` 的 chief ray wavefront 无有效样本（`ValueError: No valid ray samples found for chief-ray wavefront`）；此时 area fraction 仅 0.070（paraxial）/0.150（robust），NA_eff 0.072/0.105。
- 因此 0.8F 的“live RMS 3.83 µm”是在 ~7% 面积上算出来的，不能作为达到 0.66 MTF 目标的证据；anchor 当前远未达标。

### 6.1 为什么 live RMS 很小但 MTF 很低

0.3F live RMS 3.39 µm 看起来“很好”，但 125 lp/mm 的 MTF 只有 0.407/0.316；live RMS 是像面几何扩散的 RMS，MTF 对全 pupil 的 OPD/波像差和有效 NA 更敏感；且有效 pupil 已从 1.0 降到 0.997（robust）或 0.955（paraxial），外圈/离轴像差对高频 OPD 权重很大。**spot RMS 只能用作快速预筛，不能替代 target-frequency MTF。**

### 6.2 SampledMTF 在 vignetting 下的可靠性

- `SampledMTF` 用 uniform pupil 网格构造 `Wavefront`；wavefront 策略把非有限样本 mask 掉（OPD 置 0、intensity 置 0），但 Zernike fit 是在这些归一化 pupil 坐标上做的；pupil 被裁成不规则形状时，fit 和 OTF 采样的权重/覆盖并不等价于真实有效 pupil。
- 观测到的敏感性：anchor 0.5F，paraxial vs robust，MTF 从 0.0285/0.0201 变成 0.197/0.197（约 7×），而 live 面积占比从 0.885 到 0.974；0.8F 直接抛错。说明 **重 vignetting / 低 fill 时 MTF 数值不能直接当可信值**。
- 另外，`SampledMTF` 的 32×32 uniform 网格实际样本为 740（不是 1024），pupil fill 与前述 uniform 面积占比略不同（0.3F robust 0.997、0.5F 0.973、0.7F 0.930；0.8F 无有效 chief-ray wavefront 样本），但趋势一致。
- 建议：MTF 结果必须附带 `pupil_fill`、`effective_na`、`qualified`（chief ray wavefront valid 且 fill≥阈值，例如 0.9）；fill 低于阈值时标记 `not_scored`，不要输出可被误读的 MTF 数值。若需要 vignetted-pupil MTF，应实现加权 Zernike fit + live-pupil mask 的独立有效 pupil MTF，并明确它不是 full-NA target MTF。

## 7. 给 seed search 的可执行建模规则

1. **stop 必须建在正确位置。** EP：ST 在 L1 front 前 0.586 mm（负厚度约定），S1 是 L2b 后 0.104 mm 的独立平面（r=1.290），S2 是 L4b 前 0.118 mm 的独立平面（r=2.005；负间距合法，因为 S2 半径 2.005 大于 L4 有效口径，stop 环在透镜口径外）。不能把 stop 半径直接当 L3f/L5f 的 clear semi-diameter。US：ST 在 L1 前 0.746 mm，无内部 stop。
2. **EPD 区分专利和目标。** 专利 EP F/1.85 与 F/1.78 的 EPD 不同（目标尺度下 2.984 vs 3.101 mm）。若 seed 要与目标 F/1.85 一致，必须显式说明是按目标 stop down；若做 patent validation，用专利 EPD 并单独报告。US 两者一致（F/1.85）。
3. **滤光片和 back focus 的约定要明确。** EP 专利 TL=6.541 mm 含 0.21 mm 玻璃 filter（物理）；seed 省略 filter 并用 air-equivalent back focus（`0.400+0.210/1.517+0.262`），TTL≈6.53 mm（scaled），与物理 TL 差约 0.07 mm（scaled）。US 专利的 TTL=6.64 mm 本身定义为 air-converted（专利第 747 行明确说 TTL/back focus 把 IR filter 厚度换算为空气距离），seed 的 air-equivalent back focus 与之一致，但仍缺少 filter 的实际玻璃色散/像差。两者都会影响高次像差/MTF，但不改变 NaN 的主因。
4. **clear apertures 用离轴足迹或 Y 锚点，不用轴上边缘高度。** 后端面必须能容纳像高附近的离轴光束（EP L7b Y72≈4.074 mm；US L7b 至少 ~5 mm 量级），否则全部离轴 ray 会被 intensity=0 裁掉，engine-style RMS 成为死 ray 垃圾。若坚持“全 clear aperture 未知”，至少显式扫描/报告 clear aperture 假设对 0.8F 的影响。
5. **用 first-root / 稳健 asphere 交点，并显式处理分支。** 对强折叠 asphere，base-conic seed 可能无根或选错 branch；需要 bracketing first-root（最小正 t）或按 field 连续跟踪 branch。我们的 `robust_trace.py` 只是 fallback，能够修复“有根但 base-conic 失败”，但不能修复真实无根（那些 ray 应由 clear aperture 裁掉）。
6. **用停止传播的 aperture clipping，而不是 clip 后继续追。** Optiland 的 `RadialAperture.clip` 只清 intensity；需要自定义 tracer 在裁掉 ray 后停止其传播，或在发射阶段只生成能通过所有 stop/clear aperture 的 ray。否则 NaN 会持续污染结果。
7. **aiming：spot/MTF 用 robust，不用默认 paraxial；iterative 不作默认。** 必要时用 `retain_launch`/`trace_generic` 检查实际 pupil 映射。
8. **metric policy：** 默认 `strict` 用于目标资格判断；seed 搜索用 `valid_pupil`，必须同时报 live 数/area/NA_eff，并对 fill 低或 chief ray 无效的 field 标记 `not_scored`；`tolerant/omit` 仅诊断。
9. **不要用 0.8F 的 live RMS 单独宣称边缘达标。** 在 anchor 的 0.8F 上 live 面积仅 15%，MTF 不可算；应作为“模型/候选在 edge field 不可评分”处理，而不是通过。

## 8. 可落地到 `engine/backends.py` 的修改建议

> 以下为建议（未修改 engine，按任务约束）；改动都应保持 `first_order`/paraxial 行为不变。

### 8.1 settings

在 `settings_normalize` / `analyze` 中增加：

```python
'ray_aiming': s.get('ray_aiming', 'robust'),        # 'paraxial' | 'iterative' | 'robust'
'vignetting_policy': s.get('vignetting_policy', 'strict'),  # 'strict' | 'valid_pupil' | 'tolerant'
'pupil_fill_min': number(s.get('pupil_fill_min', 0.9), 0, 1, 'pupil_fill_min')
```

建议默认：`ray_aiming='robust'`；`vignetting_policy='strict'` 用于认证/目标资格；`seed search` 显式传 `vignetting_policy='valid_pupil'`。不要让 `tolerant` 成为默认。

### 8.2 build / aiming

在 `OptilandBackend.build` 返回前（或 `analyze` 内 `o=self.build(...)` 之后）：

```python
o.ray_tracer.set_aiming(settings['ray_aiming'])
```

- 捕获 `robust` aiming 的阶段错误，按 field 报告（例如 iterative 的 `Initial ray aiming guess produced NaNs`）。
- 不要对 `mode in ('spot','mtf')` 使用默认 paraxial；若用户显式 `ray_aiming='paraxial'`，在结果里加 `aiming='paraxial'` 并标注 `metrics_comparable=False`。

### 8.3 spot：替换/补充 `RayOperand.rms_spot_size`

当前 `RayOperand.rms_spot_size(num_rays=5, nan_policy='raise')` 不看 intensity，因此在 vignetting 下既会因死 ray 抛错，也会把死 ray 算进 RMS。建议：

1. 自己 trace 一次，取 image 面 x/y、intensity；对每 field 返回：
   - `rms_live_um`：仅 `finite(x,y) & intensity>0`，相对 live centroid；
   - `rms_all_finite_um`：仅 finite，保留给诊断（这就是当前 engine-style / omit 口径）；
   - `n_launched`, `n_finite`, `n_live`, `live_fraction_hex`；
   - 用 uniform pupil 网格（如 21×21 或 32×32，内接圆）再 trace 一次得到 `pupil_area_fraction`；`na_nominal = 1/(2*FNO)`（或使用 paraxial image-space NA），`na_effective = na_nominal * sqrt(pupil_area_fraction)`；
   - `strict_ok = (n_live == n_launched)`（同时无 NaN）。
2. 按 `vignetting_policy`：
   - `strict`：`strict_ok` 为假则 raise / 标记该 field 不合格；
   - `valid_pupil`：计算 `rms_live_um`，若 `pupil_area_fraction < pupil_fill_min` 或 `n_live==0` 则 `status='not_scored'`（返回数字但带 `qualified=False` 或直接 null，避免误用）；
   - `tolerant`：返回 `rms_all_finite_um`，附 `unphysical=True` / `note`。
3. 不要修改 `RadialAperture` 类本身（在当前引擎外不可控）；用后处理 intensity 实现；若以后允许改 Optiland adapter，最好在每条 ray 被裁后直接停止该 ray 的后续求交，从根本上避免死 ray NaN。

**候选实现示意（伪代码）：**

```python
ray = o.trace(0, field, wl, num_rays=5)  # or trace_generic for explicit grid
x = o.surfaces.x[image].ravel(); y = o.surfaces.y[image].ravel()
i = o.surfaces.intensity[image].ravel()
finite = np.isfinite(x) & np.isfinite(y)
live = finite & (i > 0)
if policy == 'strict' and not np.all(live & finite):
    raise ValueError(f'vignetted ray at field {field}: live {live.sum()}/{len(i)}')
rms = sqrt(mean((x[live]-mean(x[live]))**2 + (y[live]-mean(y[live]))**2)) * 1000
```

### 8.4 MTF：pupil fill + qualified + 加权/有效 pupil

`SampledMTF` 当前只返回 MTF 数值；引擎在 `mtf` 路径里没有 fill/qualified 信息，且遇到被裁/NaN sample 时可能给出不可比的结果或直接抛错。建议：

1. 计算 `pupil_fill = mean(intensity > 0)`（`SampledMTF.intensity` 可直接取）；同时检查 chief-ray wavefront 是否有效。将每 field 的 `pupil_fill`, `effective_na`, `qualified` 写入输出。
2. 若 `pupil_fill < pupil_fill_min` 或 chief-ray wavefront 抛错：不要直接把该 field 的 MTF 当数；返回 `qualified=False, reason='vignetted/chief-ray invalid'`，或将该 field 从 target MTF 比较中排除并注明。
3. 在 `valid_pupil` 模式下，如需计算 vignetted-pupil MTF：用只包含 live 样本的自定义 `BaseDistribution` 传给 `SampledMTF`（`Wavefront` 支持 distribution 对象），并用 intensity 加权 Zernike fit；结果必须标注 `effective_pupil_mtf=True`、`effective_na`，且**不能**与 full-NA target MTF 直接比较（除非同时按 NA 缩放频率）。
4. 理想实现：修改/复制 `SampledMTF` 路径，使用 intensity 权重做 Zernike fit（`Wavefront.fit_and_remove_tilt` 已展示 weights 用法），并在 OTF 采样中只用 live pupil；当前 0.5F paraxial vs robust 的 0.0285 vs 0.197 差异说明不这样做 MTF 不可比。
5. 目标判断：`mtf` 的 target 比较只能在 `qualified=True` 且 `vignetting_policy != 'tolerant'` 时进行；当前 anchor 轴上 0.729<0.83、0.3F/0.5F 远低于目标，0.8F not_scored。

### 8.5 IR / model 扩展（如需完整 fidelity）

当前 `model.validate` 强制 `stop_surface==1`、surfaces 成对且 material 交替。建议的 IR 扩展（按优先级）：

- `surfaces` 增加 `kind: 'refract' | 'stop' | 'filter'`（或 `is_stop`/`semi_diameter_mm` 独立于折射面）；允许 `thickness` 为负（如 S2 的 -0.118 到 stop 平面；以及 ST 的 -0.586 约定），或显式 `stop_z_offset_mm`。
- 支持多个 stop 平面（ST/S1/S2）和各自的 `clear_semi_diameter_mm`；lens 面增加独立 `clear_semi_diameter_mm`（与几何半口径/机械半口径分开）。
- 增加 `filter` 面/玻璃材料与厚度，或 `filter_thickness_mm`/`filter_nd`/`filter_vd`；保留 `air_equivalent_back_focus` 选项但显式记录。
- `validate` 的材料/奇偶检查应允许 dummy stop/filter 平面；`geometry` 的 gap 检查应忽略 stop 平面或按真实物理顺序处理 S2 负间距。
- 支持 per-field vignetting factor / effective pupil mask；这样 strict/valid_pupil 指标可以在引擎里自洽计算。
- 读取 `ray_aiming`/`vignetting_policy` 设置。

若短期内不能改 IR：至少把 EP seed/anchor 的 clear apertures 换成 Y-based 值（anchor 已有），并让引擎使用 robust aiming + live-ray/area/NA 报告；同时明确这种 engine IR 只能近似“三 stop + filter”系统，0.8F 的结果不可靠。

## 9. 候选结论

- **现有 EP/US seed**：数据/公式正确，但 stop/filter/clear-aperture 结构错误；在目标场上不能做 strict full-pupil 分析，engine-style spot 是死 ray 垃圾，live ray 在离轴场上为 0。**不可作为已达标候选，也不建议作为 strict 验证基准。**
- **EP Emb2 anchor（EP agent 提供）**：clear apertures 用 Y 锚点，结构仍为单 stop/无 filter 的 engine IR 近似；它是我复现 EP agent vignetting 数字的模型。robust aiming 下 live 面积 0.997/0.974/0.933/0.150/0.0（0.3/0.5/0.7/0.8/1.0），有效 NA 0.270/0.267/0.261/0.105/0；MTF 0.407/0.316（0.3F）、0.197/0.197（0.5F）、0.123/0.110（0.7F）、0.8F 无有效 chief-ray wavefront；轴上 0.729。**是 search seed，不是 target-passing candidate；0.8F 目前不可评分。**
- **独立 faithful 模型**（ST plane + S1/S2 + filter，无 clear apertures，robust 交点）：用于诊断；EP 的 live 面积 robust 下约 0.907/0.780/0.562/0.0，随后端面之外的失败仍受缺失 clear apertures 与交点 branch 影响。其绝对 MTF 数值对 clear aperture/分支选择敏感，不能作为专利性能结论；**不要用它替代 anchor 的 engine 结果做工艺判断**。它证明了前 stop 偏移、内部 stop 和 filter 会显著改变 pupil/vignetting 和像差平衡，是后续 IR 扩展的依据。
- **导入状态**：本次未通过 `experiments/import_candidate.py` 导入任何新候选；没有可严格验证且值得导入的 new IR。当前库里已有的 EP/US seed 只应视为 search/诊断种子，不应参与 strict target qualification。

## 10. 限制与未决

- 专利未公布 ST 半径（只给 Fno）和除 S1/S2 外的 lens clear semi-diameter；Y 比例只能给出 L1f/L6f/L6b/L7b 等锚点，其他面仍需假设。不同 clear-aperture 约定会改变 0.8F 的有效 pupil/MTF。
- 独立 faithful 模型中，强折叠 asphere 的 first-root 选择仍可能受数值分支影响；`meridional_trace.py` 用于判断无根，但 3D 全 pupil 的连续 branch 跟踪与 clear-aperture ray killing 需要更完整的自定义 tracer。
- 我们未做优化；本报告的 MTF 数值是当前 anchor/模型状态的测量，不是目标可实现性的结论。
- 目标文件规定 0.8F MTF；当前 anchor 在 0.8F 的 chief-ray wavefront 不可用、live 面积仅 ~15%，因此无法判断该字段是否达标；这是需要在模型/IR 层解决的问题，不应通过忽略 vignetting 或使用 omit 数值来掩盖。

### 附：关键数字摘要（EP anchor，robust aiming）

```
field   live/launched  area_frac  NA_eff  live_RMS_um  all_finite_RMS_um  MTF_S/T(125lp/mm)  fill
0.0     91/91          1.000      0.2703  0.956        0.956             0.729/0.729        1.000
0.3     85/91          0.997      0.2699  3.390        3.714             0.407/0.316        0.997
0.5     81/91          0.974      0.2668  7.162        7.507             0.197/0.197        0.973
0.7     79/91          0.933      0.2611  8.865        9.072             0.123/0.110        0.930
0.8     15/91          0.150      0.1047  9.138        9.138             ERROR (no valid chief-ray wavefront)
1.0     0/91           0.000      0      -            -                 -
```

目标 MTF：0F 0.83、0.3F 0.79、0.5F 0.72、0.8F 0.66（125 lp/mm，Ny/4）。
