# R28-S5-F50-C4 敏感性补跑

定稿敏感性图的补充数据包含 10 组配对成本，来自 17 次独立求解。

| 参数 | 基准值的比例 | 补跑次数 |
|---|---|---|
| DWC 建设成本 | 25%、175%、200% | 3 |
| 电池单价 | 25%、175%、200% | 6 |
| 日夜电价差 | 25%、75%、125%、175% | 8 |

DWC 建设成本变化时，未安装 DWC 的成本复用 C4 无 DWC 的 EF 基准。
每组配置只替换 `globalCfg.txt`，其余输入来自 `data/R28_N5_data`。
`runset.json` 保存输入、程序、求解参数、启动时间和每次运行的日志与方案哈希。
`runs/<任务名>/` 仅保存原始 `raw.log` 和 `final.plan`。
核验程序直接读取日志中的终止界和状态，逐项检查 `paired-results.csv`。

配对表保留各次求解的原始可行成本。电池单价为 25% 时，
允许安装 DWC 的模型找到的方案没有安装任何设施，成本也更低。
绘图时两种模型均采用该方案，因此该点的净节省为零。

在仓库根目录运行，只读校验及全新运行命令如下：

```powershell
python -m pip install -r manuscript/requirements-figures.txt
python scripts/analysis/run_sensitivity_extension.py verify
python scripts/analysis/run_sensitivity_extension.py prepare outputs/sensitivity-rerun
$env:Path = "C:/Program Files/copt80/bin;$env:Path"
python scripts/analysis/run_sensitivity_extension.py run outputs/sensitivity-rerun
```

`prepare` 只复制并核验文件，`run` 使用归档 exe 串行求解。新运行写入指定目录，
与本归档隔离。进程停止且状态仍在某个运行中的任务时，可在同一个目录使用
`python scripts/analysis/run_sensitivity_extension.py resume outputs/sensitivity-rerun`。
恢复入口会核对已完成任务并归档中断现场。Windows 需安装 COPT 8.0.7 和有效许可证。
