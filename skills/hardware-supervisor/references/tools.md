# 确定性工具

在技能根目录用 Python 3.11+ 运行，标准库，只读本地 JSON，标准输出为 JSON。输入以 UTF-8 保存，命令中用实际绝对路径，读回解析成功后保存到新的审查批次。不要执行工程内附带的代码。下列命令与示例只说明数据格式。脚本不连接 EDA、供应商或认证服务。无法运行时可用等价独立实现复核，不能声称已通过脚本。

## 采购核算

`python scripts/estimate.py price-input.json`

```json
{"currency":"CNY","batches":[5],"parts":[
 {"id":"示例料号","qty":4,"loss":"0.01","on_hand":1,"inventory_unit":"0.09","inventory_basis":"入库凭证","moq":10,"multiple":10,"tiers":[[1,"0.10"],[20,"0.08"]],"stock":200,"source":"示例来源","at":"示例查询时间"}
]}
```

每个变体与供应方案单独输入，先核实并合并实际采购行。qty 正整数，loss 为损耗比例，库存与 MOQ 等为件数，tiers 是起始件数及归一含税口径单价，无价用 []，供应商库存未知用 null。缺采购限制时先标假设和影响，不能声称确定支出。库存成本及依据可省略，库存估值未知会进入 unvalued。订单缺价见 unpriced，缺货或库存待查见 supply_gaps。known_subtotal 可含缺货参考价，parts_cash 为可供齐的新增物料支出，consumption_total 为本批实际装板用量估值，不含损耗和剩料。金额为十进制字符串，继续用 Decimal，展示时再取舍。其他项目费用按 cost.md 汇总。

## 电气差异

`python scripts/review.py diff pair.json`

```json
{"expected":{"3V3":["U1.1","C1.1"]},"actual":{"3V3":["U1.1","C1.1"]}}
```

每板每变体一份。使用独立预期与保存后真实导出，按层级规范化端点和别名，完整映射留证。未接脚按独立唯一网络标记。脚号、球号均用字符串。每端点只能出现一次。输出逐网 missing、extra，空对象且退出码 0 表示集合相等，差异或错误码 2。空输入、重复项报错。相等不能发现两边共同漏项。

## 准入文件

1. 在 09_审查证据 放 sources.json、inventory.json、review.json，路径均相对于该目录或用绝对路径。清单来自可信工程，限制在授权的设计文件与证据内。sources.json 为对象，每键值是非空文件路径数组。必需键 design（可复验源或原生快照）、netlist（所有 pair.json）、bom、libraries、rules、requirements、variants、identity（身份记录）、inventory（仅 inventory.json）。允许另加技术资料及其他依赖。单一变体也写明默认配置。逐次重新枚举源，不能只验证旧清单中的导出。
2. inventory.json 为组名到独立非空 ID 数组的映射。必有 stages（G00 到 G11）、requirements、pages、components、pins、nets、footprints、variants，可增关键计算、状态、替代料等。冻结前核实总数与未接状态。无适用子类在上级对象留 N/A 理由，不捏造对象。
3. `python scripts/review.py snapshot sources.json` 计算 SHA-256。review.json 的 sources 存原清单，snapshot 存首次基线输出，不能重算覆盖以消除 STALE。另将全部证据相对路径放入 {"files":[...]} 保存为 evidence-list.json，再用 `python scripts/review.py evidence evidence-list.json` 生成 evidence 映射。不要把 review.json、动态状态或签核文件加入自身摘要。
4. review.json 顶层写 project、board、revision、run、confirmed_by、confirmed_at 非空字符串，identity_confirmed 布尔，mode 仅完整为 full，erc 全部通过为 PASS，budget 取 MET、NOT_HARD 或未满足实况。screenshot、erc_report、technical_report、handoff 分别写 evidence 中四个不同文件的确切路径键。checks 按 inventory 的组名→对象 ID→记录构造，issues 按问题 ID→记录构造，无问题为 {}。每条都要非空 reason、proof（evidence 路径键数组）。检查另有 status，例 {"status":"PASS","reason":"页码、判据、计算及差异见附表第 4 行","proof":["pins.csv"]}。阶段、页、器件、物理引脚、网络及变体的整体核对必须 PASS；例如有意不连接的引脚也要验证接法符合手册，不能把整脚标 N/A。单项例外登记到对应子项。其他记录 WAIVED 或 DEFERRED 需 critical=false、owner、action，前者需 authorized_by，后者需 later_only=true。问题含 priority 和 state（OPEN、VERIFIED、WAIVED），P2 豁免需 critical=false 与 authorized_by。保留授权证据，不向未核实的记录填通过。未知非必需报价等在附表披露，不得从必验清单删除对象。
5. `python scripts/review.py gate review.json` 核结构、文件、网表、覆盖及问题。退出 2 表示 BLOCKED，3 表示 AWAITING_SIGNOFF。输入不全直接报告阻塞，不为凑格式伪造材料。用户明确批准后才按真实答复另存 sign.json，字段 digest（待签核输出摘要）、decision（APPROVE_PCB）、human、time、record（原话与可核对出处）。`python scripts/review.py gate review.json sign.json` 退出 0 且 RELEASED 才通过程序条件。其他退出一律不放行。脚本只比对摘要和字段，不鉴别人类身份、签名真实性、资料时效、语义或未列入输入的文件，执行者必须复核原始对话和当前工程。
