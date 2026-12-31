# EDA Verify 目标验收表

[项目首页](README.md) · [本轮输出](docs/test-results.json) · [参赛清单](docs/submission.md)

按当前立项目标分项记录，提交前与活动页保存的原文再核对。**测试复现、硬件通过和比赛提交是三个不同的状态。** 结果对应 `6db22632fb8b` 的运行代码、样例和 Skill 快照。

| 目标 | 结果与依据 | 仍需验证 |
| --- | --- | --- |
| 原理图分区设计和逐区核对 | [31 张电路页、87 个区的几何复算](examples/OpenAI/ChatGPT/RK3588/evidence/layout.json)通过。DC-DC 还覆盖分区成员与标题。 | 单独的几何检查不覆盖全部设计需求、器件选型或可读性。 |
| PCB 分区布局、按信号分类走线与分层检查 | [八层图集](examples/OpenAI/ChatGPT/RK3588/README.md)和[分层统计](examples/OpenAI/ChatGPT/RK3588/evidence/layers.csv)，单网直线长度可重算。 | 工程演进为历史快照，完整设计决策及工艺尚未逐项签核。 |
| 原理图独立监管 | [复审台账](examples/OpenAI/ChatGPT/RK3588/evidence/review.csv)保留 13 项确定整改。R03 复算两项电源问题，工程不放行。 | 关闭设计问题并在更新过的原理图上重新评审。 |
| 错误定位与局部调整 | RN1 定位 J24.20，R05 至 R07 分别核对 DDR 间距、AUX33 修改边界和压降降幅。 | 内存故障和历史改版分别取证。没有宣称自动写回或实物改版完成。 |
| 模型接入 | [OpenAI 固定样例](docs/model-openai.md)，模型字段、版本、输入、命令和判读齐备。 | 独立会话的完整录屏、其他厂商同题复测。 |
| 可复现交付 | [代码](skills/README.md)、两个案例、[实跑记录](docs/test-results.json)和[历史开发摘要](examples/OpenAI/ChatGPT/RK3588/PROCESS.md)已入库。 | 发布演示视频并在活动页正式提交。 |

## 1. 四开关 DC-DC · REV A.2

测试命令从仓库根目录运行。下表中 `check.py` 和 `test_faults.py` 的完整路径见[运行说明](README.md#快速运行)。[实际输出与文件指纹](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json)可逐项对照。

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


## 2. RK3588 · Rev C / R130

[判据和数据范围](examples/OpenAI/ChatGPT/RK3588/VERIFICATION.md) · [代码](examples/OpenAI/ChatGPT/RK3588/verify.py) · [工程限制](examples/OpenAI/ChatGPT/RK3588/LIMITATIONS.md)

| 编号 | 运行命令 | 本轮实跑结果 |
| --- | --- | --- |
| R00 | `python examples/OpenAI/ChatGPT/RK3588/verify.py files` | 核对 354 个 Skill 文件与 21 个证据文件的 SHA-256 |
| R01 | `python examples/OpenAI/ChatGPT/RK3588/verify.py frames` | 重算 31 张电路页、87 个功能区、49 条接缝的框线几何 |
| R02 | `python examples/OpenAI/ChatGPT/RK3588/verify.py nets` | 比对样例的 132 个逻辑引脚与 135 个物理焊盘，定位 S25 / B61 的 J24.20 |
| R03 | `python examples/OpenAI/ChatGPT/RK3588/verify.py supervision` | 复算 LIT 130.5 µF 与 NPU 197.2 µF，两项均低于审查门槛，保留 HOLD |
| R04 | `python examples/OpenAI/ChatGPT/RK3588/verify.py routing` | 复算 DB_DQ14 的 14 个直线段，共 15.893 mm。核对八层汇总数 |
| R05 | `python examples/OpenAI/ChatGPT/RK3588/verify.py spacing` | 在三版 DDR 数据中复得 0.2110、0.2915、0.2915 mm 的最小铜边距 |
| R06 | `python examples/OpenAI/ChatGPT/RK3588/verify.py aux` | 核对 AUX33 改版记录，12 个过孔、3 个铜面轮廓，224 条规则保持一致 |
| R07 | `python examples/OpenAI/ChatGPT/RK3588/verify.py drop` | 重算 U86.1 估算压降相对降幅 48.4%（2.4 A 分配负载） |
| R08 | `python examples/OpenAI/ChatGPT/RK3588/verify.py impedance` | 复核受控网络可估长度占比 37.16%，保留端到端未核状态 |
| R09 | `python examples/OpenAI/ChatGPT/RK3588/verify.py gates` | 核对原工程、独立副本、解压副本的存档 DRC 均为 0 |
| RN1 | `python examples/OpenAI/ChatGPT/RK3588/verify.py fault` | 仅在内存改接 J24.20，预期 SHIELD 缺少、GND 多出同一端点 |

R00–R09 的预期条件均已复现，RN1 在临时内存中检出错接。另有 `python skills/test_examples.py` 的 D01–D05，分别覆盖器件规则、阻抗子集、长度、出脚和局部长度补偿。教学数据不计入 RK3588 的原生工程结论。
