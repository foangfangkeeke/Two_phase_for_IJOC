# 论文定稿插图与实验复现

此工作流位于 `main`，为论文分支 `paper-writing-dwc` 生成 9 张矢量图，并附上含照片的引言图。
图的 LaTeX 标题、Note 和正文引用随论文维护。

## 出图

需要 Python 3.10+、Times New Roman、TeX Live 的 `pdflatex`（含
`extarticle` 和 `newtxtext`），以及 PATH 上的 `pdfinfo`、`pdfimages` 和
`pdffonts`。定稿图的输入均从当前目录树读取，无需访问其他提交或分支。

```powershell
python -m pip install -r manuscript/requirements-figures.txt
python -B scripts/verify_paper.py
python manuscript/reproduce_submission_figures.py
```

默认输出到 `outputs/submission_figures/`，也可用 `--output-dir` 指定目录。
入口核验生成图的页数、矢量内容和字体嵌入。引言图直接复制原 PDF。出图使用归档求解结果，无需 COPT。

| 输出目录 | 图 | 脚本和来源 |
| --- | --- | --- |
| 根目录 | 动态无线充电示意图 | [DWC_intro.pdf](figures/DWC_intro.pdf) |
| `ch03` | 任务链 | `figure-scripts/duty_chain_redraw.py` |
| `ch04` | 两阶段流程、修复搜索 | `figure-scripts/*_redraw.py` 内的图示定义 |
| `ch05` | 路网地图 | `chapter5_network_map_busrouter.py`，[地图数据](data/figure_inputs/) |
| `ch05` | Phase 2 的 C3 进展 | `chapter5_repair_modes_redraw.py`，归档的 Full、L2P 日志 |
| `ch05` | Jurong East 占桩、充电机会与电池、局部重分配 | `plot_jurong_planning.py`，[占桩和调度数据](data/figure_inputs/)，[固定方案审计](../experiments/section53_2026-11-09/) |
| `ch05` | 成本敏感性 | `plot_cost_sensitivity.py`，Section 5.3、电价实验和[补跑归档](../experiments/sensitivity_extension_2026-11-26/) |
| `supplement` | 五站点、40 场景访问变化热图 | `chapter5_station_visits_heatmap.py`，R28-S40 访问计数表 |

Jurong East 的平均占用图使用五个场景中每半小时的占桩分钟数。15 分钟示例采用两种方案各自的分钟记录。两个 JSON 快照、原始时刻表和固定方案汇总足以复画图中数据。固定方案日志只记录能量与机会汇总，不包含所有车辆的全天逐分钟调度。分别重求运营方案时，等价的充电时序可能不同。

原第 5 章数据出图和算法、计划审计入口仍可用于历史核查，见
[历史第 5 章复现说明](REPRODUCE_FIGURES.md)。

## 求解程序与补跑

当前源码和构建配置位于 [src](../src/) 和 [CMakeLists.txt](../CMakeLists.txt)。
按 [AGENTS.md](../AGENTS.md) 的直接 Ninja Release 命令构建，在当前克隆根目录
运行。求解需要 Windows、COPT 8.0.7 和有效的 COPT 许可证。
精确复现历史实验应使用各归档指定的 exe 和对应源码快照，版本索引见仓库
[README](../README.md)。

敏感性新增点的归档校验、串行补跑和中断恢复命令见
[敏感性补跑归档](../experiments/sensitivity_extension_2026-11-26/README.md)。
