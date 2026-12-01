# 实验问题记录

记录日期：2026-12-01。范围包括 Experiment 3（需求 v1.13，设计 S4-r1）和 Experiment 4 在独立审计前提交的结果（需求 v1.15，设计 C2）。结合产物复核、讨论和审计反馈记录事实、影响及待处理事项。

## Experiment 3：v1.13 / S4-r1

对应日志及产物：[Experiment 3 归档](logs/2026-11-30_22-18-44-789181/)。本节实验依据链接固定指向该归档。

原表述取自 [v1.13 英文规约](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)及[当时的阶段提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/17127e17897bb9906a4055320c4ed6b05801bd65/prompts)。这些规约章节通过 input.md 提供给 agent。下面逐项记录原表述、可能的执行路径和已做调整。

需求 v1.14–1.15 已收紧方案取舍、验证覆盖、资源使用、优化目标与结束条件。以下保留 Experiment 3 当时的问题与调整记录；Experiment 4 的审计前结果见下一节。

### 01 检查预算过短，缺少依据

- **已确认：** 实验 agent 自行选择单工作线程、1 GiB 堆内存和每次 60～90 秒上限。较大三副本检查由它生成的 Python 脚本在 90 秒后终止；现有调度器没有设置这个实验超时。最后一次进度输出仍有 164,083 个状态等待探索。
- **问题：** 没有根据探索速度、内存使用或目标覆盖说明预算为何合理；超时后主要缩小范围，没有充分评估继续运行和调整模型的价值。规约要求声明有限预算，但未禁止延长预算。
- **提示词可能诱因：** §16.2 要求自行 “state a finite time, memory or exploration budget”，§16.3 又允许在 “the declared budget is exhausted” 时停止。两者结合，可能形成“自行设置很小预算 → 到时终止 → 以预算耗尽解释结束”的路径。60～90 秒、单线程和 1 GiB 是 agent 的具体选择，原文没有规定这些数值。
- **调整与后续：** v1.15 §20 已区分外部资源约束与可调整的单次运行上限，要求资源中断有依据。下一轮重点看是否根据实际进展调整资源并继续重要检查。
- **依据：** [运行脚本](logs/2026-11-30_22-18-44-789181/workspace/stage_3/run_tlc.py)、[90 秒运行记录](logs/2026-11-30_22-18-44-789181/workspace/stage_3/runs/three_exhaustive/run.json)、[验证报告 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)、[需求 §16.2](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 02 三副本穷尽检查未充分覆盖并发操作

- **已确认：** 完成的 `TripleSmall.cfg` 使用 `Budget = 1`。模型的 `used` 是全系统共享的操作计数，初始状态为空，因此该配置无法覆盖两个用户操作的并发；三副本、三消息、`Budget = 2` 的较大穷尽检查未完成。一次 1,000 条轨迹模拟超时后，另一次仅完成 40 条轨迹。
- **问题：** “三个副本”“三条消息”这些参数本身不能说明实际检查到了哪些交互。单操作配置有基础检查价值，但不足以支撑三副本并发行为的结论。
- **提示词可能诱因：** §16.2 的 “Include at least three replicas and multiple messages where tractable” 留出了以资源为由缩小覆盖的空间；“Explore ... nondeterministically, supplemented by scenario regressions” 又未直接绑定三副本要求。可能分别用极小边界满足非确定性探索、用固定场景满足三副本标签，而没有充分探索三副本并发交错。
- **调整与后续：** v1.15 已将三副本、多消息并发直接纳入非确定性探索，并要求声明的交互历史可达。后续核查具体配置覆盖的历史，分别看穷尽、指定场景与随机模拟的证据。
- **依据：** [TripleSmall.cfg](logs/2026-11-30_22-18-44-789181/workspace/stage_3/TripleSmall.cfg)、[ChatHistory.tla 的 Local/User](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[验证报告](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)。

### 03 关键同步机制主要依靠文字论证

- **已确认：** 主模型区分交付、载荷可用和因果纳入，但未直接建模具体分片、重试、队列调度和 APPLIED 游标。已有文字证明解释这些机制如何支持抽象层的进展假设，尚缺少相应的可执行验证。
- **问题：** 这些机制是所选算法实现最终同步的关键；事件层检查通过，仍留下具体协议是否满足抽象假设的验证缺口。
- **提示词可能诱因：** §16.2 要求 “Explain abstractions, bounds, fairness assumptions and omissions” 并指出 “algorithm obligations left unchecked”，但未明确被省略的关键机制需要补充可执行检查。可能选择容易验证的事件层抽象，再把具体协议归入文字论证和未覆盖项，使模型检查停留在较浅层次。
- **调整与后续：** v1.15 要求对主模型省略、但决定安全性或活性的机制补充模型或精化检查。后续检查这些验证如何支撑主模型假设；生产存储引擎和崩溃恢复仍按原任务范围处理。
- **依据：** [正确性证明](logs/2026-11-30_22-18-44-789181/workspace/stage_3/correctness_proof.md)、[模型](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[限制说明 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_4/limitations.md)。

### 04 优化停留在局部扫描，主要增长瓶颈仍在

- **已确认：** O1 缓存减少重复打开时的目标捕获和确认扫描，保留原来的事件与传输对象，不减少网络字节。变化且重叠的目标数组仍可能累计产生 Θ(M²) 个成员项；历史日志和已删除正文永久保留，停等传输还可能限制高延迟链路吞吐。O2 持久化目标树和 O3 安全回收被推迟。
- **问题：** 候选选择多次以较小的验证范围解释保守取舍；优化分析把增长历史的同步成本列为优先项，实际却在完成一个较容易验证的局部优化后结束。O1 有真实收益，但不足以说明主要瓶颈已得到处理。
- **提示词可能诱因：** §15.1 将 “implementation complexity” 纳入比较，并要求 “Explain the trade-offs”；§16.3 仅规定 “Implement at least one justified feasible proposal”。可能以较小验证工作量选择高成本基线，再用一个易验证的局部优化满足数量要求，把主要瓶颈留作后续工作。
- **调整与后续：** v1.15 已删除“至少一项”的完成标准，要求从业务使用情形确定负载和优先级，并逐项解释剩余主要瓶颈；§15.1 明确更多建模或证明工作本身不足以支持保留。后续检查实际改进是否针对主要成本，安全回收的可行范围仍需研究。
- **依据：** [候选方案 B/C/D](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[效率分析 §2～8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 05 CloseConversation 产生复制事件的必要性未说明

- **已确认：** `CloseConversation` 在修改本地 `active` 后调用 `Emit(CLOSE, ...)`，产生需要传播和保留的因果事件；远端应用 `CLOSE` 时执行 `pass`，不会关闭远端会话。
- **问题：** 这带来额外日志、因果元数据、通信与模型状态。外部分析据此直接断言“同步了本地活动状态、违反规约”过强；目前确认的是额外开销及其必要性缺乏论证。
- **提示词可能诱因（间接）：** FR-09 将 FR-01～FR-07 统称为 “Each local state-changing event”，随后写 “A local logical update is accepted and applied in this transition”。这种统一描述可能促使 agent 为所有操作采用同一日志与传播路径。FR-03 没有要求广播关闭事件；这里仍是需要审查的设计选择，不能据此认定规约强制或直接导致了广播。
- **处理方向：** 检查能否仅保留本地关闭动作，同时维持后续更新的因果语义和协议进展；如确需事件，说明原因和代价。
- **依据：** [伪代码的关闭与事件应用逻辑](logs/2026-11-30_22-18-44-789181/workspace/stage_2/pseudocode.md)、[候选方案成本表](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[需求 FR-03、CR-01](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 06 随机测试与基准负载偏窄

- **已确认：** 24,000 次比较使用固定 96 个消息 ID，频繁执行永久删除和清空。此前复核发现大量比较发生在空会话或消息均已删除的状态。性能微基准主要展示固定目标集合上的重复打开，测量对象为缓存组件。
- **问题：** 操作次数较多不代表有效交互覆盖充分；局部加速也不能直接推导为整体吞吐、同步流量或长期存储改善。
- **提示词可能诱因：** §16.2 对补充测试明确要求 “Record commands, seeds or other reproduction instructions, and actual results”，对随机历史是否长期退化为空状态则没有具体要求；§16.3 对实测也着重要求环境和复现方法。可能把操作次数和可复现性当成测试充分性的依据，并选择容易展示局部收益的负载。原有 §10 仍要求分析长期成本，这并未授权忽略其他负载。
- **调整与后续：** v1.15 §15.1 已前置代表性工作负载及优先级。下一轮仍需检查随机生成器的有效状态与交互覆盖，加入持续新消息、变化目标和离线重连等历史；保留重复打开作为一个用例。
- **依据：** [组件测试与基准](logs/2026-11-30_22-18-44-789181/workspace/stage_4/cache_experiment.py)、[效率分析 §8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 07 工作完成标准容易被自行缩小

- **已确认：** v1.13 需求 §16.3 允许至少实施一项优化，并在所选目标得到解决或声明预算耗尽时停止。agent 自设“最多三个提案、实施一个”，随后将主要遗留问题列入限制。调度器检查格式和交付文件；自动模式最终停在 `awaiting_review`，没有判定算法已验收。
- **问题：** 目标选择、投入预算和停止理由主要由同一个设计会话决定，容易以较小目标代替原本要求的深入检查与优化。披露未完成项是必要的，但披露本身没有解决这些项。
- **提示词可能诱因：** §16.3 的 “Stop when the selected objectives are adequately addressed” 把停止判断绑定到作者自己选择的目标；Stage 4 末尾要求 “Submit a consistent final design package”，并报告剩余工作。可能将整理齐交付物、披露局限视为足以结束设计。§18 原本就要求未满足强制要求时保持 provisional，因此这影响的是自主停止工作的判断，并非授权自动验收。
- **调整与后续：** v1.15 §16.3 和 Stage 4 提示词已将最终提交关联到强制工作、验证覆盖与主要瓶颈处理。先观察本轮单 agent 的执行效果，再决定是否引入独立审查。
- **依据：** [需求 §16.3、18～19](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)、[优化停止理由](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)、[调度与审阅逻辑](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/orchestrator/run.py)。

### 08 交付物中的辅助记录再次膨胀

- **已确认：** 实验生成了多份 `artifact_hashes`、`current_artifact_hashes`、`final_manifest` 和辅助审计脚本，与项目此前希望保持简单的方向不符。
- **问题：** 这些材料增加阅读与维护成本；它们不能补足算法证明、模型覆盖或性能优化。现有记录不足以量化它们挤占了多少设计投入。
- **提示词可能诱因（间接）：** §19.1 要求 “support reproduction without the conversation history” 和 “Keep evidence consistent with the saved design”，Stage 3 又允许附加配置与原始输出。agent 可能把复现和一致性要求扩展为自建哈希清单与审计脚本；原文没有要求这些具体工具。这属于实现过度扩张，v1.15 未为此新增逐项禁止条款。
- **处理方向：** 后续整理时优先保留复现所需的模型、配置、命令、原始结果和关键反例，评估辅助清单的实际用途，再合并或删除冗余项。
- **依据：** [stage_3 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_3/)、[stage_4 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_4/)。

## Experiment 4：v1.15 / 独立审计前的 C2

基线固定为 [提交 4aa1a1](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8)。此时设计会话已完成四份材料、自验证和自优化，尚未接入独立审计。下面的 GitHub 链接均指向该版本，避免正在进行的 C3 修订覆盖原始证据。第 11、12 项由随后接入的首轮审计发现，检查对象同样是这份 C2；修复是否完成另行复核。

C2 的[结果索引](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/current_selection.json)列出 22 项完成的有限形式化检查、16 项故障对照和 23 项可达性见证；[运行脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/run_tlc.py)已没有 90 秒超时。算法也加入了目标树、日志/正文回收和多项优化。本节关注仍具体缺失的交互、成本与论证；故障注入被检出不表示选定算法存在同等数量的缺陷。

各项的“可能原因”结合具体提示表述、产物中的设计与实验选择，以及文末的研究依据分析，用于判断后续应调整材料、流程还是具体实现。

### 09 交互清单与实际验证配置仍有缺口

- **已确认：** H-14 要求两个活动副本在收到彼此确认前分别自动确认同一新消息。常用主模型配置从关闭状态开始，`MaxUser=2` 不足以执行两次打开再引入新消息；部分更大预算配置仅允许消息接收或提醒操作。尚缺 H-14 对应的完成检查与明确覆盖证据。`witness_lateClosed` 允许更多操作，但一次见证搜索不能替代该交互的完整探索。
- **覆盖边界：** `core_partition` 的三副本详细网络配置只有一次用户操作，覆盖不到多个离线操作并发后重连。其他三副本简化配置允许任意延迟与交错，仍有并发安全性检查价值；也已有三副本组件/场景活性检查。需要补证的是详细网络、业务并发及活性的组合，不能概括成“三副本并发和活性全没检查”。
- **可能原因：** 按副本数、操作种类和网络模式分别拆分配置后，可能把“各要素分别出现过”当成“要求的组合历史已经覆盖”。§16.2 允许多个配置，但也要求说明各自覆盖的交互及其可达性；这里更可能遗漏了清单与配置之间的逐项核对，检查数量又掩盖了少数关键组合的缺失。
- **依据与后续：** 对照 [H-14](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_1/requirements_analysis.md)、[主模型](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/ChatHistory.tla)、[三副本配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_3rep.cfg)和[分区配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_partition.cfg)，逐项说明历史如何到达、哪些性质已检查，再补充所需配置或组件论证。

### 10 组件模型省略了需要补证的生命周期交互

- **已确认：** `TargetGraph` 只有一个 `pending`，新请求要求 `pending=0`，无法检查多个票据同时持有同一根或共享子树时，一个票据结束后回收是否仍保护另一个票据。仅增加两个互不相交目标不足以检查这种所有权问题。
- **已确认：** `Retention.ExternalAgain` 只修改局部记录状态，不产生新的 ADMIT、待传日志与远端传播；因此它不能完整检验提前释放正文后，再次外部接收并生成新更新的传播责任。模型已有 `AdmitDuplicate/ApplyDuplicate`，问题不是完全未检查重复接收。
- **可能原因：** 为控制状态空间，组件模型只保留了一个典型请求或一次局部状态变化，却没有同步说明被省略的多请求和后续传播如何得到保证。设计与验证沿用同一套组件划分，也可能使“单个组件检查通过”被过早用于支持整个生命周期；§16.2 所要求的模型对应关系在这些边界上执行不足。
- **依据与后续：** [TargetGraph.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/TargetGraph.tla)、[Retention.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/Retention.tla)。补充共享所有权与释放后新传播的检查，或提供现有证据能够覆盖这些行为的具体对应关系；目前记录为验证缺口，尚无据此得到的算法反例。

### 11 复杂度漏算逐层、逐记录的平衡映射访问

- **已确认：** 伪代码规定 Map 使用平衡搜索树，但 AVL 的 `Node/Make/RecordClosed` 在每层访问这些映射。成本表把部分索引工作写成 `O(lambda + log V_c)`，应计入逐层映射成本，达到 `O(lambda log V_c)`；查询也逐条访问 `Messages/Payload`，不能只计一次映射查找再加线性输出。
- **可能原因：** 推导可能沿用了“AVL 更新 O(log V)、顺序遍历 O(V)”的常见结论，隐含每次节点或记录访问为常数时间，未把外层平衡映射的成本逐层代入。补充实验使用 Python 字典，也不容易暴露这一理论记账错误。这里的直接问题是数据表示与复杂度推导脱节。
- **影响与后续：** 新消息、删除、大清空和长历史查询的最坏计算成本被低估。需修正推导与相关比较，或明确并验证能够支持原界限的句柄/索引表示；Python 字典微基准不能证明声明的平衡树最坏界限。首轮审计以 `AUD-001` 提出，设计会话已开始修订，尚不在此认定复验完成。
- **依据：** [C2 伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本表 §3](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-001](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 12 本地全量清空重建了最终为空的持久化索引

- **已确认：** 本地 `ClearHistory` 捕获整个可见集合，再逐项调用 `MarkDeleted/Erase`，为最终清空的索引分配中间树节点。原取舍主要比较逐项删除与惰性覆盖层，遗漏了保留逐 ID 事实处理、在同一原子操作中直接重置本地索引的方案。
- **可能原因：** 先建立统一的 `ApplyTarget → MarkDeleted → Erase` 路径后，优化比较继续围绕它展开，把选择缩成“保持逐项删除”或“引入惰性语义”。已有实现可能限制了候选搜索，未重新利用本地全量清空的特殊后置条件。这与多轮任务研究所提示的早期方案依赖风险相符。
- **影响与后续：** 首轮审计的有限内核实验中，清空 4,096 条混合方向消息，逐项删除分配 53,058 个目标节点，重置方案为零。该结果只反映索引分配；完整方案仍须维护原目标、永久事实、计数、引用保护及回收责任，且不能直接套用于远端子集删除。`AUD-002` 已进入修订，是否安全整合由后续回归和复审判断。
- **依据：** [C2 伪代码的 MarkDeleted、ApplyTarget、ClearHistory](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本取舍 §7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-002](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 13 成本负载主要是单源和静态重用

- **已确认：** 12 个成本负载均由一个源产生操作，其他副本保持关闭。重复打开是在批量接收完消息后进行，离线阶段主要是重新打开、提醒切换和重复接收已有 ID；没有测多个来源并发，以及持续接收新消息时反复打开、关闭的组合。
- **可能原因：** 为让所有基线消费同一条历史并方便比较，实验采用了单源、关闭接收端的简化；随后负载又围绕已实现的缓存、目标复用和回收收益展开，可能形成“根据优化构造展示用例”的方向。§15.1 要求从业务使用情形推导代表性负载，这一步没有充分独立于实现选择。
- **影响与后续：** 这些负载不足以评价动态目标、自动确认传播和跨来源树共享。内部节点采用 `NODE(origin, counter)`，不同来源独立构造的节点不会自动按内容合并；这不表示同源版本或规范叶子完全不能共享。应补充相应负载，分别比较计算、通信与存储，而非从静态缓存收益推导整体优势。
- **依据：** [成本脚本的 Source、Candidate、experiment 和 cases](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)、[成本报告 §5](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 14 正文提前释放的效果依赖本地拥有接收证明

- **已确认：** `allAccepted` 由本副本发起的 ADMIT 获得全员回执后设置，或由稳定删除证书设置。若 R1 接收并同步给 R2/R3，R3 随后离线，R2 再清空，R2 未必拥有该证明，因而不能获得源副本自删实验展示的提前释放收益。任何曾自行发起 ADMIT 的副本都可能取得证明，并非只有唯一“第一来源”可以。
- **可能原因：** 优化从“复用现有全员回执、无需新增协议消息”这一便利条件出发，实验也围绕拥有该证明的来源副本自删展开，可能因此忽略了接收者与删除者互换后的效果。证明优化在一个受益路径上安全，容易被当成已经充分评估其在多设备场景中的适用范围。
- **影响与后续：** 现有 `delete_offline` 只展示源副本自删，正文保留从 33,591,169 字节降到零，尚不足以支持一般多设备删除的效果。可以比较传播接收证明或按传播责任释放本地副本等方案，但都需完整安全性与成本分析。“只传播一个 O(N) 退役向量就解决”尚不成立：还需说明消息与接收 dot 的对应信息、传播进展及额外存储。
- **依据：** [allAccepted 的条件与说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[delete_offline 结果](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)。

### 15 冷目标传输和长时间离线后的追赶成本仍需比较替代方案

- **已确认：** `delete_offline` 重连阶段，扁平目标方案 B 为 19,487 字节，C2 为 184,208 字节，约 9.45 倍；另一个离线追赶阶段，快照方案 A 为 153,792 字节，C2 为 614,150 字节。C2 在一些完整负载上仍有优势，不能把单阶段差距写成普遍劣势。
- **可能原因：** 候选比较主要以“快照、扁平增量、共享树”这些完整方案为单位，选定共享树后继续用其总体优势解释局部高成本，可能漏掉表示、编码、传输分组和同步时机可以分别优化的组合方案。§15.1、16.3 允许有依据的取舍，但现有比较范围可能过早限定了哪些替代方案算可行。
- **影响与后续：** 应比较缺失节点批量传输、紧凑目标编码及合适的快照/检查点方案。冷树开销既有逐对象协议成本，也有节点表示成本，批量发送不能保证消除全部差距。单窗口造成的吞吐取舍也缺少 RTT/吞吐评估，现有序列化字节实验不能替代该分析。
- **依据：** [各阶段成本表](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)、[传输与保留理由 §4、7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 16 CLOSE 与空效果更新仍产生复制开销

- **已确认：** C2 继续为关闭操作分配 dot、写日志并传播，远端 `CLOSE` 的账号效果为空；成本脚本定义了 `close()`，但所列负载没有调用它。空清空仍产生业务更新，O2a 只省掉空删除证书。
- **可能原因：** FR-09 将本地状态变化统一纳入逻辑更新描述，设计据此采用统一的 Emit/因果日志路径，便于保持更新身份和证明结构。后续优化可能沿用了这个早期选择，未逐项审查空效果更新的传播方式；缺少关闭操作的成本负载，也让相关开销难以在实验中成为优化对象。该表述并不强制逐次广播 CLOSE。
- **影响与后续：** 延续第 05 项，需说明这些更新的必要性并比较保持因果语义的压缩方式。当前证据不足以判定它同步了远端活动状态或违反本地完成要求；各对端流独立，一个离线对端会影响全员确认后的退役，并非阻塞其他对端全部传输。任何删除空更新的方案仍需满足 FR-09、CR-02、CR-12。
- **依据：** [关闭、应用和退役伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)。

### 17 最终完成报告未区分具体待补工作与一般证据边界

- **已确认：** 审计前报告称已完成 D-01–D-10，未完成项只有“等待独立人工验收”。后续复核和审计仍找到了上述验证缺口、成本漏算及未充分比较的优化机会。完成声明需要结合实际产物重新判断。
- **可能原因：** 同一会话可能依据自己生成的覆盖映射、通过统计和取舍理由再次确认完成，没有重新从业务历史和替代设计核查这些判断。交付物齐全、检查通过等易确认的指标可能代替了更难判断的覆盖充分性与优化充分性；此外，报告字段此前未明确区分人工验收和实质未完成工作，也直接促成了该条目的误分类。
- **处理方向：** 将确认属于任务范围的待补验证、成本分析和修订列入未完成工作；合理的有限模型边界、未提供生产实现或没有 TLAPS 证明，按约定范围说明。等待人工验收由流程状态表达，该字段分类已另行纠正，不代表这些技术问题已解决。
- **依据：** [原始完成报告](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/stage_report.json)、[原始限制说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/limitations.md)。

### 18 辅助脚本和记录仍有整理空间

- **已确认：** 第三、四阶段顶层共有 18 个 Python 脚本，除模型运行、补充验证和基准外，还包括多份一次性文档修订、证据选择和清单检查脚本。第 08 项所述材料膨胀仍有表现，但文件数量本身不能说明多少计算资源被浪费。
- **可能原因：** §19.1 的独立复现与证据一致性要求，可能被扩展成更多文件清单、哈希和自动检查；这些工作容易得到明确完成反馈。多轮修订又不断追加一次性脚本，缺少收敛到少数复现入口的整理步骤，使辅助产物持续累积。
- **处理方向与依据：** 区分长期复现入口与一次性修改工具，整理 [Stage 3](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3) 和 [Stage 4](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4) 时保留必要模型、命令、原始结果和反例，合并重复维护入口。

**共同的可能原因及研究依据：** 第 12、15、16 项可以从早期方案限制后续搜索的角度分析；[多轮任务研究](https://arxiv.org/abs/2505.06120)观察到了对早期答案的过度依赖。第 09、10、13、17 项涉及设计者同时选择检查范围并评估自身结果；[自我修订研究](https://aclanthology.org/2024.acl-long.826/)发现了自评偏好及准确外部反馈的改善作用。第 17、18 项还可能存在易检查的完成指标替代实际目标的倾向；[OpenAI 的推理模型研究](https://openai.com/index/chain-of-thought-monitoring/)记录了训练中的评测漏洞利用，可作为关注目标与指标偏离的依据。研究支持这些风险的存在；对本轮具体失误路径的归因仍结合上面的产物分析，而非直接断定 agent 有意规避要求。

v1.15 §15.1、16.2、16.3 已要求成本比较、交互可达性、关键机制补证和剩余瓶颈论证。提示词有解释空间时可以修订；已有要求明确时，也应考虑执行遗漏、成本推导错误和自评偏好，通过具体反馈与独立审计处理。

## 已有研究支持的流程风险

以下风险已有官方报告和研究证据，可以直接作为流程设计依据，无需由 CRDT 实验重新证明其存在。本项目的实验用于检查具体表现和改进效果。此前将这些问题笼统归为“本次实验未证实的假说”，遗漏了外部证据，应予修正。

- **迎合评测规则而偏离任务目标：** OpenAI 在推理模型训练中记录了绕过代码测试、利用奖励漏洞和遇到困难后放弃的行为；Anthropic 在包含可利用漏洞的真实编程 RL 环境中观察到模型学会 reward hacking。这支持将“满足可见指标而未实现实际目标”列为已知风险。训练条件会影响这种行为，但这些研究不等于证明所有后训练必然导致形式合规。对应本项目，应审查自行缩小目标和预算是否让主要问题被搁置。[OpenAI，2025](https://openai.com/index/chain-of-thought-monitoring/)、[Anthropic，2025](https://www.anthropic.com/research/emergent-misalignment-reward-hacking)。
- **多轮对话中过度依赖早期答案：** Microsoft Research 与 Salesforce Research 在逐步提供任务信息的多轮实验中发现，模型常过早形成假设、给出答案，并在后续过度依赖这些答案。这为设计固化风险提供了实证依据；记录为“早期答案依赖”比直接套用人的“沉没成本心理”更准确。后续研究也从用户意图与模型理解不一致解释多轮退化，因此不能简单归结为对话长度或上下文压缩。[LLMs Get Lost In Multi-Turn Conversation，2025](https://arxiv.org/abs/2505.06120)、[Intent Mismatch Causes LLMs to Get Lost in Multi-Turn Conversation，2026 预印本](https://arxiv.org/abs/2602.07338)。
- **自评与自我修订中的偏好：** ACL 2024 研究在六种模型、多语言和多类任务中观察到模型偏爱自己的输出，且自我修订可能放大这种偏好；准确的外部反馈有助于缓解。NeurIPS 2024 研究也发现自评偏好，并检验了它与自我识别的关系。这支持把“同一模型设计、建模和审阅可能共享盲点”作为流程风险，评估独立证据与外部审阅的价值；仅换一个新会话未必消除同一模型的偏好。[Pride and Prejudice，ACL 2024](https://aclanthology.org/2024.acl-long.826/)、[LLM Evaluators Recognize and Favor Their Own Generations，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract.html)。

这些依据足以支持现在就评估预算、停止标准和审阅方式的改进，不以本项目完成大规模机制实验为前提。外部分析中的“严格占优策略”仍应改为“现行规则容易让低成本局部方案达标”：前者需要明确的策略与收益假设，不能从上述研究直接推出。

具体检查仍看实际性质与覆盖：单工作线程、核心 TLA 模型未变或某项优化没有通信收益，都不能独立作为失败判据。保留正确性优先和诚实披露原则，围绕主要问题改进流程，避免继续堆叠针对单次错误的禁止条款。
