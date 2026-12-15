# stop / clear-aperture 探索：EP Emb2/Emb5 近目标种子能否变成全视场可用

范围：在独立 Optiland 模型中系统改变 EP4148478B1 Emb2（anchor / opt2）与 Emb5 liveopt 的
前 stop 轴向位置、前 stop 直径、内部 stop S1/S2 位置/半径、各面 clear semi-diameter；
用 robust aiming 与 live-ray / live-pupil MTF 口径比较。**未修改** `engine/`、`ui/`、
`examples/`、目标文件，未重启 optical service。所有脚本/结果都在 `experiments/stop-aperture/`。

目标（固定，不改）：7P，EFL 5.52 mm，F/1.85，IH 5.16 mm，FOV 85°，TTL ≤ 7.0 mm，
MTF ≥ 0.83/0.79/0.72/0.66 @ 0/0.3/0.5/0.8F（125 lp/mm，pixel pitch 1.0 µm，
Ny/4）；参考波长 588 nm 口径；550 nm 作为 liveopt 优化口径。

## 0. 核心结论

1. **前 stop 轴向位置（0–1.5 mm）不改变轴上 MTF。** 轴上物方光束平行，stop 只要在 L1 前、
   不参与成像，移动它只改变离轴视场的 chief ray 和光束截面。faithful 模型（真实 filter、
   独立 ST 平面、S1/S2）在 offset=0 到 1.5 mm 的轴上 MTF@550 全是 0.77293–0.77299，
   @588 全是 0.77161–0.77164；engine-style IR（stop@L1、无 filter、air-equiv）@550=0.71465，
   @5876=0.72877。**0.729 与 0.771 的差来自 filter/air-equiv/stop-on-curved-L1 的 IR 约定，
   不是 stop 位置。** 因此靠移动 stop 无法把轴上 MTF 从 0.729 提到 0.83。
2. **当前 engine 的 0.8F 失败主要是非球面求交/求解 NaN，不是 clear aperture 裁切。**
   opt2 engine IR（无 robust first-root fallback）在 0.8F：live area 0.131（41/313，
   21×21 uniform），first_nan 在 L1f=S1 为 34 条、L6b=S12 为 238 条，first_clip 为空。
   只把 L1 semi 增到 1.90 mm、或全部 semi ×1.2、或增到 domain 上限，engine 0.8F live 仍是
   0.13（甚至更低，因为更多本来被裁的 ray 变成 NaN）；0.3/0.5F fill 可到约 1.0/0.999。
   所以**单靠按几何放大 clear semi 不能修好 engine 的 0.8F**，必须同时有 first-root 稳健求交
   （或等价的 ray termination）。
3. **在独立模型中启用 modeling/robust_trace 的 first-root fallback，并把 clear semi 按
   0/0.3/0.5/0.8F 的 live 光束包络设置为 geometry-valid 的值**后，0.8F live pupil 可以恢复：
   - opt2 + beam-sized semis（stop@L1，min gap 0.02 mm）：**0.8F fill 0.900**（32×32），
     0.3F fill 1.000，0.5F fill 0.957；NA_eff 0.257（0.8F，nominal 0.2703）；
     0.8F live RMS 约 9 µm。
   - 0.8F live-pupil MTF（centroid，125 lp/mm，S/T）：
     @550：**0.583/0.660**；@588：**0.611/0.666**。目标 0.66：**T 恰好达标，S 未达**。
   - 0.3/0.5F live-pupil MTF（S/T）：@550 0.558/0.509、0.455/0.455；
     @588 0.564/0.502、0.467/0.459——**仍远低于 0.79/0.72 目标**。
   - 轴上 MTF：@550 0.838（≥0.83）、@588 0.816（<0.83）。
4. **没有目标达标的 stop/aperture 设置。** stop/clear-aperture 可以把 0.8F 的 live pupil
   从“不可评分”恢复为约 90%（在正确 solver 下），但 0.3/0.5F 的像差水平不达标；
   0.8F build 的 S 向和 d-line 轴上 MTF 也不达标。这需要后续光学面优化，不是光阑问题。
5. **已导入** opt2 + beam-sized 口径的 14 面 IR 种子：ID `c41962765d714a7d`，
   tag `search-stop-ep2-opt2-beamap`。validate/geometry 通过，min gap 0.02 mm。
   注意：**当前 engine 无 fallback，仍无法评分该候选的 0.8F**（fill ~0.12）；
   它的收益要在 engine 支持稳健求交后才能体现在 0.8F。
6. **CN114721126A Emb2 对照**：见 §6。CN 在 engine 下已有 0.8F fill 0.885（无需
   fallback），但轴上 MTF 仅 ~0.61、0.8F live MTF @550 仅 0.003/0.054；瓶颈是像差，
   不是 stop/clear aperture。未为 CN 制作/导入候选。
7. **EP5 liveopt 对照**：见 §5（同口径 beam-sized + fallback 结果）。
   EP5 的 0.8F fill 恢复到 **0.80**（31×31 trace_metrics 0.801 / 32×32 live_mtf 0.808；
   robust fallback；engine 模式 0.292），0.3/0.5F fill 0.980/0.875；0.8F live-pupil MTF @550 为 **0.484/0.479**（低于 0.66），
   @588 为 0.548/0.485。0.3F 0.729/0.662、0.5F 0.754/0.705 @550，与 baseline 基本不退化
   （0.5F S 改善、T 略降）。已导入 ID `421c95467ae64df1`，tag
   `search-stop-ep5-liveopt-beamap`；仍不是目标达标候选。

## 1. 模型与指标口径

- 模型：`lab.py`（EP Emb2 patent 数据、可调 ST/S1/S2/clear semis/filter）、
  `lab_ir.py`（任意 14 面 engine-schema IR，可加 ST 平面、S1/S2 平面、semis）、
  `experiments/modeling/ep_model.py`（处方来源）、`experiments/modeling/robust_trace.py`
  （仅对独立模型安装 first-root fallback，不改 engine）。
- Aiming：**全部用 robust**。`--iterative` 在重 vignetting 视场会抛
  `Initial ray aiming guess produced NaNs`，不采用。
- 指标：
  - `strict`：所有发射 ray 在 image 面 finite；若同时 intensity>0 则 `strict_full_pupil`。
  - `live` / fill：image 面 finite 且 intensity>0（即从未被任何 stop/clear aperture 裁掉），
    在 21×21 或 32×32 uniform pupil 网格上统计；**被裁 ray 不计入**。
  - `live RMS`：仅 live ray 相对其质心的 RMS（µm），只做预筛。
  - `NA_eff = NA_nom * sqrt(fill)`，NA_nom=0.5/FNO=0.2703。
  - live-pupil MTF：直接复用 `experiments/modeling/live_mtf.py`
    （32×32 uniform pupil、intensity 加权 Zernike、centroid reference sphere、
    125 lp/mm），输出 `mtf_live_sagittal/tangential`、`pupil_fill`、`NA_eff` 和
    diffraction-only MTF。**这是有效口径/vignetted pupil 的 MTF，不是 full-NA 指标**，
    与目标比较时必须同时看 fill/NA；fill 低时数值不可靠。
- 非球面有效域：base conic 实域半径 `r_dom=|R|/sqrt(1+k)`（k>-1）；超过后 even-asphere
  的 sqrt 为复数。几何约束用 engine `validate()`（sag 在 semi 处必须实数）和
  `geometry()`（相邻面不得相交）。所有候选均检查这两项。
- 目标 F/# 保持不变：所有候选/导入均 `EPD=2.98378 mm`、paraxial FNO≈1.8499；
  除非明确标注为“stop-down 诊断”，未改 F/#。

## 2. 实验矩阵与结果

### 2.1 前 stop 轴向位置

**轴上**（faithful：真实 filter + ST 平面 + S1/S2，clear semis=anchor；轴上不裁切）：

| offset (mm) | 0 | 0.1 | 0.3 | 0.5 | 0.586 | 0.7 | 1.0 | 1.25 | 1.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| axis MTF@550 | 0.77293 | 0.77293 | 0.77294 | 0.77295 | 0.77295 | 0.77296 | 0.77297 | 0.77298 | 0.77299 |
| axis MTF@588 | 0.77161 | 0.77161 | 0.77161 | 0.77162 | 0.77162 | 0.77162 | 0.77163 | 0.77164 | 0.77164 |

差异 <1e-4，证明轴上 MTF 对 stop 轴向位置不敏感。engine-style（无 filter，stop@L1 或
standalone 0.586 平面）@550=0.71465、@588=0.72927。0.729 vs 0.771 是 IR 约定差（filter
+ air-equiv back focus + stop 在曲面 L1 上）。

**轴上 MTF 对比**（同目标 EPD）：

| 模型 | axis@550 | axis@555 | axis@588 |
|---|---:|---:|---:|
| EP2 anchor engine IR | 0.7146 | 0.7097 | 0.7293 |
| EP2 faithful（filter, S1/S2, stop 0.586） | 0.7729 | 0.7653 | 0.7716 |
| EP2 opt2 engine IR | 0.8385 | 0.8293 | 0.8163 |

**离轴 stop 位置权衡**（opt2，semis=min(domain,6.5)，fallback，含 S1/S2 开/关的对照见下）：

| stop | 0.8F fill | 0.8F S/T @550 | 0.3F S/T @550 | 0.5F S/T @550 |
|---|---:|---|---|---|
| 平面 stop 在 L1 顶点/stop@L1（engine IR） | 0.922 | 0.446/0.564 | 0.558/0.509 | 0.455/0.455 |
| 平面 stop 在 L1 前 0.586 mm | 0.678 | 0.549/0.588 | 0.630/0.562 | 0.540/0.527 |

（两组都用 opt2、domain-capped semis、fallback、centroid live MTF，32×32。）
把 stop 前移到专利 0.586 mm 会改善 0.3/0.5F 像差，但降低 0.8F fill（光束在 L1/L2 更大，
受 L2f domain 1.814 mm 限制）。engine IR 只能把 stop 放在 L1，所以导入候选采用 stop@L1。

### 2.2 前 stop 直径（F/# 诊断）

保持 `epd_mm` 不变、缩小 stop 的 clear aperture 等价于缩小有效 pupil（有效 F/# 变为
1.85/rf；不是目标 F/#）。仅作诊断：

| stop radius / EPD radius | 1.00 | 0.95 | 0.90 | 0.85 |
|---|---:|---:|---:|---:|
| axis MTF@550 (faithful) | 0.7730 | 0.8048 | 0.8502 | 0.8961 |
| axis MTF@588 (faithful) | 0.7716 | 0.8012 | 0.8461 | 0.8907 |
| 等效 F/# | 1.85 | 1.95 | 2.06 | 2.18 |

要 axis@550 ≥0.83 需要约 0.9× 半径（有效 F/2.06）。**这违反目标 F/1.85，未用于候选。**
注意：由于系统 EPD 仍限制 pupil，stop 半径 > EPD/2 不改变结果；要真正改变 F/# 应改
`epd_mm`，但本任务不允许改目标 F/#。

### 2.3 内部 stops S1/S2

- EP Emb2 的 S1：radius 1.290 mm（scale 后 1.302 mm），位于 L2b→L3f 间（L2b 后 0.177 mm，
  L3f 前 0.104 mm）。S2：radius 2.005 mm（scale 后 2.023 mm），专利轴向位置在 L4b 前
  0.118 mm（负间距，落在 L4 内部；该符号/物理意义有歧义，见 modeling report）。
- 轴上：published S1/S2 不裁切 EPD 光束（faithful 轴上 live area 1.0）。
- 离轴：S1 半径 1.29 会额外裁剪。faithful（ST 0.586、S1/S2、filter、anchor semis）：
  0.3F live area 0.901、0.5F 0.773、0.8F 0.147；去掉 S1/S2/模拟 engine（stop@L1、无
  filter）时为 0.997/0.974/0.150。也就是 **S1 的 1.29 mm 口径在 0.3/0.5F 造成主要额外
  vignetting**，但它主要在轴上/小视场以外；把 S1 增大到 live 包络（约 1.42–1.45 mm）即可
  消除其额外裁剪；S2（2.005–2.07 mm）在目标视场内基本不是限制。
- 14 面 engine IR 不能表达独立 S1/S2 平面，只能把 S1/S2 近似到 L3f/L5f 的 clear semi；
  这会改变 vignetting 的轴向位置。本次导入候选保持 engine 约定（只通过 L3f/L5f semis
  近似），并未加入独立 stop 平面。
- 精确 faithful 模型中 S2 的“在 L4 内部”放置属于专利符号歧义；本报告只把它当作诊断，
  不据此做工艺结论。

### 2.4 clear semi-diameter 放大：domain、几何与 engine solver 的限制

EP2 非球面 base-conic 实域半径（target scale，mm）：
L1f S1 2.094、L1b S2 3.597、**L2f S3 1.814**、L2b S4 2.409、L3f S5 ∞、L3b S6 ∞、
L4f S7 ∞、L4b S8 ∞、L5f S9 ∞、L5b S10 ∞、L6f S11 4.324、L6b S12 3.557、
L7f S13 9.262、L7b S14 ∞。

关键观察（opt2/anchor，21×21 或 32×32；engine vs fallback）：

| 设置 | engine 0.3F/0.5F/0.8F fill | fallback 0.3F/0.5F/0.8F fill | 说明 |
|---|---|---|---|
| anchor semis（opt2） | 0.997 / 0.974 / 0.131 | — | 0.8F 主要是 NaN，不是 clip |
| L1=1.90 只放大（engine） | — / — / 0.0 | — | 更多 ray 后段 clip/NaN，无益 |
| 全部 semis ×1.2（engine） | 1.0 / 0.997 / ~0.03–0.13 | — | 0.8F 仍 solver 限制；validate 失败（conic sag 超域） |
| semis = min(domain, 6.5)（engine） | 1.0 / 0.997 / 0.131 | — | 同上；geometry 出现负 gap（不可用） |
| 几何有效 beam-sized semis | 1.0 / 0.999 / 0.116 | 1.0 / 0.957 / 0.900 | **本报告采用的方案** |
| 几何有效 maximal semis（cap 6.5, no margin） | 1.0 / 0.997 / 0.130 | 1.0 / 0.958 / 0.901 | min gap≈0，semis 达 6.5 mm；仅作上界 |

结论：
- 增大 clear semi 可以让 0.3/0.5F fill 接近 1.0，但 **engine 的 0.8F 不会因此变好**；
  其 NaN 来自 L1f/L6b 的求交/域，不是 ray 被裁。全部 ray 最终是否能 live 取决于 solver，
  不是 aperture。
- 数学上把全部 semi 放到 domain 上限仍会违反 engine `geometry()`（相邻面相交，min gap
  可到 −4.5e13 mm 量级），并且超出合理模块口径；不可作为 physical setting。
- 采用“live ray 包络 + geometry min_gap 0.02 mm + semi≤domain”后，得到物理可实现且
  geometry-valid 的 beam-sized 口径。

### 2.5 beam-sized 口径（opt2，stop@L1，导入候选）

semis（S1..S14，mm）：
`1.522, 1.481, 1.458, 1.385, 1.361, 1.491, 1.518, 1.673, 1.847, 2.028, 2.316, 2.621, 2.701, 3.279`

- validate/geometry：valid，min_gap = 0.020000 mm。
- 32×32 live-pupil fill：**0.3F 1.000、0.5F 0.957、0.8F 0.900**（fallback）；
  engine（无 fallback）0.3F 1.000、0.5F 1.000、0.8F 0.116。
- NA_eff（fallback）：0.270（0.3F）、0.264（0.5F）、0.257（0.8F），nominal 0.2703。
- live-pupil MTF（centroid，125 lp/mm，S/T）：

| field | 550 nm S/T | 588 nm S/T | target (550/588 参考) |
|---|---|---|---|
| 0.3 | 0.558 / 0.509 | 0.564 / 0.502 | 0.79 |
| 0.5 | 0.455 / 0.455 | 0.467 / 0.459 | 0.72 |
| 0.8 | 0.583 / 0.660 | 0.611 / 0.666 | 0.66 |

- 0.8F 的 diffraction-only MTF 约 0.82（@550 S/T=0.826/0.820，@588=0.824/0.817），说明
  live-pupil MTF 0.58–0.67 主要来自像差，不是有效 NA 降低；fill 0.90 下 NA_eff 仅降约 5%。
- engine（无 fallback）0.3/0.5F live MTF 分别为 0.559/0.510、0.423/0.437 @550，
  0.8F 的 0.204/0.023 是 fill 0.116 的小月牙，**不可当有效 MTF**。
- 与 anchor 对比：anchor engine 0.3/0.5/0.8F fill=0.997/0.974/0.150，live MTF
  0.3F 0.349/0.274、0.5F 0.163/0.191 @550（0.8F 不可评分）。beam-sized opt2 在 0.8F
  fill 0.90 且 live MTF 0.583/0.660 @550，**显著优于 anchor**（但未达 0.3/0.5 目标）。

### 2.6 前 stop 轴向位置对 0.8F fill 的上界（faithful）

用 no-clip trace + domain 检查（31×31，fallback）计算 0.8F 能保留到 image 的比例
（仅受非球面 domain 约束，clear semis 放到 domain/mech 上限）：

| front stop offset（L1 前） | 0 (stop@L1) | 0.3 | 0.586 | 1.0 | 1.5 |
|---|---:|---:|---:|---:|---:|
| 0.8F domain-live fraction | 0.779 | 0.681 | 0.618 | 0.498 | 0.343 |

这给出一个**上界**：stop 前移越多，0.8F 的数学可行 pupil 越小（L2f/L6b 域 + 非球面折叠）。
stop 在 L1 时上界约 78%（faithful 模型）；beam-sized/engine-convention + opt2 的实测 fill 0.90
是不同 IR 约定/无 filter 的结果，不能直接与这张 faithful 上界表混用。两者都说明
**0.8F 的可行 fill 强烈依赖 stop 位置和 solver，不能只看 clear aperture。**

## 3. 候选与导入

| 文件 | tag | 导入 ID | 状态 |
|---|---|---|---|
| `candidates/ep4148478b1-emb2-opt2-beamap.json` | `search-stop-ep2-opt2-beamap` | `c41962765d714a7d` | 已导入；validate/geometry 通过；**非达标**；engine 仍不能评分 0.8F |
| `candidates/ep4148478b1-emb2-opt2-maxap.json` | — | — | 未导入（max semis 达 6.5 mm、min_gap≈0，仅上界） |
| `candidates/ep4148478b1-emb5-liveopt-beamap.json` | `search-stop-ep5-liveopt-beamap` | `421c95467ae64df1` | 已导入；validate/geometry 通过；**非达标**；0.8F fill 0.801（fallback）/0.292（engine） |

导入命令（EP2）：

```
C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe experiments\import_candidate.py ^
  experiments\stop-aperture\candidates\ep4148478b1-emb2-opt2-beamap.json search-stop-ep2-opt2-beamap
```

导入结果：`{"id": "c41962765d714a7d", "name": "7P EP4148478B1 Emb2 opt2 + stop/aperture beam-sized", "tag": "search-stop-ep2-opt2-beamap"}`。

source.description 已写明：14 面 IR 只支持 stop@L1、无 S1/S2 独立平面、无 filter
（air-equiv back focus）；beam-sized semis；当前 engine 无 fallback 时 0.8F 仍 NaN；
0.8F 的 0.90 fill 与 0.3/0.5 的 live MTF 是在 standalone fallback + live_mtf 口径下；
不是目标达标候选，只是 search seed。

## 4. 限制与建议

1. **engine solver 是 0.8F 的主要阻塞。** 当前 `engine/backends.py` 使用 Optiland 原生
   EvenAsphere 交点（base-conic 初值 + Newton）；对 EP2 的强折叠面（L1f、L6b 等）在离轴
   视场返回 NaN。即使 clear aperture 覆盖 0.8F 光束，fill 仍 ~0.12。建议 engine 采用
   first-root bracketing（`experiments/modeling/robust_trace.py` 的 `_install_robust_distance`
   逻辑）或显式 ray termination；否则任何“全视场 fill”在 engine 里都看不出来。
2. **IR schema 限制**：stop 只能 surface 1；无法表示 ST 0.586 mm 偏移、S1/S2 独立平面、
   真实 filter。faithful 与 engine-IR 结果有实质差异（轴上 0.771 vs 0.729；离轴 vignetting
   位置不同）。本轮已确认 stop 位置对轴上无影响，但 S1/S2/filter 仍影响离轴。
3. **MTF 口径**：live-pupil MTF 是有效口径 MTF；fill 0.90 时 NA_eff 0.257，仍与 full-NA
   0.270 有差别；0.8F S 向 0.58 未达 0.66。0.3/0.5F 的 target 差距不是填 0.9 就能解决的。
4. **没有做**：面型/厚度优化（除引用已有 opt2/liveopt）、公差、三波长加权、畸变/相对照度、
   温度/杂散光。没有“目标通过”的结论。
5. **机械 plausibility**：beam-sized semis 最大 3.279 mm（S14），比 max set 的 6.5 mm 合理；
   L7b 3.279 < 像高 5.16，未覆盖全像场边缘但目标视场 0.8F 的 live 包络恰好如此；若未来
   需要 1.0F，需重新放大并检查几何。该结论只对 0.0–0.8F 有效。
6. **trace-order/grid 敏感性**：21×21 与 32×32、hex 与 uniform、先 hex 还是先 uniform
   会改变边缘/NaN 统计（弱场 ±1–2%，强 vignetting 更明显）。本报告以 live_mtf 的 32×32
   centroid 结果为准；strict 与 spot 只作辅助。

## 5. EP5 liveopt 同口径结果

Baseline（lead 提供，engine IR、原 semis）：
@550 axis 0.835，0.3F S/T 0.735/0.658 fill=1.000，0.5F 0.688/0.740 fill=0.973；
@588 axis 0.774，0.3F 0.747/0.661，0.5F 0.721/0.721；0.8F fill=0（chief 被裁，未评分）。
baseline 的 fallback-mode fills 没有单独跑完（fallback 在 0.8F 很慢）；因此“是否退化”
以 lead 的 engine baseline 数值与 beam 候选的 live MTF 比较，engine 模式的 beam 候选
0.3/0.5F fill 仍为 1.000/1.000。

按同口径（geometry min_gap 0.02 mm + domain 约束 + fallback live 包络）得到 beam-sized semis：
`1.522, 1.517, 1.493, 1.420, 1.403, 1.559, 1.568, 1.710, 1.894, 2.071, 2.374, 2.714, 2.790, 3.378`
（S1..S14，mm）。validate/geometry 通过，min_gap = 0.020000 mm。

- live-pupil fill（fallback）：31×31 trace_metrics 为 0.0F 1.000、0.3F 0.980、
  **0.5F 0.875**、**0.8F 0.801**；32×32 live_mtf 为 0.3F 0.986、0.5F 0.873、0.8F 0.808
  （与表中 fill 列一致）。engine（无 fallback，31×31）：0.0/0.3/0.5F 1.000、0.8F 0.292。
- live-pupil MTF（centroid，125 lp/mm，S/T）：

| field | 550 nm S/T | 588 nm S/T | fill (550/588) | NA_eff (fallback) | target |
|---|---|---|---|---|---|
| 0.3 | 0.729 / 0.662 | 0.742 / 0.659 | 0.986 / 0.986 | 0.269 | 0.79 |
| 0.5 | 0.754 / 0.705 | 0.763 / 0.684 | 0.873 / 0.873 | 0.253 | 0.72 |
| 0.8 | 0.484 / 0.479 | 0.548 / 0.485 | 0.808 / 0.803 | 0.244 | 0.66 |

- 0.8F diffraction-only MTF 0.799/0.783 @550（0.800/0.778 @588），因此 0.8F 的
  0.48–0.55 主要来自像差；0.8F fill 0.801 刚过 0.8 门槛，但 0.8F MTF 明显低于 0.66。
- 与 baseline 比较（@550）：0.3F 0.735/0.658 → 0.729/0.662（S −0.006，T +0.004）；
  0.5F 0.688/0.740 → 0.754/0.705（S +0.066，T −0.035）；0.3/0.5F 整体不退化。
  engine 模式 0.3/0.5F fill 仍 1.000/1.000；fallback 模式 fill 0.980/0.875 是同一个
  fallback live 集合的口径，与 lead 的 engine fill 0.973 不能直接一一比较。
- 0.8F fill 0.801≥0.8，满足 lead 的导入门槛；已导入：
  ID `421c95467ae64df1`，tag `search-stop-ep5-liveopt-beamap`。
  `source.description` 写明：14 面 IR（stop@L1、无 S1/S2、无 filter、air-equiv）、beam semis、
  engine 0.8F fill 0.292、fallback 0.801、0.8F MTF 0.48–0.55、非目标达标。

## 6. CN114721126A Emb2 对照

使用 `experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json`（f=5.59/F1.88 的
Emb2 已按目标 EFL/EPD 缩放，停靠 engine IR 约定；前 stop 0.497 mm 偏移/无内部 stop/filter
均未在 IR 中表示）。

- validate/geometry：valid，min_gap 0.0929 mm，TTL 6.7363 mm。
- semis：`1.650, 1.450, 1.420, 1.360, 1.480, 1.790, 1.980, 2.100, 2.430, 2.780, 3.180, 3.549, 3.850, 4.730`
  （S1..S14，mm；来自 web-seeds 的 ray-envelope 估计）。
- 轴上 MTF（SampledMTF，engine IR）：**0.6087@0.55、0.6091@0.555、0.5944@0.5876、0.5940@0.588**。
  这比 web-seeds 旧 `eval.json` 里的 0.9988 低很多，旧值不可复现；以本口径为准。
- engine fills（21×21）：0.0F 1.000、0.3F 0.997、0.5F 0.981、**0.8F 0.885**；
  fallback 后完全相同（fill 0.885）。**CN 已经能在 engine 下覆盖 0.8F 的 live pupil，
  其几何/口径不是瓶颈。**
- live-pupil MTF（centroid，125 lp/mm，S/T）：

| field | 550 nm S/T | 588 nm S/T | fill |
|---|---|---|---|
| 0.0 | 0.590 / 0.590 | 0.572 / 0.572 | 1.000 |
| 0.3 | 0.451 / 0.469 | 0.454 / 0.487 | 1.000 |
| 0.5 | 0.271 / 0.101 | 0.291 / 0.098 | 0.986 |
| 0.8 | **0.003 / 0.054** | 0.016 / 0.066 | 0.878 |

结论：CN Emb2 的瓶颈是**像差**（轴上 0.59、0.5F 0.10–0.27、0.8F 接近 0），不是 stop/
clear aperture。即使 0.8F fill 0.885，MTF 也远低于目标；因此没有为 CN 制作/导入候选，
也没有继续 beam-sizing。新 stop/aperture 工作不能把 CN 变成全视场可用。

## 7. 复现命令与文件

工作目录 = workspace，Python：
`C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe`。

主要脚本（按建议顺序）：
```
python experiments\stop-aperture\validate_lab.py      # 复现 anchor / faithful 基准
python experiments\stop-aperture\diag_clip.py         # 每个视场哪个面 clip/NaN
python experiments\stop-aperture\footprint.py         # domain 可行上界 vs stop offset
python experiments\stop-aperture\scan_axis.py         # 轴上 MTF vs stop offset/diameter
python experiments\stop-aperture\test_ir.py           # engine IR semis/stop 变体
python experiments\stop-aperture\test_fallback.py     # fallback vs no-fallback
python experiments\stop-aperture\engine_limit.py      # engine 0.8F NaN 限制 + geometry
python experiments\stop-aperture\mtf_live_scan.py     # opt2/anchor live-pupil MTF
python experiments\stop-aperture\maximize_apertures.py
python experiments\stop-aperture\practical_apertures.py
python experiments\stop-aperture\beam_sized.py
python experiments\stop-aperture\final_eval_beam.py   # 生成/验证导入候选
python experiments\stop-aperture\ep5_beam.py          # EP5 liveopt 同口径
python experiments\stop-aperture\regen_ep5_candidate.py
python experiments\stop-aperture\cn_check2.py         # CN 轴 MTF + engine/fallback fills
python experiments\stop-aperture\cn_live_mtf.py       # CN live-pupil MTF
```

文件清单：
- 模型/工具：`lab.py`、`lab_ir.py`、`diag_clip.py`、`footprint.py`、`scan_axis.py`、
  `test_ir.py`、`test_fallback.py`、`engine_limit.py`、`mtf_live_scan.py`、
  `maximize_apertures.py`、`practical_apertures.py`、`beam_sized.py`、
  `final_eval_beam.py`、`ep5_beam.py`、`ep5_beam2.py`、`ep5_base_check.py`、
  `regen_ep5_candidate.py`、`cn_check.py`/`cn_check2.py`、`cn_live_mtf.py`
- 日志/结果：对应的 `*.log`、`*.json`（`footprint_domain.json`、`scan_axis.json`、
  `test_ir.json`、`test_fallback.json`、`engine_limit.json`、`mtf_live_scan.json`、
  `maximized_apertures.json`、`practical_apertures.json`、`beam_sized.json`、
  `final_eval_beam.json`、`ep5_beam.json`、`ep5_beam2.log`、`cn_check2.log`、
  `cn_live_mtf.json`）
- 候选：`candidates/ep4148478b1-emb2-opt2-beamap.json`（已导入）、
  `candidates/ep4148478b1-emb2-opt2-maxap.json`（未导入）、
  `candidates/ep4148478b1-emb5-liveopt-beamap.json`（已导入，ID `421c95467ae64df1`）
- 导入日志：`import.log`

## 8. 给 lead 的直接回答

- **前 stop 轴向位置**（L1 前 0–1.5 mm）不能把轴上 MTF 提到 0.83；轴上 MTF 不变。
  专利 0.586 mm 位置相比 stop@L1 会降低 0.8F 可行 pupil（faithful 域上界 0.62 vs 0.78），
  但改善 0.3/0.5F 像差；engine IR 只能用 stop@L1。
- **内部 S1/S2**：S1（1.29 mm）在 faithful 模型里额外裁剪 0.3/0.5F；放到约 1.42–1.45 mm
  可消除；S2（2.005 mm）基本不是限制。engine IR 只能近似到 L3f/L5f semis。
- **clear aperture**：engine 下增大 L1/后续片 semis 只把 0.3/0.5F fill 提到约 1.0，
  0.8F fill 仍 ~0.13（NaN 限制）。geometry-valid beam-sized semis（min gap 0.02）+
  first-root fallback 下，opt2 0.8F fill 0.900、0.8F MTF 0.583/0.660 @550；
  0.3/0.5F fill 1.0/0.957，MTF 0.558/0.509、0.455/0.455。
- **是否达标**：否。0.8F T 勉强达 0.66，S 未达；0.3/0.5F MTF 远低于 0.79/0.72；
  d-line 轴上 0.816 < 0.83。stop/aperture 不是剩余 0.3/0.5F 像差的主因。
- **EP5 liveopt 同口径**：beam-sized semis 后 engine 0.8F fill 0.292；fallback
  0.3/0.5/0.8F fill 0.980/0.875/0.801；0.8F live MTF @550 0.484/0.479、@588
  0.548/0.485；0.3F 0.729/0.662、0.5F 0.754/0.705 @550（baseline 0.735/0.658、
  0.688/0.740）。已导入 ID `421c95467ae64df1`（tag `search-stop-ep5-liveopt-beamap`）。
  0.8F fill 刚过 0.8，但 0.8F MTF 不达标；0.3/0.5F fill 在 fallback 口径下
  0.980/0.875，0.5F 略低于 baseline 的 engine 0.973（模型口径差），engine 模式仍
  1.000/1.000。
- **CN**：engine 0.8F fill 0.885、无需 fallback，但轴上 MTF ~0.61、0.8F live MTF
  0.003/0.054 @550；瓶颈是像差，未导入 CN 候选。
- **下一步建议**：engine 加 robust first-root 交点（或 ray termination）并支持
  ST 偏移/S1/S2/filter，再对 0.3/0.5F 的像差做光学面优化；0.8F 的 MTF 目标需要面型优化，
  仅靠 stop/aperture 无法达到。
