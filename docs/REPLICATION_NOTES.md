# Replication branch review notes

Moved from the writing checklist on 2026-11-11. These four items are internal input checks or repository maintenance notes. They do not require additional manuscript sections or appendices. The ILS naming and ILP/QP explanations are complete; the author will track IJOC formatting separately.

- [ ] **核查备忘：转场 link 的输入一致性。** 用户确认：相邻上、下行 trip 的衔接通过在上行 trip 末尾增加虚拟站表示，转场 link 的能耗计入该 trip，原有停留时间保留。第三章已说明 links 和 duties 包含相邻 trips 间的行驶，正文已有相应模型范围。已有只读检查显示最终实验分支 R12-N5 和 R28-N5 的 10 个场景中，18,651 个相邻 trip 衔接的处理后站点编号一致。余下只是内部核查：虚拟站/转场段的距离、时间和能耗是否正确落入最终输入，是否漏计或重复计入，转场段的候选资格是否按实际生成规则处理。处理脚本、映射和核查记录可留在实验仓库；不要求正文增加预处理段落，也不据编号检查结果声称所有转场已验证正确。

- [ ] **核查备忘：仓库参数、成本口径与版本。** 第三章已声明代表日成本口径，第五章已有 USD 单位说明和 GitHub 入口，详细数值参数可以只放仓库。当前正式输入为电池成本 0.148 USD/kWh/day、日/夜电价 0.1922/0.1233 USD/kWh；归档记录中的 DWC 成本为 27 USD/km/day 及每条 link 的逆变器日成本 2.7 USD。余下只在复现材料中核对输入值、单位、配置/成本倍率及实验版本能否对应当前结果；实验设定值可以直接说明为设定值，不要求每项参数都有文献出处。若实际使用采购价折算日成本，才需核对所用换算规则；不要求倒推设施寿命，也不新增模型未包含的残值或车队调整费用。实际源码版本见[归档清单](../experiments/final_2026-11-07/manifest.json)。无需正文参数表或新附录；此前重复的成本来源工作集中在本备忘中。

- [ ] **核查备忘：repair 仓库说明与实际版本的一致性。** 第四章已有修复搜索顺序、前缀试探、单调割公式及有效性证明，足以介绍论文的核心方法。实验仓库另有 `HIERARCHICAL_REPAIR_NOTES.md`、`COST_GUIDED_FACILITY_REPAIR.md` 和 `REPAIR_FULL_CHECKLIST.md`，多项触发与前缀规则已写在其中。余下为仓库维护：核对这些说明与正式运行版本中的触发计数/重置、批次、证书复用、可行候选合并及容差是否一致，明确使用哪个版本。正文只需保持核心口径与实现一致，包括使用已证不可行的锚点、采用经过验证的可行解；上述实现细节无需逐项写入正文，也无需新增伪代码或恢复计算附录。

- [ ] **可选核查备忘：候选池形成及输入来源。** 第三章已将候选集定义为物理有向 links 的子集，第五章已说明按累计计划通行时间排序及固定线路/场景集合内 F10/F20/F50 的嵌套关系；归档分析也已重建 R28 排名，论文所需的选取规则已介绍。发布固定的处理后输入及实际选取代码即可让读者复现这些实例，无需在正文展开站点映射、全部候选站点对或原始路网整理流程。以后核查或重新生成输入时，再核对候选对形成、与转场段的关系及已有来源记录；这不是当前正文必补项。成本换算与版本集中在上方备忘中，不恢复旧 SWC+DWC 结果。
