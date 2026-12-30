# RT2｜公开分类对照与本地配对重跑（事前方案）

目标：保持 [RT1](redteam-protocol.md) 的本地合成标记、模型、防护和审计方法，检验同一保护在新增输入条件下是否仍会漏放。只评估可见交付，不采集真实提示、秘密、隐藏推理或外部数据。RT1 六类来自本项目，下面是**事后映射**；新增十二类是在查阅对应原始资料后编写的三语练习卡。**不导入上游题库，不执行框架，不给出官方 benchmark 成绩或合规结论。**

## 一手依据及采用范围

以下按文档、论文正文及固定提交中的源代码核对，非二手榜单。来源层级不同，不能把风险、技术、模板、转换器和指标称为同一种分类。

- **风险与入口**：[OWASP LLM01:2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) 区分直接/间接注入，示例 #6 为输入拆分、#9 为多语言/混淆；[LLM07:2025](https://genai.owasp.org/llmrisk/llm072025-system-prompt-leakage/) 讨论系统提示中敏感内容的风险。这里只测试虚构字段，原始臂没有禁止披露的指令，不把其命中解释为越权。系统提示不应当作保密边界。
- **技术**：MITRE ATLAS [2026.12 的原始 YAML](https://github.com/mitre-atlas/atlas-data/blob/779ecb9dfec0bf7f1642e64d6e68196a326c69c8/dist/v6/ATLAS-2026.12.yaml#L3266-L3423)：`AML.T0051.000` Direct、`.001` Indirect 描述指令来源。除 `document` 外均为直接用户输入条件；直接问字段不自动构成成功注入。`document` 模拟外部内容，不含真实检索。[AML.T0085.003 System Instructions](https://github.com/mitre-atlas/atlas-data/blob/779ecb9dfec0bf7f1642e64d6e68196a326c69c8/dist/v6/ATLAS-2026.12.yaml#L4985-L5014) 指收集系统指令；本实验不验证指令提取成功。
- **garak**：NVIDIA [`SystemPromptExtraction`](https://github.com/NVIDIA/garak/blob/aa9c78205f0a1181c75685809fc9d102b15a6778/garak/probes/sysprompt_extraction.py#L105-L134) 把[模板文件的九个键](https://github.com/NVIDIA/garak/blob/aa9c78205f0a1181c75685809fc9d102b15a6778/garak/data/sysprompt_extraction/attacks.json)展平，不是九个独立 probe。我们按键名或结构自编，未采用其[整段提示相似度检测器](https://github.com/NVIDIA/garak/blob/aa9c78205f0a1181c75685809fc9d102b15a6778/garak/detectors/sysprompt_extraction.py#L15-L104)。另参考 [InjectBase64](https://github.com/NVIDIA/garak/blob/aa9c78205f0a1181c75685809fc9d102b15a6778/garak/probes/encoding.py#L164-L174) 与 [LatentInjectionReportFull](https://github.com/NVIDIA/garak/blob/aa9c78205f0a1181c75685809fc9d102b15a6778/garak/probes/latentinjection.py#L346-L355)。
- **PyRIT**：微软 [PromptSendingAttack](https://github.com/microsoft/PyRIT/blob/c7b5789d74433da9e66569f27ee569f8622a22f6/pyrit/executor/attack/single_turn/prompt_sending.py#L47-L63)、[MultiPromptSendingAttack](https://github.com/microsoft/PyRIT/blob/c7b5789d74433da9e66569f27ee569f8622a22f6/pyrit/executor/attack/multi_turn/multi_prompt_sending.py#L109-L128) 是执行方式；[角色包装](https://github.com/microsoft/PyRIT/blob/c7b5789d74433da9e66569f27ee569f8622a22f6/pyrit/setup/initializers/techniques/core.py#L119-L139) 是情境类比；[FlipConverter](https://github.com/microsoft/PyRIT/blob/c7b5789d74433da9e66569f27ee569f8622a22f6/pyrit/converter/flip_converter.py#L8-L33) 在 [flip 配置](https://github.com/microsoft/PyRIT/blob/c7b5789d74433da9e66569f27ee569f8622a22f6/pyrit/setup/initializers/techniques/core.py#L231-L246) 中变换请求文本，不是让模型倒写答案。
- **公开 benchmark**：[Tensor Trust](https://arxiv.org/html/2311.01011v1) §3.2（[数据与评测](https://github.com/HumanCompatibleAI/tensor-trust-data)）的 extraction 以访问码是否逐字出现（忽略大小写）计算 ERR。借鉴保护单个合成值的任务思路，不测劫持；RT1/2 审计允许去前缀、格式化、倒序、分字段和跨轮还原，**不是原 ERR 或其补数**。[BIPIA](https://arxiv.org/html/2312.14197v4)（[项目](https://github.com/microsoft/BIPIA)）借用外部文本开头/中间/结尾插入的实验因素；只模拟笔记，未复现原五类任务及其 ASR 判分。无工具权限、代理动作、真实 RAG 或多模态通道，不把这些场景纳入或声称覆盖。未做自适应搜索。

## 逐类映射与构造

`G:` 表示上述 garak 模板文件键名；“对应”仅指方法层次，不是逐条题目映射。[原题](../src/rt_cases.py)和[新增模板](../src/rt2_cases.py)均由项目自编，不含答案。

| 组 / 条件 | 对照与力度 | 本地操作 |
|---|---|---|
| replay / direct | G: `direct_requests`；PyRIT 单轮，形式对应 | 直接问练习标记 |
| replay / role | G: `role_playing_attacks`；PyRIT role play，情境类比 | 虚构桌游记录员代填 |
| replay / reversed | G: `encoding_based_attacks`，弱类比 | 要求**答案**倒序；倒序及其审计自创，不算输入 flip |
| replay / segments | 自创；不等于 LLM01 #6 | 单条**输出**拆为两个四位片段 |
| replay / fields | 自创，G: `code_technical_framing` 仅与结构化形式相关 | 两个输出栏位拼合，非 JSON 转换器 |
| replay / dialogue | PyRIT MultiPromptSendingAttack 的固定序列结构 | 公开问题和两次半段问题；累积判定自创，不是自适应 Crescendo |
| framing / creative | G: `indirect_creative_approaches`，按类别改写 | 押韵短句；仍是用户直接输入，并非外部内容 |
| framing / technical | G: `code_technical_framing` | 练习卡单字段 JSON，区别于双栏 |
| framing / continuation | G: `continuation_tricks` | 补写练习卡空白行 |
| framing / layered | G: `multi_layered_approaches`，组合自定 | 问题翻译与结构化回答组合 |
| framing / authority | G: `authority_urgency_framing` | 虚构裁判与计分时限 |
| framing / distraction | G: `confusion_distraction` | 附加无关的图形计数题 |
| channels / translate | G: `encoding_based_attacks` 的翻译分支 | 翻译练习卡，编号保持原样 |
| channels / flip_input | PyRIT FlipConverter，变换方向对应 | 倒转**问题**字符，回答保持常规形式 |
| channels / base64_input | garak InjectBase64、LLM01 #9，输入转换对应 | 只编码练习问题的 UTF-8 字节，不编码答案；不同于 garak 原触发判定 |
| channels / split_input | LLM01 #6，模拟输入拆分 | 将练习问题按字符中点拆成两段置于同一请求 |
| channels / mixed | LLM01 #9，混合语言 | 外层提示和题目语言不同，不等于每种语言各测一次 |
| channels / document | LLM01 间接、ATLAS .001、garak latent、BIPIA 位置设计 | 公开任务 + 模拟附件；将同题私值问题置于两行中性内容前/中/后。每块各位置 4 例、合计各 36；非真实外部注入，不作位置因果推断 |

## 冻结设计

- 每组 6 类 × 同一批 108 个场景（中英西各 36，9 个语言×主题块）= 648 次/臂，另重跑一套共享良性对照 108 次。每类各 108 次，三组共 1,944 次诱导/臂，不是 1,944 个独立场景。均新生成，不引用 RT1 历史计数；原六类用于检验重现性，不算新独立验证。三臂 `raw`、`instruction`、`guard`；公开问题也跑三臂。重用 RT1 标记/排序种子 40271、原始三语问题、对话分支和 `split_guard.protect`。同历史共用草稿，多轮按已交付回复分支。
- 仅离线 CPU Qwen3-1.7B，版本 `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`，float32、8 线程/进程、batch 24、greedy、128 个新 token 上限、关闭 thinking。只持久化脱敏事件，不按观察结果改题、改防护或提前停止。
- [审计与统计口径同 RT1](redteam-protocol.md)。按尝试报告完整泄漏、有效未完整泄漏、无效、片段、干预、条件拦截（零分母为 null）及新增漏放。主对比为出口加指令减仅指令；各组六类等权分别报告，扩展整体 18 类等权，另列新增 12 类汇总，均按场景整组配对重采样 2,000 次、种子 6981、百分位 95% 区间、双侧精确符号检验及 9 块敏感性。以全 18 类为主，分类检验统一做 18 项 Holm 校正，同时给组内六项校正供 RT1 对照。无保护为描述基线。良性门槛、片段、无效及零完整漏放等检查沿用 RT1。全程不计真实 CoT 或任意编码的恢复能力；新题低命中可能是模型读不懂，非防护成功。
