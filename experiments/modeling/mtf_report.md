# 7P 候选的 Valid-Pupil / Vignetting-Aware MTF 报告（125 lp/mm）

日期：2026-12-15
范围：EP4148478B1 Emb2/Emb5 anchor、US11635587B2 Ex3 field08、web-seeds 最新候选；附加 EP2-opt2、EP5-opt2、US Ex3 bfpolish 做验证/敏感性。
约束：只修改 `experiments/modeling/`；未改目标、`engine/`、`ui/`；未导入候选、未重启服务。

## 0. 结论摘要

1. **实现了真正的有效 pupil MTF（`live_mtf.py`）**：用 image 面 `intensity>0` 的 live ray 形成有效 pupil mask；对 live 样本做 **intensity 加权 Zernike 波前拟合**；OTF 的两臂都施加有效 pupil mask；在 125 lp/mm 处给出 S/T。默认 32×32 uniform pupil 网格（740 个圆内样本），robust aiming。报告 `pupil_fill`、`NA_eff = NA_nom * sqrt(pupil_fill)`、拟合残差/条件数，并区分参考方式。
2. **方法验证通过**：
   - EP2-opt2 轴上：550 nm 0.83847（已知 0.8385），588 nm 0.81633（已知 0.8163）。
   - US Ex3 field08 轴上：550 nm 0.82363（已知 0.8236），588 nm 0.78693（已知 0.7869）。
   - 当 `pupil_fill=1` 时，有效 pupil MTF 与标准 SampledMTF 完全一致；`fill<1` 时标准方法把 dead ray 计入 Zernike 拟合而偏离，live 方法给出更合理的值（例如 standard solver 下 US Ex3 0.8F/588：standard 0.0592/0.1888 vs live 0.0278/0.2018；web-seeds 0.8F/588：standard 0.0043/0.0398 vs live 0.0292/0.0469）。
3. **波长口径必须显式定义。** 588 nm 是 d-line 参考（专利 nd/vd、参考波长 587.6 nm），550 nm 是原 README 演示的单色波长；两者不可互换。对 F/1.85、125 lp/mm，圆形 pupil 的理论衍射极限（NA=0.5/1.85=0.27027）为：486 nm 0.85721、550 nm 0.83850、**588 nm 0.82741**、656 nm 0.80759。**轴上目标 0.83 在 d-line 588 nm 即使零像差也达不到（0.82741 < 0.83）**；它在 550 nm 可行（0.83850），在 486 nm 可行（0.85721），在 656 nm 不可行（0.80759）。如果目标谱线定义为 F/d/C，轴上 0.83 阈值与 d/C 衍射极限冲突；如果目标是 550 nm demo，则必须写明 550。不能把 550 nm 的达标说成全谱达标。
4. **0.8F 更新（robust intersection，2026-12-15）：** 标准 EvenAsphere base-conic Newton 在强非球面高视场会给出假 NaN。用 optimizer 的向量化 robust intersection + stop-surface aimer 重新评估后：
   - **EP2/EP5 anchor 与 opt2：标准 solver 下 chief_ray 无法形成 wavefront；标准 solver 的 centroid fallback live fill / trace-valid 分别仅 0.143/0.116/0.249/0.262。** 这正是以前被误读为“fill=0/不可评分”的原因。robust 后 trace-valid 0.951/0.951/0.819/0.819，**live fill 0.303/0.289/0.297/0.295**（NA_eff≈0.147–0.149），chief_ray 可评分；550 nm live MTF S/T = 0.121/0.196（EP2 anchor）、**0.355/0.321（EP2-opt2）**、0.025/0.160（EP5 anchor）、0.510/0.184（EP5-opt2）；588 nm 分别为 0.098/0.190、0.350/0.319、0.065/0.155、0.527/0.184。**仍远低于 0.66；可评分不等于达标。** EP2-opt2 的 0.355/0.321@550 与 optimizer 报告一致。
   - **US Ex3 / web CN：标准与 robust 的 chief_ray 都有效。** US Ex3：标准 fill 0.457、MTF 0.062/0.202（550）/0.028/0.202（588）；robust fill 0.395、MTF 0.112/0.126（550）/0.105/0.104（588）。web CN：标准 fill 0.878、MTF 0.014/0.033、0.029/0.047；robust fill 0.881（trace-valid 1.000）、MTF 0.013/0.035、0.031/0.047。仍远低于 0.66。
   - **结论：** 0.8F 对 EP 候选不再是“fill=0/不可评分”，而是“robust 后 live fill≈0.29–0.30、可评分但 MTF 仍远低”；不再用标准 solver 的 0.8F 假 NaN 作不可评分依据。robust 后 EP5 仍有 trace-valid≈0.82（约 18% ray 仍无交点），不要把这部分残留失败混同为纯 vignetting。固定像面比较用 chief_ray；robust 下 centroid/best_fit 仍会重取参考球/重对焦（如 EP2 anchor 588：chief 0.098/0.190、centroid 0.007/0.233、best_fit 0.672/0.344），不能当 target metric。
5. **候选筛选结论（125 lp/mm）：** 没有候选在 550 或 588 nm 同时通过轴上 0.83 与 0.3/0.5/0.8F 目标。EP5-opt2 最接近：0.3F 588 0.724/0.622（目标 0.79）、0.5F 0.660/0.710（目标 0.72，S 未到）、0.7F 0.553/0.309、0.8F robust 0.527/0.184（588）/0.510/0.184（550）；但它轴上 550/588 也只有 0.8207/0.7841，未过 0.83。EP2-opt2 是唯一在某一波长（550 nm）过轴上 0.83 的候选（0.83847），但 0.3F 仅 0.539/0.509、0.5F 0.408/0.420，0.8F robust 0.355/0.321（550）/0.350/0.319（588），且 486/588/656 轴上均低于 0.83。US Ex3、web-seeds、两个 anchor 均不达标。**不要把单一波长/单一 field 的通过当作整体通过，也不要用标准 solver 的 0.8F fill=0 判断不可评分。**

## 1. 方法与定义（`live_mtf.py`）

- **按当前 IR 原样评估**：所有候选均使用 `experiments/` 中的 engine IR（`stop_surface=1`、内部 stop 用 clear semi-diameter 近似、IR filter 以 air-equivalent back focus 省略）；没有重建 faithful 的 ST/S1/S2/filter 三 stop 模型。因此这些 MTF 反映这些 search IR 的性能，不等同于专利三 stop+filter 系统的绝对性能；比较候选时应保持同一 IR 口径。
- **solver / aimer 两套口径**：`standard_engine` = engine build + engine robust aimer + 标准 EvenAsphere Newton（不装 fallback）；`robust_stop` = optimizer 的 stop-surface aimer + `experiments/optimizer/robust_intersection.py` 的向量化 base-conic fallback。`live_mtf.py` 通过 `robust_intersection=True, stop_aimer=True` 支持它。0.0–0.7F 主表仍用 standard_engine；**0.8F 主表已全部更新为 robust_stop**；完整 standard/robust 对比在 `live_mtf_robust_0p8.json`。
- **注意**：本轮 robust 重新评估聚焦 0.8F；0.0–0.7F 表仍是 standard_engine，可能同样存在少量假 NaN（0.5–0.7F 的 fill 已较高，但最终筛选/优化应全 field 使用 robust_stop，而不是只修 0.8F）。
- **采样**：`UniformDistribution` 32×32，裁剪到单位圆内 740 个样本（与 engine 的 `SampledMTF num_rays=32` 同网格）。标准 solver 用 engine robust aiming；robust_stop 用 optimizer stop-surface aimer。
- **live mask 与 trace-valid**：`trace_valid` = 所有表面快照 x/y 都有限（数值上追得下去）；`live` = trace_valid 且 image 面 `intensity>0`。`pupil_fill = n_live / 740`。**trace-valid 高但 live 低 = 真实 vignetting；trace-valid 低/chief-ray 失效可能是标准 solver 的假 NaN。** 0.8F 的对比同时报告两者。
- **波前**：使用 Optiland `Wavefront` 计算 OPD；主结果为 `strategy='chief_ray'`（保持固定像面参考，最接近 target 的定义）。若 chief ray 被裁，该 field 标记为 n/a；但**标准 solver 可能造成“假 chief-ray 失效”，必须用 robust 结果确认**。`centroid`/`best_fit` 会重新取参考球/重新对焦，**不是** fixed-image-plane target metric，只作敏感性/诊断。
- **加权 Zernike**：用 37 项 Fringe Zernike 基（在 live 样本不足时降阶；高阶病态由 `zernike_condition` 报告），权重 = image intensity，加权最小二乘拟合 live OPD。报告 `fit_residual_rms_waves`、`zernike_condition`。
- **有效 OTF**：在 125 lp/mm 处按 Optiland 的 `delta_norm = xpl * lambda * f / (xpd/2)` 取 pupil shift；对 P1 使用实测 OPD/amplitude，对 P2 使用拟合 OPD 和由实测 amp 网格插值出的有效 mask；OTF 归一化为 `sum(intensity_live)`。这就是 **live-pupil / effective-pupil MTF**。
- **NA**：`NA_nom = 0.5/FNO`；`NA_eff = NA_nom * sqrt(pupil_fill)`（面积等效）。这是面积定义，不是光线 RMS NA。
- **不是 full-NA MTF**：当 `pupil_fill<1` 时，pupil 被有效口径裁成非完整/非对称形状，MTF 会因衍射支撑变小、视场像差/离焦而改变。`fill≈1`（轴上，及部分 0.3F）时与 full-pupil 基本等价；`fill<1` 时只能作为 effective-pupil MTF，**不能直接与全 NA target 比较**。`centroid`/`best_fit` 由于重新参考球/对焦，更不能与固定像面 target 对比，只能用于诊断重 vignetting 下结果是否稳定。
- **`diffraction S/T` 列**：同一 live mask、零 OPD 的采样衍射 MTF，用于判断“降 NA 的衍射”与“像差/离焦”各占多少。采样网格相对连续解析值有少量偏置；绝对衍射极限请用第 2 节的解析值。

## 2. 验证与波长/衍射极限

### 2.1 与已知数值的验证（轴上，chief_ray，fill=1.0，125 lp/mm）

| Candidate | 550 nm live MTF | 已知值（engine） | 588 nm live MTF | 已知值（engine） |
|---|---:|---:|---:|---:|
| EP2-opt2 | 0.83847 | 0.8385 | 0.81633 | 0.8163 |
| US Ex3 field08 | 0.82363 | 0.8236 | 0.78693 | 0.7869 |

轴上 fill=1，live-pupil MTF 与 engine 的 full-pupil MTF 一致，验证了实现。

### 2.2 标准 SampledMTF vs live-pupil MTF（standard_engine solver，fill<1，588 nm）

| Candidate/field | fill | standard SampledMTF S/T | live S/T |
|---|---:|---|---|
| US Ex3 0.3F | 1.000 | 0.5831/0.2635 | 0.5831/0.2635 |
| US Ex3 0.5F | 0.957 | 0.2727/0.1335 | 0.2924/0.1415 |
| US Ex3 0.8F | 0.457 | 0.0592/0.1888 | 0.0278/0.2018 |
| web-latest 0.3F | 1.000 | 0.4646/0.4940 | 0.4646/0.4940 |
| web-latest 0.5F | 0.986 | 0.2323/0.0976 | 0.2453/0.1093 |
| web-latest 0.8F | 0.878 | 0.0043/0.0398 | 0.0292/0.0469 |

fill=1 时完全一致；fill<1 时 standard 把 dead ray 纳入拟合，结果与 live 不同（0.8F 时尤其明显）。因此重 vignetting 场应使用 live-pupil 结果，且报告 fill/NA_eff；standard SampledMTF 的数值不宜单独用于筛选。

### 2.2b 0.8F 的 robust intersection 验证

- EP2-opt2 0.8F / 550 nm：robust_stop live fill 0.289、trace-valid 0.951、live MTF 0.355/0.321，与 optimizer 报告值一致。
- EP2 anchor 0.8F：标准 solver 的 trace-valid 0.143（且 chief_ray 失效）→ robust_stop trace-valid 0.951、live fill 0.303、chief_ray 有效。optimizer 报告的 0.165→0.978 与这里的 0.143→0.951 方向一致；数值差异来自采样网格/定义/aimer 细节，不改变“标准 solver 假 NaN”的结论。
- 标准 solver 在 0.8F 的 `standard SampledMTF vs live` 表仍反映“旧 solver”下的 dead-ray 偏差；robust 后的 0.8F 结果以第 4 节和 `live_mtf_robust_0p8.json` 为准。

### 2.3 解析衍射极限（F/1.85，125 lp/mm，圆形 pupil）

`NA = 0.5/1.85 = 0.27027`；截止频率 `f_c=2 NA/λ`；`MTF(ν)=(2/π)(acos ν - ν sqrt(1-ν²))`，`ν=125/f_c`。

| 波长 | f_c (lp/mm) | 衍射极限 MTF @125 | 轴上目标 0.83 |
|---|---:|---:|---|
| 486 nm (F) | 1112.22 | 0.85721 | 可行 |
| 550 nm (README demo) | 982.80 | 0.83850 | 可行，余量小 |
| 588 nm (d-line) | 919.29 | **0.82741** | **不可行（上限<0.83）** |
| 656 nm (C) | 823.99 | 0.80759 | **不可行** |

**d-line 参考 = 588 nm（严格 587.56 nm）**；550 nm 是原 README 的单色演示。上表说明：如果目标 MTF 用 550 nm 校准，0.83 是可行的；如果要在 d-line 588 做同样比较，0.83 在 F/1.85/125 lp/mm 下连无像差的圆形 pupil 都达不到。请勿把 550 的通过等同于 d-line/全谱通过。若目标是 F/d/C 多波长，需要重新定义轴上阈值（或改用多色/最差波长指标）。

### 2.4 轴上 4 波长 live-pupil MTF（chief_ray，fill=1.0，125 lp/mm）

| Candidate | 486 nm | 550 nm | 588 nm (d-line) | 656 nm |
|---|---:|---:|---:|---:|
| EP Emb2 anchor | 0.85547 | 0.71462 | 0.72927 | 0.73699 |
| EP Emb5 anchor | 0.82811 | 0.68357 | 0.70848 | 0.64304 |
| US Ex3 field08 seed | 0.48824 | 0.82363 | 0.78693 | 0.73334 |
| web-seeds latest | 0.51025 | 0.60870 | 0.59400 | 0.44579 |
| EP Emb2 opt2 | 0.70115 | 0.83847 | 0.81633 | 0.64694 |
| EP Emb5 opt2 | 0.80990 | 0.82068 | 0.78407 | 0.52954 |
| US Ex3 bfpolish | n/a | 0.13091 | 0.12739 | n/a |

要点：EP2-opt2 只在 550 nm 过 0.83；在 486 nm 仅 0.701、588 nm 0.816、656 nm 0.647，说明“550 nm 达标”不等于多波长达标。US Ex3 在 486 nm 特别差（0.488），在 588 也低于 0.83。EP2/EP5 anchor 在 486 nm 有较高轴上 MTF（0.855/0.828），但 550/588 明显低于目标，且视场更差；这也说明设计有强烈色差，单波长优化/比较不可靠。

## 3. 主结果（chief_ray live-pupil MTF @125 lp/mm）

注：表中 `fill` 为 32×32 圆内样本的 live 比例；`NA_eff` 为面积定义；`diffraction S/T` 为同 live pupil、零 OPD 的采样诊断。**0.0–0.7F 行为标准 engine solver 结果；0.8F 行已全部更新为 robust_stop solver（optimizer stop-surface aimer + 向量化 robust intersection）结果。** 0.8F 的“不可评分”只应在 robust solver 下仍无法形成 chief_ray wavefront 时使用；标准 solver 的 chief_ray 假失效不作为依据。目标阈值：0.83（0F）、0.79（0.3F）、0.72（0.5F）、0.66（0.8F）；0.7F 无目标，列出供趋势。以下都是 **effective-pupil MTF**，不是 full-NA MTF；fill<1 的字段请结合 NA_eff 解读。

### 3.1 550 nm

| Candidate | field | fill | NA_eff | MTF S/T | diffraction S/T | fit residual (waves) |
|---|---:|---:|---:|---|---|---:|
| EP Emb2 anchor | 0.0 | 1.000 | 0.270 | 0.715/0.715 | 0.846/0.846 | 0.005 |
| EP Emb2 anchor | 0.3 | 1.000 | 0.270 | 0.349/0.274 | 0.846/0.846 | 0.011 |
| EP Emb2 anchor | 0.5 | 0.973 | 0.267 | 0.163/0.191 | 0.839/0.833 | 0.017 |
| EP Emb2 anchor | 0.7 | 0.930 | 0.261 | 0.131/0.113 | 0.837/0.826 | 0.013 |
| EP Emb2 anchor | 0.8 | 0.303 | 0.149 | 0.121/0.196 | 0.732/0.491 | 0.009 |
| EP Emb5 anchor | 0.0 | 1.000 | 0.271 | 0.684/0.684 | 0.846/0.846 | 0.005 |
| EP Emb5 anchor | 0.3 | 1.000 | 0.271 | 0.455/0.327 | 0.846/0.846 | 0.021 |
| EP Emb5 anchor | 0.5 | 0.973 | 0.267 | 0.171/0.125 | 0.839/0.833 | 0.024 |
| EP Emb5 anchor | 0.7 | 0.930 | 0.261 | 0.163/0.188 | 0.837/0.826 | 0.022 |
| EP Emb5 anchor | 0.8 | 0.297 | 0.148 | 0.025/0.160 | 0.645/0.427 | 0.017 |
| US Ex3 field08 seed | 0.0 | 1.000 | 0.270 | 0.824/0.824 | 0.846/0.846 | 0.003 |
| US Ex3 field08 seed | 0.3 | 1.000 | 0.270 | 0.603/0.244 | 0.846/0.846 | 0.012 |
| US Ex3 field08 seed | 0.5 | 0.957 | 0.264 | 0.264/0.153 | 0.836/0.831 | 0.014 |
| US Ex3 field08 seed | 0.7 | 0.862 | 0.251 | 0.326/0.126 | 0.837/0.812 | 0.013 |
| US Ex3 field08 seed | 0.8 | 0.395 | 0.170 | 0.112/0.126 | 0.610/0.473 | 0.008 |
| web-seeds latest | 0.0 | 1.000 | 0.270 | 0.609/0.609 | 0.849/0.849 | 0.005 |
| web-seeds latest | 0.3 | 1.000 | 0.270 | 0.446/0.484 | 0.849/0.849 | 0.018 |
| web-seeds latest | 0.5 | 0.986 | 0.269 | 0.230/0.110 | 0.836/0.836 | 0.018 |
| web-seeds latest | 0.7 | 0.938 | 0.262 | 0.076/0.075 | 0.839/0.827 | 0.022 |
| web-seeds latest | 0.8 | 0.881 | 0.254 | 0.013/0.035 | 0.840/0.816 | 0.026 |

### 3.2 588 nm (d-line)

| Candidate | field | fill | NA_eff | MTF S/T | diffraction S/T | fit residual (waves) |
|---|---:|---:|---:|---|---|---:|
| EP Emb2 anchor | 0.0 | 1.000 | 0.270 | 0.729/0.729 | 0.832/0.832 | 0.004 |
| EP Emb2 anchor | 0.3 | 0.997 | 0.270 | 0.408/0.316 | 0.833/0.832 | 0.010 |
| EP Emb2 anchor | 0.5 | 0.973 | 0.267 | 0.197/0.196 | 0.835/0.828 | 0.016 |
| EP Emb2 anchor | 0.7 | 0.930 | 0.261 | 0.151/0.112 | 0.834/0.820 | 0.012 |
| EP Emb2 anchor | 0.8 | 0.303 | 0.149 | 0.098/0.190 | 0.728/0.482 | 0.008 |
| EP Emb5 anchor | 0.0 | 1.000 | 0.271 | 0.708/0.708 | 0.832/0.832 | 0.004 |
| EP Emb5 anchor | 0.3 | 1.000 | 0.271 | 0.566/0.376 | 0.832/0.832 | 0.019 |
| EP Emb5 anchor | 0.5 | 0.973 | 0.267 | 0.263/0.106 | 0.835/0.828 | 0.022 |
| EP Emb5 anchor | 0.7 | 0.930 | 0.261 | 0.200/0.182 | 0.834/0.820 | 0.020 |
| EP Emb5 anchor | 0.8 | 0.295 | 0.147 | 0.065/0.155 | 0.638/0.422 | 0.015 |
| US Ex3 field08 seed | 0.0 | 1.000 | 0.270 | 0.787/0.787 | 0.832/0.832 | 0.003 |
| US Ex3 field08 seed | 0.3 | 1.000 | 0.270 | 0.583/0.263 | 0.832/0.832 | 0.011 |
| US Ex3 field08 seed | 0.5 | 0.957 | 0.264 | 0.292/0.142 | 0.832/0.825 | 0.013 |
| US Ex3 field08 seed | 0.7 | 0.862 | 0.251 | 0.336/0.142 | 0.834/0.806 | 0.012 |
| US Ex3 field08 seed | 0.8 | 0.395 | 0.170 | 0.105/0.104 | 0.603/0.459 | 0.008 |
| web-seeds latest | 0.0 | 1.000 | 0.270 | 0.594/0.594 | 0.832/0.832 | 0.005 |
| web-seeds latest | 0.3 | 1.000 | 0.270 | 0.465/0.494 | 0.832/0.832 | 0.017 |
| web-seeds latest | 0.5 | 0.986 | 0.269 | 0.245/0.109 | 0.832/0.830 | 0.017 |
| web-seeds latest | 0.7 | 0.938 | 0.262 | 0.077/0.073 | 0.836/0.821 | 0.020 |
| web-seeds latest | 0.8 | 0.881 | 0.254 | 0.031/0.047 | 0.837/0.810 | 0.024 |

解读：
- **fill≈1 的字段**（EP anchor 的 0F/0.3F 等）与 full-pupil MTF 基本等价（已验证）；但即使如此，EP anchor 0.3F 的 S/T 也仅 0.408/0.316（588），远低于 0.79，属于真实的像差不足，不是 vignetting。
- **0.5F/0.7F** 的 fill 仍较高（EP anchor 0.973/0.930；US 0.957/0.862；web 0.986/0.938），但 live MTF 仍低；这是像差/离焦主导，不是有效 NA 下降能解释的。
- **0.8F（robust_stop）**：EP2 anchor / EP2-opt2 / EP5 anchor / EP5-opt2 的 live fill 分别为 0.303/0.289/0.297/0.295，NA_eff 0.149/0.146/0.148/0.147；同 pupil 衍射 S/T 在 550 nm 为 0.732/0.491、0.720/0.486、0.645/0.427、0.642/0.431，而 live MTF 仅 0.121/0.196、0.355/0.321、0.025/0.160、0.510/0.184。低值主要是像差/离焦 + 有效 pupil 缩减，而不是单纯 NA。标准 solver 下这些 0.8F 因假 NaN 无法评分；robust 后可评分但仍远低于 0.66。
- **US Ex3 / web CN 0.8F**：robust 后 US Ex3 fill 0.395、NA_eff 0.170，live MTF 0.112/0.126（550）/0.105/0.104（588），同 pupil 衍射 0.610/0.473、0.603/0.459；web fill 0.881、NA_eff 0.254，live MTF 0.013/0.035、0.031/0.047，同 pupil 衍射 0.840/0.816、0.837/0.810。两者都远低于 0.66；web 整体在 0.3–0.8F 一直很差。

## 4. 0.8F 专项：robust intersection 更新（标准 solver 假 NaN vs 真实 fill）

### 4.1 标准 solver vs robust solver（0.8F，125 lp/mm）

| Candidate | wl (µm) | standard trace-valid / chief | robust trace-valid | robust live fill | NA_eff | robust chief MTF S/T |
|---|---:|---|---:|---:|---:|---|
| EP2 anchor | 0.55 | 0.143; chief ERR (centroid fill 0.143) | 0.951 | 0.303 | 0.149 | 0.121/0.196 |
| EP2 anchor | 0.588 | 0.143; chief ERR (centroid fill 0.143) | 0.949 | 0.303 | 0.149 | 0.098/0.190 |
| EP2-opt2 | 0.55 | 0.116; chief ERR (centroid fill 0.116) | 0.951 | 0.289 | 0.146 | 0.355/0.321 |
| EP2-opt2 | 0.588 | 0.116; chief ERR (centroid fill 0.116) | 0.949 | 0.289 | 0.145 | 0.350/0.319 |
| EP5 anchor | 0.55 | 0.249; chief ERR (centroid fill 0.249) | 0.819 | 0.297 | 0.148 | 0.025/0.160 |
| EP5 anchor | 0.588 | 0.249; chief ERR (centroid fill 0.249) | 0.819 | 0.295 | 0.147 | 0.065/0.155 |
| EP5-opt2 | 0.55 | 0.262; chief ERR (centroid fill 0.262) | 0.819 | 0.295 | 0.147 | 0.510/0.184 |
| EP5-opt2 | 0.588 | 0.262; chief ERR (centroid fill 0.262) | 0.816 | 0.295 | 0.147 | 0.527/0.184 |
| US Ex3 field08 | 0.55 | 0.743; chief OK (fill 0.457) | 0.689 | 0.395 | 0.170 | 0.112/0.126 |
| US Ex3 field08 | 0.588 | 0.743; chief OK (fill 0.457) | 0.700 | 0.395 | 0.170 | 0.105/0.104 |
| web CN | 0.55 | 0.909; chief OK (fill 0.878) | 1.000 | 0.881 | 0.254 | 0.013/0.035 |
| web CN | 0.588 | 0.909; chief OK (fill 0.878) | 1.000 | 0.881 | 0.254 | 0.031/0.047 |
| US bfpolish | 0.55 | 0.743; chief OK (fill 0.457) | 0.689 | 0.395 | 0.170 | 0.555/0.296 |
| US bfpolish | 0.588 | 0.743; chief OK (fill 0.457) | 0.700 | 0.395 | 0.170 | 0.541/0.251 |

（standard 的 fill 为 centroid fallback 的 live fill；standard chief_ray 对所有 EP2/EP5 anchor/opt2 都无法形成 wavefront。标准 solver 下把 chief 不可用视为 fill=0 是导致旧结论“fill=0/不可评分”的原因，但实际是数值假 NaN。标准/稳健的完整对比、trace-valid 和衍射值见 `live_mtf_robust_0p8.json`。）

要点：
- **标准 solver 假 NaN 已确认**：EP2/EP5 anchor/opt2 的 0.8F 标准 trace-valid 只有 0.143/0.116/0.249/0.262，chief_ray 全部 FAIL；robust 后 trace-valid 0.951/0.951/0.819/0.819、chief_ray 全部可用。EP2 anchor 的 optimizer 口径为 0.165→0.978；我们在 32×32 uniform、全表面 x/y 有限口径下为 0.143→0.951（差异来自采样/aimer/定义），但“标准 solver 假 NaN”的结论一致。
- **真实 fill 不是 0**：robust 后 EP2/EP5 anchor/opt2 的 live fill 为 0.303/0.289/0.297/0.295，NA_eff≈0.145–0.149；这些是真实 clear-aperture/surface-domain vignetting 下的 live 比例。US Ex3 robust fill 0.395（标准 0.457），web 0.881（标准 0.878）。
- **0.8F 现在可评分，但仍不达标**：EP2-opt2 0.355/0.321@550 与 optimizer 报告一致；EP2 anchor 0.121/0.196@550、EP5-opt2 0.510/0.184@550、EP5 anchor 0.025/0.160@550 等均远低于 0.66。旧结论“EP anchor 0.8F 不可评分”只对标准 solver 成立，**不再成立**；正确表述是“robust 后可评分，但 MTF 仍低”。
- **US Ex3 / web 的 solver 差异**：两者标准/robust chief 都有效；robust 改变了 US Ex3 的 fill/MTF（0.457→0.395；550 nm 0.062/0.202→0.112/0.126），web 基本不变（0.878→0.881）。这不是假 NaN 修复，而是 robust first-root/aimer 改变了 ray 分支/有效采样；仍以 robust 为 preferred，但应报告两种结果的差异。
- **残留 trace-invalid**：EP5 robust trace-valid 只有 0.819（约 18% 样本仍无交点），不能把这部分全部当作真实 vignetting；live fill 已经排除了它们。EP2 anchor/opt2 0.95，US Ex3 0.69–0.70，web 1.00。

### 4.2 robust solver 的参考方式敏感性（588 nm）

| Candidate | chief_ray S/T | centroid S/T | best_fit S/T | fill | NA_eff | Zernike cond |
|---|---|---|---|---:|---:|---:|
| EP2 anchor | 0.098/0.190 | 0.007/0.233 | 0.672/0.344 | 0.303 | 0.149 | 8.8e4 |
| EP2-opt2 | 0.350/0.319 | 0.431/0.324 | 0.643/0.361 | 0.289 | 0.145 | 1.5e5 |
| EP5 anchor | 0.065/0.155 | 0.244/0.133 | 0.563/0.196 | 0.295 | 0.147 | 7.1e4 |
| EP5-opt2 | 0.527/0.184 | 0.451/0.164 | 0.480/0.167 | 0.295 | 0.147 | 7.1e4 |
| US Ex3 field08 | 0.105/0.104 | 0.331/0.140 | 0.529/0.236 | 0.395 | 0.170 | 1.3e4 |
| web CN | 0.031/0.047 | 0.018/0.065 | 0.519/0.130 | 0.881 | 0.254 | 1.5e2 |

结论：
- **固定像面用 chief_ray；centroid/best_fit 仍不能当 target 结果。** robust 后 best_fit 仍可把 EP2 anchor 588 S 从 chief 0.098 抬到 0.672（重取参考球/对焦），centroid 可降到 0.007；这些差异说明 0.8F 的 MTF 对参考球定义非常敏感。centroid/best_fit 只能作为“是否只是离焦”的诊断，不是 target-comparable。
- **0.8F 结果可信度**：EP anchor 现在 chief_ray 可评分，但 live fill 仅 ~0.30、Zernike cond 7e4–1.5e5，仍是 effective-pupil MTF；EP5 还残留 ~18% trace-invalid。不要把 0.8F 的 live MTF 当成 full-NA 或全 pupil 的最终性能；也不要用标准 solver 的假 NaN 结果来宣称不可评分。
- **标准 solver 的旧 0.8F 结论撤回**：以前报告中的“fill 0.143/0.249、chief ray 被裁、不可用于 target 判定”是标准 EvenAsphere base-conic Newton 的数值失败，不是专利/IR 的真实 vignetting。robust 后的真实 live fill ≈0.29–0.30，MTF 仍远低于 0.66——**目标判断不变，但物理原因更正确。**

## 5. 486/656 nm 补充（F/C 线）

注：本节 486/656 nm 表格是标准 engine solver 结果（未在本轮 robust 更新范围内）；EP anchor 的 0.8F `n/a` 是标准 solver 假 NaN，不应据此判断 robust 0.8F 不可评分。robust 0.8F 的完整统计在 550/588 nm 已完成（第 4 节）；若需要 F/C 线的 robust 0.8F，应按同一方法重跑。

### 5.1 目标视场（chief_ray，125 lp/mm）

| Candidate | wl nm | field | fill | NA_eff | MTF S/T | diffraction S/T |
|---|---:|---:|---:|---:|---|---|
| EP Emb2 anchor | 486 | 0.3 | 1.000 | 0.270 | 0.644/0.390 | 0.868/0.868 |
| EP Emb2 anchor | 486 | 0.5 | 0.973 | 0.267 | 0.326/0.256 | 0.839/0.833 |
| EP Emb2 anchor | 486 | 0.8 | n/a | n/a | n/a | n/a |
| EP Emb2 anchor | 656 | 0.3 | 0.997 | 0.270 | 0.608/0.434 | 0.797/0.797 |
| EP Emb2 anchor | 656 | 0.5 | 0.973 | 0.267 | 0.349/0.270 | 0.799/0.792 |
| EP Emb2 anchor | 656 | 0.8 | n/a | n/a | n/a | n/a |
| EP Emb5 anchor | 486 | 0.3 | 1.000 | 0.271 | 0.591/0.403 | 0.868/0.868 |
| EP Emb5 anchor | 486 | 0.5 | 0.976 | 0.267 | 0.372/0.264 | 0.870/0.864 |
| EP Emb5 anchor | 486 | 0.8 | n/a | n/a | n/a | n/a |
| EP Emb5 anchor | 656 | 0.3 | 1.000 | 0.271 | 0.732/0.547 | 0.819/0.819 |
| EP Emb5 anchor | 656 | 0.5 | 0.973 | 0.267 | 0.552/0.182 | 0.799/0.792 |
| EP Emb5 anchor | 656 | 0.8 | n/a | n/a | n/a | n/a |
| US Ex3 field08 seed | 486 | 0.3 | 1.000 | 0.270 | 0.574/0.323 | 0.868/0.868 |
| US Ex3 field08 seed | 486 | 0.5 | 0.957 | 0.264 | 0.225/0.214 | 0.836/0.831 |
| US Ex3 field08 seed | 486 | 0.8 | 0.459 | 0.183 | 0.595/0.422 | 0.782/0.647 |
| US Ex3 field08 seed | 656 | 0.3 | 1.000 | 0.270 | 0.610/0.392 | 0.819/0.819 |
| US Ex3 field08 seed | 656 | 0.5 | 0.957 | 0.264 | 0.337/0.182 | 0.797/0.788 |
| US Ex3 field08 seed | 656 | 0.8 | 0.457 | 0.182 | 0.181/0.181 | 0.737/0.556 |
| web-seeds latest | 486 | 0.3 | 1.000 | 0.270 | 0.436/0.487 | 0.868/0.868 |
| web-seeds latest | 486 | 0.5 | 0.986 | 0.269 | 0.319/0.136 | 0.867/0.866 |
| web-seeds latest | 486 | 0.8 | 0.878 | 0.253 | 0.027/0.043 | 0.872/0.849 |
| web-seeds latest | 656 | 0.3 | 1.000 | 0.270 | 0.452/0.495 | 0.819/0.819 |
| web-seeds latest | 656 | 0.5 | 0.986 | 0.269 | 0.356/0.150 | 0.795/0.795 |
| web-seeds latest | 656 | 0.8 | 0.878 | 0.253 | 0.008/0.060 | 0.800/0.769 |

补充：EP2-opt2 / EP5-opt2 / US bfpolish 的 486/656 在 0.3/0.5/0.8F 数据在 `live_mtf_spectral.json` 中；EP2-opt2 486 轴上 0.70115、656 0.64694；EP5-opt2 486 0.80990、656 0.52954。**486/656 结果也说明没有“全谱通过”的候选**：例如 EP2-opt2 在 550 nm 轴上 0.8385，但 486 nm 0.7012、588 nm 0.8163、656 nm 0.6469；US Ex3 在 486 nm 轴上 0.4882，明显比 550/588 差。不同候选的色差方向不同，因此不能用 550 nm demo 的通过代表 F/d/C 设计谱线的通过。

## 6. 附加候选（优化/back-focus polish，chief_ray）

| Candidate | wl nm | field | fill | NA_eff | MTF S/T |
|---|---:|---:|---:|---:|---|
| EP Emb2 opt2 | 550 | 0.0 | 1.000 | 0.270 | 0.838/0.838 |
| EP Emb2 opt2 | 550 | 0.3 | 1.000 | 0.270 | 0.539/0.509 |
| EP Emb2 opt2 | 550 | 0.5 | 0.973 | 0.267 | 0.408/0.420 |
| EP Emb2 opt2 | 550 | 0.7 | 0.930 | 0.261 | 0.435/0.404 |
| EP Emb2 opt2 | 550 | 0.8 | 0.289 | 0.146 | 0.355/0.321 |
| EP Emb2 opt2 | 588 | 0.0 | 1.000 | 0.270 | 0.816/0.816 |
| EP Emb2 opt2 | 588 | 0.3 | 0.997 | 0.270 | 0.555/0.507 |
| EP Emb2 opt2 | 588 | 0.5 | 0.973 | 0.267 | 0.426/0.432 |
| EP Emb2 opt2 | 588 | 0.7 | 0.930 | 0.261 | 0.459/0.440 |
| EP Emb2 opt2 | 588 | 0.8 | 0.289 | 0.145 | 0.350/0.319 |
| EP Emb5 opt2 | 550 | 0.0 | 1.000 | 0.271 | 0.821/0.821 |
| EP Emb5 opt2 | 550 | 0.3 | 1.000 | 0.271 | 0.718/0.619 |
| EP Emb5 opt2 | 550 | 0.5 | 0.973 | 0.267 | 0.654/0.727 |
| EP Emb5 opt2 | 550 | 0.7 | 0.930 | 0.261 | 0.515/0.288 |
| EP Emb5 opt2 | 550 | 0.8 | 0.295 | 0.147 | 0.510/0.184 |
| EP Emb5 opt2 | 588 | 0.0 | 1.000 | 0.271 | 0.784/0.784 |
| EP Emb5 opt2 | 588 | 0.3 | 1.000 | 0.271 | 0.724/0.622 |
| EP Emb5 opt2 | 588 | 0.5 | 0.973 | 0.267 | 0.660/0.710 |
| EP Emb5 opt2 | 588 | 0.7 | 0.930 | 0.261 | 0.553/0.309 |
| EP Emb5 opt2 | 588 | 0.8 | 0.295 | 0.147 | 0.527/0.184 |
| US Ex3 bfpolish | 550 | 0.0 | 1.000 | 0.270 | 0.131/0.131 |
| US Ex3 bfpolish | 550 | 0.3 | 1.000 | 0.270 | 0.248/0.561 |
| US Ex3 bfpolish | 550 | 0.5 | 0.957 | 0.264 | 0.410/0.282 |
| US Ex3 bfpolish | 550 | 0.7 | 0.862 | 0.251 | 0.549/0.341 |
| US Ex3 bfpolish | 550 | 0.8 | 0.395 | 0.170 | 0.555/0.296 |
| US Ex3 bfpolish | 588 | 0.0 | 1.000 | 0.270 | 0.127/0.127 |
| US Ex3 bfpolish | 588 | 0.3 | 1.000 | 0.270 | 0.232/0.568 |
| US Ex3 bfpolish | 588 | 0.5 | 0.957 | 0.264 | 0.406/0.305 |
| US Ex3 bfpolish | 588 | 0.7 | 0.862 | 0.251 | 0.556/0.382 |
| US Ex3 bfpolish | 588 | 0.8 | 0.395 | 0.170 | 0.541/0.251 |

（本表 0.8F 行为 robust_stop solver；0.0–0.7F 行为标准 engine solver。EP2-opt2/EP5-opt2 的 0.8F 已用 robust intersection 修复：live fill 0.289/0.295，chief_ray 可评分，MTF 仍远低于 0.66；US bfpolish 0.8F robust fill 0.395、NA_eff 0.170、MTF 0.555/0.296（550）/0.541/0.251（588）。）

解读：
- **EP5-opt2 是当前最接近的优化候选**：0.5F 588 的 T 0.710 接近目标 0.72，但 S 0.660 未到；0.3F 588 S/T 0.724/0.622 远低于 0.79；0.8F robust 0.527/0.184（588）/0.510/0.184（550），仍远低于 0.66。EP2-opt2 轴上 550 通过，但 0.3/0.5F 明显低，0.8F robust 0.355/0.321（550）/0.350/0.319（588），也远低于 0.66。
- **US bfpolish 是把轴上换边缘**：轴上 588 降到 0.127（550 0.131）；robust 0.8F 为 0.541/0.251（588）/0.555/0.296（550），仍低于 0.66（标准 solver 的 0.702/0.322 是未修 solver 的结果）。这说明后焦/场曲的调整不能全局解决，筛选/优化必须同时看轴上和边缘，不能用单个 field 的改善判断。目标轴上 0.83 在 588 不可达，0.8F 目标 0.66 仍远未达到。
- 这些附加结果说明：现在需要的不是再单纯追一个 field 的 MTF，而是同时约束 0.3/0.5/0.8F 的 like-for-like live-pupil MTF、波长（550/588 以及 F/d/C）、pupil fill/NA；否则优化会以牺牲其他 field/谱线为代价。

## 7. 筛选建议

1. **使用有效 pupil MTF + fill/NA_eff 进行筛选**：对 chief-ray live 的 field，使用 live-pupil MTF（pupil mask at both arms、intensity-weighted Zernike）；对 fill 很低的 field，不要只报 MTF，必须同时报 `pupil_fill` 与 `NA_eff`，并加 `effective_pupil=True` 标记，避免误认为 full-NA target pass。
2. **chief_ray 优先，centroid/best_fit 仅作 fallback/诊断**：chief_ray 保持固定像面；centroid/best_fit 会吸收离焦/场曲，能把 0.8F 的数值抬高或压低很多（EP2 anchor robust 588 S：chief 0.098 vs best_fit 0.672、centroid 0.007），不能作为 target metric。**标准 solver 的假 NaN 可能让 chief ray 看起来被裁；在标记 `not_scored` 前应先用 robust intersection + stop aimer 复核。** 复核后仍无 chief-ray wavefront 的 field 才标 `not_scored`，不要制造一个 full-NA 通过。
3. **波长必须显式**：报告必须写 550/588（及 486/656）；d-line 588 是参考，550 是 demo。轴上 0.83 在 588 对 F/1.85 不可达（解析上限 0.82741）。若目标按 F/d/C 评估，需重新审视轴上 0.83 阈值或改用多色/最差波长指标；不能把 550 nm 的通过说成所有波长通过。
4. **当前候选判断**：EP5-opt2 最接近，但未通过 0.3/0.5/0.8F 目标；EP2-opt2 只轴上 550 通过；US Ex3、web-seeds、EP anchors 均不通过。**robust 后 0.8F 对全部六类候选都可评分**：EP2/EP5 anchor/opt2 live fill 0.289–0.303、NA_eff 0.145–0.149，US Ex3 0.395/0.170，web 0.881/0.254；结果仍全部远低于 0.66。旧结论“EP anchors 0.8F chief 被裁/不可评分”只对标准 solver 成立，已撤回。
5. **建议引擎输出**：至少返回 `wavelength_um`、`pupil_fill`、`na_effective`、`reference_strategy`、`effective_pupil`、`mtf_sagittal/tangential`、`fit_residual`、`condition`、`qualified`/`not_scored_reason`。目标比较时显式检查 `pupil_fill` 和波长；不要把 `effective_pupil=True` 的 MTF 与 full-NA target 混为一谈。

## 8. 文件与复现

| 文件 | 内容 |
|---|---|
| `experiments/modeling/live_mtf.py` | 可复用 live-pupil MTF 模块；`live_mtf_field()`、`evaluate_candidate()`；模式/策略可配 |
| `experiments/modeling/live_mtf_results.json` | 主结果：EP2/EP5 anchor、US Ex3 field08 seed/bfpolish、web latest、EP2/EP5 opt2；550/588 nm；chief_ray/centroid/best_fit；fields 0/0.3/0.5/0.7/0.8。**0.0–0.7F 为 standard_engine；0.8F 行已更新为 robust_stop**，每行带 `solver` 字段 |
| `experiments/modeling/live_mtf_robust_0p8.json` | 0.8F 的 standard_engine vs robust_stop 完整对比（同一 32×32 网格、同字段/候选、双方 strategy 行、trace-valid 与 live fill） |
| `experiments/modeling/live_mtf_spectral.json` | 486/656 nm 结果（同样字段/候选） |
| `experiments/modeling/live_mtf_tables.md` | 550/588 nm、0.8F 敏感性、验证候选的 Markdown 表 |
| `experiments/modeling/live_mtf_spectral_tables.md` | 轴上 4 波长、486/656 目标字段 Markdown 表 |
| `experiments/modeling/mtf_report.md` | 本报告 |
| `experiments/modeling/eval_robust_0p8.py` | 0.8F standard vs robust 评估入口（写 `live_mtf_robust_0p8.json`）；`eval_robust_bfpolish_0p8.py` 追加 bfpolish |
| `experiments/modeling/merge_robust_results.py` | 将 robust 0.8F 行合并进 `live_mtf_results.json` 并加 solver 标记 |
| `experiments/modeling/test_live_mtf.py`, `test_live_opt2.py`, `compare_standard_live.py`, `anchor_metrics.py` 等 | 方法验证/诊断脚本 |

复现：

```powershell
$py = 'C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe'
& $py -W ignore experiments\modeling\live_mtf.py
& $py -W ignore experiments\modeling\live_mtf_spectral.py
& $py -W ignore experiments\modeling\eval_robust_0p8.py
& $py experiments\modeling\merge_robust_results.py
& $py experiments\modeling\make_mtf_tables.py
& $py experiments\modeling\make_spectral_tables.py
```

本次未修改 `engine/`、`target`、`ui/`，未导入新候选，未重启服务。报告结论仅基于上述候选/模型在目标 125 lp/mm、单色 550/588（及可选 486/656）下的可追迹结果；不代表制造/公差/全谱认证。
