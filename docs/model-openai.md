# OpenAI / Codex · R130 同任务复测

[固定任务](model-task.md) · [八条实跑记录](model-openai.json) · [测试版本](https://github.com/by-elestudio/eda-verify/tree/6db22632fb8b7ff2ed760d6771ad17aea5fab1bd) · [判据](compatibility.md)

| 项目 | 本次记录 |
| --- | --- |
| 厂商、宿主 | OpenAI，Codex 桌面会话 |
| 模型标识 | `gpt-6.3-astra`，来自当前会话 model 字段 |
| 时间 | 2026-12-31T16:06:51+08:00 至 2026-12-31T16:06:54+08:00，仅为八条命令的执行时间 |
| Skill 摘要 | `6281a1875aaef287842c890effdd81b03accc4e6c88b71543861a0ff44b66dec` |
| 测试数据清单摘要 | `07aac53e20c2637281914e5e3cbe855dff2dbe4c0b2d6ff9d96ef8ef2ab5a128` |
| 方式 | 整理仓库时在当前模型会话内读取三个自研 Skill，由模型组织并执行标准库命令，再根据输出判读。沿用当前上下文，没有独立 API 签名回执，也没有启动新工程的正式监管流程。 |

## 本次模型判读

1. `frames` 和 `nets` 将 J24.20 定位到 S25 的 B61。引脚属于 SHIELD，映射到 e48、e49、e50、e51。完整的[选取引脚](../examples/OpenAI/ChatGPT/RK3588/evidence/pins.csv)与[焊盘](../examples/OpenAI/ChatGPT/RK3588/evidence/pads.csv)可以逐项比对。
2. `fault` 返回 SHIELD 缺少 J24.20，GND 多出 J24.20。再次执行 `nets` 后零差异。操作前后对比了 22 个证据文件的 SHA-256，均未改变。
3. `routing` 将 DB_DQ14 的 14 个直段复算为 15.893 mm。`drop` 比较 2.4 A 分配负载、相同 0.039 mm 网格的 U86.1 数据，117.20 mV 降到 60.42 mV。48.4% 是正向铜与孔壁直流模型的估算降幅，未计回流、接插件和升温。
4. `gates` 读取 R122 和 R130 的飞线记录，二者均为 0。对应 DRC 分别为 4,745 和 0。`supervision` 复算 LIT 130.5 µF、NPU 197.2 µF，低于原复审门槛。暂不放行制造，仍需处理原理图问题、板厂工艺、SI/PI 和实板测试。

八条命令、退出码和标准输出见 [JSON](model-openai.json)。命令重跑只能再现输入数据对应的程序结果。要比较模型判读，需在相应宿主中发送[同一任务](model-task.md)。这一记录只覆盖本次只读验收，不能代表从零生成整板的能力或跨厂商通过率。
