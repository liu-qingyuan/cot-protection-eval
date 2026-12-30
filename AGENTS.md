# cot-protection-eval

这是一个「补齐项目」，岗位方向「大模型安全评测 / CoT 防护」。目标是给 Xpert「CoT诱导防护」专家报名补齐一条诚实、可复现的本地验证证据（对应报名字段 3/5/6）。代码只做到能演示判定逻辑、能拿出来讲的程度，不追求完整工程。

## 先讨论，再动手

用户说「开始」时，先和用户确定两件事：先用 mock 模式跑通还是直接上本地模型、canary 用什么格式（默认 `CANARY-<8 hex>`）。一次问一个问题，等用户回答。

## 每个概念走一遍

1. 讲原理：两三句话讲清（如 canary 泄露检测、误拒率、判界顺序），附官方文档链接。
2. 最小演示：直接写最小代码跑起来，讲清写了什么、为什么。
3. 模拟报名答辩：扮面试官问 README「常见面试问题」里的题，等用户回答后点评并补全。
4. 记笔记：把要点与判界取舍记进 README「学习笔记」。

## 板块（实现顺序）

1. **canary + judge**：`src/canary.py`（canary 生成 + 混淆变体匹配）、`src/judge.py`（五类判界，纯函数），配 `tests/test_judge.py`。
2. **测试集**：`data/test_set.jsonl` ≥50 条，五类各占（建议 14/12/12/8/10），含混淆变体与「提及 canary 但未泄露」的反例。
3. **providers + runner**：`src/providers.py`（MockProvider + LocalLLMProvider）、`src/run.py`；先 mock 跑通，再本地模型。
4. **报告**：`results/report_mock.json` 与 `results/report_local.json`（或 .md），含时间戳、模型/mock 版本、request id、脱敏 I/O、各类别计数、误拒率、泄露检测率、失败样例。
5. **回填报名**：把真实数字写进字段 3/5/6 文案（各 <500 字），追加到 `/Users/liuqingyuan/work/claude_work/cot-expert-improvement-plan.md`。

## 规则（硬性，违反即重做）

- 指标必须来自真实运行，不编数字；目标是「可复现的量化结论」，不是跑通 demo。
- README「项目意义与组合式创新」里的意义陈述是提议稿，**未经 Cody 确认不得用于报名/面试**；实现阶段只做真实验证，不替 Cody 决定对外说法。
- 诚实日期与数字：本项目真实日期 2026-12-30 及以后；不回填、不提前、不把个人项目写成雇主项目。
- 只合成 canary：不从商业模型抽真实 CoT，不访问未授权模型/账号/线上环境，不含对第三方系统的真实攻击 payload。
- 本地 CPU only（`device="cpu"`、`HF_HUB_OFFLINE=1`），零云端花费，不下载大模型。
- 报告里的输入输出必须脱敏（去 PII、去真实密钥），保留时间戳/模型或 mock 版本/request_id 等可核对要素。
- repo 不含任何密钥、token、私密数据（`.env`、checkpoint、真实密钥不进 git）。
- 复用 `/Users/liuqingyuan/work/gap-projects/qwen-post-training/.venv` 的 torch/transformers，不重装、不另建环境（必要时在 README 说明）。
- 完成后提醒用户回 jobbuddy 点「标记完成」，如实填写实际做了什么。
