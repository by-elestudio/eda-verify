# RK3588 · Rev C · R130

[返回项目首页](../../../../README.md) · [开发过程](PROCESS.md) · [验收证据](VERIFICATION.md) · [验证边界](LIMITATIONS.md) · [运行输出](../../../../docs/test-results.json)

166 × 124 mm，双面装配，八层 2+4+2 HDI。当前阶段为工程验证。下图为嘉立创 EDA 三维渲染，实物和器件装配尚未验收。

| 正面 | 背面 | 斜视 |
| :---: | :---: | :---: |
| ![正面](images/3d/front.webp) | ![背面](images/3d/back.webp) | ![接口与封装](images/3d/corner.webp) |

三维视图取自作者提供的 RK3588 屏幕录制，仅保留视口。原录屏没有显示工程文件摘要，三维外观仅作展示。R130 版次以[交付摘要](evidence/board.json)与[重开记录](evidence/reopen.json)核对。

## 先查一个端点

从仓库根目录运行以下命令。第一次查正确连接，第二次模拟一个错误，第三次确认输入保持原样。

```shell
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
python examples/OpenAI/ChatGPT/RK3588/verify.py fault
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
```

在 HDMI 图页 S25 的 B61 分区里，J24.20 接 SHIELD。封装内 e48、e49、e50、e51 四个焊盘共用这个引脚。模拟移到 GND 后，监管脚本必须同时指出两条网的差异。详见[端点表](evidence/pins.csv)和[焊盘表](evidence/pads.csv)。

## 原理图与功能区

34 页中有 3 张导读页、31 张电路页，合计 87 个功能分区。下图分别选自 Rev C 的系统索引和第 28 页。点击查看大图。

[![RK3588 系统索引](images/schematic/system-map.png)](images/schematic/system-map.png)

[![S25 HDMI 数字视频输出，B61 至 B64](images/schematic/hdmi-S25.png)](images/schematic/hdmi-S25.png)

## 布局和路由

| 顶面 · 627 个器件 | 底面 · 740 个器件 |
| :---: | :---: |
| ![顶面布局](images/layout/top.webp) | ![底面布局](images/layout/bottom.webp) |
| 多层走线叠图，局部铜面简化 | 核心区引出 |
| ![整板路由](images/routing/board.webp) | ![核心区](images/routing/core.webp) |

## 八层铜面

图中层号是从顶面到底面的物理顺序，对应编辑器层 ID 见[层表](evidence/layers.csv)。L7 的原生直线对象数为零，该层仍有参考地铜面。

| L1 · 顶面器件与信号 | L2 · 主参考地 |
| :---: | :---: |
| ![L1](images/layers/L1.webp) | ![L2](images/layers/L2.webp) |
| **L3 · 内层信号与局部供电** | **L4 · 电源与局部走线** |
| ![L3](images/layers/L3.webp) | ![L4](images/layers/L4.webp) |
| **L5 · 电源与局部走线** | **L6 · 内层信号与局部供电** |
| ![L5](images/layers/L5.webp) | ![L6](images/layers/L6.webp) |
| **L7 · 主参考地** | **L8 · 底面器件与信号** |
| ![L7](images/layers/L7.webp) | ![L8](images/layers/L8.webp) |

## 追踪高速信号

[HDMI 从 J24 到主控](images/routing/hdmi.webp) · [DDR 区域放大](images/routing/ddr.webp) · [DB_DQ14 的 14 个直线段](evidence/dq14-lines.csv)

![DB_DQ14 模型覆盖情况](images/routing/db-dq14.webp)

平面路径 15.893 mm，当前可估算 6.326 mm。复杂区间不填补虚构数值。[阻抗记录](evidence/impedance.json)仍把制造与端到端状态标为未核。

## 局部修改与复验

AUX33 的 12 个过孔调整了位置，3 处铜面轮廓重绘。对照时保留相同视口，左列 R129，右列 R130。

| 修改前 | 修改后 |
| :---: | :---: |
| ![L3 前](images/aux33/L3-before.png) | ![L3 后](images/aux33/L3-after.png) |
| ![L5 前](images/aux33/L5-before.png) | ![L5 后](images/aux33/L5-after.png) |

![压降数据对照](images/verification/drop.png)

[复算压降](evidence/dc-drop.csv) · [受影响铜面](evidence/aux-change.json) · [完整测试项目和预期](../../../../README.md#快速运行)
