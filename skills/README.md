# EDA-Verify Agent Skills

本目录收录 EDA-Verify 参赛交付的 5 个 Agent Skill。每个子目录以 `SKILL.md` 为入口，其余文件是按需读取的规则、参考资料、脚本或宿主配置。仓库的离线回归见[根目录 README](../README.md)。

## 目录

| 目录 | 用途 | 来源 | 依赖 |
| --- | --- | --- | --- |
| [schematic-design](schematic-design/SKILL.md) | 原理图选型、接线、功能分区、整页布局与复核 | 本项目自研流程 Skill | `scripts/layout_check.py`：Python 3.9+ 标准库 |
| [pcb-layout](pcb-layout/SKILL.md) | BGA 逃线、器件约束、分层走线、阻抗与等延时复核，禁止自动布线器 | 本项目自研流程 Skill（第十版） | Python 3.10+，仅 `scripts/layer_views.py` 需要 Pillow |
| [hardware-supervisor](hardware-supervisor/SKILL.md) | 独立原理图监管、改版复核、成本与固件交接 | 本项目自研流程 Skill | 脚本需 Python 3.11+，标准库 |
| [easyeda-cli](easyeda-cli/SKILL.md) | 用嘉立创 EDA 专业版 `lceda-pro` CLI 管理会话、调用 API、校验和导出 | 嘉立创 EDA 接口 Skill，引用[官方命令行指南](https://prodocs.lceda.cn/cn/api/guide/cli.html)，目录内无独立版本/许可标注 | 本机安装嘉立创 EDA 专业版且 `lceda-pro` 可用（说明标注客户端最低 V4.1.70） |
| [easyeda-api](easyeda-api/SKILL.md) | EasyEDA Pro API 参考与 WebSocket 桥接 | `SKILL.md` 元数据标注作者 JLCEDA、版本 1.0.3、MIT | Node.js 18+、`ws`（由 `package.json` 安装）、EasyEDA Pro 桌面客户端 |

`easyeda-cli` 的说明和参考文件不需要额外的 Python 包，实际 EDA 操作需要可用的本机客户端。`easyeda-api` 的 Node 依赖、桥接服务和 `run-api-gateway.eext` 扩展安装步骤见其 `SKILL.md` 的 Quick Start。`pcb-layout` 只有 `layer_views.py` 用到 Pillow，其余 Python 脚本仅使用标准库。

## 安装与调用

1. 这些目录采用 Agent Skills 布局，`SKILL.md`，以及 `references/`、`scripts/` 等子目录，`hardware-supervisor` 和 `pcb-layout` 还带有 `agents/openai.yaml`。将所需子目录放到所用宿主加载 Skill 的位置，或让宿主按仓库内的 `skills/<名称>/SKILL.md` 路径加载。加载目录由宿主决定，不要只复制 `SKILL.md` 而漏掉同目录的参考文件和脚本。
2. 仓库未包含 `node_modules/`。需要 `easyeda-api` 的桥接服务时，在仓库根目录执行以下命令。

   ```shell
   cd skills/easyeda-api
   npm install
   ```

   然后在后台运行 `node scripts/bridge-server.mjs`。需要按层合成图片时安装 Pillow（`python -m pip install Pillow`），需要实际连接编辑器时，按 [easyeda-cli](easyeda-cli/SKILL.md) 和 [easyeda-api](easyeda-api/SKILL.md) 的说明确认本机 `lceda-pro` / EasyEDA 客户端与扩展。
3. 在支持显式调用 Skill 的宿主中，可以按名称调用，可以参考以下输入。

   - `使用 $schematic-design 检查原理图的分区与跨区连接`
   - `使用 $pcb-layout 只读复核 PCB 的分层走线，禁止自动布线器`
   - `使用 $hardware-supervisor 先展示真实原理图截图，等待确认后再审查`
   - `使用 $easyeda-cli 查询当前会话和 lceda-pro 版本`
   - `使用 $easyeda-api 启动 API 桥接并查询连接状态`

   不支持 `$名称` 语法的宿主可让 Agent 读取对应的 `skills/<名称>/SKILL.md`。实际写入工程、运行 EDA 操作或对外提交仍需按该 Skill 和用户授权执行。

## 来源与范围

- `schematic-design`、`pcb-layout`、`hardware-supervisor`：本项目自研的流程 Skill，随本次提交入库。
- `easyeda-cli`、`easyeda-api`：嘉立创 EDA 的接口类 Skill。`easyeda-api` 在 `SKILL.md` 中标注 MIT、`author: JLCEDA`、版本 `1.0.3`，`easyeda-cli` 引用官方指南，目录内没有独立版本号或许可证声明。请按来源核对使用及再分发条件。此处的四份 CLI 说明未标明与任何同名仓库一致的版本。
- 仓库包含 5 个技能目录的 `SKILL.md`、规则/参考资料和脚本，未包含 `easyeda-api/node_modules/` 或压缩包，`easyeda-api/package.json` 与 `package-lock.json` 保留了依赖声明。

## 版本与回归

本次同步五个目录的入口、规则、脚本和参考资料，共 354 个文件。换行统一为 LF 后计算每个文件的 SHA-256，排序后的[清单](SHA256SUMS.txt)摘要为 `6281a1875aaef287842c890effdd81b03accc4e6c88b71543861a0ff44b66dec`。各目录摘要见[版本记录](snapshot.json)。索引、清单和测试入口放在五个技能目录之外。

运行 `python skills/test_examples.py` 可检查 PCB 第十版自带的教学数据。D01 至 D05 的子程序预期退出码依次为 3、1、0、1、0，只有退出码和具体诊断都符合预期才判为复现成功。原工程开发期间曾使用其他版本，当前快照只标识这次交付的代码。
