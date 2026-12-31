# 只读回读与阻抗核算

先按 [设计与实板复核](impedance.md) 建清单、选截面、核对实际铜。已能用板厂、EDA 或 SI 工具提供可追溯的等效覆盖时直接用，不重复转录。AI 负责准备输入并运行需要的工具，用户不必编段表。采集与核算工具均不设计路径、不写板、不自动配线。不要在只有思想实验的委托里连接 EDA。

## 先试随附的模拟数据

用 Python 3.10+ 标准库执行 [check_impedance.py](../scripts/check_impedance.py)。在技能根目录运行，输出改为授权工作区内不存在的新文件。下列相对路径假设当前目录可写，实际执行宜把输出给绝对路径。

```text
python scripts/check_impedance.py assets/impedance-example/rules.json assets/impedance-example/board.json assets/impedance-example/mapping.json --html trial.html --json trial.json
```

示例均为虚构值。[规则](../assets/impedance-example/rules.json)、[图元](../assets/impedance-example/board.json)、[对应关系](../assets/impedance-example/mapping.json) 对应 4 条路径。预期返回 **1**，示例故意保留异常。DQ_A 两次换层，不横跨过孔算反射。DQ_B 最后 4 mm 实际截面与计划不符且超限。DQS 联合测得边距 0.13 mm。DQ_C 中段 3 mm 参考缺口不填估值。严禁把示例改名充当实板证据。

## 从真实 PCB 取数

1. 按 [通用图元快照](board-data.md) 核实目标、实际图元覆盖、物理层序、坐标、单位、变体、版本和已填充铜的独立证据。仅在使用嘉立创 EDA 时参阅 [对应的取数方法](easyeda-adapter.md)。
2. **参考证据另取。** 检查实际已填充的铜、所属网络、地缝、孔反焊盘及上下左右邻铜。只读审查不能为取得新结果重铺。copper_id 标识经核实的独立铜面与邻域快照，不能只填写设计名或拿铺铜边界代替。不得用脚本读取成功证明参考连续、工艺适用或已保存。
3. 直接读同版板或独立导出后，按相同字段归一化并保留原始快照。编辑委托另把坐标、孔位、转角、宽度、层和邻线与原计划逐项比对。脚本中 planned 仅核截面，不能验证整条路径与意图一致。若精确接口不可用，完成仍能确认的部分，保留证据缺口。

## 三份相互独立的数据

以随附 JSON 为格式样本，键和标识区分大小写，数值用十进制，规则尺寸均为 mm，阻抗为 Ω。保留主数据与实际模型报告。脚本不自行补全任何物理条件。

### 一、rules.json

- `binding` 绑定目标、叠层及基准。真实工程不使用 demo 标志或 example 数据。`sections` 按环境编号列物理层 layer、全部参考 refs（层:网）、材料/导体/邻铜/阻焊/频率/工艺条件 details 及 source。可精确引用外部有版本资料。信号另一侧参考和邻近铜不能省略。
- `profiles` 按截面 ID 列 section、widths（单端一值，差分按 P/N 两值）、差分铜边净距 gap、method、source。widths 和 gap 采用**绘制几何**，模型结果应已按工艺映射到成品几何。相同环境和几何只有一份结果，矛盾先查版本和来源。变动频率、工艺和参考条件应更新相应的环境记录。
- method 为 `fab` 或 `solver` 时，ohm 为该截面的板厂计算值或适用的场求解结果，差分填写耦合 Zdiff。可给有证据的成品上下界 window 和 window_source。仅给目标公差不能生成 window。必要时加入不在允许清单内的实际截面结果，便于量化违规。
- 可选 `microstrip` 仅用于外层、单参考、无阻焊覆盖、无显著共面或相邻耦合的孤立单端初估。section 要指定 `"structure":"bare_isolated_microstrip"`。给 h（介质净距）、t（成品铜厚）、er、finished_width（成品线宽），不填 ohm 或 window。公式 Z₀≈87/√(er+1.41)·ln[5.98h/(0.8·finished_width+t)]。核实适用几何和频率，始终标为未验证。不可用于内层、带涂覆、差分、共面或过渡。参考 [TI 表 6.2](https://www.ti.com/lit/ug/snaa103/snaa103.pdf#page=76) 与 [Polar 对误差的讨论](https://www.polarinstruments.com/support/cits/IPC1999.pdf#page=1)。
- `paths` 必须从独立的应查端点清单取得。每路径含按顺序的 nets、start、end（单端各一项，差分各两项）、target、limits（含边界）、basis 和 allowed（获准截面 ID）。已建模但未获准的截面报不符。缺模型时保持阻抗未验证，仅当有独立证据证明几何白名单完备且强制，才加 `"approved_geometry_complete":true`，使未列入的几何也报不符。特殊缩颈另查位置、长度和例外依据，不因全网允许某线宽就放行。缺目标依据或获准清单留未验证，不适用统一限值的部分分开核对。
- 默认精确匹配，不用最近值。仅在证实是 mil 转换或序列化尾数时，可选 representation_decimals 为 10–15 的整数，并以 representation_source 记录依据，仅将宽度和对间距归到指定 mm 小数位匹配。这个选项不放宽生产或 DRC 限制。工程实际栅格不同需据实重建截面。

### 二、board.json

见 [通用图元快照的 board.json 字段](board-data.md)。必须与本次 rules 的 binding 一致。即使其他用途只量直线，阻抗核算也必须单独核查真实参考铜、邻域及未建模事件。

### 三、mapping.json

先运行 `python scripts/check_impedance.py rules.json board.json --fingerprints`，将输出的两个文件摘要与本轮复核记录关联。新板、新数据或新规则先复查影响再更新对应关系。不能只更新摘要来掩盖陈旧数据。摘要仅检查文件绑定，不能证明采集真实性或版本仍然有效。

- `copper_id` 必须与板快照对应，`copper_current` 仅在最终铜面与邻域证据有效时设为 true。`areas` 按已观察区域记录 section、实查 refs、reference（continuous、gap 或 unknown）和 evidence。依据是当前铜环境，不能盲抄计划。仅标签一致不能证明实板。
- `paths` 按实际端到端顺序列出行数组。单端 ids 为 [图元ID]，差分为 [P图元ID,N图元ID]。直段给 area，有原计划时给 planned 截面 ID。不要从实际几何倒填 planned。每个换层孔单列并给实际去往的层 to。工具用起点识别图元正反方向，不连接、重排或生成路径。
- 同一图元内环境变化可在多行引用该 ID，按每路的 parts 给原图元 a→b 长度比例区间。例如 `{"ids":["L7"],"parts":[[0,0.4]],"area":"normal"}` 与 `{"ids":["L7"],"parts":[[0.4,1]],"area":"edge"}`。反向通过时倒排行序，每个区间仍以小值在前。只对实测边界切分，不能更改原图元，整段可省 parts。区间并集应恰覆盖 [0,1]，遗漏、重叠或跨路径复用要查清。真实共用主干须另做物理去重与逐分支核验。
- 差分仅联合计算同向、同层、平行、两端法向对齐的对应直段，按垂距扣两半宽计算铜边净距。错位先按实际耦合范围切分。仅一侧存在的区间用 null 保留另一空位。实际渐变、分离、蛇形强耦合等用 event 说明该区间并另行提取。用脚本检查不了的结构仍需专项核算。
- 该工具侧重无分支直段和孔的有序子集。多分支、器件间跨网、缺损或特殊焊盘的路径保留真实 ID，独立检查铜和拓扑。不因中心点不完全相等直接宣判开路。严禁伪造端点、板数据或已连路径来取得成功返回码。

## 复核与读数

执行 `python scripts/check_impedance.py rules.json board.json mapping.json --json review.json --html review.html`。不指定 --json 时打印完整 JSON。--html 使用 [离线模板](../assets/impedance-review.html)，不需要联网，可筛网、查图元与实测几何。文件嵌入路径、标识与来源，按工程权限保管。仅创建新文件，不覆盖已有输出。

- 返回码 0 仅表示提供的有效子集未发现所检异常，1 为已知不符（包括偏离计划），2 为格式、版本绑定或读写错误，3 为存在待核或不足。失败与待核可以并存。模拟数据的所有结果仅演示。不得以退出码替代工程验收。
- 先读 scope_gaps、unassigned、partial、repeated、extra_pads 和 extra_nets，再查各路径 failures、gaps、records、event_rows。对象点名数、路径有估算值与实际覆盖率是不同指标。未取得的图元或弧长不能算零，后续里程仅相对于已知直段。路径取自规则表，表外遗漏须用板级清单另查。
- nominal 为已列均匀段标称判定，process 只比较所给制造范围，缺范围保持未验证。subset 不包括全链路、制造证明或测量。显示值可舍入，判定使用原计算值。平面长度 planar_mm 分 P/N 两路，estimated_mm、out_of_band_mm 和图轴按单端或 P 路。margin_ohm 为最小下侧和上侧余量。
- width_changes 统计直接相邻的宽度变化，all_width_changes 同时比较换层等事件前后已知宽度。steps 仅对可比、同环境、直接相邻共线截面的非零阶跃给 ΔZ 和带方向 Γ。转角、参考改变、过孔、未建模位置单列，不跨越估算。跳变少不自动放行。首末焊盘、连接器、返回与邻近串扰均须另验。
