# EDA-Verify

面向嘉立创 EDA 的原理图与 PCB 分级验收工具 · AI Agent 赛道

#嘉立创EDA AI生态热身赛

[目标验收表](ACCEPTANCE.md) · [示例总览](examples/README.md) · [四开关 DC-DC 工程](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/) · [五页图册](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/DCDC_100V_75V_3A-REV-A2.pdf) · [矢量原理图](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/Schematic-REV-A2.pdf) · [运行记录](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json)

一块板改版后，原理图上的功能框还对应原来的器件吗？调试口的网络有没有接错？顶层线段数量没变，路径有没有变长？EDA-Verify 希望让每次审查都能指出具体的分区、位号、网络和图层，便于工程师定位问题、局部修改和复验。

**当前可直接复跑的内容**为一个真实硬件设计案例的离线检查程序；配套的 5 个 Agent Skill（原理图设计、PCB 布局布线、独立监管及嘉立创 EDA 接口）已随仓库提供，入口、来源与依赖见 [Agent Skills 索引](skills/README.md)。仓库尚未附这些技能在本版输入上的调用与模型复测记录。下方测试无需模型账号，不计入模型兼容性成绩。

## 首个案例 · 单向四开关 DC-DC

据项目作者说明，本板由 **ChatGPT（OpenAI）** 绘制，作者给出的模型名称为 **ChatGPT 6.3 Astra**。该标注记录原工程的绘制来源，[参赛 Skill 的模型复测](docs/submission.md#模型运行记录)另行记录；示例按厂商归档见[示例目录](examples/README.md)。

示例按模型厂商归档：[OpenAI / ChatGPT](examples/OpenAI/README.md) 保存这份绘制来源说明；[DeepSeek](examples/DeepSeek/README.md)、[Google](examples/Google/README.md)、[Alibaba](examples/Alibaba/README.md)、[ByteDance](examples/ByteDance/README.md) 目前只有占位目录，尚无同版实测记录，未计入已验证厂商。

| [正面装配渲染](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/front.png) | [背面装配渲染](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/back.png) |
| :---: | :---: |
| ![REV A.2 正面，输入端子在左、输出端子在右](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/front.png) | ![REV A.2 背面，驱动器 U5 与 U3 位于上方](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/back.png) |

REV A.2 采用 STM32F103C8T6，原理图划分为 9 个功能区，PCB 为双层双面装配。100 V 输入、75 V / 3 A 输出是设计目标。**高压、非隔离，未完成实板验证，仅供设计评审。** [案例说明](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/README.md)列出了项目来源、图纸索引、测试边界及已知格式问题。

## 安装与运行

1. 安装 Python 3.10 或更高版本。检查脚本仅使用标准库，不需安装第三方包。已在 Windows 和 Python 3.11.1 下验证。
2. 克隆仓库，或从 GitHub 下载 ZIP 并解压。当前为开发期私有仓库，访问需要仓库权限。使用 ZIP 时在解压后的仓库根目录打开终端，跳过下面前两行。
3. 在仓库根目录运行。Windows 如使用 Python 启动器，可将 `python` 换成 `py -3`。

```shell
git clone https://github.com/by-elestudio/eda-verify.git
cd eda-verify
python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py all
python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/test_faults.py
```

正常情况下第一条 Python 命令输出四行 `PASS`，第二条输出三行 `DETECTED` 和 `PASS: 3/3 injected changes detected on temporary copies`。两条命令均应返回退出码 0。第二条的 `DETECTED` 行会引用被测程序的 `FAIL` 诊断，表示故意引入的错误已被识别。

**要看可编辑工程**，请在完整目录的副本中，用嘉立创 EDA 专业版打开 [DCDC_100V_75V_3A.eprj3](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/DCDC_100V_75V_3A.eprj3)。请保留旁边的 `sch/`、`pcb/` 和 `panel/`。离线测试不需要启动编辑器。

## 三个可单独运行的测试案例

三项使用同一块板的不同工程数据。另有文件完整性检查和三个故障对照。原始工程不会被脚本改写。

| 案例 | 运行命令 | 基线预期结果 | 临时副本中的反例 |
| --- | --- | --- | --- |
| T01 原理图分区 | `python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py zones` | 9 个有标题的框，158 个位号，161 个带位号的符号单元 | B7 标题改变后定位到 B7 |
| T02 逐网端点 | `python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py nets` | 76 个网络，414 个有网焊盘，34 个未分配网络的焊盘 | J3.2 改接 GND 后，同时报告 SWDIO 缺少及 GND 多出的端点 |
| T03 分层布线 | `python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py layers` | 1,004 条有效线段，顶层 538、底层 466。另计 208 个过孔和 24 个覆铜区 | 同一条 SWA 走线端点移动后，定位到顶层线长变化 |

`python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py files` 单独核对五份工程源文件的 SHA-256 和工程索引。现场复现时建议先运行这项检查，再打开编辑器副本。

### 如何解读结果

- 一条板外 VIN 短线使原始文件的 LINE 数为 1,005。脚本明确识别该记录，再对照编辑器导出的 1,004 条走线。
- 原工程留存的 [DRC 记录](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/review-2026-12-18.json)显示 8 组违规数均为 0。[本次 CLI 格式检查](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/format-validate.json)仍报告 PCB 文件有 4 个错误、2 个警告。两项检查范围不同，原始文件保持不变。
- 静态回归只验证与该设计快照的一致性。它不证明电路功能、物理导通、绝缘和温升符合目标。

## 项目目标与交付进度

| 目标 | 本版可以验证的内容 | 后续验收 |
| --- | --- | --- |
| 原理图分区与跨区整合 | 比对框、标题、器件原点和网名 | 独立推导接线、完整图面复核 |
| PCB 分区布局与分类走线 | 对照器件面别、分层线长、过孔和覆铜统计 | 验证布局、通道、跨层回流和逐段执行过程 |
| 独立监管与局部修正 | 临时副本上检测三类差异 | 授权修改、回读、邻区复验及回退 |
| 多模型兼容 | 已记录 ChatGPT（OpenAI）的绘制来源，其余四家为占位目录；尚缺 Skill 复测记录 | 固定同一提交及输入，记录厂商、模型版本、命令和实际输出 |

完整的判定标准、证据及缺口见[目标验收表](ACCEPTANCE.md)。[参赛说明与复现记录](docs/submission.md)列出模型验证及演示视频的交付要求。

[赛事官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem) · [官方 FAQ](https://oshwhub.com/article/article_lmhssouw) · [开发历史](https://github.com/by-elestudio/eda-verify/commits/main/)
