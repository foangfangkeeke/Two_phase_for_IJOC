# 无线充电实验

## 论文实验图复现

当前实验与出图分支为 `main`，论文撰写分支为 `paper-writing-dwc`。
在仓库根目录运行 `python manuscript/reproduce_submission_figures.py`，可生成 9 张矢量图，并复制含照片的引言图。
绘图依赖、图与数据的对应关系及求解入口见 [定稿复现说明](manuscript/REPRODUCE_SUBMISSION.md)。

## 固定排班与重新排班对比（Table 3，S1-C4）

[对比结果](experiments/evsp_2026-12-25/comparison.csv)和[逐线路下界](experiments/evsp_2026-12-25/H_by_route.csv)对应 3、12、28 条线路与 10、20、50 条候选道路的九种组合。每组使用 `data/R*_N5_data/base` 的基础时刻表，每站 4 个插头。[原始记录](experiments/evsp_2026-12-25/runs.zip)保留每次求解的 COPT 日志和完整解，超时未获可行解时仅附结果记录。

在仓库根目录运行 `python -B scripts/evsp/verify_table3.py` 可用 Python 3.10+ 重放已有方案、核对上下界并输出损失区间，无需求解器。各模型保留各自的下界。可行方案的成本可作为同一网络下候选集相同或更大的联合模型的上界，固定布局模型还要求所选道路相同。

配置好 Release Ninja 后，在仓库根目录依次运行下列命令复现 EC.6 解析上界。只编译时刻表计算程序，无需重跑 MILP。

```powershell
cmake --build out/build/x64-ninja --config Release --target timetable
out/timetable.exe
out/timetable.exe --s5
python -B scripts/evsp/reproduce_ec6.py
```

默认输出 S1 的 `H.csv` 和 `H_by_route.csv`，加 `--s5` 后输出 `H_S5.csv` 和 `H_S5_by_route.csv`。两组均按有插头终点的首班 5 分钟、接续班次 10 分钟计算全天插电供能上界。S5 按五场景累计通行时间降序选取共同候选路段，同分按有向站号对升序排列，再按 `scenarioCfg.txt` 的概率加权各场景成本下界。

脚本用 S1 归档的 EA 可行成本和 S5 的 [R-TPILS 终止日志](experiments/final_2026-11-07/logs)（`*_full.log`，保留六位小数）分别计算 `100 × (U/H − 1)`，显示时向上保留两位小数。复算表存入 `outputs/evsp_ec6/`。其中 `comparison.csv` 仅重算 S1 的 `H` 和 `EC6_pct` 两列，`comparison_S5.csv` 对应[九组 S5-C4 结果](experiments/evsp_2026-12-25/comparison_S5.csv)。

如需重新求解 MILP，在仓库根目录运行 `cmake --build out/build/x64-ninja --config Release --target evsp_zero`。下例重跑一组实验，输出目录须为新目录。

```powershell
out/evsp_zero.exe 3 10 ea outputs/R3-F10
out/evsp_zero.exe 3 10 fixed outputs/R3-F10
out/evsp_zero.exe 3 10 full outputs/R3-F10
```

`ea` 固定排班，`fixed` 固定 EA 布局，`full` 联合优化。后两者都使用 EA 成本上限，不传入初始解。三者均使用 COPT 8.0.7、12 线程、7200 秒时限，绝对和相对目标间隙均为 0。限时算例再次求解时上下界可能变化。

## 当前结果

[全量结果表](experiments/final_2026-11-07/results.md) | [两行表头 HTML](experiments/final_2026-11-07/results.html) | [逐项日志索引](experiments/final_2026-11-07/analysis/log_index.md)

| 组别 | 结果位置 |
|---|---:|
| 主表 | 45 |
| Lifted VI 开／关（R12、R28） | 4 |
| R28 Full / L2P | 16 |
| 合计 | 65 |

共 57 份独立原始日志、14 个用例，当前选定范围无待跑项。

- [结果数值](experiments/final_2026-11-07/results.json)、[输入对应](experiments/final_2026-11-07/cases.json)、[缺失信息](experiments/final_2026-11-07/MISSING.md)。
- [版本对应](experiments/final_2026-11-07/versions.json)：33 份日志对应 7d932b9 / 98f7719a，24 份对应 c29cdc5 / a14be609；源码快照和 exe 已保存。
- [原始日志复核](experiments/final_2026-11-07/analysis/raw_review.json)、[全部文件校验值](experiments/final_2026-11-07/manifest.json)。

## 代码和用例

当前工作区的 `src/` 与提交 `83d3156`、[Section 5.3 源码快照](experiments/section53_2026-11-09/versions/ef_audit/source_snapshot.zip) 一致。该版本的 [EF／固定方案审计 exe](experiments/section53_2026-11-09/versions/ef_audit/wireless.exe) 用于 Section 5.3 的 EF 和审计记录，以及电价实验的 EF 和审计记录。

主表、VI 和 R28 Full／L2P 的日志按 [版本索引](experiments/final_2026-11-07/versions.json) 分别对应 `7d932b9` 或 `c29cdc5` 的归档源码与 exe。Section 5.3 和电价实验的 Full 记录使用 [c29cdc5 exe](experiments/final_2026-11-07/versions/c29cdc5/wireless.exe)。复现具体结果时，以各包的清单、日志和归档版本为准。

逐项记录中的 `original_launch` 路径保留原运行机器的位置；复现时使用版本索引所指的归档 exe。旧冻结包已从当前发布树移出，其版本证据仍保存在上述归档和 Git 历史中。

正式数据按 R/N 命名，scenarioCfg.txt 确定场景组合和顺序，F/C 为运行参数。运行需要 COPT 8.0.7 和有效许可证；构建使用 AGENTS.md 记录的直接 Ninja 命令。

## 拉取

```powershell
git clone --single-branch --branch main git@github.com:foangfangkeeke/Two_phase_for_IJOC.git wireless-results
cd wireless-results
```

已有目录在同一分支执行 `git pull --ff-only`。
