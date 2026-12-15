# US11635587B2（Tokyo Visionary Optics）全部 6 个实施例：7P 种子适配、评估与失败诊断

日期：2026-12-15  
工作目录：`C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design`  
本目录：`experiments/us-patent/`（所有脚本、JSON、日志、图都在本目录；未修改共享目标、`examples/`、`engine/` 或 `ui/`，未重启服务）

## 0. 结论摘要

1. 已从本地 HTML 解析全部 6 个实施例（每例 14 个折射面，即 7 片透镜；A4–A20 和 conic 全部保留），并按 `s = 5.52 / f_patent` 统一缩放；EPD 固定为 `5.52/1.85 = 2.9838 mm`，FOV 固定 85°，目标图像高度 5.16 mm，d 线 587.6 nm。
2. 6 个实施例适配后的一阶指标都落在目标附近：EFL 5.521–5.529 mm，Fno 1.850–1.853，TTL 6.115–6.992 mm，几何检查全部有效。
3. **没有任何一例通过目标 MTF，也没有一例能在当前引擎中完成真实光线 spot/MTF 分析。** 6 例的 `analyze(...,"spot"/"mtf")` 都在同一点失败：`engine/backends.py:75` 的 `RayOperand.y_intercept(o, image, 0, 1, 0, 0, wl)` 返回非有限值，即归一化 **field = 1.0（42.5° 半视场）的主光线**在到达像面前已经被 TIR 或外推非球面截断。引擎在算 MTF 之前先算这个像高，所以目标要求的 0–0.8 视场 MTF 也一起被拦掉。
4. On-axis（0 视场）MTF @125 lp/mm（单色 587.6 nm，pitch 1.0 µm，pupil_grid 32）为：Ex1 0.688，Ex2 0.767，Ex3 0.787，Ex4 0.706，Ex5 0.600，Ex6 0.489。目标 0.83；最接近的是 **Ex3**。
5. 失败不是简单的“clear semi-diameter 太小”。把 CA 增大到几何/斜率安全上限后，主光线虽然落入 CA，仍会在 S8/S9 或 S10/S11 处进入外推非球面的 TIR/无交点区域。把光阑改为 L1 前方的平板窗口（16 面，7 个有光焦度透镜 + 1 个零光焦度窗口，`lens_count=8`），或按另一种符号解释把光阑放在 L1 内部（仅诊断，不可由 v0.1 IR 表示），全视场主光线仍失败。因此没有严格通过目标的量产候选；按用户明确要求仅将首选研究种子 Ex3 field08 导入库（ID `e917395ef30c45ba`，tag `search-us-ex3-field08`），其余候选未导入。
6. 后续重设计建议以 **Ex3 为主起点**（与目标 IH/FOV 匹配、on-axis 最好、TTL 余量 0.804 mm），**Ex4/Ex6 作为偏轴/边缘视场互补起点**（Ex4 的 0.3/0.5 视场 MTF 最高；Ex6 的 0.8 视场透过率和 TTL 余量更稳健）。

## 1. 专利约定与解析

- 专利文字明确说明光阑 ST 位于第一透镜 L1 的物侧。表中 surface 1 (Stop) 的 `d = -0.7460` 等负值按“光阑在 L1 前方 |d|”处理；因此 stop 到 L1 前表面的距离为 0.746 mm（缩放后见附录 A）。
- L1 前表面为专利 surface 2，最后透镜面为 surface 15；surface 18/19 为 IR cut filter 两面的平面（nd=1.517, vd=64.20, 厚 0.2100 mm），其后为 image plane。
- 非球面使用专利 Equation 1：`Z = cH²/(1+sqrt(1-(k+1)c²H²)) + A4H⁴ + ... + A20H²⁰`。14 个折射面全部为偶次非球面，A4–A20 共 9 项。
- 参考波长 d 线：587.6 nm（引擎的 `wavelength_um=0.5876`）。目标还给出 F/d/C 0.486/0.588/0.656 µm，但当前服务/引擎分析接口一次只接受一个 `wavelength_um`，所以本次 MTF 均为 d 线单色，不是多色 MTF（见限制）。
- **解析校验**：将 Ex1 适配结果与现有 `examples/7p-us11635587b2-ex1-seed.json` 比较，曲率、厚度、conic、A4–A20、on-axis CA 一致；仅最后一面到像面的厚度差 0.0003 mm（0.03%），来自滤光片空气等效后焦距的末位取整。这说明解析和缩放公式正确。
- 统一缩放关系：`R' = sR`，`c' = c/s`，`d' = sd`，`A_(2j)' = A_(2j) s^(1-2j)`，conic 不变。IR filter 被去掉，最后一面到像面的厚度改为 `d15 + (t_filter/n_filter + d_after_filter)`（空气等效后焦）；镜头从 L1 前表面到像面的 TTL 与专利 TTL 定义一致（不含光阑前距离）。

## 2. 适配方案

- 目标固定：7P，EFL 5.52，F/1.85，IH 5.16，FOV 85°，TTL ≤ 7.0，pitch 1.0 µm，Ny/4 = 125 lp/mm，MTF 0.83/0.79/0.72/0.66 @ 0/0.3/0.5/0.8。未修改目标。
- **主适配（14 面 IR）**：专利光阑在 L1 前方 |d| 处，但 v0.1 IR 只允许 `stop_surface=1`（第一折射面）。因此主 IR 将光阑近似在 S1/L1 前表面；这是与已有 Ex1 种子一致的约定。光阑距离本身没有作为空气间隙保留。
- **光阑窗口诊断（16 面 IR）**：在 L1 前插入一个近空气平板（`nd=1.01, vd=100`，厚=缩放后光阑距离，后面 0.001 mm 空气间隙），使 entrance pupil 仍在 L1 前方。它让 `lens_count=8`（7 个有光焦度透镜 + 1 个零光焦度窗口），只用于诊断，不作为 7P 候选。
- **Clear semi-diameter 方案**（专利没有给出 CA，这是本任务最大的不确定项）：
  - `onaxis`：`1.05 × on-axis 边缘光线高度`（复现已有 Ex1 种子方法）。
  - `safe`：每个面独立取 `slope |dz/dr| ≤ 2、|sag| ≤ 2.5、相邻面间隙 ≥ 0.02 mm（含像面间隙）` 的最大半径。这是“探索上界”，不是制造规格。
  - `field08`：`min(safe, |chief(field=0.8)| + 1.05 × on-axis marginal height)`，用于尽量让 0.8 视场光束通过，同时不越过 safe 上界。
- **Ex4–Ex6 的视场/像高不匹配**：按 f 缩放后它们的 native IH 只有 4.458/4.315/4.447 mm（native HFOV 38.4°/37.6°/38.4°），而目标 IH 5.16 mm、FOV 85°。本适配仍把元数据设为目标的 85°/5.16 mm，并把它们作为“需要扩视场/扩像高的不同种子”评估，而不是直接匹配种子。
- **TTL 余量**：Ex4 适配后 TTL 6.992 mm，距 7.0 只剩 0.008 mm；Ex5 6.827 mm，Ex6 6.905 mm。后续任何扩视场/增厚都要非常小心。

## 3. 基线评估

### 3.1 一阶与 on-axis

| Ex | source f | source Fno | source HFOV | source IH | source TTL | s | 适配 EFL | Fno | 适配 TTL | on-axis RMS (µm) | on-axis MTF |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5.99 | 1.85 | 42.5 | 5.60 | 6.64 | 0.921536 | 5.5238 | 1.8513 | 6.1152 | 1.69 | 0.688 |
| 2 | 6.00 | 1.85 | 42.5 | 5.60 | 6.73 | 0.920000 | 5.5268 | 1.8523 | 6.1952 | 0.83 | 0.767 |
| 3 | 6.00 | 1.85 | 42.5 | 5.60 | 6.73 | 0.920000 | 5.5278 | 1.8526 | 6.1960 | 0.64 | 0.787 |
| 4 | 3.90 | 1.55 | 38.4 | 3.15 | 4.94 | 1.415385 | 5.5287 | 1.8529 | 6.9920 | 1.13 | 0.706 |
| 5 | 4.03 | 1.60 | 37.6 | 3.15 | 4.98 | 1.369727 | 5.5212 | 1.8504 | 6.8270 | 1.64 | 0.600 |
| 6 | 3.91 | 1.55 | 38.4 | 3.15 | 4.89 | 1.411765 | 5.5267 | 1.8523 | 6.9050 | 1.89 | 0.489 |

“on-axis MTF”均为 sagittal=tangential（轴上旋转对称），目标 0.83。几何检查全部 valid；最小间隙 0.034–0.065 mm；离焦（paraxial focus offset）为 −0.0247 至 +0.0026 mm。

### 3.2 偏轴

用 `field08` CAs 的 125 lp/mm 单色 MTF（sagittal/tangential）和 0.8 视场透过率：

| Ex | 0.3 视场 MTF | 0.5 视场 MTF | 0.8 视场 MTF | 0.8 视场透过率 |
|---|---|---|---|---|
| 1 | 0.023/0.037 | 0.044/0.006 | 0.012/0.032 | 0.004 |
| 2 | 0.042/0.014 | 0.008/0.011 | ERR | 0.002 |
| 3 | 0.036/0.044 | 0.111/0.024 | 0.038/0.045 | 0.000 |
| 4 | 0.474/0.397 | 0.251/0.171 | 0.035/0.153 | 0.218 |
| 5 | 0.299/0.300 | 0.081/0.062 | 0.031/0.053 | 0.175 |
| 6 | 0.305/0.353 | 0.207/0.162 | 0.089/0.007 | 0.393 |

这些值都远低于目标 0.79/0.72/0.66。注意：0.8 视场有些只有 0.2–0.4% 的采样光线通过（甚至无有效光线、MTF 报 ERR），所以这些数字只能说明“目前不可用”，不能当作稳定设计指标。`onaxis` CAs 下偏轴 MTF 基本为 0，因为光束被小 CA 大量截断。

### 3.3 引擎分析失败

所有 6 例的 `spot` 和 `mtf` 均在 `OptilandBackend.analyze` 的 `image_height_real_mm` 行失败，错误为：

`ValueError: non-finite optical result (invalid ray or system)`

失败点是 `RayOperand.y_intercept(o, image, 0, 1, 0, 0, wl)`，即 **Hy=1.0** 的主光线；此时还没有进入 SampledMTF。目标 MTF 只到 0.8，但引擎的固定路径要求 full-field（1.0）主光线可追。这是本次“无论怎么调 CA 都进不了 MTF”的直接原因，也与 `experiments/README.md` 中已知失败一致。

## 4. 全视场失败面/入射角/TIR 诊断

使用 `field08` CAs 追 Hy=1.0 主光线，逐面记录 y、方向余弦 (L,M,N)：

| Ex | 机制 | 面 | 最后有限面的主光线高 / on-axis CA（倍率） | 具体诊断 |
|---|---|---|---|---|
| 1 | **TIR** at glass→air | S8 (L4 back) | 1.80× (1.917 mm / 1.063 mm) | 入射角 44.11° > 临界角 40.37°（nd=1.544）；S8 有有限交点、出射方向非有限，随后 S9 起 y 为 NaN |
| 2 | 非球面外推、无交点 | S10→S11 | 2.59× (2.420 / 0.935) | S10 后空气中光线角 48.51°；在 S11 顶点估算 r=2.911 mm，sag≈−0.633 mm；S11 交点失败（非 TIR，air→glass） |
| 3 | 非球面外推、无交点 | S10→S11 | 2.75× (2.508 / 0.914) | 空气中光线角 57.88°；估算 r=3.204 mm，sag≈+1.699 mm |
| 4 | 非球面外推、无交点 | S8→S9 | 1.82× (1.944 / 1.070) | 空气中光线角 68.94°；估算 r=2.786 mm，sag≈−65.18 mm（外推已完全失真） |
| 5 | **TIR** at glass→air | S10 (L5 back) | 3.05× (2.714 / 0.890) | 入射角 75.29° > 临界角 38.29°（nd=1.614） |
| 6 | 非球面外推、无交点 | S8→S9 | 1.84× (1.958 / 1.067) | 空气中光线角 60.40°；估算 r=2.428 mm，sag≈−0.47 mm |

解释：

- 在 on-axis CA 下，full-field 主光线高度已经是设计 CA 的 1.8–3.05 倍；也就是说这个紧凑 7P 设计在 42.5° 半视场的主光线本来就落在 L4/L5/L6 的有效口径之外。实际镜头会由镜片边缘把这条主光线拦掉，边缘视场仍可由偏移后的剩余光束成像。
- 在 `safe`/`field08` 放大 CA 后，主光线可变成本身落入 CA（如 Ex1 的 1.917 mm < 2.165 mm），但 **TIR/外推失效仍发生**。原因是 Optiland 的 `surface.aperture.clip` 只把 intensity 置 0，**并不终止光线**；光线继续进入 CA 之外的非球面外推区，在 S8/S10 出现 TIR，或在 S9/S11 无交点。于是 `y_intercept` 仍为 NaN。
- 因此，**在 v0.1 IR（stop 只能在 S1）下，单靠改 CA 无法得到能完成 full-field 主光线追迹的 14 面版本**。必须修改面形（重设计）或让引擎在截断光线时停止追踪/用透射光束的质心定义像高。

### 4.1 光阑/口径近似试验（Ex1）

| 模型 | 面数 | TTL | 0.3 视场 MTF | 0.5 视场 MTF | full-field 主光线 |
|---|---|---|---|---|---|
| 光阑在 S1/L1，on-axis CAs | 14 | 6.115 | 0.000/0.000 | 0.000/0.000 | 非有限 |
| 光阑在 S1/L1，field08 CAs | 14 | 6.115 | 0.023/0.037 | 0.044/0.006 | 非有限 |
| 光阑窗口（近空气平板，16 面），field08 CAs | 16 | 6.804 | 0.046/0.023 | 0.039/0.054 | 非有限 |
| 光阑在 L1 内部（仅诊断，不可由 v0.1 IR 表示） | — | — | — | — | S12 (L6 back) 失败；S11 主光线高 2.294 mm |

结论：table 中的 16 面窗口没有修复 full-field，偏轴 MTF 也没有改善；把光阑放到 L1 内部（另一种负号解释）同样在 S12 失败。**stop@L1 的光阑近似反而是现有引擎下最不坏的近似**，但它与真实光阑位置有约 0.69 mm 的差别，偏轴光束中心因此不同，是后续重设计需要重新引入的自由度。

## 5. 优化尝试

| 尝试 | 变量 | 预算 | 引擎一阶 merit 初始→最好 | 结果 on-axis MTF | 结论 |
|---|---|---|---|---|---|
| Ex3 field08 一阶曲率 polish | S1,3,5,7,9,11,13 曲率 ±0.08 | 50 | 0.04310 → 0.04310 | 0.787 | 没有接受任何一步；一阶 merit 对当前解已是局部平台 |
| Ex3 field08 后焦 polish | S14 厚度 ±0.05 | 20 | 0.04310 → 0.00874 | 0.128 | 一阶 merit 改善（paraxial focus offset→0），但真实 MTF 从 0.787 塌到 0.128，RMS 0.64→2.90 µm；一阶最优焦面不是 MTF 最优焦面 |

- 没有运行引擎的真实光线 MTF 优化：`optimize(..., mode='mtf')` 在初始化时也会走 `image_height_real_mm` 的 Hy=1.0 主光线，因而对 6 例全部立即失败（与 section 3.3 同一错误）。
- 按任务“至少一轮 first-order 或真实光线优化”的要求，上述两轮 first-order 优化已完成并保存；最终仅按用户明确要求导入一份首选研究种子（见 6.1）。
- 若继续，建议实现一个独立的真实光线 merit（在 field 0–0.8 上用透射光束的 MTF/质心，不经 `image_height_real`），或直接重设计 L4/L5/L6 的曲率/非球面和 CA，使 full-field 主光线不进入外推区。

## 6. 候选与后续重设计起点

### 6.1 库候选

**按用户明确要求，仅导入首选研究种子 Ex3 field08。** 库 ID：`e917395ef30c45ba`，tag：`search-us-ex3-field08`。它不是严格通过目标的量产候选：6 例全部未通过目标 MTF，而且服务端 `analyze` 仍会在 field=1.0 的 image_height_real 处失败（section 3.3）；导入仅用于研究种子。其余 5 例和其他 CA 方案未导入。

本地保存的完整 JSON：

- `seeds/ex{1..6}-onaxis.json`、`seeds/ex{1..6}-field08.json`、`seeds/ex{1..6}-safe.json`（6 例 × 3 种 CA 方案；完整 14 面 IR）
- `candidates/us11635587-ex3-field08-seed.json`、`candidates/us11635587-ex4-field08-seed.json`、`candidates/us11635587-ex6-field08-seed.json`（从 seeds 复制的首选重设计起点 IR；其中 Ex3 已按用户要求导入库，ID `e917395ef30c45ba`，Ex4/Ex6 未导入）
- `candidates/ex3-field08-firstorder.json`（一阶曲率 polish；与初始相同）
- `candidates/ex3-field08-bfpolish.json`（一阶后焦 polish；MTF 变差，仅诊断）
- `results/*.json`、本报告的完整表格 `report_tables.md`、`us11635587-examples.json`（专利原始数据解析结果）

### 6.2 为什么 Ex3 / Ex4 / Ex6 值得作为后续起点

**Ex3（首选，接近目标的 on-axis 起点）**

- 与目标 IH/FOV 匹配：缩放后 native IH 5.152 mm（目标 5.160），HFOV 42.5°。
- TTL 6.196 mm，距 7.0 有 0.804 mm 余量；几何 valid，最小间隙 0.065 mm。
- 6 例中 **on-axis MTF 最高（0.787）**、on-axis RMS 最小（0.64 µm），最接近 0.83 的轴上目标。
- Ex1–3 中 0.5 视场 sagittal MTF 最高（0.111；Ex1 0.044、Ex2 0.008），说明其后组在中等视场相对更有潜力。
- 失败点 S10→S11（L5 back→L6 front），空气中光线角 57.9°；重设计时优先处理 L5/L6 边缘与 L4/L5/L6 的 CA/斜率。它适合作为“把 on-axis 推过 0.83、再修 0.3–0.8 视场”的主起点。

**Ex4（偏轴 0.3/0.5 视场最好，但 TTL 极紧、需扩视场/扩像高）**

- 6 例中 **0.3 视场 MTF 最高（0.474/0.397）**，0.5 视场也最高（0.251/0.171）；0.8 视场 MTF 0.035/0.153，0.8 透过率 21.8%。
- 原生 F/1.55（比目标 F/1.85 更快）；按目标 EPD 降速后仍有较好的偏轴表现，说明其后组对场曲/像散的校正思路值得借用。
- 需要解决：native IH 4.458 mm、HFOV 38.4°，必须扩到目标 42.5°/5.16 mm；适配 TTL 6.992 mm，只有 0.008 mm 余量，任何扩视场/增厚都需要同时减薄其他组。
- 失败点 S8→S9（L4 back→L5 front），空气中光线角 68.9°；边缘组重设计时可先处理此处。
- 适合作为“偏轴/像散/场曲重设计”的参考起点，或用于给 Ex3 的后组提供初始构型。

**Ex6（TTL 余量比 Ex4 好、0.8 视场透过率最高，但 on-axis 较弱）**

- 0.3 视场 MTF 0.305/0.353，0.5 视场 0.207/0.162；0.8 视场透过率 39.3%（Ex4/Ex5/Ex6 中最高），0.8 MTF 0.089/0.007。
- TTL 6.905 mm，余量 0.095 mm，比 Ex4 的 0.008 mm 宽松；几何 valid，最小间隙 0.044 mm。
- 需要解决：on-axis MTF 只有 0.489（需先提高轴上对比度），且 native IH 4.447 mm/HFOV 38.4° 同样需要扩视场/扩像高。
- 失败点 S8→S9（同 Ex4），空气中光线角 60.4°。
- 适合作为“边缘视场透过率/TTL 折中”的次级起点，或和 Ex4 一起作为偏轴优化对照。

**Ex1/Ex2/Ex5 的定位**：Ex1 与 Ex2/Ex3 同族但 on-axis 0.688、0.767，且 Ex1 的 full-field 失败是明确的 L4 back TIR（44.1°）；Ex2 与 Ex3 很接近但 on-axis 0.767、0.5 视场 0.008；Ex5 on-axis 最低档之一（0.600）且 L5 back TIR 75.3°。它们保留作对照和族内差异验证，不作为首选。

## 7. 限制

- 专利未给 clear aperture；所有 CA 都是估计。`onaxis` 是已有种子的 1.05× 约定，`safe/field08` 是探索上界，不是制造口径或公差结果。
- 光阑近似：主 IR 把专利 L1 前 0.69–0.70 mm 的光阑移到 S1/L1；真实光阑位置只能通过 16 面窗口或重设计近似。16 面窗口改变了 `lens_count`，不是 7P 库约定。
- IR filter 用空气等效后焦替代；专利 BF 与空气等效最后厚度有 ~0.0003 mm 的取整差（Ex1 校验）。
- MTF 是 d 线单色、SampledMTF、pupil_grid 32；不是多色（F/d/C）加权 MTF，也不是衍射/公差/相对照度验证。目标给出 F/d/C，但当前引擎接口一次仅一个波长。
- 目标 MTF 很高（0.83/0.79/0.72/0.66 @125 lp/mm），6 例中最好的 on-axis 也只有 0.787；偏轴更是数量级差距（很多为 ~0.01–0.1 或无法计算）。这是“种子搜索”的起点评估，不是可量产结论。
- 服务/引擎未修改。建议后续由维护者决定是否： (a) 在 `image_height_real` 中允许 full-field 主光线被截断（用透射光束质心或跳过该诊断），或 (b) 在非球面/光阑处理上让被截断光线终止，避免外推区 TIR；否则这类真实存在渐晕的专利镜头无法进入 MTF 评估。这是与具体专利无关的引擎层限制。
- 未做公差、热分析、衍射极限/FFT MTF 对照、多色加权、杂光/相对照度、可制造性（斜率/最小边缘厚度/注塑）评估。

## 8. 复现

Python：`C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe`

```powershell
cd C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design
$py = 'C:\Users\oxyfl\.dsh\optical-design-venv\Scripts\python.exe'
& $py experiments\us-patent\parse_patent.py            # HTML -> us11635587-examples.json
& $py experiments\us-patent\baseline.py                # seeds + results/baseline-summary.json
& $py experiments\us-patent\diagnose_fullfield.py      # full-field chief failure surfaces
& $py experiments\us-patent\diagnose_incidence.py       # TIR incidence / asphere extrapolation
& $py experiments\us-patent\explore_stop.py            # stop window + stop-behind diagnostic
& $py experiments\us-patent\optimize_first_order.py    # first-order curvature polish
& $py experiments\us-patent\optimize_bf.py             # back-focus polish
& $py experiments\us-patent\make_tables.py             # report_tables.md
```

脚本：

- `parse_patent.py`：从本地 HTML 解析 6 个实施例（含 stop、filter、A4–A20）。
- `us_patent_lib.py`：缩放、CA 方案、引擎/自定义光线评估、MTF、compact summary。
- `baseline.py`：6 例 × 3 种 CA 方案。
- `diagnose_fullfield.py` / `diagnose_incidence.py`：失败面、主光线、入射角、TIR 诊断。
- `explore_stop.py`：光阑窗口和光阑在 L1 内部的诊断。
- `optimize_first_order.py` / `optimize_bf.py`：一阶优化及结果。
- `make_tables.py`：从 JSON 重新生成本报告表格。

## 9. 附录：完整表格

以下表格由 `make_tables.py` 从保存的 JSON 自动生成；`report_tables.md` 是同内容文件。

### A. Source and scaled first-order parameters

| Ex | source f | source Fno | source HFOV | source IH | source TTL | scale s | scaled f | target Fno | target EPD | scaled native IH | scaled native HFOV | adapted TTL | min gap | focus offset |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5.99 | 1.85 | 42.5 | 5.6 | 6.64 | 0.921536 | 5.5238 | 1.8513 | 2.9838 | 5.161 | 42.5 | 6.1152 | 0.0344 | -0.01839 |
| 2 | 6.0 | 1.85 | 42.5 | 5.6 | 6.73 | 0.920000 | 5.5268 | 1.8523 | 2.9838 | 5.152 | 42.5 | 6.1952 | 0.0625 | -0.01787 |
| 3 | 6.0 | 1.85 | 42.5 | 5.6 | 6.73 | 0.920000 | 5.5278 | 1.8526 | 2.9838 | 5.152 | 42.5 | 6.1960 | 0.0649 | -0.01854 |
| 4 | 3.9 | 1.55 | 38.4 | 3.15 | 4.94 | 1.415385 | 5.5287 | 1.8529 | 2.9838 | 4.458 | 38.4 | 6.9920 | 0.0497 | -0.02468 |
| 5 | 4.03 | 1.6 | 37.6 | 3.15 | 4.98 | 1.369727 | 5.5212 | 1.8504 | 2.9838 | 4.315 | 37.6 | 6.8270 | 0.0411 | 0.00144 |
| 6 | 3.91 | 1.55 | 38.4 | 3.15 | 4.89 | 1.411765 | 5.5267 | 1.8523 | 2.9838 | 4.447 | 38.4 | 6.9050 | 0.0438 | 0.00263 |

Stop printed d (object side of L1, magnitude) and scaled offset: 
| Ex | printed d (mm) | scaled offset (mm) | last surface to image (mm, filter air-equivalent) |
|---|---|---|---|
| 1 | -0.746 | 0.6875 | 0.9283 |
| 2 | -0.7346 | 0.6758 | 0.9308 |
| 3 | -0.7649 | 0.7037 | 0.9421 |
| 4 | -0.407 | 0.5761 | 1.2931 |
| 5 | -0.43 | 0.5890 | 1.2039 |
| 6 | -0.431 | 0.6085 | 1.2814 |

### B. Scaled prescription (on-axis scheme; R=1/c, 0=flat)


**Example 1** (scale 0.921536; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.8615 | 0.8227 | 1.544 | 55.93 | -0.18974 | -0.0434958 | 1.5665 |
| S2 | 6.3246 | 0.0558 | AIR | - | -10.049 | -0.0184662 | 1.5024 |
| S3 | 12.6899 | 0.2765 | 1.671 | 19.24 | 0 | -0.0248317 | 1.4480 |
| S4 | 5.0820 | 0.3865 | AIR | - | 0 | -0.0119443 | 1.2439 |
| S5 | 11.8038 | 0.2799 | 1.671 | 19.24 | 0 | 0.00911231 | 1.2099 |
| S6 | 10.1251 | 0.2464 | AIR | - | 0 | -0.0640984 | 1.1795 |
| S7 | 40.4153 | 0.3419 | 1.544 | 55.93 | 0 | 0.0137577 | 1.1112 |
| S8 | -27.6387 | 0.3166 | AIR | - | 0 | 0.0483213 | 1.0633 |
| S9 | 0.0000 | 0.3809 | 1.614 | 25.59 | 0 | 0.0789697 | 0.9568 |
| S10 | 0.0000 | 0.4437 | AIR | - | 0 | 0.0535555 | 0.8923 |
| S11 | 7.4069 | 0.4752 | 1.535 | 55.69 | 0 | 0.0503993 | 0.7481 |
| S12 | -10.3385 | 0.5709 | AIR | - | 0 | 0.0484293 | 0.6489 |
| S13 | -16.7739 | 0.5900 | 1.535 | 55.69 | 0 | -0.139905 | 0.4201 |
| S14 | 2.2848 | 0.9283 | AIR | - | -10.733 | -0.0695578 | 0.2821 |

**Example 2** (scale 0.920000; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.9312 | 0.8286 | 1.544 | 55.86 | 0 | -0.011121 | 1.5665 |
| S2 | 7.1347 | 0.0807 | AIR | - | 0 | -0.0271712 | 1.4879 |
| S3 | 13.1312 | 0.2760 | 1.671 | 19.24 | 0 | -0.0307501 | 1.4315 |
| S4 | 5.1562 | 0.4261 | AIR | - | 0 | 0.000870234 | 1.2402 |
| S5 | 15.8537 | 0.2782 | 1.671 | 19.24 | 0 | -0.0436861 | 1.1891 |
| S6 | 13.4774 | 0.3005 | AIR | - | 0 | -0.0404564 | 1.1674 |
| S7 | -14.0631 | 0.4742 | 1.544 | 55.86 | 0 | 0.029234 | 1.0970 |
| S8 | -5.1613 | 0.1905 | AIR | - | 0 | 0.124066 | 1.0552 |
| S9 | -7.1235 | 0.3220 | 1.614 | 25.58 | 0 | 0.151685 | 0.9759 |
| S10 | -12.2789 | 0.4349 | AIR | - | 15.756 | 0.0480631 | 0.9346 |
| S11 | 3.9889 | 0.4541 | 1.535 | 55.66 | 0 | 0.00928597 | 0.7637 |
| S12 | 24.2257 | 0.7492 | AIR | - | 0 | 0.0434744 | 0.6579 |
| S13 | -42.5669 | 0.4494 | 1.535 | 55.66 | 0 | -0.156957 | 0.3787 |
| S14 | 2.2196 | 0.9308 | AIR | - | -12.347 | -0.0738398 | 0.2733 |

**Example 3** (scale 0.920000; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 1.9082 | 0.8329 | 1.544 | 55.86 | 0 | -0.0117515 | 1.5665 |
| S2 | 6.2910 | 0.0776 | AIR | - | 0 | -0.024855 | 1.4788 |
| S3 | 8.7244 | 0.2760 | 1.671 | 19.24 | 0 | -0.0387577 | 1.4233 |
| S4 | 4.4658 | 0.4193 | AIR | - | 0 | -0.00489456 | 1.2312 |
| S5 | 12.5356 | 0.2823 | 1.671 | 19.24 | 0 | -0.0359632 | 1.1837 |
| S6 | 11.4218 | 0.2740 | AIR | - | 0 | -0.0387099 | 1.1575 |
| S7 | -22.4557 | 0.4314 | 1.544 | 55.86 | 0 | 0.0387733 | 1.0888 |
| S8 | -6.0519 | 0.1913 | AIR | - | 0 | 0.126043 | 1.0413 |
| S9 | -8.2930 | 0.3674 | 1.671 | 19.24 | 0 | 0.140565 | 0.9635 |
| S10 | -14.6332 | 0.4366 | AIR | - | 16.4 | 0.0594953 | 0.9137 |
| S11 | 4.5813 | 0.4652 | 1.535 | 55.66 | 0 | 0.0399594 | 0.7504 |
| S12 | 75.0051 | 0.6019 | AIR | - | 0 | 0.0555289 | 0.6420 |
| S13 | -58.6976 | 0.5980 | 1.535 | 55.66 | 0 | -0.140144 | 0.4143 |
| S14 | 2.1897 | 0.9421 | AIR | - | -10.9 | -0.0598805 | 0.2739 |

**Example 4** (scale 1.415385; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.6354 | 0.9782 | 1.544 | 55.86 | 0 | -0.00101556 | 1.5665 |
| S2 | 8.4559 | 0.0497 | AIR | - | 0 | -0.0319663 | 1.4429 |
| S3 | 6.1643 | 0.3114 | 1.661 | 20.37 | 3.5799 | -0.0309814 | 1.4079 |
| S4 | 5.0477 | 0.5860 | AIR | - | -1.4339 | 0.00779006 | 1.3111 |
| S5 | 20.6209 | 0.3255 | 1.671 | 19.24 | 0 | 0.00570091 | 1.1892 |
| S6 | 15.9374 | 0.1410 | AIR | - | 0 | 0.028553 | 1.1543 |
| S7 | 26.5269 | 0.6167 | 1.535 | 55.66 | 0 | -5.20356e-05 | 1.1337 |
| S8 | 24.5971 | 0.3241 | AIR | - | 0 | -0.0470133 | 1.0696 |
| S9 | 6.1739 | 0.3739 | 1.614 | 25.58 | 0 | -0.0694772 | 0.9777 |
| S10 | 3.6777 | 0.1548 | AIR | - | 0 | -0.106225 | 0.9130 |
| S11 | 3.3271 | 0.7915 | 1.535 | 55.66 | -9.5 | 0.0177462 | 0.8692 |
| S12 | -4.1284 | 0.4383 | AIR | - | -6.5 | 0.0786137 | 0.7228 |
| S13 | 15.5692 | 0.6078 | 1.535 | 55.66 | 0 | -0.0950265 | 0.5258 |
| S14 | 1.7629 | 1.2931 | AIR | - | -5.9964 | -0.0520798 | 0.3656 |

**Example 5** (scale 1.369727; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.5432 | 0.9866 | 1.544 | 55.86 | 0 | 0.000713625 | 1.5665 |
| S2 | 9.3765 | 0.0411 | AIR | - | 0 | -0.0339801 | 1.4422 |
| S3 | 6.4502 | 0.3013 | 1.661 | 20.37 | 4.9176 | -0.0326558 | 1.4060 |
| S4 | 4.9517 | 0.6510 | AIR | - | -0.71347 | 0.00927449 | 1.3024 |
| S5 | -20.5459 | 0.3013 | 1.614 | 25.58 | 0 | 0.0176436 | 1.1702 |
| S6 | -36.9826 | 0.0441 | AIR | - | 0 | 0.0490678 | 1.1433 |
| S7 | 15.8243 | 0.5599 | 1.535 | 55.66 | 0 | 0.00405268 | 1.1308 |
| S8 | 19.3163 | 0.3963 | AIR | - | 0 | -0.0495161 | 1.0692 |
| S9 | 6.8552 | 0.3796 | 1.614 | 25.58 | 0 | -0.0694412 | 0.9590 |
| S10 | 3.3512 | 0.1326 | AIR | - | 0 | -0.117478 | 0.8901 |
| S11 | 3.0937 | 0.7513 | 1.535 | 55.66 | -8.0236 | 0.0183374 | 0.8521 |
| S12 | -4.2482 | 0.4960 | AIR | - | -4.1976 | 0.088404 | 0.7130 |
| S13 | 17.6669 | 0.5820 | 1.535 | 55.66 | 0 | -0.105486 | 0.4947 |
| S14 | 1.7772 | 1.2039 | AIR | - | -6.2352 | -0.0578142 | 0.3426 |

**Example 6** (scale 1.411765; A4 shown; full A4–A20 in JSON)

| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |
|---|---|---|---|---|---|---|---|
| S1 | 2.6208 | 0.9867 | 1.544 | 55.86 | 0 | -0.000616731 | 1.5665 |
| S2 | 8.3873 | 0.0438 | AIR | - | 0 | -0.032484 | 1.4401 |
| S3 | 6.0472 | 0.3174 | 1.661 | 20.37 | 3.8519 | -0.0305946 | 1.4060 |
| S4 | 4.9244 | 0.5506 | AIR | - | -1.4371 | 0.00786908 | 1.3064 |
| S5 | 23.4007 | 0.3568 | 1.671 | 19.24 | 0 | 0.00563712 | 1.1940 |
| S6 | 11.9384 | 0.0994 | AIR | - | 0 | 0.0281636 | 1.1542 |
| S7 | 14.3684 | 0.6877 | 1.535 | 55.66 | 0 | 0.00281662 | 1.1409 |
| S8 | 13.4335 | 0.2670 | AIR | - | 0 | -0.0481701 | 1.0665 |
| S9 | 4.2353 | 0.3723 | 1.614 | 25.58 | 0 | -0.0746666 | 0.9895 |
| S10 | 4.3765 | 0.3131 | AIR | - | 0 | -0.0944544 | 0.9256 |
| S11 | 3.8293 | 0.6452 | 1.535 | 55.66 | -5.6396 | 0.0147048 | 0.8339 |
| S12 | -5.5199 | 0.4444 | AIR | - | -12.458 | 0.078388 | 0.7038 |
| S13 | 21.1765 | 0.5394 | 1.535 | 55.66 | 0 | -0.0931398 | 0.5093 |
| S14 | 1.8367 | 1.2814 | AIR | - | -6.2765 | -0.0524408 | 0.3660 |

### C. Baseline (on-axis CAs) and traceable-field results

On-axis CAs = 1.05× on-axis marginal height. MTF is monochromatic SampledMTF at 125 lp/mm, 587.6 nm, pupil_grid 32.
| Ex | on-axis RMS (um) | on-axis MTF sag/tan | 0.3 field MTF (field08) sag/tan | 0.5 field MTF (field08) sag/tan | 0.8 field MTF (field08) sag/tan | 0.8 field transmission (field08) |
|---|---|---|---|---|---|---|
| 1 | 1.69 | 0.688/0.688 | 0.023/0.037 | 0.044/0.006 | 0.012/0.032 | 0.004 |
| 2 | 0.83 | 0.767/0.767 | 0.042/0.014 | 0.008/0.011 | ERR | 0.002 |
| 3 | 0.64 | 0.787/0.787 | 0.036/0.044 | 0.111/0.024 | 0.038/0.045 | 0.000 |
| 4 | 1.13 | 0.706/0.706 | 0.474/0.397 | 0.251/0.171 | 0.035/0.153 | 0.218 |
| 5 | 1.64 | 0.600/0.600 | 0.299/0.300 | 0.081/0.062 | 0.031/0.053 | 0.175 |
| 6 | 1.89 | 0.489/0.489 | 0.305/0.353 | 0.207/0.162 | 0.089/0.007 | 0.393 |

Engine analyze (optiland, default settings 587.6 nm, pitch 1.0, pupil_grid 32):
| Ex | reuses seed? | first-order EFL | F-number | TTL | geometry valid | engine spot | engine MTF | error |
|---|---|---|---|---|---|---|---|---|
| 1 | - | 5.5238 | 1.8513 | 6.1152 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 2 | - | 5.5268 | 1.8523 | 6.1952 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 3 | - | 5.5278 | 1.8526 | 6.1960 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 4 | - | 5.5287 | 1.8529 | 6.9920 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 5 | - | 5.5212 | 1.8504 | 6.8270 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |
| 6 | - | 5.5267 | 1.8523 | 6.9050 | True | False | False | ValueError: non-finite optical result (invalid ray or system) |

### D. Field-1.0 chief-ray failure diagnosis (field08 scheme)

| Ex | mechanism | surface | chief height / CA at last finite surface (onaxis CA) | detail |
|---|---|---|---|---|
| 1 | TIR at glass->air surface | S8 | 1.80× (y=1.917, CA=1.063) | y=1.9166 mm, incidence 44.11° > critical 40.37° (nd=1.544) |
| 2 | asphere intersection failure in air after previous surface | S10→S11 | 2.59× (y=2.420, CA=0.935) | air ray angle 48.51° after S10; estimated r at S11 = 2.911 mm, sag≈-0.633 mm (asphere extrapolation) |
| 3 | asphere intersection failure in air after previous surface | S10→S11 | 2.75× (y=2.508, CA=0.914) | air ray angle 57.88° after S10; estimated r at S11 = 3.204 mm, sag≈1.699 mm (asphere extrapolation) |
| 4 | asphere intersection failure in air after previous surface | S8→S9 | 1.82× (y=1.944, CA=1.070) | air ray angle 68.94° after S8; estimated r at S9 = 2.786 mm, sag≈-65.184 mm (asphere extrapolation) |
| 5 | TIR at glass->air surface | S10 | 3.05× (y=2.714, CA=0.890) | y=2.7142 mm, incidence 75.29° > critical 38.29° (nd=1.614) |
| 6 | asphere intersection failure in air after previous surface | S8→S9 | 1.84× (y=1.958, CA=1.067) | air ray angle 60.40° after S8; estimated r at S9 = 2.428 mm, sag≈-0.47 mm (asphere extrapolation) |

### E. Optimization attempts

| attempt | variables | budget | merit initial → best | resulting on-axis MTF | note |
|---|---|---|---|---|---|
| Ex3 field08 first-order curvature polish | S1,3,5,7,9,11,13 curvature ±0.08 | 50 | 0.04310 → 0.04310 | 0.787 | no accepted step |
| Ex3 field08 first-order back-focus polish | S14 thickness ±0.05 | 20 | 0.04310 → 0.00874 | 0.128 | first-order merit improves, MTF collapses |

No real-ray engine optimization was possible: the engine's `optimize` mode starts by evaluating the same field-1.0 image-height term that fails for every seed. A custom real-ray optimizer was not required by the task and no candidate met the strict target.

### F. Stop / clear-aperture exploration (Ex1)

| model | surfaces | TTL | 0.3 field MTF | 0.5 field MTF | full-field chief |
|---|---|---|---|---|---|
| stop at S1/L1, on-axis CAs | 14 | 6.115 | 0.000/0.000 | 0.000/0.000 | non-finite |
| stop at S1/L1, field08 CAs | 14 | 6.115 | 0.023/0.037 | 0.044/0.006 | non-finite |
| stop window (near-air plate, 16 surfaces), field08 CAs | 16 | 6.804 | 0.046/0.023 | 0.039/0.054 | non-finite |

