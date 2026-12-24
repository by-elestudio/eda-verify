# EDA-Verify 目标验收表

[项目首页](README.md) · [示例总览](examples/README.md) · [工程与图册](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/) · [复现记录](docs/submission.md)

**本次范围**为单向四开关 DC-DC 工程 REV A.2 的静态复核。记录日期为 2026-12-20。[源文件提交](https://github.com/by-elestudio/eda-verify/commit/a852707f823356da1a2a49a590479457968b9a09)和[测试提交](https://github.com/by-elestudio/eda-verify/commit/06f521bf91483dd486877047de4be2d421607213)分别固定输入与检查方法。

“通过”只覆盖该行列出的条件。“不通过”表示有可复现的偏差。“依据不足”表示缺少必要证据，不能判为合格。计划中的功能单列，未发布的能力不折算为通过。

## 1. 可复现的工程检查

测试命令从仓库根目录运行。下表中 `check.py` 和 `test_faults.py` 的完整路径见[运行说明](README.md#安装与运行)。[实际输出与文件指纹](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json)可逐项对照。

| 编号 | 验收目标 | 操作及通过条件 | 当前结果 | 证据 |
| --- | --- | --- | --- | --- |
| F01 | 可编辑工程与归档一致 | `check.py files`，入口、图页、图配置、PCB、面板五份文件的哈希和引用均匹配 | 通过，5/5 | [归档摘录](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/review-2026-12-18.json) |
| T01 | 分区标题和成员归属正确 | `check.py zones`，9 个图框及标题位置与分区表匹配，所有成员原点落入所属框 | 通过，158 个位号，161 个单元 | [分区索引](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/zones.csv) |
| T02 | 逐网核对端点 | `check.py nets`，图页网名、存档预期与回读清单、PCB 焊盘网络明细一致 | 通过，76 网、414 个有网焊盘，另有 34 个未分配 | [端点表](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/netlist.csv) |
| T03 | 分层和逐网统计与导出表一致 | `check.py layers`，单列原始 VIN 短线后核对各网分层线长、过孔数、覆铜区数和元件面别总数 | 通过，顶层 538 段、底层 466 段、208 个过孔、24 个覆铜区 | [布线表](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/routing.csv) |
| N01 | 检出错误分区 | `test_faults.py`，在副本中改 B7 标题，诊断必须指向 B7 | 通过 | [测试程序](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/test_faults.py) |
| N02 | 检出错接 | 在副本中改 J3.2 的网络，预期能指出 SWDIO 缺失和 GND 多出的同一端点 | 通过，两条网络均报出 J3.2 | [实测输出](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json) |
| N03 | 检出段数不变的路径变化 | 在副本中移动 SWA 顶层线端点，诊断必须指向 SWA 和第 1 层 | 通过，合计线长变化约 0.09175 mm | [实测输出](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json) |
| F02 | 原生文件严格格式校验 | `lceda-pro format validate` 内层结果为真，且无错误 | **不通过**，PCB 仍有 4 个字段错误及 2 个缓存引用警告 | [逐项诊断](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/format-validate.json) |
| V01 | 图册可读且可定位 | 5 页依次为原理图、顶层、底层、正面与背面，原理图另提供可放大的矢量版 | 通过，已逐页查看并比对 5 张原图像素 | [图册](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/DCDC_100V_75V_3A-REV-A2.pdf) · [矢量版](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/Schematic-REV-A2.pdf) |

反例仅在临时工作副本中执行，各自先验证原始输入可通过，再验证指定错误。3/3 是这三种人工改动的检出结果，不能推算未知工程的检出率。

## 2. 立项目标与缺口

| 目标 | 可核验的完成条件 | 当前进展 | 还缺什么 |
| --- | --- | --- | --- |
| 需求与方案 | 每条需求对应功能区、依据、约束及验证方法 | 示例有 9 区分工与设计目标 | 物料选型证据、工作条件及最坏情况复算 |
| 原理图分区设计 | 从需求建立独立引脚和网络基准，生成可编辑功能区并逐区复核 | 已提供图页和 T01、T02 | 从新输入生成的记录、全页和逐区视觉检查、ERC 记录 |
| PCB 布局与分类走线 | 给出分区、网络类别和通道依据，逐段指定几何并回读，检查各层和跨层关系 | 已提供双层 PCB、逐网用途和 T03 | 同版执行过程、跨层回流证据和可重放的布线决策 |
| 独立监管 | 监管者独立获取证据，输出问题位置、影响及三态结论 | 三类受控差异可检出 | 完整监管工作流及对未知问题的验证 |
| 局部调整与复验 | 保留修改前快照，按授权最小修改，核对原问题、邻区和未授权差异，异常可回退 | 已具备对照用的前后状态测试 | 实际修正、回退和复验记录 |
| 多模型兼容 | 至少一家模型厂商按同一版本、同一输入复现，有模型名称、版本、操作与结果 | 已记录 ChatGPT（OpenAI）的绘制来源，尚缺同版 Skill 的可复现实测；其余四家为占位目录 | [模型验证规范](docs/submission.md#模型运行记录) |
| 完整交付 | 参赛 Skill 完整开源，能在指定宿主中安装调用，有至少 3 个可运行测试案例、公开仓库和演示视频 | 离线样例、中文说明、本表和 [5 个 Skill 目录](skills/README.md) | 同版实际调用与模型实测、演示视频、公开仓库及正式提交 |

**阶段结论**　示例的离线回归和三个故障对照均已运行，严格格式检查仍有未解决项；5 个 Skill 的文档与脚本已入库，但没有同版实测记录。当前材料不足以宣称整板电气、实物性能或完整 Skill 参赛作品已通过验收。
