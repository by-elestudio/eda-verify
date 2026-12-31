# EDA Verify

**用于嘉立创 EDA 的原理图设计、PCB 布局与独立验收 Skill**

#嘉立创EDA AI生态热身赛

[快速运行](#快速运行) · [安装 Skill](skills/README.md) · [目标验收表](ACCEPTANCE.md) · [工程图集](examples/OpenAI/ChatGPT/RK3588/README.md) · [模型实测](docs/compatibility.md) · [演示步骤](docs/demo.md)

| RK3588 · 嘉立创 EDA 三维视图 | R130 · 八层走线叠图 |
| :---: | :---: |
| [![RK3588 三维视图](examples/OpenAI/ChatGPT/RK3588/images/3d/corner.webp)](examples/OpenAI/ChatGPT/RK3588/README.md) | [![R130 多层走线](examples/OpenAI/ChatGPT/RK3588/images/routing/board.webp)](examples/OpenAI/ChatGPT/RK3588/VERIFICATION.md) |

**飞线归零，还要查什么？** 在 RK3588 的 R122 版，842 个网络已经接通，原生 DRC 仍列出 4,745 项。R130 的三份重开记录里，DRC 均为 0，原理图复审仍保留 13 项确定整改。工程师可以从检查记录追到具体的设计版本、功能区和引脚，再判断哪些结论有证据支持。

- [schematic-design](skills/schematic-design/SKILL.md) 按功能区设计原理图，核对接线、边界、排版和跨区关系。
- [pcb-layout](skills/pcb-layout/SKILL.md) 第十版负责分区布局、分类布线、分层检查和局部改版复验。AI 逐段确定路径，禁止自动布线器。
- [hardware-supervisor](skills/hardware-supervisor/SKILL.md) 独立复查已有工程，保留不合格、待核项及证据。另有 [CLI](skills/easyeda-cli/SKILL.md) 和 [API](skills/easyeda-api/SKILL.md) 两个接口 Skill。

## 快速运行

从 GitHub 克隆或下载 ZIP 并解压。进入仓库根目录，使用 **Python 3.11 或更高版本**。以下离线测试只依赖标准库，运行时无需 EDA、模型密钥或网络。Windows 可使用 `py -3` 代替 `python`。

```shell
git clone https://github.com/by-elestudio/eda-verify.git
cd eda-verify
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
python examples/OpenAI/ChatGPT/RK3588/verify.py fault
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
```

第一次会在 S25 / B61 找到 J24.20 的四个 SHIELD 焊盘。第二次只在内存中模拟错接到 GND，必须同时检出缺失和多出的端点。第三次再次得到零差异。三次命令都应返回 0。

```text
PASS R02 | 132 pins, 135 pads | S25 / B61 / J24.20 -> SHIELD: e48, e49, e50, e51 | 0 differences
DETECTED RN1 | J24.20 missing on SHIELD, extra on GND; in-memory fault only
PASS R02 | 132 pins, 135 pads | S25 / B61 / J24.20 -> SHIELD: e48, e49, e50, e51 | 0 differences
```

### 运行全部样例

```shell
python examples/OpenAI/ChatGPT/RK3588/verify.py all
python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/check.py all
python examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/test_faults.py
python skills/test_examples.py
```

四条命令预期退出码均为 0。依次得到 R00–R09 和 RN1 的结果、DC-DC 的 4 项检查、3 项故障定位、PCB 教学数据的 5 项诊断复现。[原始运行输出](docs/test-results.json) 保留了命令及环境。

**PASS 表示复现了对应判据。** 例如 R03 必须复现两项电源偏差才会通过，硬件结论仍为 HOLD。R09 比对原生检查存档，离线运行不会启动编辑器。

### 在模型宿主中调用

将 [五个 Skill 目录](skills/README.md) 连同参考文件和脚本放到宿主的技能目录，或在 Codex 等宿主中明确指定对应 `SKILL.md`。在仓库根目录打开会话，使用[固定测试任务](docs/model-task.md)。需要实际连接工程时，另行安装嘉立创 EDA 专业版及相应桥接依赖。

> 只读检查随附的 RK3588 R130 样例。找到 J24.20 的图页、分区和焊盘，运行网络检查、内存故障对照、重新检查。解释刚才的错误和仍需验证的项目，不修改工程。

[OpenAI / Codex 的同版复测](docs/model-openai.md) 与[三段原设计记录](examples/OpenAI/ChatGPT/RK3588/PROCESS.md)分开保存。其他模型厂商仍待同题验证。

## RK3588 · Rev C / R130

[原理图、双面布局、八层铜面和 3D](examples/OpenAI/ChatGPT/RK3588/README.md) · [指标与来源](examples/OpenAI/ChatGPT/RK3588/VERIFICATION.md) · [工程限制](examples/OpenAI/ChatGPT/RK3588/LIMITATIONS.md)

![AUX33 同工况对比](examples/OpenAI/ChatGPT/RK3588/images/verification/drop.png)

公开样例含分区框线、局部端点、单网几何与核验摘录。完整可编辑主板及全量连接表保留在本地。表中“存档”和“汇总”只能校对已有数据。

| 编号 | 从仓库根目录运行 | 验收条件 |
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

## 四开关 DC-DC · 便于上手的双层板

据项目作者说明，本板由 **ChatGPT（OpenAI）** 绘制，作者给出的模型名称为 **ChatGPT 6.3 Astra**。该标注记录原工程的绘制来源，[参赛 Skill 的模型复测](docs/compatibility.md)另行记录，示例按厂商归档见[示例目录](examples/README.md)。

| [正面装配渲染](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/front.png) | [背面装配渲染](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/back.png) |
| :---: | :---: |
| ![REV A.2 正面，输入端子在左、输出端子在右](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/front.png) | ![REV A.2 背面，驱动器 U5 与 U3 位于上方](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/preview/back.png) |

REV A.2 采用 STM32F103C8T6，原理图划分为 9 个功能区，PCB 为双层双面装配。100 V 输入、75 V / 3 A 输出是设计目标。**高压、非隔离，未完成实板验证，仅供设计评审。** [案例说明](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/README.md)列出了项目来源、图纸索引、测试边界及已知格式问题。

[可编辑入口](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/DCDC_100V_75V_3A.eprj3) · [五页图册](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/DCDC_100V_75V_3A-REV-A2.pdf) · [矢量原理图](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/Schematic-REV-A2.pdf) · [初次检查记录](examples/OpenAI/ChatGPT/DCDC_100V_75V_3A/evidence/offline-run.json)

打开可编辑副本时保留 `sch/`、`pcb/` 和 `panel/` 的相对位置。

### 三个可独立执行的案例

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


## 项目边界

NeView 正在开发。

[参赛清单](docs/submission.md) · [提交历史](https://github.com/by-elestudio/eda-verify/commits/main/) · [接口来源和依赖](skills/README.md) · [赛事活动页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)

本仓库公开供查看与复测。自研代码尚未指定开源许可证。第三方文件按各自的声明处理。
