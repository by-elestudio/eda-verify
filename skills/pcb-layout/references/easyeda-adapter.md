# 嘉立创 EDA 的会话和只读取数

只在使用对应产品和接口时读取。其他环境直接遵循 [工程写入与恢复](execution.md)、[通用图元快照](board-data.md) 和 [分层导出](layer-export.md)。先核实际客户端版本、授权和能力。下列名称用于查找本机接口，缺少配套技能时查本机帮助或使用可靠导出。示例不授权连接、写板、重铺或自动布线。

## 核对会话与画布

1. 按通用流程核对工程、板、版本、变体、坐标、锁定和未保存改动。只读操作也要确认目标。
2. 嘉立创 EDA 按版本查 `easyeda-cli`、`easyeda-api` 与本机帮助。先通过 `doctor`、`session list` 找已打开的目标会话，优先复用用户正在看的窗口。核会话 ID、工程路径、标题、PCB 页和当前标签。多个同名工程、多个板或相同路径开了多个窗口时，不能仅凭标题或路径选择。仍无法唯一确定时再问。
3. 当前文档型接口在执行入口核对目标仍然正确。已有目标页就复用。确需打开 PCB 页时按实际接口使用 `DMT_EditorControl.openDocument` 和 `waitForDocumentReady` 等。打开工程不代表 PCB 页已就绪。用户切到其他页时不要把修改发到新的当前页。
4. `open` 会另开编辑器窗口，`--headless` 无可见画布。无意中改到副本、隐藏窗口或另一会话时，当前视图不会成为可靠的进度依据。不为刷新而关闭、重载或销毁用户窗口，不切换全局模式，不绕过编辑器覆盖正在打开的工程文件。只能离线处理时说清副本、目标和写回状态。

需要验证显示时，在目标页取得新画面。例如 `getCurrentRenderedAreaImage(tabId)`，检查当前视口、显示层和实际变化。空白、过期、遮挡或未就绪时只读排查，不能重发写入。

嘉立创专业版可参考[图层管理器](https://prodocs.lceda.cn/cn/pcb/tools-layer-manager/index.html)和[导出 PDF/图片](https://prodocs.lceda.cn/cn/pcb/export-pdf-image/)。显隐和图片导出只服务于看图，使用前后核查并恢复原视图。

参照[命令行会话与调用](https://prodocs.lceda.cn/cn/api/guide/cli.html)和[获取画布渲染区域图像](https://prodocs.lceda.cn/cn/api/reference/pro-api.dmt_editorcontrol.getcurrentrenderedareaimage.html)。接口以当前客户端为准。

## 在支持的版本采集真实图元

1. 仅在已获准的目标会话中，按 [只读快照](board-data.md) 核实工程 UUID、PCB UUID、当前标签、单位及实际采集范围。缺少接口就保留缺口，不能用计划图元填补。
2. 嘉立创EDA 可用 [read_easyeda_impedance.js](../scripts/read_easyeda_impedance.js)。先按本机版本查 `easyeda-api` 中的 `DMT_SelectControl`、`PCB_Net`、`PCB_PrimitiveLine`、`IPCB_PrimitiveVia`、`IPCB_PrimitiveComponent` 等。脚本定义一个函数，没有连接客户端或启动程序的代码。在受支持、已核对会话的 API 执行上下文中传入函数定义，末尾追加 `return await readPcbTraces(eda, request);`，将 request 绑定到本次参数的 JSON 值。不得在普通 Node 进程伪造 eda 数据替代实板。
3. request 结构如下。所有标识、层 ID、网名均为占位示例，需从本机目标核实。binding.layers 与 layer_ids 为按实际物理顺序一一对应的名称及枚举，不能将数字从小到大排列代替层序。binding 内的版本、物理层和 frame 由采集者核实。该适配器按 PCB API 的 mil 保存真实读数，不改变原点或镜像。不同版本的单位或接口不一致时改用可靠导出。

```json
{
  "binding":{"project_id":"PROJ","board_id":"BOARD","variant":"main","revision":"R1","frame":"top-O1+x+y","stack_id":"S1","layers":["L1","L2","L3","L4"]},
  "tab_id":"PCB-TAB","snapshot_id":"capture-01","copper_id":"copper-01",
  "layer_ids":[1,15,16,2],"nets":["DQ_A","DQS_P","DQS_N"]
}
```

4. 读取函数核对当前文档类型、工程、文档、标签，查询指定网真实线、弧、折线、孔及焊盘，能用时按网二次对账。只取返回的业务数据对象保存为 `board.json`。核对异常、返回截断、缺少的方法、实际图元数量及网络。采集不具备原子性。大板可按组取数，复查同一板状态与版本再合并，不能将旧读数混入。查询范围外的网、组件内部图形、复杂连接和额外铜另核。
5. **参考证据另取。** 检查实际已填充的铜、所属网络、地缝、孔反焊盘及上下左右邻铜。可核对本机 `pcb_PrimitivePoured.getAll()` 与 `getState_PourPrimitiveId()`、`getState_PourFills()` 关联的实际填充，结合平面、填充、开槽和真实层图。只读审查不能为取得新结果重铺。copper_id 标识经核实的独立铜面与邻域快照，不能只填写设计名或拿铺铜边界代替。函数仅传递此标识，不自动核验实际铺铜、邻铜退让、材料、参考连续性或保存状态。

接口资料见 [按网络获取线](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitiveline.getall.html)、[读取线宽](https://prodocs.lceda.cn/cn/api/reference/pro-api.ipcb_primitiveline.getstate_linewidth.html)、[获取过孔](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivevia.getall.html)。当前版本与实际返回为准。

将同版已核数据交给 [阻抗核算](impedance-audit.md) 或其他对应量测。脚本提供的是查询结果，不会判断端到端意图或出具生产放行结论。
