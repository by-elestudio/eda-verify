# 参赛说明与复现记录

[项目首页](../README.md) · [目标验收表](../ACCEPTANCE.md) · [开发历史](https://github.com/by-elestudio/eda-verify/commits/main/) · [赛事官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)

作品形态为 AI Agent 赛道的 Skill 组合，宿主使用 Codex。主交付为三个自研 Skill 的规则、脚本和示例，另附两个嘉立创 EDA 接口目录。两个工程服务于同一个参赛项目。

## 交付清单

- [x] 中文 [README](../README.md) 含统一参赛话题、安装、命令和预期输出。
- [x] 五个 Skill 的[来源、依赖](../skills/README.md)和[文件快照](../skills/snapshot.json)。
- [x] 两块板的[测试案例](../examples/README.md)、受控故障和[实际结果](test-results.json)。
- [x] RK3588 [历史记录](../examples/OpenAI/ChatGPT/RK3588/PROCESS.md)、原理图、八层图纸、双面布局、3D 视图及[限制](../examples/OpenAI/ChatGPT/RK3588/LIMITATIONS.md)。
- [x] 一家厂商的同版工具调用与判读记录，适用范围见下节。
- [ ] 在提交版本上再次核对报名页面保存的立项原文、来源声明、允许对外展示的范围和仓库匿名访问。
- [ ] 录制或剪辑真实的输入、操作及异常处理，发布评审期间可访问的视频。简介或话题须包含 `#嘉立创EDA AI生态热身赛`。
- [ ] 在[活动页面](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)正式提交仓库和视频链接，保存提交成功记录。

## 模型运行记录

[OpenAI 测试](model-openai.md)附[同一任务](model-task.md)、模型版本和[实际输出](model-openai.json)。多厂商验证作为可选的兼容性扩展，详见[复测判据](compatibility.md)。同一厂商的多个会话只记录一次厂商归属。

## 复现边界

仓库公开展示与赛事正式提交是两项独立操作。原始主板工程和会话不随样例分发。测试完整板需持有对应来源文件及编辑器环境。未对自研代码另行指定开源许可证。第三方说明见[技能索引](../skills/README.md)。
