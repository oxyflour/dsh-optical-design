# 7P 种子搜索：独立评估器、有界优化与候选阶段报告

更新：2026-12-15（Asia/Shanghai）  
工作目录：`C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design`  
范围：只写 `experiments/optimizer/`；未修改 `engine/`、`ui/`、`examples/7p-target.json`、任何 seed 文件，未重启服务。  
Python：`C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe`

本报告区分三套口径，不混用：

- **strict / no-NaN**：只看光线是否有限（NaN/Inf 即失败），可以包含已经被 aperture 裁掉但仍在传播的光线。
- **live**：`trace_valid` 且穿过所有 clear semi-diameter 且最终 `intensity > 0`；只有当所有样本都 live 时才称为 strict-live。
- **有效光瞳 MTF**：`experiments/modeling/live_mtf.py` 的口径（live mask、强度加权 Zernike 拟合、effective pupil/NA），不是 full-NA MTF；报告必须同时给出 `pupil_fill`。

---

## 0. 摘要

### 0.1 团队当前最佳种子（stop-aperture beamap，已导入）

| 项 | 值 |
|---|---|
| Library ID | `421c95467ae64df1`（stop-aperture 导入） |
| Tag | `search-stop-ep5-liveopt-beamap` |
| 文件 | `experiments/stop-aperture/candidates/ep4148478b1-emb5-liveopt-beamap.json` |
| 来源 | EP4148478B1 Emb5 liveopt 面型 + beam-sized clear semi-diameters（按 live 0/0.3/0.5/0.8F 光线包络）；EPD/stop/面型保持；geometry min gap 0.0200 mm |
| 550 nm live-pupil MTF（centroid，engine robust aimer + robust solver，grid 32） | 0F 0.835；0.3F 0.729/0.662（fill 0.986）；0.5F 0.754/0.705（fill 0.873）；0.8F 0.484/0.479（fill 0.808） |
| 588 nm 参考（centroid） | 0F 0.774；0.3F 0.742/0.659；0.5F 0.763/0.684；0.8F 0.548/0.485 |
| 一阶/几何（550 / 588） | EFL 5.5018/5.5200 mm；F# 1.8439/1.8500；TTL 6.6407 mm；min gap 0.0200 mm；paraxial focus offset −0.0249/−0.0153 mm；real IH 5.1887/5.1888 mm（目标 5.16，+0.029 mm） |

本 agent 已用 `eval_live_mtf.py`（engine robust aimer + robust solver，grid 32）复算该文件，centroid 结果与 lead/stop-aperture 报告一致（0.3F 0.729/0.662、0.5F 0.754/0.705、0.8F 0.484/0.479，fill 0.986/0.873/0.808）。**0.8F 的数值强烈依赖 reference strategy**：同一文件用 chief_ray 复算为 0.262/0.130（fill 0.808），用 centroid 为 0.484/0.479；两者都远低于 0.66，但说明 0.8F 报告必须写明 centroid/chief_ray 和 fill。按 lead 当前口径，421c 采用 centroid 计分，0.8F 已达 fill 0.808、可计分，但 MTF 仍未达 0.66。

前一版团队最佳 liveopt（ID `03974795be9a4935`，`experiments/ep-patent/candidates/ep4148478b1-emb5-liveopt.json`，clear apertures 未放大、0.8F not scored）作为形状起点保留。用相同 robust 口径（chief_ray，grid 32）复算 liveopt：550 nm 0F 0.835，0.3F 0.726/0.662（fill 0.986），0.5F 0.753/0.712（fill 0.846），0.8F 0.505/0.216（fill 0.227）；588 nm 0F 0.774，0.3F 0.744/0.661，0.5F 0.765/0.700，0.8F 0.529/0.210。标准-solver 口径（lead/EP agent 报告）下 liveopt 为 0.3F 0.735/0.658、0.5F 0.688/0.740、fill 1.000/0.973。两种 solver/strategy 的差异（尤其 0.5F、0.8F）必须分别报告，不能混用；421c 是当前 best，liveopt 是它的面型来源。

### 0.2 本 agent 导入的候选（EP2-opt2 系，research seed）

| 项 | 值 |
|---|---|
| Library ID | `55148a548e964705` |
| Tag | `search-opt-ep2opt2-wl550-mtf` |
| 文件 | `experiments/optimizer/candidates/ep2opt2-wl550-mtf-import.json` |
| 来源 | `experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json` |
| 改动 | 仅 S1,S2,S7,S8,S14 的 A4/A6/A8；15 个归一化变量，z∈[-1.5,1.5]；不改 EPD、stop、clear semi-diameter、材质 |
| 优化 | `scipy.optimize.least_squares(trf)`，550 nm，MTF 目标视场 0/0.3/0.5/0.8 全纳入；on-axis 残差权重 ×3；105 次不同候选评估 |
| 评估 | stop-surface aimer + robust even-asphere intersection fallback；验证用 modeling `live_mtf.py` |

有效光瞳 MTF（`live_mtf`，chief_ray，125 lp/mm，32×32 均匀光瞳，550 nm；588 nm 参考）：

| 视场 | 550 nm S/T | fill | 目标 | 550 nm gap | 588 nm S/T |
|---|---|---|---|---|---|
| 0.0 | **0.832/0.832** | 1.000 | 0.83 | 满足（+0.002） | 0.795/0.795 |
| 0.3 | **0.575/0.512** | 1.000 | 0.79 | −0.215/−0.278 | 0.583/0.508 |
| 0.5 | **0.440/0.441** | 0.938 | 0.72 | −0.280/−0.279 | 0.459/0.455 |
| 0.8 | **0.420/0.330** | 0.281 | 0.66 | −0.240/−0.330 | 0.415/0.328 |

同口径对比 EP2-opt2（550 nm）：0F 0.838，0.3F 0.539/0.509（fill 1.000），0.5F 0.429/0.444（fill 0.941），0.8F 0.355/0.321（fill 0.289）。因此该候选在保持 550 nm 轴上 ≥0.83 的同时，把 0.3/0.5/0.8 视场相对 EP2-opt2 向上推了一档；但它**没有达到** 0.3/0.5/0.8 的 MTF 目标，且 image height（5.351 mm vs 5.16 mm）仍偏大。0.8F 的 fill 只有 0.281，0.8F 是 shape-only 的 effective-pupil 数字，**按 lead 规则应标 not-scored**，不能当作 full-NA 达标。用 engine robust aimer + robust solver 复算（550 nm）：0F 0.832，0.3F 0.575/0.512（fill 1.000），0.5F 0.448/0.441（fill 0.932），0.8F 0.420/0.326（fill 0.278），与 stop-aimer 数值仅差 0.005–0.01。该候选现在被 EP5-liveopt 在主目标上超过，但仍是可复现的 EP2 系备选种子。

一阶/几何（550 nm）：EFL 5.5111 mm（目标 5.52，−0.16%），F# 1.8470（目标 1.85，−0.16%），TTL 6.5286 mm ≤ 7.0，paraxial focus offset −0.0236 mm，real image height 5.3510 mm（目标 5.16，gap +0.191 mm），geometry min gap 0.0630 mm，`validate`/`geometry` 通过。

live-ray spot RMS（`C.evaluate`，550 nm，µm）0/0.3/0.5/0.7/0.8F：2.22/2.49/3.25/4.09/6.00，live coverage 1.000/0.934/0.824/0.868/0.374；1.0F 没有 live ray（spot 不可从 live 数据宣称）。在 550 nm 的 MTF 视场中，0F 与 0.3F fill=1.000 且 live（strict-live），0.5F/0.8F 只有 tolerant/effective-pupil 指标。

### 0.3 最重要的方法发现

1. **默认 paraxial ray aiming 对弯曲 stop 是错的。** Optiland 的 paraxial aimer 把光线瞄到 stop 顶点平面，而不是实际 stop 面。EP2 anchor 0.3F 的 finite spot 是 66.4 µm（paraxial）对 3.7 µm（robust / stop-surface aimer）；US 种子同样从 70.3 µm 降到 27.4 µm。iterative 在 0.5F+ 多处直接异常。这是引擎默认设置问题，不是种子本身的 0.3F 像质问题。
2. **高视场 NaN 大量来自数值失败，不是物理 vignetting。** Optiland 0.6.3 的 EvenAsphere 用 base-conic 作为 Newton seed，对强非球面高视场会无根/错误根。安装 robust intersection fallback 后，EP2 anchor 0.8F 的 trace-valid 从 0.165 升到 0.978，1.0F 从 0 升到 0.835；real image height（1.0F chief ray）从 NaN 变成 5.179 mm。live fill 仍只有约 0.28–0.37，那部分才是 clear-aperture vignetting。**`live_mtf_results.json` 中 EP2-opt2/EP5-opt2 的 0.8F fill=0（标准 solver 口径）至少大部分来自数值失败；同一 optic/aimer 换 robust solver 后 0.8F fill≈0.28–0.30，不能把它当作物理 fill=0。**
3. **finite-ray RMS/MTF 会把被裁光线算进去。** `RadialAperture.clip()` 只把 intensity 置 0，光线仍继续传播；`RayOperand.rms_spot_size` 只看 x/y；engine 的 `SampledMTF` 对 Zernike 拟合不做 intensity 加权。EP2 anchor 0.5F 例子：live spot 5.96 µm vs finite-all 402.89 µm；live OPD RMS 0.571 waves vs no-NaN 22.27 waves；0.8F 对应 9.99 µm vs 256.44 µm、0.589 vs 46.34 waves。用 0.571/22.27 之外的数字做“改善”声明都是错误的。
4. **波长不能混用。** 目标 README 的 demo 是 550 nm 单色；`wavelengths_um=[0.486,0.588,0.656]` 是设计谱线，目标 JSON 没有指定 primary MTF 波长。F/1.85 在 588 nm 的衍射极限轴上 125 lp/mm MTF 约 0.827，低于目标 0.83；550 nm 约 0.8385，可达。后续以 550 nm 为主、588 nm 参考，分别报告。
5. **我最初的 stop-surface aimer 在高视场有局限。** 对 liveopt 的检查显示：在 0.5F，我的 direct stop-surface aimer 有 15/91 条 ray 在 S1 的径向坐标达到 2.17 mm（>EPD/2=1.492 mm），而 engine robust aimer 的 S1 径向全部 ≤1.492 mm；0.8F 分别为 21/91 和全部 ≤EPD/2。我的 aimer 通过近似直线直接命中 stop sag 点；上述差异可能来自弯曲 stop 的多交点/边缘处理，尚需进一步验证。**因此不能笼统地说 stop-surface aimer 在所有视场优于 robust；团队后续 liveopt 系工作统一改用 engine robust aimer（目标标定仍是同一 EPD/S1），stop-surface aimer 结果仅作为早期 EP2/US 研究和对照保留。**

---

## 1. 评估口径

### 1.1 光线采样与 validity

独立脚本 `opt_core.py` 从 IR 构建 Optiland optic。早期版本把 aimer 替换为 direct stop-surface aimer：因为 stop 是 S1、物体无限远，对每个归一化光瞳点 `(Px,Py)`，光线方向由视场角固定，位置直接通过实际 S1 锥面/非球面 sag 上的点 `(Px·EPD/2, Py·EPD/2, sag)`，从上游沿入射方向发射，用于绕过 paraxial aimer 的 stop 顶点平面误瞄。后续验证加入了 engine robust aimer 选项；liveopt 阶段的最终口径使用 engine robust aimer（原因见 §1.2 修正），两种模式的结果都保留。

每条 ray 在每个 surface 记录：

| 名称 | 定义 |
|---|---|
| `trace_valid` | 所有 surface 的 x,y 均有限；NaN/Inf 归为 trace failure（漏面、TIR、非球面定义域、solver 失败） |
| `clear_valid` | 每个有有限交点的 surface 上 `sqrt(x²+y²) ≤ semi_diameter_mm` |
| `live` | 最终 image 面 `intensity > 0`；被任何 aperture 裁掉即为 0 |
| `valid` | `trace_valid & clear_valid & live` |
| `coverage` | `valid` ray 数 / 总 ray 数 |
| `strict` | 所有 ray 都 `valid`（对 spot/MTF 样本） |
| `strict_no_nan` | 所有 ray 都 `trace_valid`，不管 intensity/clear aperture |
| `finite_all` | 所有 trace-valid 的 image x/y 的 spot（忽略 intensity 和 clear aperture） |

`strict` 与 `strict_no_nan` 是两套指标；报告不把 `finite_all` 的改善当作 live 改善。spot 使用 engine 的 5-ring hexapolar（91 rays）；MTF 使用 32×32 uniform（740 in-disk samples）。所有采样数都在日志中写明。

### 1.2 Aiming 对比

`aimer_compare.py` 使用标准 asphere solver，对同一 IR 分别用 paraxial / robust / iterative / 我们的 stop-surface aimer。表中为 trace-valid rays 的 finite RMS（µm，忽略 intensity；用于隔离 aiming）：

| Design / field | paraxial | robust | stop_surface | 备注 |
|---|---:|---:|---:|---|
| 7p-seed 0.3F | 167.9 | 180.8 | 180.8 | 不同 aimer 给出不同像差，不能当真实改善 |
| 7p-seed 0.8F | 793.0 | 845.1 | 845.1 | 同上 |
| US Ex1 0.3F | 70.3 | 27.4 | 27.4 | paraxial aimer 严重退化 |
| US Ex1 0.5F | 47.4 | 12.7 | 20.8 | robust/iterative 的 ray subset 与 stop-surface 不同；iterative ERR |
| EP Emb2(旧 7p 种子) 0.3F | 66.4 | 3.7 | 3.7 | 与 lead 的实测一致 |
| EP Emb2(旧 7p 种子) 0.5F | 142.1 | 7.5 | 7.8 | iterative ERR |
| EP Emb5 anchor 0.3F | 39.7 | 5.8 | 5.8 | adaptive stop 后同光学 prescription；paraxial 明显偏差 |
| EP Emb5 anchor 0.5F | 237.9 | 12.2 | 12.2 | 0.8F paraxial 956.2 vs robust 22.3 |
| US Ex3 field08 0.5F | 26.5 | 8.3 | 60.9 | 不同 aimer 的 ray subset 不同；必须结合 S1 半径、live mask 和 trace-valid 一起看 |

关键结论：iterative aimer 在多数设计 0.5F+ 抛异常，不适合作为默认 fallback；robust aimer 显著优于 paraxial。stop-surface aimer 在低视场与 robust 一致，但在高视场存在下面修正所述的问题；本报告早期 EP2/US 结果用 stop-surface aimer，liveopt 后续工作使用 engine robust aimer。

**修正（liveopt 阶段）**：不能用“stop-surface aimer 更精确”解释所有差异。对 `ep4148478b1-emb5-liveopt.json` 的 0.5F，stop-surface aimer 有 15/91 条 ray 在 S1 处径向达到 2.17 mm（EPD/2=1.492 mm），而 engine robust aimer 的 S1 径向全部 ≤1.492 mm；0.8F 为 21/91 vs 全部 ≤EPD/2。我的 aimer 用“目标点 + 直线入射”直接命中 stop sag；差异可能来自弯曲 stop 的多交点/边缘处理，尚需进一步验证。后续 liveopt 系优化统一采用 **engine robust aimer**；早期 EP2/US 的 stop-aimer 结果保留作对照，不再作为最终口径。在同样的标准-solver 口径下，engine robust aimer 复算 liveopt 与 lead 报告一致（0.3F .735/.658、fill 1.000；0.5F .688/.740、fill .973）；本报告同时列出 robust-solver 口径的差异值（§0.1、§3.1），两者不能混用。

### 1.3 Robust even-asphere intersection（数值失败修复）

`experiments/modeling/robust_trace.py` 由 modeling agent 发现：EvenAsphere 的 Newton seed 来自 base conic，强非球面高视场可能不存在 base-conic 实交点；我们用相同思想实现了向量化版本 `robust_intersection.py`（沿 ray 扫描 + 二分，只对残差 >1e-7 或非有限的 ray 触发）。它只在 standalone 进程内 monkeypatch 自己构建的 optic，不改 engine 或 Optiland 安装。

EP2 anchor 的对比（stop-surface aimer，hexapolar 5，588 nm）：

| field | trace-valid (standard) | trace-valid (robust) | live coverage (robust) |
|---|---:|---:|---:|
| 0.5 | 1.000 | 0.956 | 0.824 |
| 0.7 | 0.934 | 0.956 | 0.868 |
| 0.8 | 0.165 | 0.978 | 0.374 |
| 1.0 | 0.000 | 0.835 | 0.000 |

`image_height_real`（1.0F chief ray）standard = None/NaN，robust = 5.1788 mm。0.5F 的 trace-valid 也发生变化，因为原来少数 ray 被错误的 Newton 根接受；我们统一用 robust 结果做最终比较，并保留 standard 结果（引擎默认路径）作为对照。bisection 的初始版本在非有限中间点时误改括号，导致轴上 spot 错误增大；已修复并与 modeling 的 scalar fallback 行为对齐（401/1001/4001 采样结果一致）。

结论：0.8F/1.0F 的“fill=0”至少部分是数值失败。robust 后 trace-valid 很高，但 live fill 仍受 clear semi-diameter 限制（约 0.28–0.37），所以不能把 robust 后 trace-valid 当作“全视场通过”。

### 1.4 MTF 与 OPD 口径

两套 MTF：

1. **本优化器 merit 用的快速 masked live MTF**（`opt_core.mtf_metrics`）：在 uniform 32（优化时 16）网格上，只对 live 样本做 Zernike fit，用 intensity 掩膜做 OTF 积分；报告为 `sagittal/tangential`。它是优化用的可计算 proxy，不是最终口径。
2. **modeling 的 `live_mtf.py`**（最终口径）：live mask、centroid/chief_ray reference、强度加权 Zernike fit、shifted pupil 双线性振幅、OTF 实部归一，报告 `pupil_fill`、`NA_eff`、effective-pupil MTF 及 diffraction-only。`eval_live_mtf.py` 只读调用它，并把我们 stop-aimer+robust-intersection 的 optic 传给它。最终候选的 550/588 数字以这套为准。

OPD 也在 uniform 网格上区分：`opd_rms_waves_live` 只用 live+clear+trace-valid 样本；`opd_rms_waves_no_nan` 用所有 trace-valid 样本（包含 intensity=0 的死 ray），后者仅作诊断。数值例子见 §0.2。

### 1.5 有效光瞳解释

`live_mtf` 的 fill 与 NA° 说明：0.8F 的 fill 约 0.28 时，effective NA 约为 nominal 的 0.53 倍；此时 0.8F 的 diffraction-only live MTF 只有约 0.721/0.471（S/T）。因此 0.8F 的 tangential 目标 0.66 在 fill=0.28 下**物理上不可由像差校正达到**（除非增大 clear aperture / 改变 stop）。0.5F fill=0.938 时 diffraction-only 约 0.839/0.827，目标 0.72 仍有像差改善空间。0.3F fill=1.0、diffraction-only 约 0.846，目标 0.79 也仍有空间。这是下一阶段优化必须同时针对 fill 和 aberration 的原因。

---

## 2. 优化器

### 2.1 算法与变量

- `optimize_seed.py`：`scipy.optimize.least_squares(method="trf")`，2-point finite differences，`diff_step=1e-5`，`x_scale="jac"`，`ftol=xtol=gtol=1e-9`，bounds 用归一化变量 z。
- 归一化：`raw = raw0 + z * scale`（z=0 即种子）。curvature scale `max(0.02, 0.30·|c0|)`，thickness `max(0.05, 0.25·t0)`，conic scale 1，asphere A(2k) scale = `sag_span / semi^(2k)`，A4–A10 `sag_span=0.05 mm`，A12–A30 `sag_span=0.02 mm`。这避免曲率和 asphere 系数之间量级失配。
- 变量集：`curv`(14)、`thick`(14)、`conic`(14)、`curv_conic`(28)、`curv_thick`(28)、`a4`(14)、`a46`(28)、`curv_a4`(28)、`asphere16`(A4–A16 on S1,S2,S7,S8,S14=35)、`asphere_high`(A18–A30 on S1,S2,S7,S14=28)、`curv_asphere16`(14 curv + A4–A10 on S1,S7,S14=26)、`a468_sel`(A4/A6/A8 on S1/S2/S7/S8/S14=15)。全部在 `build_variables()` 中实现，初始值检查在 bounds 内。
- 预算：`max_nfev` 是 scipy 的 base evaluation/iteration 预算；每个 finite-difference Jacobian 还要 n_vars 次 residual 调用。实际不同候选评估数记录在日志的 `evaluations`（例如 15 vars × 15 迭代约 105 次 distinct evals；35 vars 那次 725 次）。每个 distinct z 都有缓存。

### 2.2 目标函数（merit）

基础 residual（对所有模式）：

- `(EFL − 5.52)/0.02`，`(F# − 1.85)/0.015`
- `max(0, TTL − 7.0)/0.01`
- `paraxial_focus_offset/0.02`
- `(image_height_real − 5.16)/0.10`（chief ray 失败时给 50 的硬惩罚）
- `max(0, 0.02 − geometry.min_gap)/0.003`（geometry invalid 给 100）

spot 模式：每个视场加 `live_rms/10`、`(1 − live_coverage)/0.05`、`[min(0.5, max_positive_relative_excess)+clear_fail_fraction]/0.10`。
MTF 模式：每个目标视场加 `max(0, target − S)/0.02` 与 `max(0, target − T)/0.02`（最终 EP2 run 对 0F 再乘 3）、`(1 − coverage_live)/0.05`。
`optimize_live_mtf.py` 使用相同的 base residuals，但 MTF 项直接调用 modeling `live_mtf.live_mtf_field(..., strategy='chief_ray', num_rays=grid)`：每视场加 `max(0, target − S/T)/0.02` 和 `(1 − pupil_fill)/0.015`；0F 的 MTF 残差乘以 `--onaxis-weight`。grid 16 只用于优化 merit，最终报告必须是 grid 32。
这些尺度是 engineering provisional，不是验收标准；报告同时给出实际指标与 gap。

失败项处理：目标函数不可行/几何无效返回大 residual；早期版本曾出现“单条 wild ray 的 relative excess≈760 主导 merit”的问题；已把 excess 限制在 0.5 并单独使用 clear-fail fraction，避免被一条坏 ray 绑架。早期 7p-seed 的部分日志使用了初版目标/旧口径，不能与后期日志直接比较。

### 2.3 主要运行矩阵

完整日志在 `logs/*.log.json`，`list_runs.py` 可重建摘要。主要 EP 运行：

| run | seed | varset | mode | λ (nm) | nvar | distinct evals | 结果 |
|---|---|---|---:|---:|---:|---:|---|
| `emb5-mtf0-asp16` | EP5 anchor | asphere16 | MTF 0F | 588 | 35 | 725 | 轴上 588: 0.708→0.802；550 后评估 0.826 |
| `emb5-mtf0-curvasp` | EP5 anchor | curv_asphere16 | MTF 0F | 588 | 26 | 571 | 轴上 588: 0.708→0.814；550 0.820；0.3F 588 0.739/0.561 |
| `usex3-mtf0-asp16` | US Ex3 | asphere16 | MTF 0F | 588 | 35 | 690 | 轴上 588: 0.787→0.813；550 0.839；0.8F 550 0.676/0.440（fill 0.39；IH 仍 None）|
| `emb5-mtf-full-asp16` | EP5 anchor | asphere16 | MTF 0/.3/.5/.8 | 588 | 35 | 约 510（取消） | 被 liveopt 新起点取代；取消时 merit 3763→268.8，未形成最终候选 |
| `ep2opt2-wl550-mtf` | EP2-opt2 | a468_sel | MTF 0/.3/.5/.8 | 550 | 15 | 105 | merit 1386→1035；轴上 550 0.838→0.832；0.3/0.5/0.8 均改善；最终导入候选 |
| `ep5opt2-wl550-mtf-a468sel` | EP5-opt2 | a468_sel | MTF 0/.3/.5/.8 | 550 | 15 | 147 | merit 1249→847；550 masked MTF 0/0.3/0.5/0.8F 0.812、0.748/0.782、0.721/0.747、0.528/0.245；live_mtf engine robust+robust 0.812、0.726/0.709(fill .986)、0.710/0.652(fill .849)、0.548/0.226(fill .227) |
| `ep2opt2-wl550-mtf-highA` | EP2-opt2 | asphere_high (A18–A30) | MTF 0F | 550 | 28 | 60 | IH 5.354→5.238，轴上 0.838→0.838，0.5/0.8 MTF 下降；仅作 A18–A30 变量测试 |

### 2.4 后续 liveopt / beamap 系运行与取消项

- `emb5-mtf-full-asp16`（EP5 anchor，588 nm 全四视场，35 变量）：评估约 5 s/eval，到 ~510 evals 时 merit 3763→268.8，但耗时过长；lead 引入 550 nm liveopt 新起点后已取消。保留部分日志 `logs/emb5-mtf-full-asp16.txt`，不产生最终候选。
- `ep5opt2-wl550-mtf-a468sel`（EP5-opt2，550 nm，15 变量，147 distinct evals）：最终 merit 1249→847。用 modeling live_mtf（engine robust aimer + robust solver + 32×32）复算 550 nm：0F 0.812，0.3F 0.726/0.709（fill 0.986），0.5F 0.710/0.652（fill 0.849），0.8F 0.548/0.226（fill 0.227）。它改善 0.3F/0.8F S，但 0F 从 0.821 降到 0.812（未过 0.83），0.5F 也低于 EP5-opt2/ liveopt；shape-only，0.8F 标 not-scored，不导入。
- `liveopt-shape035-wl550-livemtf`（shape-only，字段 0/0.3/0.5，15 变量，66 evals，485 s）：merit 121.59→112.04，但最终 live_mtf grid 32 的 550 nm 为 0F **0.828**（从 liveopt 的 0.835 降到目标 0.83 以下）、0.3F 0.730/0.678（fill 0.986）、0.5F 0.741/0.715（fill 0.846）；588 nm 0F 0.753。除 0.3F T 略有改善外没有足够收益且 0F 失守，**不导入**。shape-only 的 0.8F 按规则 not-scored。
- `liveopt-apx-wl550-livemtf`（liveopt-aperture-expanded，字段 0/0.3/0.5/0.8，15 变量，chief_ray，65 evals，797 s）：merit 606.09→471.43；最终 live_mtf grid 32 的 550 nm 为 0F **0.820**（低于 0.83）、0.3F 0.732/0.663（fill 0.986）、0.5F 0.769/0.707（fill 0.873）、0.8F 0.257/0.203（fill 0.808）；588 nm 0F 0.767、0.3F 0.753/0.664、0.5F 0.780/0.690、0.8F 0.304/0.248（fill 0.805）。它在 0.5F/0.8F T 有改善，但 0F 从 0.835 掉到 0.820，**没有达到保持轴上的要求，不导入**。这也说明当前残差标量化会牺牲 0F 来改善低权重的高视场；下一轮应硬约束 0F≥0.83（或在 merit 中对 0F 加下限约束/更重权重）。
- `liveopt-shape035-axis32-wl550-livemtf`（shape-only，0/0.3/0.5，axis grid 32 + target floor .832 + on-axis weight 20，51 evals，361 s）：merit 121.59→116.63；最终 live_mtf grid 32 550 nm 为 0F **0.833**（保持 ≥0.83）、0.3F 0.728/0.670（fill 0.986）、0.5F 0.744/0.720（fill 0.846）；588 nm 0F 0.763、0.3F 0.738/0.664、0.5F 0.753/0.707。与第一版 shape035（0F 0.828）相比 axis 保住了，但 0.5F S 仍比 liveopt 低（0.753→0.744），并非净改善；0.8F shape-only 仍 not-scored。不导入。
- `beamap-shape-wl550-livemtf`（421c beamap，shape-only，0/0.3/0.5/0.8，centroid，15 变量，axis grid 32 + target floor .832 + on-axis weight 20，35 evals，389 s）：merit 472.98→460.82；最终 live_mtf grid 32 的 550 nm centroid 为 0F **0.831**、0.3F **0.726/0.655**（fill 0.986）、0.5F **0.762/0.685**（fill 0.873）、0.8F **0.512/0.472**（fill 0.805）；588 nm 0F 0.780、0.3F 0.746/0.657、0.5F 0.773/0.666、0.8F 0.576/0.472（fill 0.800）。几何 min_gap=0.0200001 mm 保持。它改善 0.5F S 和 0.8F S，但 0.3F S/T、0.5F T、0.3F 轴 0F 和 0.8F T 没有改善或下降，**不是净改善，不导入**；421c beamap 仍为 current best。
- 结论：这些 live_mtf merit 的 bounded 运行（liveopt shape035 / shape035-axis32 / apx，以及从 421c 出发的 beamap-shape）都没有得到净改善；因此没有新的 liveopt/421c 系候选导入。它们运行时的团队最佳是 liveopt（ID `03974795be9a4935`）；随后 stop-aperture 的 421c beamap（ID `421c95467ae64df1`）成为新的 current best。

### 2.5 7p-seed 早期探索（被 superseded）

这些运行用于验证优化器和变量集，但早期评估器尚未加入 live-ray 口径，且部分 merit 的 scale/常数项后来被修正，所以不作为最终 live 改善证据。典型结果（588 nm，记录于各自日志）：

- `curv-low`：14 curv，3 个低视场，低视场 merit 2414.6→270.1；最终 0/0.3/0.5F spot 约 77.7/37.2/132.1 µm，strict 到 0.7F（当时口径）。
- `curv_a4-low`：28 变量（14 curv + 14 A4），低视场 merit 2414.6→141.6；最终在旧口径下 0/0.3/0.5/0.7F 约 62.3/24.4/88.4/277.5 µm，0.8F 曾经 strict；但一阶漂移（EFL 5.472、focus 0.0688 mm）。未作为 live 结论。
- `a46-low`：28 变量（A4/A6 on all），低视场 merit 2414.6→185.0；一阶保持，IH≈5.23；0.5F 约 106.7 µm。未作为 live 结论。
- `curv_conic-low`：28 变量（curv+conic），低视场 merit 2414.6→242.2；轴上 84.0 µm，0.5F 120.4 µm。
- `curv_tight`/`a4-fields5` 等全视场早期运行保留了日志，但旧口径+旧权重，报告不据此宣称达标。
- 这些运行证明了 scipy least_squares + 归一化变量能降低 merit，但 7p-seed 本身像质差（轴上 live MTF ~0.065@550nm，spot ~70 µm）、高视场有真实 TIR/clear-aperture 限制；最终候选因此改从 EP anchor 出发。

---

## 3. 种子与基线（550/588 分开）

下表是早期/EP2 阶段的 stop-surface aimer + robust intersection + masked live MTF 对照（`C.evaluate`，32×32 MTF 网格，hex5 spot）。"axis MTF" 为 125 lp/mm。它与 modeling `live_mtf` 的 effective-pupil 结果在强 vignetting 视场会有差异，liveopt 阶段的最终口径见下面的第二张表。 

| 设计 | EFL 550/588 | F# 550 | IH 550 | axis MTF 550/588 | 0.3F S/T (550) | 0.5F S/T (550) | 0.8F S/T (550) | 0.8F fill | live spot 0/0.3/0.5/0.8F (550, µm) |
|---|---|---|---|---|---|---|---|---|---|
| 7p-seed | 5.4947/5.4990 | 1.8482 | 4.572 | 0.065/0.062 | 0.037/0.016 | 0.028/0.038 | 0.030/0.040 | 0.85 | 70.8/182.5/451.9/650.9 |
| EP2 anchor | 5.5111/5.5197 | 1.8470 | 5.179 | 0.713/0.728 | 0.349/0.274 | 0.174/0.198 | 0.212/0.200 | 0.30 | 1.18/3.63/6.16/9.84 |
| EP5 anchor | 5.4961/5.5143 | 1.8420 | 5.166 | 0.683/0.708 | 0.484/0.360 | 0.246/0.139 | 0.049/0.141 | 0.30 | 1.90/6.43/13.47/25.27 |
| EP2-opt2 | 5.5111/5.5197 | 1.8470 | 5.354 | 0.838/0.816 | 0.539/0.509 | 0.431/0.428 | 0.400/0.367 | 0.29 | 1.29/2.44/3.59/6.88 |
| US Ex3 field08 | 5.5189/5.5279 | 1.8496 | 4.904 | 0.824/0.787 | 0.650/0.290 | 0.295/0.184 | 0.088/0.223 | 0.39 | 1.97/17.74/59.33/12.71 |
| EP5-opt2 | 5.4961/5.5143 | 1.8420 | 5.309 | 0.821/— | 0.707/0.605 | 0.683/0.664 | 0.510/0.184 | 0.295 | — |

注：EP5-opt2 的 550 nm 三视场数字来自 `eval_live_mtf.py` 的 modeling 口径；表中 axis 0.821 亦为该口径。7p-seed 的 live spot 0F 为 70.79 µm，而 finite-all/early 值约 69.67 µm；以 live 为准。EP 旧 `examples/7p-ep...seed` 与旧 US 种子的 clear semi-diameter 严重偏小，0.3F live coverage 为 0（所有 ray 至少被一个 aperture 裁掉），在旧种子上不能评估真实 off-axis live 指标；新 anchor 正是对该问题的修正。US Ex3/EP anchors 的 IH 在 550/588 有差异是色差/材料色散；不能只报一个波长。

### 3.1 liveopt / beamap 阶段：engine robust aimer + live_mtf（550 nm，grid 32）

| 设计 | solver / 口径 | 0F | 0.3F S/T (fill) | 0.5F S/T (fill) | 0.8F S/T (fill) | 588 0F |
|---|---|---|---|---|---|---|
| liveopt（前一版最佳/421c 面型来源） | 标准 solver（lead 报告） | 0.835 | 0.735/0.658 (1.000) | 0.688/0.740 (0.973) | **not scored** | 0.774 |
| liveopt | engine robust aimer + robust solver | 0.835 | 0.726/0.662 (0.986) | 0.753/0.712 (0.846) | 0.505/0.216 (0.227) | 0.774 |
| 421c beamap（当前最佳种子） | engine robust aimer + robust solver，**centroid** | 0.835 | 0.729/0.662 (0.986) | 0.754/0.705 (0.873) | 0.484/0.479 (0.808) | 0.774 |
| 421c beamap | engine robust aimer + robust solver，**chief_ray** | 0.835 | 0.726/0.662 (0.986) | 0.756/0.698 (0.873) | 0.262/0.130 (0.808) | 0.774 |
| liveopt + 选择性 clear-aperture 扩大（本 agent 预处理） | engine robust aimer + robust solver，chief_ray | 0.835 | 0.726/0.662 (0.986) | 0.756/0.698 (0.873) | 0.262/0.130 (0.808) | 0.774 |
| EP2-opt2 | engine robust aimer + robust solver | 0.838 | 0.539/0.509 (1.000) | 0.435/0.443 (0.935) | 0.372/0.331 (0.284) | 0.816 |
| 本 agent 导入候选（EP2-opt2 系） | engine robust aimer + robust solver | 0.832 | 0.575/0.512 (1.000) | 0.448/0.441 (0.932) | 0.420/0.326 (0.278) | 0.795 |

说明：liveopt 的标准-solver 口径是 lead/EP agent 使用的最初口径；robust-solver 口径是本 agent 为修复 EvenAsphere Newton seed 数值失败后的结果。两者的 fill/MTF 在 0.3F/0.5F 有小差异，在 0.8F 差异尤其大（标准 solver 下 liveopt 的 chief-ray fill=0，不能计分）。**0.8F 还强烈依赖 reference strategy**：421c beamap 在 centroid 下 550 nm 0.8F 0.484/0.479（fill 0.808），在 chief_ray 下 0.262/0.130（fill 0.808）；两者差的是 reference sphere/相位定义，不是 fill。0.8F 报告必须写清 centroid/chief_ray 与 fill，不能把不同 strategy 的数混在一起。421c 的 0.8F 仍未达 0.66（centroid 口径 gap −0.176/−0.181）。选择性 clear-aperture 扩大只改 S1/S2/S5/S6/S11/S13 等口径，不改面型/厚度/EPD/stop；几何 min gap=0.0200 mm。stop-aperture agent 的 beam-sized 421c 结果与我们的口径修复方向一致；shape-only 的候选（EP2-opt2 系导入候选、本阶段 surface-only 运行）按 lead 规则 0.8F 标 not-scored。

7p-seed 的主要问题：
- 轴上 spot 70+ µm、MTF 0.065（550），远离 0.83；
- 高视场有 trace failure（0.8F live coverage 0.79，1.0F 0.58；早期未逐条区分数值失败和真实 TIR/漏面）；
- clear semi-diameter 与 stop/EPD 设置使 0.7F+ 只有部分光瞳 live；
- 使用旧的 examples 种子时甚至 0.3F clear coverage=0，不能作为 live 基线。

---

## 4. 候选与导入

### 4.1 已导入

- **`421c95467ae64df1` / `search-stop-ep5-liveopt-beamap`**：stop-aperture 导入的 `ep4148478b1-emb5-liveopt-beamap.json`，当前团队最佳（见 §0.1）；不是本 agent 导入。
- **`03974795be9a4935`**：EP agent 导入的 `ep4148478b1-emb5-liveopt.json`，前一版团队最佳、421c 的面型来源（见 §0.1）；不是本 agent 导入。
- 说明：`03974795be9a4935`（liveopt）是 421c 的面型来源（前一版最佳），当前已被 421c 替代，不再称为 current best。
- **`55148a548e964705` / `search-opt-ep2opt2-wl550-mtf`**：本 agent 导入的 EP2-opt2 系研究种子（见 §0.2）；shape-only，按 lead 规则 0.8F not-scored。
- 导入命令：
  ```
  C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe experiments\import_candidate.py ^
    experiments\optimizer\candidates\ep2opt2-wl550-mtf-import.json search-opt-ep2opt2-wl550-mtf
  ```
- 导入时未重启服务；返回 `{"id":"55148a548e964705", ...}`。Source description 明确标出实际 gap：0.3/0.5/0.8 MTF 未达标、IH 偏大、0.8F fill 低（effective-pupil）、588 axis 目标不可由 F/1.85 衍射极限达到、engine 默认 solver/aimer 仍会产生 NaN。
- 该候选不是 production pass，是 best-so-far research seed。验证器 `validate_candidate.py` 在 550/588 nm 均通过 `validate`/`geometry`；engine 默认 `analyze(spot/mtf)` 仍因非有限 ray 报错（见 `logs/ep2opt2-wl550-mtf-import.validate.json`）。在 liveopt/421c 出现后，该候选的主目标指标（0.3/0.5）明显低于当前最佳；同口径（engine robust aimer + robust solver，chief_ray）下，liveopt 0.8F 0.505/0.216（fill 0.227），本候选 0.420/0.326（fill 0.278），两者都远低于 0.66 且 0.8F 都按 shape-only 规则 not-scored，不作为主比较指标。

### 4.2 其他值得保留的候选

- `liveopt-aperture-expanded.json`：在 liveopt 面型上用选择性 clear-aperture 扩大（不改面型/厚度/EPD/stop；geometry min gap=0.0200）。engine robust aimer + robust solver + live_mtf 550 nm：0F 0.835，0.3F 0.726/0.662（fill 0.986），0.5F 0.756/0.698（fill 0.873），0.8F 0.262/0.130（**chief_ray**；同样的 S5 限制下 421c beamap 的 centroid 为 0.484/0.479，fill 0.808）。它证明了“口径修复后可计分 0.8F”并暴露真实离轴像差；没有单独导入，随后由 stop-aperture 更好的 421c beamap 取代。
- `ep5opt2-wl550-mtf-a468sel.json`：从 EP5-opt2 做法在 550 nm、15 变量、0/0.3/0.5/0.8 视场优化（merit 1249→847，147 evals）；live_mtf engine robust + robust solver 550：0F 0.812，0.3F 0.726/0.709，0.5F 0.710/0.652（fill 0.849），0.8F 0.548/0.226（fill 0.227）；0F 降破 0.83，未导入。
- `liveopt-shape035-wl550-livemtf.json`：以 liveopt 为起点、modeling `live_mtf` 为 merit、仅优化 0/0.3/0.5 的 bounded shape-only 运行；最终 0F 0.828（跌破 0.83）、0.3F 0.730/0.678、0.5F 0.741/0.715，未导入。shape-only 的 0.8F 按 lead 规则 not-scored。
- `liveopt-apx-wl550-livemtf.json`：以 liveopt-aperture-expanded 为起点、live_mtf merit（chief_ray）、0/0.3/0.5/0.8 四视场；最终 0F 0.820（失守）、0.3F 0.732/0.663、0.5F 0.769/0.707、0.8F 0.257/0.203（fill 0.808），未导入；0.8F 的 centroid/chief_ray 需分别报告，且 0F 失守。
- `liveopt-shape035-axis32-wl550-livemtf.json`：axis-grid 32 保护后的 shape-only 版本；最终 0F 0.833、0.3F 0.728/0.670、0.5F 0.744/0.720（588 0F 0.763），axis 保住但 .5F S 未改善，未导入。
- `beamap-shape-wl550-livemtf.json`：从 421c beamap（当前最佳）出发，保持 clear apertures/EPD/stop、面型仅 A4/A6/A8 on S1/S2/S7/S8/S14，550 nm、0/0.3/0.5/0.8、centroid、grid16 merit、最终 grid32 核对。最终 0F 0.831、0.3F 0.726/0.655、0.5F 0.762/0.685、0.8F 0.512/0.472（fill 0.805）；588 nm 0F 0.780、0.3F 0.746/0.657、0.5F 0.773/0.666、0.8F 0.576/0.472（fill 0.800）。min_gap=0.0200 mm 保持；它只改善部分 S，T 退步，未导入。
- `emb5-mtf0-asp16.json`：从 EP5 anchor 出发，轴上 MTF 550 0.826（588 0.802），0.3F 550 0.677/0.462，0.5F 0.450/0.208；0.8F 仍差。比 EP5 anchor 的 0.683（550 axis）显著改善，但轴上未过 0.83，0.5 tan 偏差大。
- `emb5-mtf0-curvasp.json`：轴上 550 0.820、588 0.814；0.3F 588 0.739/0.561，0.5F 0.543/0.208；EFL 550 5.488（−0.58%），F#1.8393（−0.58%），IH 5.159。off-axis spot 在 550 显著改善（0.5F 10.86 vs EP5 anchor 13.47），但 0.8F 仍差。
- `usex3-mtf0-asp16.json`：轴上 550 0.839、588 0.813；0.8F 550 0.676/0.440（fill 0.39），但 0.3F 0.694/0.345，0.5F 0.294/0.209，IH 在 588 仍 None；属于失衡候选，不建议作为最终种子。
- `ep2opt2-wl550-mtf-highA.json`：A18–A30 变量测试，IH 5.354→5.238，轴上维持 0.838，但 0.5/0.8 MTF 变差（0.5 tan 0.428→0.335，0.8 sag 0.400→0.373）；只作为 high-order 变量测试，不建议导入。
- 更早的 7p-seed low-field 候选（`curv_a4-low.json`、`a46-low.json` 等）保留在 `candidates/`，用于重现方法演变；按 live/严格口径没有目标通过的候选。

---

## 5. 失败/限制与建议

### 5.1 未达标项（当前最佳 421c beamap 及本 agent 候选）

- **421c beamap（当前最佳，550 nm，centroid，engine robust aimer + robust solver）**：0F 0.835（满足 0.83）；0.3F 0.729/0.662（fill 0.986，gap −0.061/−0.128）；0.5F 0.754/0.705（fill 0.873，S 满足，T gap −0.015）；0.8F 0.484/0.479（fill 0.808，gap −0.176/−0.181）；588 nm 0F 0.774、0.3F 0.742/0.659、0.5F 0.763/0.684、0.8F 0.548/0.485。一阶/几何 550：EFL 5.5018（−0.33%）、F# 1.8439（−0.33%）、TTL 6.6407、min gap 0.0200、IH 5.1887（目标 5.16，+0.029）。0.8F 的 centroid/chief_ray 差异很大（chief_ray 0.262/0.130），必须写明 strategy；两者都低于 0.66。
- **本 agent 导入候选（EP2-opt2 系）**：550 nm 0.3F 0.575/0.512、0.5F 0.440/0.441（fill 0.938）、0.8F 0.420/0.330（fill 0.281，shape-only not-scored）；IH 5.351 vs 5.16（+0.191 mm）；EFL/F# 也有约 −0.16% 偏差。它只比 EP2-opt2 改善，不是 current best。
- 0.8F 的主要剩余问题是真实离轴像差：421c 在 fill 0.808、centroid 下仍只有 0.484/0.479（目标 0.66）；shape-only 继续只调 A4/A8 不能把 tangential 0.66 做到（0.8F 在 shape-only 情况下也按规则 not-scored）。clear aperture 已由 stop-aperture 的 beam-sized 处理解决了一部分，但还不足以达 0.66。
- 550 nm 轴上目标可达但余量小（421c 0.835，仅 +0.005）；588 nm 轴上 0.827 是衍射极限，目标 0.83 在 588 不可满足。
- 1.0F 没有 live ray；spot 1.0F 不能以 live 指标报告。没有做 tolerance、制造约束、杂散光、多色权重、温度、公差敏感度；本报告不是 production validation。

### 5.2 引擎/工具问题（待 lead 协调）

1. 默认 paraxial aimer 应换成 **engine robust aimer**（或进一步验证后的自定义 aimer）；否则 0.3F spot/MTF 会被错算，甚至产生假 NaN。本 agent 的 direct stop-surface aimer 在高视场会偏差（见 §1.2 修正），不建议直接替换为它。
2. EvenAsphere Newton seed 需要 robust intersection（或增加求解 fallback）；否则高视场 trace-valid/live fill 被低估，`live_mtf_results` 的 0.8F fill=0 不可信。建议 modeling 的 `live_mtf.py` 用装 robust fallback 的 optic 重算 0.8F。
3. `RadialAperture.clip()` 仅置 intensity=0 且继续传播；建议在 trace 中终止被裁 ray，或至少在所有 spot/MTF 指标中使用 live mask。`RayOperand.rms_spot_size` 应按 live/intensity 过滤，`SampledMTF` 的 Zernike fit 应按 intensity 加权/只用 live 样本（modeling 的新模块已实现后者）。
4. 目标需要明确 MTF primary wavelength；若坚持 0.83 轴上线，588 nm 不可行，应标 550 nm 或调整目标。建议固定 550 nm primary + 588 nm 参考，并分别记录。
5. stop 固定在 S1 是 IR v0.1 的限制；真实专利前 stop 偏移无法表达，EP agent 实测可使轴上 MTF 改变约 0.03–0.04。若要追 0.5/0.8，需在 IR/引擎层面支持 stop 位置，或接受当前近似。

### 5.3 推荐下一步

- 以 **421c beamap** 为起点、以 modeling `live_mtf.py`（centroid 用于 0.8F，550 nm；最终 32×32）为最终 merit，保持其 clear apertures/EPD/stop，做 shape-only 的 0.3/0.5/0.8 优化。shape-only 时 0.8F 按 lead 规则 not-scored；421c 已通过 beam-sized clear aperture 让 0.8F fill 0.808，因而 0.8F 可以计分（centroid），但必须明确 fill/strategy。
- 保持 0F ≥0.83 作为硬约束/强惩罚：本 agent 的 liveopt shape-only 运行（`liveopt-shape035`、`liveopt-shape035-axis32`）显示，若只按目标残差，优化器会把 0F 从 0.835 降到 0.828/0.820 以换取 off-axis；这是不可接受的。`axis_grid 32 + axis margin 0.002 + strong weight` 可减轻 grid 16/32 的 0F 差异，但仍需要最终 grid32 核对。
- clear semi-diameter/EPD 必须与 stop-aperture agent 协调；改变 EPD 时同时约束 F#=1.85。421c 只改 clear semis，未改 EPD/stop；其 min gap=0.020 已经在临界，后续 shape-only 必须逐次检查 min_gap≥0.02。
- 在约束中加入 IH（421c IH 5.1887，与目标 5.16 差 +0.029 mm，可接受但需保持），可以显式做 distortion/first-order polish。
- 目前候选的 live_mtf 数值在标准 solver 和 robust solver、centroid 和 chief_ray 下必须分别报告；标准 solver 的 0.8F chief-ray fill=0 不应被当作物理限制。

---

## 6. 复现

```powershell
$py = 'C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe'

# 关键候选复算
& $py experiments\optimizer\validate_candidate.py `
    experiments\optimizer\candidates\ep2opt2-wl550-mtf-import.json `
    --robust-asphere --standard-also --wavelengths 0.55,0.588

# 本优化器与 modeling valid-pupil MTF 交叉验证
& $py experiments\optimizer\eval_live_mtf.py `
    experiments\optimizer\candidates\ep2opt2-wl550-mtf.json `
    experiments\ep-patent\candidates\ep4148478b1-emb2-opt2.json `
    experiments\ep-patent\candidates\ep4148478b1-emb5-opt2.json `
    --strategies chief_ray

# liveopt 阶段：engine robust aimer + robust solver + modeling live_mtf
& $py experiments\optimizer\eval_live_mtf.py `
    experiments\ep-patent\candidates\ep4148478b1-emb5-liveopt.json `
    experiments\optimizer\candidates\liveopt-aperture-expanded.json `
    --aimer engine_robust --solver robust --strategies chief_ray

# 421c beamap（当前最佳）centroid 口径复核
& $py experiments\optimizer\eval_live_mtf.py `
    experiments\stop-aperture\candidates\ep4148478b1-emb5-liveopt-beamap.json `
    --aimer engine_robust --solver robust --strategies chief_ray,centroid

# 重新运行 EP2 系导入候选的优化（seed 取自 EP agent 的 opt2）
& $py experiments\optimizer\optimize_seed.py `
    --seed experiments\ep-patent\candidates\ep4148478b1-emb2-opt2.json `
    --varset a468_sel --mode mtf --mtf-fields 0,0.3,0.5,0.8 `
    --mtf-grid 16 --max-nfev 15 --wavelength 0.55 --onaxis-weight 3 `
    --robust-asphere --name ep2opt2-wl550-mtf

# 以 modeling live_mtf 作为 merit 的 bounded 优化（grid 16 优化，最终须 grid 32 核对）
& $py experiments\optimizer\optimize_live_mtf.py `
    --seed experiments\optimizer\candidates\liveopt-aperture-expanded.json `
    --varset a468_sel --fields 0,0.3,0.5,0.8 --mtf-grid 16 --wavelength 0.55 `
    --max-nfev 5 --name liveopt-apx-wl550-livemtf

# 从 421c 出发的 shape-only 优化（保持 clear apertures/EPD/stop；centroid）
& $py experiments\optimizer\optimize_live_mtf.py `
    --seed experiments\stop-aperture\candidates\ep4148478b1-emb5-liveopt-beamap.json `
    --varset a468_sel --fields 0,0.3,0.5,0.8 --mtf-grid 16 --axis-grid 32 `
    --axis-margin 0.002 --strategy centroid --wavelength 0.55 --geo-scale 0.0005 `
    --max-nfev 5 --onaxis-weight 20 --name beamap-shape-wl550-livemtf

# 基线表
& $py experiments\optimizer\summarize.py
```

注意：`--robust-asphere` 使用本目录 `robust_intersection.py`；不加时是引擎默认 standard EvenAsphere solver，两者高视场差异很大，日志也分别保留。`live_mtf` 的 grid 16 结果不能替代 grid 32 验收；本报告中最终候选的数字均为 32×32。

---

## 7. 文件索引

| 文件 | 用途 |
|---|---|
| `opt_core.py` | optic 构建、stop-surface aimer、live/clear/trace 指标、masked MTF、OPD |
| `robust_intersection.py` | 向量化 robust even-asphere intersection fallback |
| `optimize_seed.py` | scipy least_squares 优化器、变量集、merit、候选/日志保存 |
| `optimize_live_mtf.py` | 以 modeling `live_mtf.py` 为 merit 的 bounded 优化器（engine robust aimer + robust solver） |
| `validate_candidate.py` | 550/588 dual-wavelength standalone + engine 验证 |
| `summarize.py` | 多候选 550/588 汇总（live/strict/coverage） |
| `eval_live_mtf.py` | 用 modeling `live_mtf.py` 验证；可选 stop aimer / engine robust aimer、robust/standard solver |
| `aimer_compare.py` | paraxial/robust/iterative/stop-surface aimer 对比 |
| `repair_apertures.py` | clear semi-diameter 修复/扩大实验；`liveopt-aperture-expanded.json` 由其实施（7p-seed repair 会超 TTL） |
| `diagnose.py` | 初始 seed 的 engine 路径/NaN 诊断 |
| `candidates/ep2opt2-wl550-mtf-import.json` | 本 agent 导入候选（ID 55148a548e964705） |
| `logs/live_mtf_421c_validate.json` | 421c beamap 的 550/588、centroid/chief_ray、engine robust aimer + robust solver 复核 |
| `candidates/beamap-shape-wl550-livemtf.json` | 从 421c 出发的 shape-only 运行结果（若完成；见日志） |
| `logs/beamap-shape-wl550-livemtf.log.json` | 421c shape-only 优化日志 |
| `candidates/liveopt-aperture-expanded.json` | liveopt + 选择性 clear-aperture 扩大；0.8F fill 0.808，MTF 0.262/0.130（已改口径，可计分但仍远离目标） |
| `candidates/ep5opt2-wl550-mtf-a468sel.json` | 从 EP5-opt2 的 550 nm 15 变量全四视场优化；0F 0.812，未导入 |
| `candidates/liveopt-shape035-wl550-livemtf.json`, `liveopt-apx-wl550-livemtf.json` | live_mtf merit 的 liveopt 系运行（shape-only 0/0.3/0.5 / aperture-expanded 0/0.3/0.5/0.8）；两者均因 0F 跌破 0.83 未导入 |
| `candidates/liveopt-shape035-axis32-wl550-livemtf.json` | axis-grid-32 保护的 liveopt shape-only 运行；0F 0.833 保住，但 .5F S 未改善，未导入 |
| `candidates/emb5-mtf0-asp16.json`, `emb5-mtf0-curvasp.json`, `usex3-mtf0-asp16.json` | 其他 EP/US 优化候选 |
| `candidates/ep2opt2-wl550-mtf-highA.json` | A18–A30 变量实验 |
| `candidates/curv_a4-low.json`, `a46-low.json`, `curv-low.json`, ... | 7p-seed 方法探索候选 |
| `logs/aimer_compare.json` | aimer 对比完整数据 |
| `logs/summary.json`, `logs/summary_table.txt` | 基线/候选 550/588 汇总 |
| `logs/live_mtf_engine_robust_compare.json` | engine robust aimer + robust solver 下 liveopt/EP2/本候选/EP5 的 550/588 live_mtf 对照 |
| `logs/live_mtf_liveopt_aperture_expanded.json` | liveopt-aperture-expanded 的 550/588 live_mtf 验证 |
| `logs/live_mtf_liveopt_ep5new.json` | liveopt、liveopt-hf、ep5opt2-wl550 候选的 550/588 live_mtf 验证 |
| `logs/live_mtf_ep2opt2_candidates.json` | modeling live_mtf 与 stop-aimer optic 的验证（EP2-opt2、EP5-opt2、本候选） |
| `logs/ep2opt2-wl550-mtf-import.validate.json` | 导入候选双波长验证 + engine 默认路径错误 |
| `logs/ep2opt2-wl550-mtf.log.json` | 本 agent 导入候选优化日志（merit、变量、105 evals、双波长最终评估） |
| `logs/ep2opt2-wl550-mtf-highA.log.json` | A18–A30 实验日志 |
| `logs/*.log.json` | 其余优化/基线运行日志 |

---

## 8. 最终结论

- 我们交付了一个独立、可复现的 7P 优化器与评估器，并修正/隔离了四类会误导优化的工具问题：stop-plane aiming、EvenAsphere Newton-seed 数值失败、aperture-only-intensity（裁掉 ray 仍传播）与 finite-ray spot/MTF 口径；同时修正了本 agent 早期“direct stop-surface aimer 在所有视场更精确”的错误认识——它在高视场与 engine robust aimer 的 ray subset 不一致，liveopt 后续统一使用 engine robust aimer。
- 团队 current best 是 stop-aperture 的 **421c beamap**（ID `421c95467ae64df1`，tag `search-stop-ep5-liveopt-beamap`）：550 nm（centroid，engine robust aimer + robust solver）0F 0.835（达到 0.83）、0.3F 0.729/0.662（fill 0.986）、0.5F 0.754/0.705（fill 0.873）、0.8F 0.484/0.479（fill 0.808）；588 nm 0F 0.774、0.3F 0.742/0.659、0.5F 0.763/0.684、0.8F 0.548/0.485。它仍未达到 0.3F 0.79 和 0.8F 0.66，0.5F T 也差 0.015。前一版最佳 liveopt（ID `03974795be9a4935`）是 421c 的面型来源；本 agent 导入的 EP2-opt2 系研究种子（ID `55148a548e964705`，tag `search-opt-ep2opt2-wl550-mtf`）只是 EP2 备选，主目标明显低于 421c。
- 用 robust solver + live_mtf 复算，liveopt 0.8F（chief_ray）为 fill 0.227、0.505/0.216（shape-only，not-scored）；421c 通过 beam-sized clear aperture 使 0.8F（centroid）fill 0.808、0.484/0.479，但 chief_ray 下仍是 0.262/0.130。**0.8F 的数值对 centroid/chief_ray 极度敏感，必须写明 strategy 和 fill；无论哪种口径都离 0.66 有显著 gap。** 物理瓶颈是真实离轴像差与部分 fill 的组合，不是单纯 asphere 可解决。
- 以 modeling live_mtf 为 merit 的 bounded 运行均没有净改善：liveopt 的 shape-only `liveopt-shape035` 最终 0F 0.828、0.3F 0.730/0.678、0.5F 0.741/0.715；apx 版最终 0F 0.820、0.3F 0.732/0.663、0.5F 0.769/0.707、0.8F（chief_ray）0.257/0.203；axis-grid-32 保护的 `liveopt-shape035-axis32` 最终 0F 0.833、0.3F 0.728/0.670、0.5F 0.744/0.720（axis 保住但 .5F S 仍未改善）。从 421c beamap 出发的 `beamap-shape-wl550-livemtf` 最终 550 nm centroid 0F 0.831、0.3F 0.726/0.655、0.5F 0.762/0.685、0.8F 0.512/0.472（fill 0.805）；588 nm 0F 0.780、0.3F 0.746/0.657、0.5F 0.773/0.666、0.8F 0.576/0.472（fill 0.800）；仅部分 S 改善、T/0F 退步，min_gap 保持 0.0200001。因此**没有从 421c/ liveopt 得到可导入的净改善**，当前最佳仍是 421c（ID `421c95467ae64df1`，tag `search-stop-ep5-liveopt-beamap`）。
- 所有代码、日志与候选都在 `experiments/optimizer/`；没有修改 `engine/`、`ui/`、`examples/7p-target.json` 或任何 seed；未重启服务。当前已导入的相关种子：stop-aperture 的 `421c95467ae64df1`、EP agent 的 `03974795be9a4935`、本 agent 的 `55148a548e964705`（仅 EP2 系备选）。
