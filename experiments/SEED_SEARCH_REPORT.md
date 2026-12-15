# 7P 种子搜索与深度优化报告

状态：6 h 种子搜索阶段已收尾；深度优化已将 0.5F 的 S/T 双方向做到目标 0.72（当前最佳 `fe3da64ecea444f6`），但 0.3F 与 0.8F 仍未达标，尚无全视场通过设计。  
目标：`examples/7p-target.json` 固定，**未为使候选通过而修改目标值**。

## 0. 目标与口径

- 7P，EFL 5.52 mm，F/1.85，IH 5.16 mm，FOV 85°（HFOV 42.5°），TTL ≤ 7.0 mm。
- MTF 归一化视场 0 / 0.3 / 0.5 / 0.8 的最低值 0.83 / 0.79 / 0.72 / 0.66，频率 Ny/4。
- 像素间距 1.0 µm（50 MP、1/1.56" 类传感器）；Ny/4 = 125 lp/mm。
- 设计波长登记为 F/d/C = 486 / 588 / 656 nm；SMARTPHONE 镜头专利的参考波长多为 587.56 nm 或 555 nm。
- **关键口径问题**：目标文件没有指定 MTF 验收波长。原 README demo 用单色 550 nm；登记的 F/d/C 是设计谱线。
  F/1.85、125 lp/mm、圆形光瞳的解析衍射极限约为：486 nm 0.857、550 nm 0.8385、588 nm 0.8274、656 nm 0.8076。
  因此**轴上 0.83 在 588 nm d-line 物理上不可达**；只有在 550 nm 附近才可能（且余量很小）。
  本报告分别给出 550 nm 与 588 nm，不把两者混用，也不据此修改目标。
- **MTF reference**：目标对比优先使用 `chief_ray`（固定像面）；`centroid` 会为每个视场重取参考球，是诊断值，不能直接与 full-NA target 比较。二者对 0.8F 差异很大，报告必须同时标注 strategy 与 fill。

## 1. 已核查来源

| 来源 | 内容 | 状态 |
|---|---|---|
| 合成 `7p-seed` | 近轴/初始种子 | 已有；轴上 MTF 极低，不可用 |
| US11635587B2 | 6 个 7P 实施例（Tokyo Visionary Optics） | 全部解析；Ex1 原始种子已在库；Ex3 另存 |
| EP4148478B1 | 8 个 7P 实施例（Largan Precision） | 全部解析；Emb2/Emb5 等 anchor/优化种子在库 |
| CN114721126A | Emb2，7P，f=5.59，Fno=1.88，HFOV=42.68，TTL=6.9 | 已导入研究种子；FNO 约定异常，未达标 |
| US20200363611A1 | Sunny Optical 7P，Emb2/Emb6（f=6.64/6.44，Fno=1.87/1.88，HFOV=42.44/42.54，TTL=7.54/7.93，IH=6.25） | 已解析；缩放后几何/一阶接近目标，但轴上 live MTF 最高仅约 0.64（Emb6 @550）且离轴崩溃；**不具竞争力** |
| EP4546026A2 | 7P，f=6.75，F#=1.80，HFOV=41.0°，带逐面孔径半径（large sensor format） | 已缩放评估；最佳焦移后 550nm 轴上仅约 0.60–0.63，离轴/0.5F 约 0.27，HFOV 比目标窄约 3.7%；**不具竞争力** |
| US10222585B2 | f≈1.29 mm 的小型镜头 | 量级不符，排除 |
| DE202025107684U1 | 遮光元件/镜筒结构实用新型 | 无公开数值处方，线索关闭 |

## 2. 建模结论（比种子本身更关键）

1. **Asphere 公式、conic 符号、A4–A30 索引、缩放律均与专利核对一致**；不要修改 `coefficients=[0]+A4...` 的约定。NaN 不是索引错误。
2. **clear semi-diameter 不能用轴上边缘光线高度估计**。原 EP/US 种子的 1.1×/1.05× 轴上束高在离轴场会裁掉大量光线；EP anchor 已改用专利 Y 比值/临界点锚点，仍存在估计成分。前片口径还要覆盖 `EPD/2 + stop_offset*tan(field)`；例如 EP2 在 0.8F 需约 1.89 mm，而 anchor 仅约 1.54 mm。
3. **默认 paraxial ray aiming 不可靠**；85° 场会产生明显错误 spot。`robust` aiming 已设为 `engine/backends.py` 默认（settings `ray_aiming` 可选 robust/paraxial/iterative）。`iterative` 在高场会直接异常。
4. **Optiland EvenAsphere 的标准 Newton 初值在强折叠非球面高场会“假 NaN”**。独立实验需加 robust first-root/bracketing fallback；EP2-opt2 0.8F live fill 从 0（标准 solver）变为约 0.28–0.29（robust fallback）。因此不要把标准 solver 的 NaN 直接当成物理 vignetting。
5. **`RadialAperture.clip()` 只把 intensity 置 0**，被裁 ray 仍继续传播；而现有 `RayOperand.rms_spot_size`、`SampledMTF` 的 Zernike 拟合不按 intensity/有效 pupil 正确加权。重 vignetting 场的标准 spot/MTF 数值不可信。必须区分：
   - strict：所有发射 ray finite 且 intensity>0；
   - valid_pupil/live：只取 live ray，并报告 fill、NA_eff、fit 质量；
   - tolerant/omit：仅数值诊断，不能筛选。
6. **当前插件 IR 不能精确表达**：前 stop 轴向偏移、内部 stop S1/S2、IR filter、真实离轴 clear apertures、多重 stop。专利种子只能近似为单 stop/14 面 IR；独立评估需忠实模型。
7. 目标/候选的 **FNO 约定** 需要核对。CN114721126A 的 FNO=1.88 可能不是标准 f/EPD；按标准 F/1.85 时像质差，降到标准 F/2.90 才与专利图量级相符。Sunny 专利则明确有 `1.87<f/EPD<1.90` 条件，F=1.87 是标准口径。

## 3. 设计库中的种子（研究用，不是生产验证/达标认证）

库路径：`C:\Users\oxyfl\.dsh\optical-design\library.sqlite3`；标签以 `search-` 开头为本次搜索的候选。

| ID | tag | 说明 | 轴上 MTF 550 / 588 nm（125 lp/mm） |
|---|---|---|---:|
| `03974795be9a4935` | search-ep-emb5-liveopt-v2 | EP5 live-MTF 优化；0–0.5F 基线种子 | 0.835 / 0.774 |
| `4e404a48bdf04858` | search-ep-emb2-opt2 | EP2 anchor + A4/conic 优化 | 0.8385 / 0.8163 |
| `55148a548e964705` | search-opt-ep2opt2-wl550-mtf | EP2-opt2 A4/A6/A8 多视场 550nm 优化 | 0.832 / 0.795 |
| `c41962765d714a7d` | search-stop-ep2-opt2-beamap | EP2-opt2 + beam-sized clear apertures；0.8F 可用（需 robust solver） | 0.838 / 0.816 |
| `421c95467ae64df1` | search-stop-ep5-liveopt-beamap | EP5 liveopt + beam-sized clear apertures；当前 0.8F fill 最佳候选（chief_ray/centroid 的 0.8F 差别很大） | 0.835 / 0.774 |
| `c927175b14ce4f8e` | search-deep-ep5-asp16 | 421c + A4–A16 on S1/S2/S7/S8/S14（550nm chief_ray 深度优化；整体目标缺口约 −5%，0.3F T 约 −0.002） | 0.8349 / 0.7733 |
| `fe3da64ecea444f6` | search-deep-ep5-coord | c927 + 曲率/厚度/conic/A6 坐标搜索；**0.5F 双方向达到 0.72**，0.3F/0.8F 仍不足 | 0.838 / 0.779 |
| `e917395ef30c45ba` | search-us-ex3-field08 | US11635587B2 Ex3 研究种子 | 0.8236 / 0.7869 |
| `b3b9335b73484137` | search-ep-anchor-emb2 | EP2 anchor | 0.7146 / 0.7293 |
| `e8761bc3121f4bef` | search-ep-anchor-emb5 | EP5 anchor | 0.6837 / 0.7085 |
| `a19954a755cf4ae8` | search-web-cn114721126a-emb2 | CN114721126A Emb2 研究种子；FNO 约定异常 | 0.6087 / 0.5940 |
| `7p-seed` | synthetic-seed | 合成初始种子（很差） | 0.0645 / 0.0623 |
| `ef0e066e073b442e` | patent-example-us11635587b2-ex1 | US Ex1 原始适配种子 | 0.7400 / 0.6924 |
| `843bae989cff4ce6` | patent-example-ep4148478b1-emb2 | EP Emb2 原始适配种子（已被 anchor/opt2 超越） | 0.7146 / 0.7293 |

**重复/已取代条目**：`a5023000a3734285` 与 `e917395ef30c45ba` 是同一 US Ex3；`d9b7db1f589d42f8` 与 `03974795be9a4935` 是同一 EP5 liveopt（前者 description 单位写错）；`843bae...` 的 EP 原始 seed 半口径过小，已被 anchor/opt2 取代。库 append-only，无法删除。

## 4. 目前最佳指标与差距（550 nm，live-pupil MTF，S/T）

- **EP5 liveopt (`03974795...`)**：
  - 标准 solver + robust aiming live-pupil 结果：0F 0.835；0.3F 0.735/0.658；0.5F 0.688/0.740（fill 1.000/0.973）；0.8F chief 在标准 solver 下不可用（假 NaN）。
  - **统一口径（engine robust aimer + robust even-asphere intersection + live_mtf 32×32）**：0F 0.835；0.3F 0.726/0.662（fill 0.986）；0.5F 0.753/0.712（fill 0.846）；0.8F 0.505/0.216（fill 0.227，shape-only not-scored）。588 nm：0F 0.774；0.3F 0.744/0.661；0.5F 0.765/0.700；0.8F 0.529/0.210。
  - 选择性扩大 clear aperture 后（不改面型/EPD，min gap 0.020）：0.8F fill 0.227→0.808，但 0.8F MTF 仅 0.262/0.130，说明 0.8F 的瓶颈主要是真实离轴像差，不只是 fill。
  - 目标 0.83/0.79/0.72/0.66：0F 达标；0.3F 差约 0.064/0.128；0.5F S 已过 0.72（0.753），T 0.712 略低；0.8F 远低于 0.66。
- **EP2 opt2 (`4e404a...`)**：0F 0.8385；0.3F 0.539/0.509；0.5F 0.408/0.420；0.8F 0（标准 solver）；轴上/0.3/0.5 不如 EP5，但可通过后续 beam-sized 口径改善 0.8F。
- **EP2 + beamap (`c419...`)**：0.8F fill≈0.900（robust fallback）；**centroid** 0.8F MTF S/T=0.583/0.660（550 nm，T 数值上到 0.66），0.3F 0.558/0.509、0.5F 0.455/0.455；chief_ray 值未在该报告中逐项列出，不能把 centroid 的 0.66 当作目标可比通过。该候选 0.8F 只能在带 robust intersection 的独立 pipeline 评估；共享 engine 当前标准 solver 下仍无法评分。
- **EP5 liveopt + beamap (`421c...`)**：0.3F/0.5F/0.8F fill 0.986/0.873/0.808；engine robust aimer + robust solver、**chief_ray（目标可比口径）** 550 nm：0.3F 0.726/0.662，0.5F 0.756/0.698，0.8F **0.262/0.130**；centroid（重取参考球）550 nm：0.3F 0.729/0.662，0.5F 0.754/0.705，0.8F **0.484/0.479**。可见 0.8F 对 reference strategy 极敏感；无论用哪个，都离目标 0.66 有显著差距。588 nm centroid：0.3F 0.742/0.659、0.5F 0.763/0.684、0.8F 0.548/0.485。engine 无 fallback 时 0.8F fill 仅 0.292，因此 0.8F 仍需实验 pipeline 评分。
- **Deep A4–A16 (`c927...`)**：在 421c 上优化 S1/S2/S7/S8/S14 的 A4–A16（35 变量，550 nm chief_ray）；550 nm chief_ray：0F 0.8349；0.3F 0.7257/0.6604；0.5F 0.7552/0.7072；0.8F 0.2691/0.1484；fill 1.000/0.986/0.873/0.805。588 nm：0F 0.7733；0.3F 0.7429/0.6585；0.5F 0.7650/0.6901；0.8F 0.4064/0.2591。整体目标缺口约下降 5%；但 0.3F T 比 421c 低约 0.002，所有离轴目标仍未达标，0.8F 仍远低于 0.66。研究种子，不是目标通过候选。
- **Deep coordinate (`fe3d...`)**：从 c927 做 24 变量有界坐标搜索（14 曲率、S4/S8/S12/S14 厚度、S2/S8/S12/S14 conic、S2/S12 A6；clear aperture/EPD/stop 不变）。550 nm chief_ray：0F 0.838；0.3F 0.727/0.662；0.5F 0.747/0.725（**S/T 均 ≥ 0.72 目标**）；0.8F 0.254/0.211；fill 1.000/0.986/0.873/0.808。588 nm：0F 0.779；0.3F 0.741/0.645（T 比 c927 低约 0.013）；0.5F 0.755/0.700；0.8F 0.357/0.317。相对 421c/c927，550 nm 各场 min-MTF 均改善；0.3F 和 0.8F 仍远离 0.79/0.66。研究种子，非目标通过候选。
- **Sunny US20200363611A1 Emb2**：按标准目标 F/1.85、550/588 nm 的 robust aiming/intersection live-pupil 评估，轴上 MTF 约 0.376–0.395 @550、0.380–0.427 @588；0.3F 0.301/0.249（chief, 550）、0.5F 0.185/0.177、0.8F fill0.414 且 MTF 0.130/0.097，均远低于 EP5 liveopt；EPD 降到 1.9 mm（标准 F/2.9）也仅约 0.56–0.64，仍达不到 0.83。**目前不作为竞争候选。**

**结论：目前没有任何候选同时满足全部目标视场。** 0.8F 的主要瓶颈已从“无法追迹/fill 不足”转到真实离轴像差：421c beamap 的 fill 约 0.81，但 0.8F MTF 在 centroid 下约 0.48、在目标可比的 chief_ray 下仅约 0.26/0.13（目标 0.66）；0.3F/0.5F 也仍有差距，需要更好的架构或更强优化。

## 5. 已做优化/搜索方法

- EP: 8 实施例解析、anchor 口径反推、A4 与 conic 坐标搜索、550nm live-pupil MTF 优化（EP5 liveopt）。
- US: 6 实施例、field08/safe 口径、first-order/后焦 polish、TIR/口径诊断。
- optimizer: scipy least_squares（trf）多视场 550nm MTF 优化；robust intersection fallback；live-ray/valid-pupil 评估。
- stop-aperture: 前 stop 位置扫描、内部 stop/clear aperture、beam-sized 口径；发现 stop 位置对轴上 MTF 几乎无影响、0.8F 标准 solver NaN 与真实口径需分开。
- modeling: 忠实 EP/US 模型、robust aiming、robust intersection、live-pupil MTF（fixed chief_ray + intensity 加权 Zernike + live mask）。
- web-seeds: CN114721126A 解析/导入；DE 线索关闭。
- patent-hunt: US20200363611A1（Sunny）Emb2/Emb6 解析评估；US10222585B2 排除（5 片，f=1.29）；未导入。
- recent-seeds: 2023–2026 专利扫描；EP4546026A2 评估（见上）；其他缓存专利无数值处方或量级不符；未导入。
- deep-opt: 从 421c 继续做 550nm chief_ray 多视场优化；`asphere16` 产生 `c927...`（已入库）；`curv_asphere16` 0F 失守、`deep_curv_thick_conic` 无改善、A18–A30 与 curv+thick+asphere 未形成净改善；坐标搜索（curv+thick+conic/A6）正在 `c927` 上运行。详见 `experiments/deep-opt/README.md`。

## 6. 建议与限制

1. **先确认 MTF 验收波长**：若为 d-line 588 nm，轴上 0.83 物理不可达（极限约 0.827），目标需要重新定义或用 550 nm。若为 550 nm，最佳 seed 已压到衍射极限附近，但离轴仍有差距。
2. **整合引擎改进**（当前只默认 robust aiming；其余在实验中）：robust first-root intersection、vignetting-aware live-ray spot/MTF、前 stop 偏移/内部 stop/filter IR 支持、clear aperture 字段。否则 workbench 的标准分析对专利种子仍会报 non-finite/错误数值。
3. **Sunny 专利**（US20200363611A1）Emb2 已评估：结构/口径接近目标，但轴上/离轴 live MTF 明显低于 EP5；不能用 FNO 非常规约定解释（EPD190 仍不足）。若后续其他实施例/专利更好再记录。
4. **库内 seed 均为研究种子**，不是通过目标的候选；最终报告会明确标出每个候选的填充/NA/波长/未计分场。

## 7. 当前推荐（持续更新）

### 7.1 建议优先查看的库内 ID

- **`fe3da64ecea444f6` / `search-deep-ep5-coord`** — 当前最佳 550 nm 目标可比种子：0F 0.838；0.3F 0.727/0.662；0.5F 0.747/0.725（双方向达到 0.72 目标）；0.8F 0.254/0.211；fill 1.000/0.986/0.873/0.808。588 nm 0.3F T 有回退，0.3F/0.8F 仍未达标。
- **`c927175b14ce4f8e` / `search-deep-ep5-asp16`** — fe3d 的面型来源；550 nm 0F 0.8349；0.3F 0.7257/0.6604；0.5F 0.7552/0.7072；0.8F 0.2691/0.1484。
- **`421c95467ae64df1` / `search-stop-ep5-liveopt-beamap`** — 基线种子。0.8F fill 0.808；550 nm **centroid** 0.8F 0.484/0.479，但目标可比的 **chief_ray** 仅 0.262/0.130。0.3F 0.726/0.662，0.5F 0.756/0.698（chief_ray，550）。0F 0.835。
- **`03974795be9a4935` / `search-ep-emb5-liveopt-v2`** — 421c 的面型来源。550 nm chief_ray：0F 0.835、0.3F 0.726/0.662、0.5F 0.753/0.712、0.8F 0.505/0.216（fill 0.227）。若看重 0.8F 的 chief_ray MTF（在低 fill 下），它比 421c 高；但 full-NA/fill 条件不满足。
- **`c41962765d714a7d` / `search-stop-ep2-opt2-beamap`** — EP2 系，0.8F fill≈0.9；centroid 0.8F 0.583/0.660，但 0.3F/0.5F 明显低于 EP5，chief_ray 需要另行核对。
- **`4e404a48bdf04858`**（EP2 opt2）、**`55148a548e964705`**（EP2-opt2 550nm 优化）、**`a19954a755cf4ae8`**（CN114721126A，注意 FNO 异常）作为 EP2/其他架构的研究对照。

### 7.2 结论

1. 在固定目标下，**没有任何候选满足全部视场 MTF**。当前 0.5F 的 S/T 已双双达到 0.72 目标（fe3d：0.747/0.725，550 nm chief_ray），0F 0.838；但 0.3F（0.727/0.662）和 0.8F（0.254/0.211）仍明显低于 0.79/0.66；0.8F 主要是真实离轴像差，不是单纯 fill。
2. **波长必须先拍板**：若验收为 588 nm（d-line），轴上 0.83 本身高于 F/1.85/125 lp/mm 的衍射极限（≈0.827），目标不可达；若验收为 550 nm（原 demo），0.83 可达到但余量很小，0.3F/0.5F/0.8F 仍需更好的设计或更强优化。
3. 公开专利种子的 clear aperture、前 stop 偏移、内部 stop、filter 多为近似；当前插件 14 面单 stop IR 无法精确表达。需要把 `engine/backends.py` 的默认 robust aiming 之外，再集成 robust first-root intersection、live-ray/vignetting-aware 指标、ST/S1/S2/filter IR 支持；否则 workbench 标准 spot/MTF 对专利种子仍会给出 non-finite 或含死 ray 的误导数值。
4. 建议下一阶段（若继续）：先确认 MTF 波长与是否允许 vignetting；在 `c927`/`421c`/`0397` 基础上用全变量（含高次 A10–A30、厚度、conic）做 550 nm 全视场优化，并把 0.8F 的 chief_ray 作为硬指标；同时继续寻找更高像质的新架构，而不是只移动 stop/口径。
