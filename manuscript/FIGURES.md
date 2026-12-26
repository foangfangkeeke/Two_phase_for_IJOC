# 历史插图与 LaTeX 排版

当前 10 张图请使用[定稿图复现说明](REPRODUCE_SUBMISSION.md)。以下记录对应早期稿件。

## 投稿用 PDF

本目录含 13 个单页矢量 PDF，每组图对应一个文件。多联图已经拼好，分面字母、坐标轴和图例在 PDF 内。主图标题、分面说明和 Note 用下方的 IJOC `\FIGURE` 示例从 LaTeX 排版。

从 `manuscript/main.tex` 编译时，`\FIGURE` 的三个参数依次为图文件、标题与标签、Note 正文。

绘图脚本、对应数据与求解入口见主分支的[定稿图复现说明](https://github.com/foangfangkeeke/Two_phase_for_IJOC/blob/235ca54aeda82213f8340ad6bf806076950285cb/manuscript/REPRODUCE_SUBMISSION.md)。

## 第 3 章 Problem Setting and Formulation

### Vehicle duty

- **Title** A vehicle duty with in-motion and plug-in charging opportunities.
- **拼接** 单图，正文通栏。
- **投稿 PDF** [duty-chain.pdf](ch03/duty-chain.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch03/duty-chain.pdf}}
    {A vehicle duty with in-motion and plug-in charging opportunities.\label{fig:daily-duty-operation}}
    {The shared plug-in location is shown on both duties. The selected DWC link supplies energy while the bus is in motion.}
\end{figure}
```

### Two-stage decisions

- **Title** Timing of infrastructure, battery sizing, and charging decisions under alternative service plans.
- **拼接** 单图，正文通栏。
- **投稿 PDF** [two-stage-decisions.pdf](ch03/two-stage-decisions.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch03/two-stage-decisions.pdf}}
    {Timing of infrastructure, battery sizing, and charging decisions under alternative service plans.\label{fig:two-stage-decisions}}
    {The DWC layout is chosen before the service plan is realized. Battery sizes and representative-day charging are determined for the realized service plan.}
\end{figure}
```

### Network mapping

- **Title** Mapping from service-network traversal events to a physical link.
- **拼接** 单图，建议 0.85 倍正文宽度。
- **投稿 PDF** [service-physical-mapping.pdf](ch03/service-physical-mapping.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.85\linewidth]{figures/ch03/service-physical-mapping.pdf}}
    {Mapping from service-network traversal events to a physical link.\label{fig:link-event-mapping}}
    {The three rows represent distinct traversals. Dashed lines identify the corresponding physical stations.}
\end{figure}
```

## 第 4 章 A Two-Phase Integer L-Shaped Method

### Two-phase framework

- **Title** Two-phase solution framework for TPILS.
- **拼接** 单图，正文通栏。两阶段之间的箭头和传递量属于流程图。
- **投稿 PDF** [two-phase-framework.pdf](ch04/two-phase-framework.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch04/two-phase-framework.pdf}}
    {Two-phase solution framework for TPILS.\label{fig:two-phase-framework}}
    {Phase 1 relaxes the shared plug-in capacity constraints and passes the lower bound and route-level cuts to Phase 2. Phase 2 restores the shared capacity constraints.}
\end{figure}
```

### Repair search

- **Title** Example of the repair search and excluded regions for one scenario.
- **拼接** 单图，建议 0.80 倍正文宽度。
- **投稿 PDF** [repair-search.pdf](ch04/repair-search.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.80\linewidth]{figures/ch04/repair-search.pdf}}
    {Example of the repair search and excluded regions for one scenario.\label{fig:repair-search-example}}
    {Numbers indicate the order of the trials. Right and up denote componentwise increases.}
\end{figure}
```

## 第 5 章 Computational Experiments

### 5.1 Network map

- **Title** Geographic coverage of the 28 selected bus services in western Singapore.
- **拼接** 单图，建议 0.60 倍正文宽度。地图署名随 Note 排版。
- **投稿 PDF** [network-map.pdf](ch05/network-map.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.60\linewidth]{figures/ch05/network-map.pdf}}
    {Geographic coverage of the 28 selected bus services in western Singapore.\label{fig:benchmark-map}}
    {The five labeled terminals are the existing plug-in charging locations. Map data: \copyright{} OpenStreetMap contributors, Protomaps, and BusRouter SG (LTA/SLA/Citymapper).}
\end{figure}
```

### 5.2 Phase 2 on C3

- **Title** Phase 2 bounds and master-solution changes on R28-S5-F50-C3.
- **拼接** 公用图例在上方居中。(a) 左、(b) 右，顶对齐；右图宽度约为左图一半。
- **投稿 PDF** [phase2-c3.pdf](ch05/phase2-c3.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch05/phase2-c3.pdf}}
    {Phase 2 bounds and master-solution changes on R28-S5-F50-C3.\label{fig:repair-phase2}}
    {Panel (a) compares bounds over wall-clock time measured from each method's Phase~2 switch. The inset enlarges the 2,000--3,000~s interval. Lower bounds are the best bounds to date. Markers indicate LB gains of at least 1. TPILS found no incumbent. Panel (b) reports the number of facility and battery decisions that changed between consecutive master solutions.}
\end{figure}
```

### 5.3 Route charging and batteries

- **Title** Charging opportunities and battery capacities for routes serving Jurong East.
- **拼接** (a) 左、(b) 中、公用图例最右，顶对齐。按约 200:156:80 的原始宽度比例组合，使两列的线路行对齐。
- **投稿 PDF** [jurong-opportunities-batteries.pdf](ch05/jurong-opportunities-batteries.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch05/jurong-opportunities-batteries.pdf}}
    {Charging opportunities and battery capacities for routes serving Jurong East.\label{fig:jurong-opportunities-batteries}}
    {Panel (a) reports grid-side charging opportunities from eligible plug-in and DWC windows in kWh per bus-day. Panel (b) compares mean battery capacities in kWh per bus for the matched plans. The shading highlights Route~49.}
\end{figure}
```

### 5.3 Plug occupancy

- **Title** Half-hour mean plug occupancy at Jurong East.
- **拼接** 单图，建议 0.90 倍正文宽度。
- **投稿 PDF** [jurong-occupancy.pdf](ch05/jurong-occupancy.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.90\linewidth]{figures/ch05/jurong-occupancy.pdf}}
    {Half-hour mean plug occupancy at Jurong East.\label{fig:jurong-plug-occupancy}}
    {Each point gives the mean number of concurrently occupied plugs in one half-hour interval across the five scenarios. Dashed lines give the time averages shown for the two plans.}
\end{figure}
```

### 5.3 Route 49

- **Title** Route 49 plug-in energy and the requirement for a 300 kWh battery.
- **拼接** 单图，建议 0.90 倍正文宽度。
- **投稿 PDF** [route49-energy-gap.pdf](ch05/route49-energy-gap.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.90\linewidth]{figures/ch05/route49-energy-gap.pdf}}
    {Route 49 plug-in energy and the requirement for a 300 kWh battery.\label{fig:route49-energy-gap}}
    {Bars give the maximum grid-side plug-in energy available within Route~49's dwell windows, holding other routes' plug use fixed at the respective plan. The dashed threshold gives the minimum daily plug-in energy required at 300~kWh per bus.}
\end{figure}
```

### 5.3 Charging reallocation

- **Title** Route 333 charging and plug reallocation at Jurong East.
- **拼接** 两张等宽 PDF 纵向拼接。(a) 上方是 333 的补能构成，(b) 下方是逐分钟占桩。停站窗口和两方案时间轴都留在 (b) 内对齐。
- **投稿 PDF** [jurong-charging-reallocation.pdf](ch05/jurong-charging-reallocation.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch05/jurong-charging-reallocation.pdf}}
    {Route 333 charging and plug reallocation at Jurong East.\label{fig:jurong-plug-reallocation}}
    {Panel (a) reports energy delivered to the battery of the illustrated Route~333 bus by charging mode. Panel (b) shows coincident plug use during 13:30--13:45. The highlighted 13:36--13:39 interval is occupied by Route~333 in the no-DWC plan and Route~49 in the DWC-enabled plan. The vertical stacks count concurrent occupancy by route.}
\end{figure}
```

### 5.4 Cost sensitivity

- **Title** Battery cost savings and net additional facility and electricity costs.
- **拼接** 公用图例居上。(a)、(b)、(c) 横排并顶对齐，共用横轴名称和纵轴刻度。(a) 和 (b) 的参数范围为 25% 至 200%，(c) 为 0% 至 200%。步长均为 25 个百分点，100% 档位使用同一组基准解。
- **投稿 PDF** [cost-sensitivity.pdf](ch05/cost-sensitivity.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=\linewidth]{figures/ch05/cost-sensitivity.pdf}}
    {Battery cost savings and net additional facility and electricity costs.\label{fig:planning-cost-sensitivity}}
    {Panels (a), (b), and (c) vary the battery unit cost, DWC construction cost, and day--night tariff spread, respectively. At each level on R28-S5-F50-C4, each model is represented by the lowest-cost solution found that is feasible for that model. At 25\% of the baseline battery unit cost, both models are evaluated using the same plan, which installs no DWC. Battery cost savings equal the no-DWC battery cost less the DWC-enabled battery cost. Net additional facility and electricity costs give the increase in these components when DWC is allowed. The difference in the heights of the two curves is the net saving. The 100\% level is the common baseline. In the tariff experiment, the arithmetic mean of the two prices is fixed, and the 0\% level represents equal day and night prices.}
\end{figure}
```

## 补充材料

### Scenario visits

- **Title** Changes in scheduled visits to five existing plug-in stations.
- **拼接** 单图，建议 0.60 倍正文宽度。
- **投稿 PDF** [station-visits.pdf](supplement/station-visits.pdf)

```latex
\begin{figure}[!htbp]
  \FIGURE
    {\includegraphics[width=.60\linewidth]{figures/supplement/station-visits.pdf}}
    {Changes in scheduled visits to five existing plug-in stations.\label{fig:station-visits}}
    {Cells show differences from the base plan for R28-S40. Scenario~1 is the base plan. The rightmost column reports its visit counts. Colors are binned as shown in the legend.}
\end{figure}
```

## 后续排版

Phase 1 的图由已商定的下界表承接。VI 消融仍计划放补充材料，本目录收录已找到的重绘图。
