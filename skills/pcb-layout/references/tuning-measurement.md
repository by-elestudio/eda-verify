# 量一处已指定的调长段

只在需要复算 [主路径与等长补偿](routing-intent.md) 的几何增量、同网折返间距或复核真实铜时使用。简单任务在 EDA 内量即可，手绘方法图不需要运行本工具。

[measure_tuning.py](../scripts/measure_tuning.py) 每次接收一处主路径和一个 AI 已确定的替换段，必须同网、同层、同宽、无分支、同两个接点和方向。仅建模圆端直线。原段可以含必要的避障折点。AI 负责证明基准可用。不能把穿障碍的直线作为基准，也不能把原先的随意绕行算入必须保留的长度。弧线、变宽、换层、盘内连接和复杂铜面须另核。差分两路各量自身几何后仍需联合验电气。

## 示例与计划

Python 3.10+，保留同目录的 [几何](../scripts/check_geometry.py)、[阻抗输入](../scripts/check_impedance.py) 和 [图元检查](../scripts/inspect_traces.py) 脚本。使用技能目录下的 [单折算例](../assets/tuning-example.json)。

```text
python -B scripts/measure_tuning.py assets/tuning-example.json
```

- 演算用 demo，明确段表的预检用 plan。revision、net、layer、scope 说明版本、网络、层和观察范围。unit 取 mm 或 mil，输入全部坐标和宽度同单位，输出统一用 mm。baseline.basis 标明通道可行性依据，baseline.points 和 replacement.points 按行进方向含两端，默认基准与替换段宽度相同。几何信息必须由 AI 明确，不能让工具试探参数。
- leg_pairs 中每一对是人工选定的两条不相邻走线段，按**替换段从 1 起**编号，点 1 至点 2 为第 1 段。取形状上需要检查的内侧折返，勿漏掉跨折并行和邻近主体。空数组只量增量与自身接触，并提示未给折返对。
- 示例的几何净增量约 1.33137 mm。第 3 段与第 7 段垂直于主通道且互相平行，沿线重叠长度 0.50 mm，铜边间隔 0.90 mm。数据只为演算，不设通用间距要求。

## 从已画出的对象回读

使用 [直线图元核对](trace-audit.md) 的独立 board.json。保留主路径依据及两端坐标。把 source 改成 readback，revision 和 unit 与该板绑定信息一致。将 **整个 replacement** 换成如下结构，示意的摘要、快照和图元 ID 用真实值替换。可用 `python -B scripts/inspect_traces.py board.json --fingerprint` 读文件摘要及快照标识，核实采集来源与实际板版本。ids 只列替换区，须按连通顺序给齐，leg_pairs 亦按这次实际分段重新编号。

```json
{
  "snapshot_id": "example-revision-a",
  "board_sha256": "replace-with-actual-board-digest",
  "ids": ["track-a","track-b","track-c","track-d","track-e","track-f","track-g","track-h","track-i"]
}
```

```text
python -B scripts/measure_tuning.py interval.json --board board.json
```

从指定图元读取坐标和线宽，逐一检查网、层、连通顺序、方向与 A/B。核对实际新增或残留铜。extra_direct_ids 仅提示同层同网另有**一根直线**跨接两个接点。多段旁路、支桩、孔盘搭接、过孔和铜区不能靠此判定，仍要查实际拓扑。工具不连接 EDA、不搜索路径、不返回新折点、不评分，也不编辑文件。

## 判读

- centerline_delta_mm 是替换段长度减基准段长度。负数表示变短，不能取绝对值当成补偿。仅落在高精度开方与累加的数值舍入范围内的差记为零，此处理不包含任何工程容差。先确认替换后只有预期通路，再用增量更新完整路径和受影响的比较组。若物理铜可能跨接，不得按中心线绕行长度估计有效延时。
- edge_gap_mm 为两条有限线段中心线的最短距离减两半宽之和，包含端帽。用精确平方距离判断 touch_or_overlap，负值不能当作真实重叠深度。parallel_overlap_mm 只报告严格平行段在长度方向的重叠，平行错开的为零，非平行留空。栅格和序列化尾差、端部靠近及倾斜段还要看真实铜。
- 对两条路径分别检查同段回走、中心线自交和非相邻铜相触。紧邻小倒角处同网铜自然并合也可能触发，须区分正常接合与意外旁路。返回 2 代表输入、路径或回读绑定不成立，3 提醒查看 review、回读提示或证据缺口。返回 0 仅表示本次量测无上述提示。数值按输入宽度计算，未判断公差、工艺间距、邻网、参考、阻抗、自耦或时序是否满足。禁止批量运行以搜索最优几何。
