# R28-S5-F50-C4 敏感性补跑

归档包含 12 份变体配置、20 次独立求解的原始日志、终止结果、启动参数和最终可行方案，
以及 12 个新增配对结果。对 DWC 建设成本的补跑复用原无 DWC 的 EF 基准。
变体只覆盖 `globalCfg.txt`，其他文件由 `data/R28_N5_data` 提供。
`runset.json` 记录输入哈希、执行顺序和归档求解器版本。
`result.json` 的 `raw_log`、`plan` 相对于各自运行目录，`native_log` 记录
原求解器写出的日志名。每个 `raw.log` 保留原字节，方案首行记录原日志哈希。
补跑归档保留实际运行的零成本用例，投稿图只展示正的电池单价和 DWC 建设单价；
日夜价差为零的档位表示日夜同价。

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
