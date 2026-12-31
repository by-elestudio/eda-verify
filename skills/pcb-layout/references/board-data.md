# 通用 PCB 图元快照与长度清单

能用目标 EDA 或有出处的导出完成同等核查时直接使用。下列字段只为随附工具交换数据。无需为读图、咨询或普通直连建立新文件，也不能为了运行脚本虚构真实数据。

## 先核对采集范围

1. 按 [目标核对](execution.md) 确认工程和 PCB 的稳定标识、变体、版本、板页、实际层序、单位、坐标轴与原点。用两个已知尺寸和不共线焊盘核对单位、视向与镜像。记录来源、时间、网和对象范围、未保存改动、新旧覆铜状态。确认当前会话和可用接口，必要时参阅 [嘉立创 EDA 适配](easyeda-adapter.md)。
2. 从真实板独立读取，不把计划段表改名当作实板。保留原始快照，对照网表及端点清单查未连、分支、异常、截断、变更和未支持的几何。大板可内部按组取数，核对同一板状态、版本和重复 ID 后再合并。写入、切页、重铺或采集期间发生变化时重取受影响部分，不能拼接不同状态。
3. 只有局部证据就只报告局部。在 [长度审查](route-length.md) 中，按组核对已查、遗漏及排除项。电气核查另取实际填充、参考平面、反焊盘、开槽和邻铜。摘要与版本标签只防混用，不能证明采集完备、时序合格或板已保存。

## 按任务选输入

|要做的事|用什么|
|---|---|
|复查球阵和出口容量|[球位数据与规划](bga-views.md) 的 balls.json 和 zoning.json|
|检查 AI 已明确的坐标与端点|[几何预检](geometry-check.md) 的 plan.json 和独立 endpoints.json|
|统计已画直线、核对折点、回读补偿段、估算阻抗|下方 board.json，另按任务读 [折点与出脚](trace-audit.md)、[局部补偿](tuning-measurement.md) 或 [阻抗核算](impedance-audit.md)|
|复核图像和实际参考层|[分层导出与合成](layer-export.md) 的视图清单和同版图像|

文件名只是示例。球阵规划、已定路径、端点快照和实板走线快照的内容不同，不能互相替代。无可靠的目标标识、精确坐标或单位时，保留可核验的发现并报告缺项。

## board.json 只读图元格式

参见 [模拟图元](../assets/impedance-example/board.json)。标识区分大小写。binding 包括 project_id、board_id、variant、revision、frame、stack_id 及按物理顺序排列的 layers。标识取自目标或有依据的外部记录，单位为整份快照的统一单位。下文的 rules 指阻抗任务的规则文件，单独统计长度不需要它。

- 由目标板取得，source 取 eda 或 export，模拟演练用 demo。binding 与 rules 一致，另有 snapshot_id、copper_id、unit（mm 或 mil）、nets（实际查询范围）、incomplete（采集疑点数组，确实无疑点时为空）。无有效铜面证据则 copper_id 留空，不能仅改标签复用旧结果。
- `pads` 按实际焊盘键列 id、net、layer、at。坐标均为 [x,y]。器件焊盘和自由焊盘分清。仅工具的中心点接入模型可直接核算，偏心进出、通孔多层接入、重号焊盘按真实接触形状单独复核。
- `objects` 用真实 ID 索引。line 取 net、layer、a、b、width。via 取 net、at、diameter、drill、span（物理起止层）。未知孔跨不推断。arc、polyline 等复杂几何原样保留，转入独立提取，不能用弦替代弧长。不能先删除未对上计划的图元。

对象的 kind 指明类型。ID 是同版原始图元标识，每个 ID 只存一个对象。多个分支、时序路径或重叠分组可引用同一个 ID，不能复制成多段铜。偏心接入、平面导通、复杂焊盘及几何相交时另按实际连接核验。

## 可选的只读长度清单

使用 Python 3.10+ 标准库，从技能根目录运行 [length_inventory.py](../scripts/length_inventory.py)，保留同目录的 [check_impedance.py](../scripts/check_impedance.py) 供输入校验。仅从一个现有快照按图元 ID 量已画的直线，打印 JSON，不连接 EDA，不生成、搜索、选择、排序或修改路线。没有 Python 时用 EDA 同口径量测。

```text
python -B scripts/length_inventory.py assets/impedance-example/board.json --details
python -B scripts/length_inventory.py assets/impedance-example/board.json --groups groups.json
```

第一条取得 snapshot_id 和 board_sha256。第二条可选，由 AI 按工程约束为同版数据准备 groups.json。下面用随附样本演示组间重叠。使用前核对文件摘要和实际分组，不能通过换摘要复用过期的映射。

```json
{
  "snapshot_id": "illustration-01",
  "board_sha256": "2ce32a6d73cfe2bd50ca4ae6ffdbf33ffd175ff9d3a68f5b1a33ebe2bf9bb869",
  "groups": {
    "data": ["DQ_A", "DQ_B"],
    "strobe": ["DQS_P", "DQS_N"],
    "shared": ["DQ_B", "DQ_C"]
  }
}
```

- `--details` 按 ID 列出量测，net_totals 按网，groups 按指定组，snapshot_total 按整个输入快照汇总。straight_mm 仅含平面直线中心线，by_layer_mm 按层列，孔只计数。示例共 12 条直线、2 个孔，各网 16 mm，L1 为 74 mm，L3 为 6 mm。三组各 32 mm，其中 DQ_B 被两组引用，快照总数为 80 mm。查 shared_nets 和 ungrouped_nets，不能直接累加各组。
- 先读 gaps。返回 0 仅表示本次直线统计未发现列出的缺口，2 表示输入或绑定错误，3 表示统计有缺口。非直线、未知孔跨、快照标明的缺项、无直段的网或同层共线重叠都须另查。缺直段时该网长度为 null。其他汇总只给已知直段小计。重叠的不同 ID 仍按各自原长列账，有重叠时不能把原始和当作不重复占用量。
- 不检查分支连通、缺失图元、走线是否合理、非共线交叠、接触宽度或真实铜并集。不能从该清单推断有效传输长度、过孔垂直长度、实际时延、阻抗或冗余量。即使返回 0，仍须从独立清单核对范围，补算弧、孔与特殊结构，按真实端点和规定路径复核。
