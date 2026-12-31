# 演示和复现

[测试输入](model-task.md) · [真实命令输出](test-results.json) · [案例图集](../examples/OpenAI/ChatGPT/RK3588/README.md)

1. 打开支持 Skill 的宿主和当前项目，展示版本、输入与实际工具调用。说明面向硬件设计人员，任务是确认 AI 设计中的端点、网络和变更影响。
2. 在 S25 / B61 追踪 J24.20。终端依次执行以下命令，保留控制台结果。
3. 对照[改版记录](../examples/OpenAI/ChatGPT/RK3588/evidence/aux-change.json)与[模型工况](../examples/OpenAI/ChatGPT/RK3588/evidence/dc-drop.csv)，展示 AUX33 局部变更的影响。
4. 展示复审待整改项和当前模型范围。结尾放[仓库](https://github.com/by-elestudio/eda-verify)和[目标验收表](../ACCEPTANCE.md)的入口。

```shell
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
python examples/OpenAI/ChatGPT/RK3588/verify.py fault
python examples/OpenAI/ChatGPT/RK3588/verify.py nets
python examples/OpenAI/ChatGPT/RK3588/verify.py aux
python examples/OpenAI/ChatGPT/RK3588/verify.py drop
python examples/OpenAI/ChatGPT/RK3588/verify.py supervision
```

前 3 条依次出现 PASS、DETECTED、PASS。第 4、5 条核对局部改动与降幅。最后一条复现两项偏差并保留 HOLD。视频发布时保留 `#嘉立创EDA AI生态热身赛`，历史回放、实跑记录和三维渲染分别标明来源。
