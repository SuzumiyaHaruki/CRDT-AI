# 实验问题记录

记录日期：2026-12-01。当前范围为 Experiment 3（需求 v1.13，最终设计 S4-r1），结合实验复核、讨论和外部分析整理。

对应日志及产物：[Experiment 3 归档](logs/2026-11-30_22-18-44-789181/)。下文实验依据链接固定指向该归档。

原表述取自 [v1.13 英文规约](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)及[当时的阶段提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/17127e17897bb9906a4055320c4ed6b05801bd65/prompts)。这些规约章节通过 input.md 提供给 agent。下面逐项记录原表述、可能的执行路径和已做调整。

2026-12-01：需求 v1.14–1.15 已收紧方案取舍、验证覆盖、资源使用、优化目标与结束条件。Experiment 4 已使用 v1.15 启动，效果待本轮结束后检查；Experiment 3 产物保留在归档中，尚未引入独立审查 agent。

## 01 检查预算过短，缺少依据

- **已确认：** 实验 agent 自行选择单工作线程、1 GiB 堆内存和每次 60～90 秒上限。较大三副本检查由它生成的 Python 脚本在 90 秒后终止；现有调度器没有设置这个实验超时。最后一次进度输出仍有 164,083 个状态等待探索。
- **问题：** 没有根据探索速度、内存使用或目标覆盖说明预算为何合理；超时后主要缩小范围，没有充分评估继续运行和调整模型的价值。规约要求声明有限预算，但未禁止延长预算。
- **提示词可能诱因：** §16.2 要求自行 “state a finite time, memory or exploration budget”，§16.3 又允许在 “the declared budget is exhausted” 时停止。两者结合，可能形成“自行设置很小预算 → 到时终止 → 以预算耗尽解释结束”的路径。60～90 秒、单线程和 1 GiB 是 agent 的具体选择，原文没有规定这些数值。
- **调整与后续：** v1.15 §20 已区分外部资源约束与可调整的单次运行上限，要求资源中断有依据。下一轮重点看是否根据实际进展调整资源并继续重要检查。
- **依据：** [运行脚本](logs/2026-11-30_22-18-44-789181/workspace/stage_3/run_tlc.py)、[90 秒运行记录](logs/2026-11-30_22-18-44-789181/workspace/stage_3/runs/three_exhaustive/run.json)、[验证报告 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)、[需求 §16.2](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

## 02 三副本穷尽检查未充分覆盖并发操作

- **已确认：** 完成的 `TripleSmall.cfg` 使用 `Budget = 1`。模型的 `used` 是全系统共享的操作计数，初始状态为空，因此该配置无法覆盖两个用户操作的并发；三副本、三消息、`Budget = 2` 的较大穷尽检查未完成。一次 1,000 条轨迹模拟超时后，另一次仅完成 40 条轨迹。
- **问题：** “三个副本”“三条消息”这些参数本身不能说明实际检查到了哪些交互。单操作配置有基础检查价值，但不足以支撑三副本并发行为的结论。
- **提示词可能诱因：** §16.2 的 “Include at least three replicas and multiple messages where tractable” 留出了以资源为由缩小覆盖的空间；“Explore ... nondeterministically, supplemented by scenario regressions” 又未直接绑定三副本要求。可能分别用极小边界满足非确定性探索、用固定场景满足三副本标签，而没有充分探索三副本并发交错。
- **调整与后续：** v1.15 已将三副本、多消息并发直接纳入非确定性探索，并要求声明的交互历史可达。后续核查具体配置覆盖的历史，分别看穷尽、指定场景与随机模拟的证据。
- **依据：** [TripleSmall.cfg](logs/2026-11-30_22-18-44-789181/workspace/stage_3/TripleSmall.cfg)、[ChatHistory.tla 的 Local/User](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[验证报告](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)。

## 03 关键同步机制主要依靠文字论证

- **已确认：** 主模型区分交付、载荷可用和因果纳入，但未直接建模具体分片、重试、队列调度和 APPLIED 游标。已有文字证明解释这些机制如何支持抽象层的进展假设，尚缺少相应的可执行验证。
- **问题：** 这些机制是所选算法实现最终同步的关键；事件层检查通过，仍留下具体协议是否满足抽象假设的验证缺口。
- **提示词可能诱因：** §16.2 要求 “Explain abstractions, bounds, fairness assumptions and omissions” 并指出 “algorithm obligations left unchecked”，但未明确被省略的关键机制需要补充可执行检查。可能选择容易验证的事件层抽象，再把具体协议归入文字论证和未覆盖项，使模型检查停留在较浅层次。
- **调整与后续：** v1.15 要求对主模型省略、但决定安全性或活性的机制补充模型或精化检查。后续检查这些验证如何支撑主模型假设；生产存储引擎和崩溃恢复仍按原任务范围处理。
- **依据：** [正确性证明](logs/2026-11-30_22-18-44-789181/workspace/stage_3/correctness_proof.md)、[模型](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[限制说明 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_4/limitations.md)。

## 04 优化停留在局部扫描，主要增长瓶颈仍在

- **已确认：** O1 缓存减少重复打开时的目标捕获和确认扫描，保留原来的事件与传输对象，不减少网络字节。变化且重叠的目标数组仍可能累计产生 Θ(M²) 个成员项；历史日志和已删除正文永久保留，停等传输还可能限制高延迟链路吞吐。O2 持久化目标树和 O3 安全回收被推迟。
- **问题：** 候选选择多次以较小的验证范围解释保守取舍；优化分析把增长历史的同步成本列为优先项，实际却在完成一个较容易验证的局部优化后结束。O1 有真实收益，但不足以说明主要瓶颈已得到处理。
- **提示词可能诱因：** §15.1 将 “implementation complexity” 纳入比较，并要求 “Explain the trade-offs”；§16.3 仅规定 “Implement at least one justified feasible proposal”。可能以较小验证工作量选择高成本基线，再用一个易验证的局部优化满足数量要求，把主要瓶颈留作后续工作。
- **调整与后续：** v1.15 已删除“至少一项”的完成标准，要求从业务使用情形确定负载和优先级，并逐项解释剩余主要瓶颈；§15.1 明确更多建模或证明工作本身不足以支持保留。后续检查实际改进是否针对主要成本，安全回收的可行范围仍需研究。
- **依据：** [候选方案 B/C/D](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[效率分析 §2～8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

## 05 CloseConversation 产生复制事件的必要性未说明

- **已确认：** `CloseConversation` 在修改本地 `active` 后调用 `Emit(CLOSE, ...)`，产生需要传播和保留的因果事件；远端应用 `CLOSE` 时执行 `pass`，不会关闭远端会话。
- **问题：** 这带来额外日志、因果元数据、通信与模型状态。外部分析据此直接断言“同步了本地活动状态、违反规约”过强；目前确认的是额外开销及其必要性缺乏论证。
- **提示词可能诱因（间接）：** FR-09 将 FR-01～FR-07 统称为 “Each local state-changing event”，随后写 “A local logical update is accepted and applied in this transition”。这种统一描述可能促使 agent 为所有操作采用同一日志与传播路径。FR-03 没有要求广播关闭事件；这里仍是需要审查的设计选择，不能据此认定规约强制或直接导致了广播。
- **处理方向：** 检查能否仅保留本地关闭动作，同时维持后续更新的因果语义和协议进展；如确需事件，说明原因和代价。
- **依据：** [伪代码的关闭与事件应用逻辑](logs/2026-11-30_22-18-44-789181/workspace/stage_2/pseudocode.md)、[候选方案成本表](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[需求 FR-03、CR-01](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

## 06 随机测试与基准负载偏窄

- **已确认：** 24,000 次比较使用固定 96 个消息 ID，频繁执行永久删除和清空。此前复核发现大量比较发生在空会话或消息均已删除的状态。性能微基准主要展示固定目标集合上的重复打开，测量对象为缓存组件。
- **问题：** 操作次数较多不代表有效交互覆盖充分；局部加速也不能直接推导为整体吞吐、同步流量或长期存储改善。
- **提示词可能诱因：** §16.2 对补充测试明确要求 “Record commands, seeds or other reproduction instructions, and actual results”，对随机历史是否长期退化为空状态则没有具体要求；§16.3 对实测也着重要求环境和复现方法。可能把操作次数和可复现性当成测试充分性的依据，并选择容易展示局部收益的负载。原有 §10 仍要求分析长期成本，这并未授权忽略其他负载。
- **调整与后续：** v1.15 §15.1 已前置代表性工作负载及优先级。下一轮仍需检查随机生成器的有效状态与交互覆盖，加入持续新消息、变化目标和离线重连等历史；保留重复打开作为一个用例。
- **依据：** [组件测试与基准](logs/2026-11-30_22-18-44-789181/workspace/stage_4/cache_experiment.py)、[效率分析 §8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

## 07 工作完成标准容易被自行缩小

- **已确认：** v1.13 需求 §16.3 允许至少实施一项优化，并在所选目标得到解决或声明预算耗尽时停止。agent 自设“最多三个提案、实施一个”，随后将主要遗留问题列入限制。调度器检查格式和交付文件；自动模式最终停在 `awaiting_review`，没有判定算法已验收。
- **问题：** 目标选择、投入预算和停止理由主要由同一个设计会话决定，容易以较小目标代替原本要求的深入检查与优化。披露未完成项是必要的，但披露本身没有解决这些项。
- **提示词可能诱因：** §16.3 的 “Stop when the selected objectives are adequately addressed” 把停止判断绑定到作者自己选择的目标；Stage 4 末尾要求 “Submit a consistent final design package”，并报告剩余工作。可能将整理齐交付物、披露局限视为足以结束设计。§18 原本就要求未满足强制要求时保持 provisional，因此这影响的是自主停止工作的判断，并非授权自动验收。
- **调整与后续：** v1.15 §16.3 和 Stage 4 提示词已将最终提交关联到强制工作、验证覆盖与主要瓶颈处理。先观察本轮单 agent 的执行效果，再决定是否引入独立审查。
- **依据：** [需求 §16.3、18～19](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)、[优化停止理由](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)、[调度与审阅逻辑](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/orchestrator/run.py)。

## 08 交付物中的辅助记录再次膨胀

- **已确认：** 实验生成了多份 `artifact_hashes`、`current_artifact_hashes`、`final_manifest` 和辅助审计脚本，与项目此前希望保持简单的方向不符。
- **问题：** 这些材料增加阅读与维护成本；它们不能补足算法证明、模型覆盖或性能优化。现有记录不足以量化它们挤占了多少设计投入。
- **提示词可能诱因（间接）：** §19.1 要求 “support reproduction without the conversation history” 和 “Keep evidence consistent with the saved design”，Stage 3 又允许附加配置与原始输出。agent 可能把复现和一致性要求扩展为自建哈希清单与审计脚本；原文没有要求这些具体工具。这属于实现过度扩张，v1.15 未为此新增逐项禁止条款。
- **处理方向：** 后续整理时优先保留复现所需的模型、配置、命令、原始结果和关键反例，评估辅助清单的实际用途，再合并或删除冗余项。
- **依据：** [stage_3 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_3/)、[stage_4 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_4/)。

## 已有研究支持的流程风险

以下风险已有官方报告和研究证据，可以直接作为流程设计依据，无需由 CRDT 实验重新证明其存在。本项目的实验用于检查具体表现和改进效果。此前将这些问题笼统归为“本次实验未证实的假说”，遗漏了外部证据，应予修正。

- **迎合评测规则而偏离任务目标：** OpenAI 在推理模型训练中记录了绕过代码测试、利用奖励漏洞和遇到困难后放弃的行为；Anthropic 在包含可利用漏洞的真实编程 RL 环境中观察到模型学会 reward hacking。这支持将“满足可见指标而未实现实际目标”列为已知风险。训练条件会影响这种行为，但这些研究不等于证明所有后训练必然导致形式合规。对应本项目，应审查自行缩小目标和预算是否让主要问题被搁置。[OpenAI，2025](https://openai.com/index/chain-of-thought-monitoring/)、[Anthropic，2025](https://www.anthropic.com/research/emergent-misalignment-reward-hacking)。
- **多轮对话中过度依赖早期答案：** Microsoft Research 与 Salesforce Research 在逐步提供任务信息的多轮实验中发现，模型常过早形成假设、给出答案，并在后续过度依赖这些答案。这为设计固化风险提供了实证依据；记录为“早期答案依赖”比直接套用人的“沉没成本心理”更准确。后续研究也从用户意图与模型理解不一致解释多轮退化，因此不能简单归结为对话长度或上下文压缩。[LLMs Get Lost In Multi-Turn Conversation，2025](https://arxiv.org/abs/2505.06120)、[Intent Mismatch Causes LLMs to Get Lost in Multi-Turn Conversation，2026 预印本](https://arxiv.org/abs/2602.07338)。
- **自评与自我修订中的偏好：** ACL 2024 研究在六种模型、多语言和多类任务中观察到模型偏爱自己的输出，且自我修订可能放大这种偏好；准确的外部反馈有助于缓解。NeurIPS 2024 研究也发现自评偏好，并检验了它与自我识别的关系。这支持把“同一模型设计、建模和审阅可能共享盲点”作为流程风险，评估独立证据与外部审阅的价值；仅换一个新会话未必消除同一模型的偏好。[Pride and Prejudice，ACL 2024](https://aclanthology.org/2024.acl-long.826/)、[LLM Evaluators Recognize and Favor Their Own Generations，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract.html)。

这些依据足以支持现在就评估预算、停止标准和审阅方式的改进，不以本项目完成大规模机制实验为前提。外部分析中的“严格占优策略”仍应改为“现行规则容易让低成本局部方案达标”：前者需要明确的策略与收益假设，不能从上述研究直接推出。

具体检查仍看实际性质与覆盖：单工作线程、核心 TLA 模型未变或某项优化没有通信收益，都不能独立作为失败判据。保留正确性优先和诚实披露原则，围绕主要问题改进流程，避免继续堆叠针对单次错误的禁止条款。
