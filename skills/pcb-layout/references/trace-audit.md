# 只读检查已画出的折点、线宽和出脚

用 [inspect_traces.py](../scripts/inspect_traces.py) 复核同一版 PCB 上 **AI 已核定顺序** 的线段，以及指定焊盘连接锚点接入的图元。输入沿用 [只读图元快照](board-data.md) 的 board.json，不要求阻抗目标。Python 3.10+ 标准库，保留同目录的 [check_impedance.py](../scripts/check_impedance.py)。工具不连接 EDA、不寻找或补全路径、不评分、不返回替代坐标。简单任务直接在 EDA 测量即可。

## 试用

在技能目录运行。仅向终端输出 JSON。文件为虚构演算，不能移用其中的限值。

```text
python scripts/inspect_traces.py assets/impedance-example/board.json --fingerprint
python scripts/inspect_traces.py assets/impedance-example/board.json assets/trace-scope.example.json
```

[快照](../assets/impedance-example/board.json) 与 [指定范围](../assets/trace-scope.example.json) 示例预期第二条返回 1。B 段有三次线宽变化，源端超过本例假定上限，对端没有提供限值。示例中其他网络未纳入。另用 [受控网络核算](impedance-audit.md) 检查阻抗。

## 提供同版数据

- 从实际板取得 board.json，核准工程、板、层序、变体、版本、单位、坐标系、网名和完整性。用第一条命令取得 snapshot_id 与文件摘要。发生变化先核对实物、段序与依据，再更新映射。摘要只能防止混用文件，不验证真实来源或当前板是否又变了。
- scope 是本次检查的边界说明。runs 和 pins 至少一个非空。由 AI 编写独立范围文件。每条 run 是同网同层的连续直线图元序列，start、end 与 board 使用相同单位和坐标。按真实接触顺序明确指定 ids，可以和图元原始方向相反。换层、分合流、焊盘内部桥接、曲线和铜面交界处拆开，另核未建模事件。不能按存储顺序、最近端点或网名自动补数据。
- pins 以板上实际焊盘键索引，分别列两端。ids 只列与该盘连接锚点直接相接且适用该判据的线。无此类线时留空，对偏心、盘内多段、弧、盘中孔、直连覆铜等转查原生轮廓。board.pads 中的 at 取 EDA 实际连接锚点。存在 padOffset、镜像或旋转时，铜中心可能不同。量焊盘和开窗须另外施加正确的几何变换。
- 用真实网、层和坐标精确对照。若 API 浮点尾数造成微小错位，回查同一保存状态的原生坐标、单位和量化规则，保留原读数与取值依据。不能吸附端点伪造相等，不从端点不匹配直接报开路。板上有未保存修改时，旧文件不可覆盖当前读数。
- 选填 land 和 limit。**二者一律为 mm**，即使原始坐标为 mil。land 为人工核定的出线法向焊盘宽度，仅提示。limit 必须是对所列线图元宽度成立且口径一致的上限，basis 给出处、条件和对象。required 为已核硬上限，preferred 为建议。upper_bound 仅用于可以证明超过它就违反要求的必要条件。例如适用条款规定不得超过端子宽度，能确认其最大外形尺寸时可作单向排除。没有该条款或计量对象不同就不填。不能用最大尺寸以下的结果放行，不能把焊盘宽度直接复制成限值。

- 已有明确证据证明这一端**不适用该项出线宽度上限**时可用 `"limit":{"level":"not_applicable","basis":"具体对象、排除理由和出处"}`，不填 mm。仍查宽于焊盘、工艺、实际铜和其他约束。查不到上限与确认不适用分开处理。

## 读报告并回到局部图

指定折返具有调时用途时，可用 [补偿段量测](tuning-measurement.md) 对照同版实际图元和有依据的主路径，复算净增量和已指定的同网折返对。不要把反向投影长度当成补偿量，也不要据此推断作者意图。

- runs 列真实端点、线段和物理长度。events 列变宽与转向，change_deg 表示沿行进方向转过的角度，直行不计，掉头为 180°。reverses_change 只指变宽趋势反转。opposite_ids 表示相对这段两端连线投影为负的图元，可能是必要绕障或时延补偿。坐标舍入引起的小角度需核对原始精度。任何数字均不能单独证明设计不合理。
- pins 对比所给中心线图元的线宽与声明限值，over_land_mm 是两种宽度之差，不代表实际外露量。工具不查真实有效铜、锡膏、开窗、焊盘形状、焊接结果或工艺窗口。按 [制造检查](power-dfm.md) 和 [局部放大图](spatial-review.md) 确认盘内外、端帽、同网叠铜和孔区。
- 先看 failures、review、gaps，与 unlisted_ids、unlisted_pads 对照应查范围。未列图元不参与计算。引用同一共享段时按物理 ID 去重，不汇总成全板长度。返回 0 仅表示所给子集无触发，1 表示违反已给硬上限或有依据的单向界限，2 表示输入、摘要、对应关系或顺序问题，3 表示有复核提示或证据缺口。失败和缺口可以同时存在。脚本不能替代完整连通、视觉、DFM、SI/PI 或电流检查。
