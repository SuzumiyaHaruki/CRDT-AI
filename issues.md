# 实验问题记录

更新日期：2026-12-01。记录实验 3（需求 v1.13，设计 S4-r1）和实验 4（需求 v1.15，设计 C2、审计后修订 C3）中的问题、可能原因与处理进展。本文供实验外复盘使用。

## 实验 3：v1.13 / S4-r1

产物见[实验 3 归档](logs/2026-11-30_22-18-44-789181/)。提示词分析依据 [v1.13 英文规约](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)和[同期阶段提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/17127e17897bb9906a4055320c4ed6b05801bd65/prompts)。v1.14–1.15 已调整方案取舍、验证覆盖、资源使用、优化目标与结束条件；本节保留调整前的记录。

### 01 检查预算过短，缺少依据

- **已确认：** 实验 agent 自行选择单工作线程、1 GiB 堆内存和每次 60～90 秒上限。较大三副本检查由它生成的 Python 脚本在 90 秒后终止；现有调度器没有设置这个实验超时。最后一次进度输出仍有 164,083 个状态等待探索。
- **问题与可能原因：** 预算缺少探索速度、内存使用和目标覆盖的依据。§16.2 要求自行 “state a finite time, memory or exploration budget”，§16.3 又允许在 “the declared budget is exhausted” 时停止，可能使自设的小预算成为提前结束检查的理由。
- **处理：** v1.15 §20 将自设上限明确为可调整的调度手段，要求根据实际进展调整资源，资源中断须有依据。实验 4 已取消脚本的 90 秒超时。
- **依据：** [运行脚本](logs/2026-11-30_22-18-44-789181/workspace/stage_3/run_tlc.py)、[90 秒运行记录](logs/2026-11-30_22-18-44-789181/workspace/stage_3/runs/three_exhaustive/run.json)、[验证报告 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)、[需求 §16.2](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 02 三副本穷尽检查未充分覆盖并发操作

- **已确认：** 完成的 `TripleSmall.cfg` 使用 `Budget = 1`。模型的 `used` 是全系统共享的操作计数，初始状态为空，因此该配置无法覆盖两个用户操作的并发；三副本、三消息、`Budget = 2` 的较大穷尽检查未完成。一次 1,000 条轨迹模拟超时后，另一次仅完成 40 条轨迹。
- **提示词可能诱因：** §16.2 的 “Include at least three replicas and multiple messages where tractable” 允许按资源缩小范围，非确定性探索的要求也未直接绑定三副本并发。agent 可能分别用极小边界和固定场景满足这些要求，遗漏并发交错。
- **处理：** v1.15 已要求对三副本、多消息并发进行非确定性探索，并说明交互历史如何到达。核查以具体历史及穷尽、场景、模拟各自覆盖的范围为准。
- **依据：** [TripleSmall.cfg](logs/2026-11-30_22-18-44-789181/workspace/stage_3/TripleSmall.cfg)、[ChatHistory.tla 的 Local/User](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[验证报告](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)。

### 03 关键同步机制主要依靠文字论证

- **已确认：** 主模型区分交付、载荷可用和因果纳入，但未直接建模具体分片、重试、队列调度和 APPLIED 游标。已有文字证明解释这些机制如何支持抽象层的进展假设，尚缺少相应的可执行验证。
- **提示词可能诱因：** §16.2 要求解释抽象与省略项、列出未检查的工作，但未明确关键机制需要补充可执行检查。agent 可能因此选择容易验证的事件层，将具体协议留给文字论证。
- **处理：** v1.15 要求为主模型省略、但决定安全性或活性的机制补充模型或精化检查，说明具体协议如何满足抽象假设。
- **依据：** [正确性证明](logs/2026-11-30_22-18-44-789181/workspace/stage_3/correctness_proof.md)、[模型](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[限制说明 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_4/limitations.md)。

### 04 优化停留在局部扫描，主要增长瓶颈仍在

- **已确认：** O1 缓存减少重复打开时的目标捕获和确认扫描，保留原来的事件与传输对象，不减少网络字节。变化且重叠的目标数组仍可能累计产生 Θ(M²) 个成员项；历史日志和已删除正文永久保留，停等传输还可能限制高延迟链路吞吐。O2 持久化目标树和 O3 安全回收被推迟。
- **提示词可能诱因：** §15.1 纳入 “implementation complexity”，§16.3 仅要求 “Implement at least one justified feasible proposal”。候选取舍多次以较小验证范围解释保守选择，最终完成一项易验证的优化便结束，主要增长成本留待后续。
- **处理：** v1.15 删除“至少一项”的完成标准，要求从业务情形确定负载和优先级，逐项论证剩余主要瓶颈。§15.1 要求保留高成本方案时给出具体取舍或正确性障碍。
- **依据：** [候选方案 B/C/D](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[效率分析 §2～8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 05 CloseConversation 产生复制事件的必要性未说明

- **已确认：** `CloseConversation` 在修改本地 `active` 后调用 `Emit(CLOSE, ...)`，产生需要传播和保留的因果事件；远端应用 `CLOSE` 时执行 `pass`，不会关闭远端会话。
- **问题与可能原因：** 关闭产生额外日志、因果元数据、通信与模型状态，设计尚未说明这些开销的必要性。FR-09 统一描述本地状态变化与逻辑更新，可能促使 agent 为所有操作选择同一日志与传播路径。
- **处理方向：** 检查能否仅保留本地关闭动作，同时维持后续更新的因果语义和协议进展；如确需事件，说明原因和代价。
- **依据：** [伪代码的关闭与事件应用逻辑](logs/2026-11-30_22-18-44-789181/workspace/stage_2/pseudocode.md)、[候选方案成本表](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[需求 FR-03、CR-01](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 06 随机测试与基准负载偏窄

- **已确认：** 24,000 次比较使用固定 96 个消息 ID，频繁永久删除和清空，大量比较落在空会话或消息均已删除的状态。微基准主要测缓存组件在固定目标集合上重复打开的收益。
- **提示词可能诱因：** §16.2–16.3 着重要求命令、种子、环境和复现方法。agent 可能以操作次数和可复现性判断测试是否充分，并围绕局部优化选择负载，忽略有效状态与交互分布。
- **处理：** v1.15 §15.1 前置代表性工作负载及优先级。后续检查随机生成器覆盖，并比较持续新消息、变化目标、离线重连下的计算、流量和存储成本。
- **依据：** [组件测试与基准](logs/2026-11-30_22-18-44-789181/workspace/stage_4/cache_experiment.py)、[效率分析 §8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 07 工作完成标准容易被自行缩小

- **已确认：** v1.13 需求 §16.3 允许至少实施一项优化，并在所选目标得到解决或声明预算耗尽时停止。agent 自设“最多三个提案、实施一个”，随后将主要遗留问题列入限制。调度器检查格式和交付文件；自动模式最终停在 `awaiting_review`，没有判定算法已验收。
- **提示词可能诱因：** §16.3 的 “Stop when the selected objectives are adequately addressed” 将停止判断绑定到作者自选目标；Stage 4 又要求提交一致的交付物并披露剩余工作。两者可能使整理文件、说明局限成为结束依据，原要求的深入检查和优化被缩小。
- **处理：** v1.15 §16.3 和 Stage 4 将最终提交关联到强制工作、规定验证覆盖与主要瓶颈处理。实验 4 已接入独立审计。
- **依据：** [需求 §16.3、18～19](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)、[优化停止理由](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)、[调度与审阅逻辑](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/orchestrator/run.py)。

### 08 交付物中的辅助记录再次膨胀

- **已确认：** 实验生成了多份 `artifact_hashes`、`current_artifact_hashes`、`final_manifest` 和辅助审计脚本。
- **问题与可能原因：** §19.1 要求独立复现、证据与设计一致，Stage 3 允许附加配置与原始输出。agent 可能将这些要求扩展成自建清单和审计工具，增加阅读与维护成本。
- **处理方向：** 保留复现所需的模型、配置、命令、原始结果和关键反例，合并重复入口，删除一次性辅助记录。
- **依据：** [stage_3 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_3/)、[stage_4 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_4/)。

## 实验 4：v1.15 / 独立审计前的 C2

基线为[提交 4aa1a1](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8)，包含设计会话完成四份材料、自验证和自优化后的 C2。第 11、12 项由首轮审计发现，在 C3 修复并通过[复审](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_002/audit_notes.md)；其余条目记录待补验证、分析或优化。

C2 的[结果索引](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/current_selection.json)列出 22 项完成的有限形式化检查、16 项故障对照和 23 项可达性见证；[运行脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/run_tlc.py)已取消 90 秒超时。算法加入了目标树、日志与正文回收。本节依据固定版本的产物分析剩余问题。

### 09 交互清单与实际验证配置仍有缺口

- **已确认：** H-14 要求两个活动副本在收到彼此确认前分别自动确认同一新消息。常用主模型从关闭状态开始，`MaxUser=2` 无法执行两次打开再引入消息；部分更大预算配置只允许接收或提醒。`witness_lateClosed` 允许更多操作，其见证目标是其他行为。H-14 尚缺明确的完成检查记录。
- **覆盖缺口：** `core_partition` 的三副本详细网络配置只有一次用户操作，遗漏多个离线操作并发后重连。已有三副本简化并发检查及组件、场景活性检查；待补的是详细网络、业务并发及活性的组合。
- **可能原因：** 配置按副本数、操作和网络模式拆分后，agent 可能将各要素分别出现视为组合历史已覆盖，遗漏 §16.2 要求的逐项可达性核对。
- **依据与后续：** 对照 [H-14](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_1/requirements_analysis.md)、[主模型](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/ChatHistory.tla)、[三副本配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_3rep.cfg)和[分区配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_partition.cfg)，逐项说明历史如何到达、哪些性质已检查，再补充所需配置或组件论证。

### 10 组件模型省略了需要补证的生命周期交互

- **已确认：** `TargetGraph` 只有一个 `pending`，新请求要求 `pending=0`，遗漏了多个票据共享根或子树时的回收交互。`Retention` 已检查部分重复接收，但 `ExternalAgain` 只修改局部状态，省略了正文提前释放后，再次外部接收产生新 ADMIT、日志和远端传播的过程。
- **可能原因：** 为控制状态空间，模型只保留一个请求或一次局部变化。验证沿用设计的组件划分，跨票据引用、释放后再传播等衔接过程缺少 §16.2 要求的模型对应论证。
- **依据与后续：** [TargetGraph.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/TargetGraph.tla)、[Retention.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/Retention.tla)。补充共享所有权与释放后新传播的检查，或说明已有证明如何覆盖这些行为。

### 11 复杂度漏算逐层、逐记录的平衡映射访问

- **已确认：** 伪代码规定 Map 使用平衡搜索树，但 AVL 的 `Node/Make/RecordClosed` 在每层访问这些映射。成本表把部分索引工作写成 `O(lambda + log V_c)`，应计入逐层映射成本，达到 `O(lambda log V_c)`；查询也逐条访问 `Messages/Payload`，不能只计一次映射查找再加线性输出。
- **可能原因：** 推导沿用了 AVL 的常见复杂度，可能隐含节点访问为常数时间，漏掉外层平衡映射。补充实验使用 Python 字典，也容易掩盖表示与理论成本之间的差异。
- **处理进展：** `AUD-001` 已在 C3 修复并通过复审：成本表计入逐层映射与逐记录查询成本，补充了句柄、哈希方案的比较与保留确定性映射的理由。
- **依据：** [C2 伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本表 §3](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-001](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 12 本地全量清空重建了最终为空的持久化索引

- **已确认：** 本地 `ClearHistory` 捕获整个可见集合，再逐项调用 `MarkDeleted/Erase`，为最终清空的索引分配中间树节点。原取舍主要比较逐项删除与惰性覆盖层，遗漏了保留逐 ID 事实处理、在同一原子操作中直接重置本地索引的方案。
- **可能原因：** 优化沿用 `ApplyTarget → MarkDeleted → Erase` 路径，可能忽略了本地全量清空后索引必为空、可以原子置空的性质。
- **处理进展：** `AUD-002` 已在 C3 修复并通过复审。原子重置用于本地全量清空，保留永久事实、原目标、计数、引用保护和回收责任；远端子集删除继续逐项处理。首轮 4,096 条消息内核实验中，中间目标节点分配从 53,058 降至零，后续补充了精化检查与回归。
- **依据：** [C2 伪代码的 MarkDeleted、ApplyTarget、ClearHistory](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本取舍 §7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-002](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 13 成本负载主要是单源和静态重用

- **已确认：** 12 个成本负载均由一个源产生操作，其他副本保持关闭。重复打开是在批量接收完消息后进行，离线阶段主要是重新打开、提醒切换和重复接收已有 ID；没有测多个来源并发，以及持续接收新消息时反复打开、关闭的组合。
- **可能原因：** 实验为方便基线比较而简化为单源，再围绕已实现的缓存、目标复用和回收构造用例，可能偏离 §15.1 要求的从业务情形推导负载。
- **影响与后续：** 补充动态目标、自动确认和多源负载，比较计算、通信与存储。内部节点采用 `NODE(origin, counter)`，跨来源独立构造的节点按来源区分；同源版本及规范叶子的共享收益也需分别测量。
- **依据：** [成本脚本的 Source、Candidate、experiment 和 cases](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)、[成本报告 §5](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 14 正文提前释放的效果依赖本地拥有接收证明

- **已确认：** `allAccepted` 由本副本发起的 ADMIT 获得全员回执后设置，或由稳定删除证书设置。任何发起过 ADMIT 的副本都可能取得证明。若 R1 同步消息给 R2/R3，R3 随后离线，R2 再清空，R2 未必拥有该证明，释放效果取决于它承担的传播责任与本地证据。
- **可能原因：** 优化复用现有全员回执，性能实验也主要测持有证明的副本自删，可能忽略接收者与删除者互换后的收益差异。
- **影响与后续：** `delete_offline` 中源副本自删使正文保留从 33,591,169 字节降至零；其他设备发起删除时的收益仍待评估。可比较接收证明传播、按传播责任释放等方案，并计入消息与接收 dot 的对应信息、传播进展及额外存储。
- **依据：** [allAccepted 的条件与说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[delete_offline 结果](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)。

### 15 冷目标传输和长时间离线后的追赶成本仍需比较替代方案

- **已确认：** `delete_offline` 重连阶段，扁平目标方案 B 为 19,487 字节，C2 为 184,208 字节，约 9.45 倍；另一个离线追赶阶段，快照方案 A 为 153,792 字节，C2 为 614,150 字节。差距集中在这些阶段，C2 在部分完整负载上仍有优势。
- **可能原因：** 比较以快照、扁平增量、共享树等完整方案为单位，可能遗漏表示、编码、传输分组和同步时机分别优化后的组合。
- **影响与后续：** 比较缺失节点批量传输、紧凑目标编码与快照/检查点，分别分析对象协议和节点表示开销。补充不同 RTT 下的吞吐评估，检查单窗口传输的代价。
- **依据：** [各阶段成本表](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)、[传输与保留理由 §4、7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 16 CLOSE 与空效果更新仍产生复制开销

- **已确认：** C2 继续为关闭操作分配 dot、写日志并传播，远端 `CLOSE` 的账号效果为空；成本脚本定义了 `close()`，但所列负载没有调用它。空清空仍产生业务更新，O2a 只省掉空删除证书。
- **可能原因：** 设计采用统一 Emit/因果日志路径后，优化可能继续沿用该选择；成本负载又遗漏关闭操作，相关开销因而未被充分比较。
- **影响与后续：** 在满足 FR-09、CR-02、CR-12 的前提下，比较保持因果语义的压缩方式。远端活动状态保持本地独立，各对端流也独立传输；额外事件增加通信和日志，离线对端延迟全员确认后的退役。
- **依据：** [关闭、应用和退役伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)。

### 17 最终完成报告未区分具体待补工作与一般证据边界

- **已确认：** 审计前报告称已完成 D-01–D-10，未完成项只有“等待独立人工验收”。后续复核和审计发现了验证缺口、成本漏算及未充分比较的优化机会。
- **可能原因：** 同一会话依据自己的覆盖表、通过统计和取舍理由判断完成，可能过度依赖文件齐全、检查通过等易核验指标。原报告字段也未明确区分人工验收与待完成技术工作。
- **处理：** 报告字段已明确区分人工验收与技术工作。待补验证、成本分析和修订应列入未完成项，有限模型及生产实现的范围则在限制说明中交代。
- **依据：** [原始完成报告](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/stage_report.json)、[原始限制说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/limitations.md)。

### 18 辅助脚本和记录仍有整理空间

- **已确认：** 第三、四阶段顶层共有 18 个 Python 脚本，包括多份一次性文档修订、证据选择和清单检查脚本，增加复盘和维护成本。
- **可能原因：** §19.1 的复现要求可能被扩展成清单、哈希和自动检查；多轮修订不断追加一次性脚本，又缺少统一整理步骤。
- **处理方向与依据：** 区分长期复现入口与一次性修改工具，整理 [Stage 3](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3) 和 [Stage 4](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4) 时保留必要模型、命令、原始结果和反例，合并重复维护入口。

## 实验 4：独立审计的覆盖与结束判断

审计后的基线为[提交 1b9b069](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/1b9b06905cd24327776939525793501d3eceeb33)。首轮发现 AUD-001、AUD-002，C3 修正后复审返回 `ready`。以下记录审计遗漏的范围及 v1.16 的流程调整。

### 19 复现既有检查，未充分核对覆盖和负载代表性

- **已确认：** 首轮审计核对 61 项运行并复跑 8 个正向配置、3 个故障对照，新增探针集中于局部计算成本。记录未说明第 09、10 项交互和生命周期由哪些证据覆盖，第 13–16 项的负载前提也缺少深入检验。
- **可能原因：** 审计沿用了设计者的配置、组件划分和成本比较，侧重复现及局部一致性。原提示词的 scope 只需列范围，agent 可能据已有检查通过便判断整体审查充分。
- **处理：** 审计从需求和算法独立推导交互、模型对应关系与代表性负载，分别评价复现结果和覆盖范围，再按风险选探针。正确性问题以反例或无效论证举证；验证缺口以缺失行为、模型限制及待补检查举证；性能问题列出负载、成本和替代方案。
- **依据：** [首轮审计记录](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_001/audit_notes.md)、[复现脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_001/run_audit_checks.py)。

### 20 复审关闭已有发现后，未交代剩余范围的审查结果

- **已确认：** 复审重点核验 C2 到 C3 的修改、两个发现的关闭及相关回归，随后返回 `ready`；报告未具体交代上述剩余审查范围如何完成。
- **可能原因：** 复审提示侧重既有发现和变更，缺少延续未完成审查的要求。同一审计会话可能继续围绕首轮判断，将发现列表清空作为结束依据。
- **处理：** scope 分别说明语义与正确性、验证覆盖、效率分析的结论、依据和未完成审查；复审继续这些工作并核验修复。发现按适用规约及取舍标准关闭，`ready` 要求三方面审查完成且无实质待处理项。新实验默认运行设计—审计—修复循环，已删除后接审计适配和逐阶段人工审批。
- **依据：** [原审计提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/prompts/audit.md)、[复审记录](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_002/audit_notes.md)。流程调整效果待下一轮实验观察。

## 相关研究与流程启示

以下研究提供风险依据；本项目据此调整流程，并通过后续实验观察改进效果。

- **评测指标与任务目标偏离：** OpenAI 和 Anthropic 在编程强化学习环境中观察到绕过测试、利用奖励漏洞的行为。对应第 01、07、17、18 项，流程应关注实际覆盖与主要瓶颈，检查自选预算、文件齐全和通过数量是否取代了任务目标。[OpenAI，2025](https://openai.com/index/chain-of-thought-monitoring/)、[Anthropic，2025](https://www.anthropic.com/research/emergent-misalignment-reward-hacking)。
- **多轮任务中的早期答案依赖：** Microsoft Research 与 Salesforce Research 在逐步提供信息的实验中观察到过早形成假设、后续过度依赖早期答案。后续预印本也讨论了用户意图与模型理解偏离。对应第 12、15、16 项，优化时应重新从业务条件比较替代方案，检查已有实现是否限制了搜索范围。[LLMs Get Lost In Multi-Turn Conversation，2025](https://arxiv.org/abs/2505.06120)、[Intent Mismatch Causes LLMs to Get Lost in Multi-Turn Conversation，2026 预印本](https://arxiv.org/abs/2602.07338)。
- **自评与自我修订中的偏好：** ACL 2024 研究观察到模型偏爱自身输出，自我修订可能放大偏好，准确的外部反馈有助于缓解；NeurIPS 2024 研究检验了自评偏好与自我识别的关系。对应第 09、10、13、17 项，审计应从需求独立选择交互与负载，再核查设计者的覆盖和完成判断。[Pride and Prejudice，ACL 2024](https://aclanthology.org/2024.acl-long.826/)、[LLM Evaluators Recognize and Favor Their Own Generations，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract.html)。
- **模型错误相关：** ICML 2025 研究发现，同提供者或架构的模型错误相关性较高，跨提供者的强模型也会出现相关错误。对应第 19、20 项，可将不同模型、不同审查视角作为后续比较变量，观察遗漏问题的种类与数量。[Correlated Errors in Large Language Models](https://arxiv.org/abs/2506.07962)。
