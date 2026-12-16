# 7P 镜头：更换起点 + 512 起点优化报告

日期：2026-12-16（Asia/Shanghai）
预算：4 h；本次实际使用约 1 h 52 min，在多个 512 起点轮次与 LBFGS 抛光均平台化后提前停止。
目标：`examples/7p-target.json`（未修改）——7P、EFL 5.52 mm、F/1.85、IH 5.16 mm、TTL ≤ 7.0 mm、550 nm 下 125 lp/mm 的 MTF ≥ 0.83/0.79/0.72/0.66（0/0.3/0.5/0.8 视场）。

## 1. 最终结果

**库内最佳设计：`d483f13a1a4f420c`**
- 名称：`7P EP5 / 512-start AD + LBFGS conic polish merit 8.25`
- 标签：`starts512-lbfgs-af41-conic`
- 优化器记分：**merit 8.2511**
- 血缘：`8db6a0c9fba94da6 → af41033ccee24d76 → d483f13a1a4f420c`

插件官方 `optical_analyze`（Optiland/批处理回退，550 nm，125 lp/mm，32×32，robust）：
- EFL 5.5077 mm（目标 5.52，−0.22%）
- F/# 1.8459（目标 1.85，−0.22%）
- TTL 6.6408 mm（≤ 7.0）
- 真实主光线 IH 5.1594 mm（目标 5.16，差 −0.0006 mm）
- 几何 `min_gap = 0.0337 mm`，`valid = true`
- 近轴离焦 −0.0207 mm
- MTF S/T：
  - 0F 0.822 / 0.822
  - 0.3F 0.774 / 0.767
  - 0.5F 0.740 / 0.708
  - 0.8F 0.653 / 0.581

**稳健建模口径（stop-surface aimer + robust solver，32×32 live_mtf，550 nm）**：
- 0F：0.822 / 0.822，fill 1.000
- 0.3F：0.744 / 0.740，fill 0.908
- 0.5F：0.691 / 0.660，fill 0.827
- 0.8F：0.514 / 0.432，fill 0.308
- 588 nm 参考：0F 0.783；0.3F 0.764/0.716；0.5F 0.709/0.650；0.8F 0.523/0.421

结论：最终设计在插件记分上从本轮初始候选的 **242.82**（旧 IH 口径）/ **445.4**（修正 IH 后）降到 **8.25**，IH 基本落在目标；但稳健建模口径下 **MTF 目标仍未达成**，尤其 0.8F 的 pupil fill 仅 0.308，且 0.8F T 仅 0.432。588 nm 轴上衍射极限低于 0.83，MTF 的验收波长仍是未决事项。

## 2. 关键的 AD 移植根问题与修正

在 EP5 这类强非球面设计上，`engine/ad.py::_intersect` 原先把 Newton 初值放在“下一面顶点平面交点”：

```
t = (z_s - z) / N
```

对高视场主光线（例如 421c 的 1.0F 主光线）会在 S10 收敛到较后的根，导致主光线 IH 被严重低估：
- 421c/03974795：旧 AD 读数约 **2.71 mm**，稳健模型为 **5.189 mm**
- 旧 eea0879：旧 AD 读数 2.899 mm，稳健模型为 **8.270 mm**

改为从上一面位置向前找根：

```
t = torch.zeros_like(z)
```

后，库内所有有效设计的 AD 主光线 IH 与稳健 stop-aimer/robust-solver 结果一致（差值 < 1e-5 mm；7p-seed 的 IH 不受影响）。这使 `merit` 中的 IH 项终于真实可信。

其他引擎修正：
- 最终候选验证池从 4 个扩大到最多 32 个起点；当没有候选优于起点时回退到起点设计，避免把坏候选当成结果。
- 几何惩罚余量从 0.02 mm 调到 0.021 mm（验证仍要求 ≥ 0.02 mm），以减少优化器选中几何边缘候选的情况。
- 已用 `plugin_manager` 重启插件使 Python 光学服务加载修正；`tests/test_core.py`（5 项）与 `tests/test_ad.py`（3 项）通过。

## 3. 主要轮次（全部 AD 轮次均为 starts=512）

| 轮次 | 起点 | 结果 | merit | 说明 |
|---|---|---|---:|---|
| — | 421c | 未导入 | 842.69 | 高 fill 起点；顶候选多数几何越界，未采纳 |
| — | 03974795 | 未导入 | 976.60 | 旧 IH 口径下慢速改善，未跑完 |
| r1 | a183d（conic 变量集） | `139f42b20c564565` | 74.30 | 新起点分支，已导入 |
| r2 | 3b8c（conic 变量集） | `10a6f5321e3b4abc` | 63.48 | 已导入；后续作 LBFGS/AD 起点 |
| r5 | 10a6（宽曲率/conic） | `576aafbe7871437c` | 35.94 | 已导入；最终最佳分支的前身 |
| — | 3b8c 分支 LBFGS | `db9a2d2f713e460f` / `97fd55668584498e` | 12.66 / 12.64 | 已导入；后续平台化 |
| r10 | b3ac（宽 conic） | `51a51e42b50547ea` | 42.13 | 已导入；另一分支 |
| — | 8db6 + off-axis LBFGS | `af41033ccee24d76` | 8.258 | **最终最佳分支** |
| — | af41 + conic LBFGS | `d483f13a1a4f420c` | **8.2511** | **最终最佳** |

- 8db6、eea、b3ac、10a6 等起点还做了 LBFGS 抛光；其中 8db6 直接给出最终最佳分支。
- 10a6、576a、139f、b3ac 等起点在相同变量集下多次进入平台，后续 AD 轮次提前终止。
- 高阶非球面 LBFGS（`d483-high`）只把 merit 从 8.2511 改到 8.2509（< 0.001），未导入，视为数值噪声。
- 最终最佳并不是由某一次 512 起点 AD 直接产生，而是 **512 起点 AD 探索 + 对 8db6 系做 off-axis LBFGS 抛光** 的结果；512 起点轮次本身把 10a6 分支从 63.5 推到 35.9、把 b3ac 分支从 381.8 推到 42.1。

## 4. 文件与复现

- 脚本与结果：`experiments/starts512/`
  - `run_ad.py`：单轮 512 起点 AD（可配曲率/厚度/conic/asph/varset、lr、seed、IH 权重）
  - `lbfgs_polish.py`：全 merit LBFGS 抛光（offaxis / polish / conic / high 变量集）
  - `import_candidate.py`：通过本地服务 API 把候选作为 branch 导入
  - `screen_library.py`、`verify_ih_fix.py`、`test_intersect_init.py`、`compare_chief.py`：起点筛选与 IH 修正验证
  - `runs/`：每轮日志、result JSON、lens JSON
  - `live_mtf_*.json`：稳健 live_mtf 复核
- 最终候选 lens：`experiments/starts512/runs/starts512-lbfgs-af41-conic.lens.json`
- 最终 lens 的官方分析 run ID：`a2b9567bcda9467c`
- 相关未审核经验：`optical_lessons` 中 `aac321229e98400c`（最终版；此前同 run 的 `9c95ff33d849408e` 已由这一条摘要替代）

## 5. 下一步建议

1. **把优化目标切换到稳健 live-MTF**（stop aimer + robust solver + fill 约束），否则插件批处理口径在高视场会明显偏乐观（0.8F 插件 0.653/0.581，对稳健模型 0.514/0.432）。
2. **修复 0.8F 的真实 fill**（当前 0.308）或明确 low-fill/effective-pupil 的验收规则；这是比继续压插件 merit 更关键的差距。
3. 若必须坚持 512 起点 AD，建议直接在稳健 live-MTF 目标上做 LBFGS/无梯度局部抛光，并把插件结果只作快速筛选；继续在现有批处理 merit 上堆起点已接近收益上限。
4. 明确 0F 的 MTF 验收波长（550 nm 可行，588 nm 衍射极限约 0.827，低于 0.83）。

*本报告为工程研究记录，不构成生产或量产合格声明。*
