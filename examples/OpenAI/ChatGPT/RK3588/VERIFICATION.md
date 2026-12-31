# 验收记录与复算范围

[案例图集](README.md) · [运行命令](../../../../README.md#快速运行) · [全部离线输出](../../../../docs/test-results.json) · [限制](LIMITATIONS.md)

从仓库根目录运行 `python examples/OpenAI/ChatGPT/RK3588/verify.py all`。程序遇到不符的判据返回非零退出码。下表区分重新计算和已有记录核对。

| 证据 | 本次可重复的操作 | 结果 |
| --- | --- | --- |
| [分区几何](evidence/layout.json) · [分区表](evidence/zones.csv) | 逐页调用 schematic-design 的 layout_check.py，检查外沿、间隙和接缝 | 31 张电路页，87 个分区，49 条接缝 |
| [逻辑引脚](evidence/pins.csv) · [焊盘](evidence/pads.csv) | 对 B61 和两个电源案例调用 hardware-supervisor 的 review.py diff，检查多焊盘映射 | 样本 132 个逻辑引脚，135 个焊盘。J24.20 对应 4 个 SHIELD 焊盘 |
| [受控错接](verify.py) | 只改变内存中的端点集合，检查两条网及子程序退出码 2 | RN1 报 SHIELD 缺少、GND 多出 J24.20，外层确认后返回 0 |
| [电容](evidence/capacitors.csv) · [判据](evidence/criteria.csv) · [初查](evidence/supervision.csv) · [复审](evidence/review.csv) | 依据两个端点剔除反馈跨接电容，按原判据复算标称总量 | LIT 130.5 µF，要求大于 150 µF。NPU 197.2 µF，要求大于 200 µF。两项不合格 |
| [单网几何](evidence/dq14-lines.csv) · [八层汇总](evidence/layers.csv) | 调用 pcb-layout 的 length_inventory.py 复算 DB_DQ14，另加总八层记录 | 单网 15.893 mm，整板汇总 11,525 个直线对象，199 个铜区 |
| [DDR](evidence/ddr-space.csv) | 按版本求 DB_DMI0 和 DB_DQ14 在 L3 上的最小铜边距 | R128 的 0.211 mm 改为 R129 的 0.2915 mm，R130 保持 |
| [过孔](evidence/aux-moves.csv) · [工况](evidence/dc-drop.csv) | 检查位移记录和局部变化范围，以同一工况重算降幅 | U86.1 从 117.20 降至 60.42 mV，降幅 48.4%。GPU、LOGIC 另按 1 A 对照 |
| [阻抗](evidence/impedance.json) | 复核平面长度分解和估算覆盖比例 | 336 个受控网，38,333 个区间。当前可估长度占 37.16%，53 网有 63 个投影缺口 |
| [工程摘要](evidence/board.json) · [三次重开](evidence/reopen.json) | 交叉检查版本、压缩包摘要、板文件摘要和原生记录 | 842 网连通，42 网依赖铺铜。飞线、异网短接、孤立组、逐脚差异为 0。三份记录的原生 DRC 均为 0 |

## 如何解释整板数字

整理前在本地对照了 R130 文件夹和完整 ZIP 的 573 项内容，核对了所有 5,964 个逻辑引脚和 5,967 个物理焊盘。公开样本中不包含整板网表。脚本可以复核[摘要与历史记录](evidence/reopen.json)的内部一致性，无法从这些摘录独立重建整个板子的铜连通性。

本次离线运行未调用嘉立创 EDA 原生 DRC，未开展新的板级电气审查或打样。公开样例覆盖范围见 [LIMITATIONS.md](LIMITATIONS.md)。
