# 投稿图的数据快照

- `busrouter-singapore.pmtiles` 来自 [BusRouter SG 的新加坡底图](https://assets.busrouter.sg/tiles/singapore.pmtiles)。
  快照仅保留图中使用的 30 个 14 级瓦片。Protomaps Basemap 4.11.9 的元数据标注了 OpenStreetMap 和 Natural Earth。
  © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，底层 OSM 数据按 ODbL 提供。
- `busrouter-r28-2026-11-06.geojson` 和 `busrouter-2026-11-06-stops.json` 来自
  [BusRouter SG 数据快照 2845a9b](https://github.com/cheeaun/sgbusdata/tree/2845a9b82150be62706a50f9d7b58d0046126904)。
  线路快照保留论文使用的 28 条线路，站点文件只含图上标出的五个终点站，数据署名为 BusRouter SG、LTA、SLA 和 Citymapper。
- `charger_visits_by_station_r28_n40.csv` 是补充材料热图使用的五站点访问计数。
  使用[时刻表检查程序](../../../scripts/analysis/check_inputs.py)从 R28-S40 输入复核 200 个站点访问量。
- `jurong-occupancy-bins.json` 记录五个场景、两种规划方案、每半小时的占用分钟数。
  `jurong-reallocation.json` 保存线路 49 的可用停站分钟数及线路 333 和 49 的个例。
  数据来自与 [固定方案审计](../../../experiments/section53_2026-11-09/) 匹配的
  可行充电调度重构，图脚本会核对归档的线路汇总与这些输入的关键数值。
