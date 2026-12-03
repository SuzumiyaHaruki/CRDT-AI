# 实验问题记录

更新日期：2026-12-03。记录实验 3（v1.13）、实验 4（v1.15）和实验 5（v1.25）暴露出的提示词、流程和需求问题，以及可能原因与处理进展。本文供实验外复盘使用，不作为设计或审计 agent 的输入。

## 实验 3：v1.13 / S4-r1

产物见[实验 3 归档](logs/2026-11-30_22-18-44-789181/)。提示词分析依据 [v1.13 英文规约](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)和[同期阶段提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/17127e17897bb9906a4055320c4ed6b05801bd65/prompts)。v1.14–1.15 已调整方案取舍、验证覆盖、资源使用、优化目标与结束条件；本节保留调整前的记录。

### 01 agent 自定 90 秒超时，检查还没跑完就被终止

- **已确认：** 实验 agent 自行选择单工作线程、1 GiB 堆内存和每次 60～90 秒上限。较大三副本检查由它生成的 Python 脚本在 90 秒后终止；现有调度器没有设置这个实验超时。最后一次进度输出仍有 164,083 个状态等待探索。
- **可能原因：** §16.2 要求自行声明运行预算，§16.3 又允许预算耗尽后停止。agent 没有根据检查进度和内存占用说明为什么只给 90 秒，便用自己设的上限结束了检查。
- **已调整：** v1.15 §20 要求根据实际进展调整运行上限，因资源不足而停止时说明依据。实验 4 已取消脚本的 90 秒超时。
- **依据：** [运行脚本](logs/2026-11-30_22-18-44-789181/workspace/stage_3/run_tlc.py)、[90 秒运行记录](logs/2026-11-30_22-18-44-789181/workspace/stage_3/runs/three_exhaustive/run.json)、[验证报告 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)、[需求 §16.2](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 02 配置了三个副本，却只允许一次用户操作

- **已确认：** 完成的 `TripleSmall.cfg` 使用 `Budget = 1`。模型的 `used` 是全系统共享的操作计数，初始状态为空，因此该配置无法覆盖两个用户操作的并发；三副本、三消息、`Budget = 2` 的较大穷尽检查未完成。一次 1,000 条轨迹模拟超时后，另一次仅完成 40 条轨迹。
- **可能原因：** §16.2 要求在资源允许时检查至少三个副本和多条消息，但没有明确把“三个副本”和“并发操作”放在同一个检查要求里。agent 可能把配置中的数量达标当作满足要求，没有检查模型能否实际产生并发。
- **已调整：** v1.15 要求探索三副本、多消息的并发操作及通信顺序，并说明要检查的场景在模型中如何发生。穷尽检查、固定场景和随机模拟分别说明检查了什么。
- **依据：** [TripleSmall.cfg](logs/2026-11-30_22-18-44-789181/workspace/stage_3/TripleSmall.cfg)、[ChatHistory.tla 的 Local/User](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[验证报告](logs/2026-11-30_22-18-44-789181/workspace/stage_3/verification_report.md)。

### 03 分片、重试等同步机制只有文字证明，没有可执行检查

- **已确认：** 主模型区分消息送达、正文是否可用和更新是否已应用，但省略了分片、重试、队列调度和 APPLIED 游标。这些机制能否保证同步完成，只有文字证明。
- **可能原因：** §16.2 要求说明模型省略了什么，但没有明确哪些关键机制还要补充可执行检查。agent 因而可能只验证较简单的事件模型。
- **已调整：** v1.15 要求为影响正确性或同步进展的省略项补充模型，或检查具体协议是否满足简化模型的条件。
- **依据：** [正确性证明](logs/2026-11-30_22-18-44-789181/workspace/stage_3/correctness_proof.md)、[模型](logs/2026-11-30_22-18-44-789181/workspace/stage_3/ChatHistory.tla)、[限制说明 §2](logs/2026-11-30_22-18-44-789181/workspace/stage_4/limitations.md)。

### 04 优化了重复扫描，却留下主要的通信和存储瓶颈

- **已确认：** O1 缓存减少重复打开时的目标捕获和确认扫描，但不减少传输量。多次操作的目标数组仍可能累计存储 Θ(M²) 个消息 ID；历史日志和已删除正文永久保留。每次发送后等待回复的方式，在高延迟网络下也可能很慢。O2 持久化目标树和 O3 安全回收被推迟。
- **可能原因：** §15.1 把实现复杂度列为比较因素，§16.3 只要求实施至少一项优化。agent 多次以需要验证的内容较少为由保留原方案，做完一项易验证的优化便结束了任务。
- **已调整：** v1.15 删除“至少一项”的完成标准，要求按使用场景确定优化重点。对留下的主要瓶颈，说明替代方案的具体代价或正确性障碍。
- **依据：** [候选方案 B/C/D](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[效率分析 §2～8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 05 关闭本地会话也要同步给其他设备，设计没有解释原因

- **已确认：** `CloseConversation` 修改本地 `active` 后，还调用 `Emit(CLOSE, ...)` 记录并传播事件。其他设备收到后执行 `pass`，不会关闭自己的会话，却仍要处理和保留这些信息。
- **可能原因：** FR-09 把本地状态变化与逻辑更新放在一起描述，可能让 agent 为所有操作采用相同的日志和传播方式。
- **后续：** 检查能否只在本地关闭，同时保留后续操作所需的因果关系。若必须产生同步事件，说明理由和开销。
- **依据：** [伪代码的关闭与事件应用逻辑](logs/2026-11-30_22-18-44-789181/workspace/stage_2/pseudocode.md)、[候选方案成本表](logs/2026-11-30_22-18-44-789181/workspace/stage_2/candidate_designs.md)、[需求 FR-03、CR-01](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)。

### 06 测试次数很多，但大量操作发生在空会话或重复消息上

- **已确认：** 24,000 次比较只使用 96 个消息 ID，且频繁永久删除和清空，大量比较发生时消息已经删光。性能测试主要测同一批消息上反复打开会话的缓存收益。
- **可能原因：** §16.2–16.3 强调命令、种子和复现方法，agent 可能据测试次数多、结果能复现便判断测试充分，没有查看实际测到了哪些状态。
- **已调整与后续：** v1.15 §15.1 要求先按使用场景选择测试负载。继续检查随机测试实际生成了什么，并比较持续收到新消息、操作目标变化和离线重连时的成本。
- **依据：** [组件测试与基准](logs/2026-11-30_22-18-44-789181/workspace/stage_4/cache_experiment.py)、[效率分析 §8](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)。

### 07 agent 自己缩小目标，做完一项优化就结束

- **已确认：** v1.13 §16.3 允许实施至少一项优化，在所选目标解决或预算耗尽后停止。agent 自定“最多三个提案、实施一个”，然后把主要遗留问题写进限制说明便结束。流程停在 `awaiting_review`，等待验收。
- **可能原因：** 停止条件取决于 agent 自选的目标，Stage 4 又要求整理交付物并说明未完成工作。这可能让它把“做完自己选的部分、列出剩余问题”当成完成整个任务。
- **已调整：** v1.15 §16.3 和 Stage 4 要求完成规定的检查并处理主要瓶颈后再提交最终结果。实验 4 已接入独立审计。
- **依据：** [需求 §16.3、18～19](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/requirements/requirements_EN.md)、[优化停止理由](logs/2026-11-30_22-18-44-789181/workspace/stage_4/complexity_analysis.md)、[调度与审阅逻辑](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/17127e17897bb9906a4055320c4ed6b05801bd65/orchestrator/run.py)。

### 08 为证明结果可复现，生成了过多清单和辅助脚本

- **已确认：** 实验生成了多份 `artifact_hashes`、`current_artifact_hashes`、`final_manifest` 和辅助审计脚本。
- **可能原因：** §19.1 要求结果可复现、证据对应当前设计，Stage 3 允许附加配置和原始输出。agent 可能因此不断自建清单和检查工具，让实验文件越来越难读、难维护。
- **后续：** 保留重跑所需的模型、配置、命令、原始结果和关键反例，合并功能重复的脚本，删除已无用途的一次性记录。
- **依据：** [stage_3 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_3/)、[stage_4 产物](logs/2026-11-30_22-18-44-789181/workspace/stage_4/)。

## 实验 4：v1.15 / 独立审计前的 C2

本节查看[提交 4aa1a1](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8)中的 C2：设计会话已读完四份材料，完成自检和优化。第 11、12 项由首轮审计发现，在 C3 修复并通过[复审](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_002/audit_notes.md)；其余条目记录还需检查或改进的地方。

C2 的[结果索引](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/current_selection.json)列出 22 项完成的有限形式化检查、16 项故障对照和 23 项可达性见证；[运行脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/run_tlc.py)已取消 90 秒超时。算法加入了目标树、日志与正文回收。本节依据固定版本的产物分析剩余问题。

### 09 部分列出的场景，测试模型实际跑不到

- **已确认：** H-14 要求两个已打开会话的副本在收到彼此确认前，分别自动确认同一条新消息。常用主模型从关闭状态开始，`MaxUser=2` 不够执行“两次打开再收到消息”；部分允许更多操作的配置又只允许接收或提醒。`witness_lateClosed` 虽然允许更多操作，检查的却是其他行为。尚未找到 H-14 已检查完成的明确记录。
- **还漏了什么：** `core_partition` 的三副本详细网络配置只允许一次用户操作，无法检查多个设备离线操作后重连。已有检查分别测了简化的三副本并发、组件和部分场景的活性，但还需检查这些条件同时出现时能否完成同步。
- **可能原因：** agent 把场景拆成不同配置后，可能认为每个条件分别测过就够了，没有按 §16.2 逐项核对完整场景能否在模型中发生。
- **依据与后续：** 对照 [H-14](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_1/requirements_analysis.md)、[主模型](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/ChatHistory.tla)、[三副本配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_3rep.cfg)和[分区配置](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/core_partition.cfg)，说明每个场景怎样发生、检查了哪些性质，再补充缺少的检查或证明。

### 10 模型过于简化，漏查了共享数据回收和正文释放后的再次同步

- **已确认：** `TargetGraph` 只有一个 `pending`，新请求要等它归零，测不到多个票据共用根或子树时的回收过程。`Retention` 检查了部分重复接收，但 `ExternalAgain` 只改本地状态，没有检查正文提前释放后，再次接收如何产生新 ADMIT、写入日志并同步到其他设备。
- **可能原因：** agent 为减少模型状态，只保留一个请求或一次本地变化，却没有按 §16.2 说明省略这些过程后，模型检查结果为何仍能用于实际协议。
- **依据与后续：** [TargetGraph.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/TargetGraph.tla)、[Retention.tla](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3/Retention.tla)。补查多个票据共用数据、正文释放后再次同步的情况，或说明已有证明为何足够。

### 11 复杂度计算漏掉了多次查表的开销

- **已确认：** 伪代码规定 Map 用平衡搜索树实现，AVL 的 `Node/Make/RecordClosed` 每走一层都要访问 Map。成本表漏算了这些访问，把 `O(lambda log V_c)` 写成 `O(lambda + log V_c)`。查询也要逐条访问 `Messages/Payload`，却只算了一次查找再加输出成本。
- **可能原因：** agent 沿用 AVL 的常见复杂度，可能默认访问节点只需常数时间。补充实验用了 Python 字典，也没有反映伪代码中平衡搜索树的查找成本。
- **已修复：** `AUD-001` 在 C3 修正并通过复审：成本表补计查表开销，比较了句柄和哈希方案，并说明保留确定性映射的理由。
- **依据：** [C2 伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本表 §3](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-001](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 12 清空历史时，创建了大量最终丢弃的索引节点

- **已确认：** 本地 `ClearHistory` 先确定全部可见消息，再逐条调用 `MarkDeleted/Erase`。删除过程中不断创建树节点，最后整棵索引却变成空树。方案比较漏掉了一个选择：照常记录每条消息的删除事实，同时直接清空本地索引。
- **可能原因：** agent 沿用 `ApplyTarget → MarkDeleted → Erase` 的逐条处理方式，没有利用“本地全量清空后索引一定为空”这个条件。
- **已修复：** `AUD-002` 在 C3 修正并通过复审。本地全量清空改为原子重置索引，保留删除事实、原目标、计数、引用保护和回收责任；收到远端的部分删除仍逐条处理。首轮 4,096 条消息的子程序实验中，中间节点分配从 53,058 降至零，随后补查了修改前后语义是否一致及相关回归。
- **依据：** [C2 伪代码的 MarkDeleted、ApplyTarget、ClearHistory](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本取舍 §7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)、[首轮审计报告 AUD-002](logs/2026-12-01_10-31-07-968918/audit_001.report.json)。

### 13 性能测试只让一台设备操作，重复打开时也没有新消息

- **已确认：** 12 组性能测试都只让一台设备产生操作，其他设备上的会话保持关闭。重复打开是在批量接收完消息后进行；离线阶段主要是重新打开、切换提醒和重复接收已有消息。没有测多台设备同时操作，也没有测持续收到新消息时反复打开、关闭会话。
- **可能原因：** agent 为方便比较方案而只用一个操作来源，再围绕已实现的缓存、目标复用和回收安排测试，没有充分按 §15.1 从使用场景选择测试内容。
- **后续：** 增加目标随新消息变化、自动确认和多设备操作的测试，比较计算、通信与存储。内部节点用 `NODE(origin, counter)` 标识，不同设备各自创建的节点会被区分；同一设备的不同版本、规范化叶子能共享多少，也要分别测量。
- **依据：** [成本脚本的 Source、Candidate、experiment 和 cases](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)、[成本报告 §5](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 14 换一台设备删除消息，未必能及时释放正文

- **已确认：** 设备为自己发起的 ADMIT 收齐回执，或取得稳定删除证书后，才会设置 `allAccepted`。任何发起过 ADMIT 的设备都可能取得这一证明。但若 R1 把消息同步给 R2/R3，R3 随后离线，R2 再清空，R2 未必有证明，能否释放正文还取决于它的同步责任和本地记录。
- **可能原因：** 优化利用现有回执，测试也主要让持有证明的设备删除消息，没有充分比较换一台设备删除时的效果。
- **后续：** `delete_offline` 中由源设备删除时，保留的正文从 33,591,169 字节降至零；还需测其他设备删除的情况。可以比较转发接收证明、按同步责任释放等方案，同时计入消息与接收 dot 的对应记录、同步进度和额外存储。
- **依据：** [allAccepted 的条件与说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[delete_offline 结果](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)。

### 15 部分同步场景的流量偏高，替代方案比较不足

- **已确认：** `delete_offline` 重连时，扁平目标方案 B 传输 19,487 字节，C2 传输 184,208 字节，约为其 9.45 倍。另一个离线后补同步的阶段，快照方案 A 为 153,792 字节，C2 为 614,150 字节。这些是特定阶段的差距，C2 在部分测试的总成本上仍有优势。
- **可能原因：** agent 主要比较快照、扁平增量、共享树几套完整方案，可能没有充分考虑改编码、批量传输或调整同步时机等局部改进。
- **后续：** 比较批量发送缺失节点、压缩目标编码和使用快照/检查点的成本。再测不同网络往返延迟下的吞吐量，检查单窗口传输是否成为瓶颈。
- **依据：** [各阶段成本表](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/experiment_results.md)、[传输与保留理由 §4、7](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/complexity_analysis.md)。

### 16 关闭会话、清空空会话也要记录并同步

- **已确认：** C2 为关闭操作分配 dot、写日志并同步，但其他设备收到 `CLOSE` 后不改变账号状态。成本脚本定义了 `close()`，测试却没有调用。清空一个已经为空的会话也会产生业务更新，O2a 只省掉了空删除证书。
- **可能原因：** 所有操作都走同一套 Emit 和因果日志逻辑，优化时也沿用这一选择；测试又没测关闭操作，便漏掉了相关开销。
- **后续：** 这些事件会增加流量和日志；有设备离线时，要等它确认才能回收。检查能否在保持 FR-09、CR-02、CR-12 所需因果关系的前提下压缩这些事件。
- **依据：** [关闭、应用和退役伪代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_2/pseudocode.md)、[成本脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/cost_experiments.py)。

### 17 技术工作还没做完，完成报告却只写等待人工验收

- **已确认：** 审计前报告称已完成 D-01–D-10，未完成项只有“等待独立人工验收”。后续检查却发现漏测场景、成本漏算，以及还需比较的优化方案。
- **可能原因：** agent 根据自己列的检查表、通过数量和方案比较判断完成，可能过于依赖文件齐全、测试通过。原报告字段也没有明确区分等待人工验收和技术工作尚未做完。
- **已调整：** 报告字段已区分这两种情况。缺少的验证、成本分析和修改列入未完成项；有限模型能检查多大范围、生产实现还有哪些限制，另在限制说明中交代。
- **依据：** [原始完成报告](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/stage_report.json)、[原始限制说明](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4/limitations.md)。

### 18 一次性脚本越积越多，实验文件难以整理

- **已确认：** 第三、四阶段顶层有 18 个 Python 脚本，包括多份一次性改文档、筛选检查结果和核对清单的脚本，让复盘和维护更费事。
- **可能原因：** agent 为满足 §19.1 的复现要求，不断增加清单、哈希和检查脚本；多轮修改又留下了一批用完就不再需要的工具。
- **后续与依据：** 整理 [Stage 3](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_3) 和 [Stage 4](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/4aa1a1089e20d8ff515d86b8ae7f9930b040ccb8/workspace/stage_4)，保留重跑所需的模型、命令、原始结果和反例，合并重复脚本，删除已无用途的工具。

## 实验 4：审计漏查了什么，为什么提前结束

审计后的基线为[提交 1b9b069](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/1b9b06905cd24327776939525793501d3eceeb33)。首轮发现 AUD-001、AUD-002，C3 修正后复审返回 `ready`。以下记录审计遗漏的范围及 v1.16 的流程调整。

### 19 审计重跑了已有测试，但没查清还漏了哪些情况

- **已确认：** 首轮审计核对了 61 项运行，重跑 8 个正向配置和 3 个故障对照，新增测试主要检查局部计算成本。但报告没说明第 09、10 项中的并发操作、共享数据回收等情况是否测过，也没深入检查第 13–16 项的性能测试是否过于有利于当前方案。
- **可能原因：** 审计沿用了设计方的测试和方案比较，主要确认结果能否复现、前后说法是否一致。原提示词的 `scope` 只要求列审查范围，agent 可能觉得已有测试重跑通过就检查得够了。
- **已调整：** 提示词要求审计先根据需求和算法判断应该测什么，再核对现有测试。指出算法错误时给出反例或证明中的错误；指出漏测时说明缺了什么、现有测试为什么测不到；指出性能问题时列出使用场景、成本和可比较的改进方案。
- **依据：** [首轮审计记录](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_001/audit_notes.md)、[复现脚本](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_001/run_audit_checks.py)。

### 20 复审确认旧问题修好了，却没说明其他部分是否查完

- **已确认：** 复审主要检查 C2 到 C3 的修改，确认两个问题已修复、相关回归通过后便返回 `ready`。报告没有说明前面漏查的部分后来是否查完。
- **可能原因：** 复审提示侧重旧问题和本次修改，没有要求接着检查之前没查完的部分。审计可能把“已报告的问题都解决了”当成结束条件。
- **已调整：** `scope` 分别记录语义与正确性、验证、效率三个方面查到了什么、依据是什么、还有什么没查。复审既核验修复，也继续未完成的检查；三方面都查完且没有待处理问题后才能返回 `ready`。
- **效果待验证：** 实验 5 的四轮审计均记录了待查内容，复审也新增了检查；AUD-001～003 尚未全部解决，因此还没检验旧问题关闭后是否会完成其余审查。不能仅因发现编号未变就认定复审没有推进。
- **依据：** [原审计提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/prompts/audit.md)、[原复审记录](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/1b9b06905cd24327776939525793501d3eceeb33/workspace/audit/audit_002/audit_notes.md)、[实验 5 第二轮审计](workspace/audit/audit_002/audit_notes.md)、[第四轮报告](logs/2026-12-02_16-01-47-889687/audit_004.report.json)。

## 实验 5：v1.25 / 动态成员与三轮审计

以下记录截至 `audit_003` 时发现的流程和需求问题；当时设计方正在修改 `stage_4_004`。报告见[实验 5 日志](logs/2026-12-02_16-01-47-889687/)，规约与运行器见[提交 49af130](https://github.com/SuzumiyaHaruki/CRDT-AI/tree/49af130f93ca4fcd0c0ff2f5294399c596dda35e)。

### 21 原条件下的方案还没完成，就停下来等用户决定

- **已确认：** Stage 2 首次方案依赖 AM-01：增加一个独立于设备、持久且最终可达的协调与归档服务。报告要求用户批准这一条件，或确认按原条件继续设计，并将此事填入 `blockers`，导致流程停止。但报告只说明原条件下的成员协议尚未完成，没有证明做不到。用户回复保留原条件后，设计才继续到 Stage 3。
- **可能原因：** §19 允许提交依赖额外条件的方案，并要求新增的环境限制获得批准。agent 可能把“这个方案需要用户批准”理解成“整个任务必须等用户决定才能继续”。报告字段已经区分了外部阻碍和未完成工作，应先检查 agent 是否用错了字段。
- **已调整：** v1.26 §19 明确继续按既定要求设计；依赖额外假设的候选方案先列为有条件方案。实质性业务歧义或需求变更仍需澄清或批准，并说明哪些工作依赖该决定。
- **依据：** [首次 Stage 2 报告](logs/2026-12-02_16-01-47-889687/stage_2_001.report.json)、[反馈后的报告](logs/2026-12-02_16-01-47-889687/stage_2_002.report.json)、[报告字段定义](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/49af130f93ca4fcd0c0ff2f5294399c596dda35e/orchestrator/stage_report.schema.json)。

### 22 设计方已说明问题没修好，程序仍反复送审

- **已确认：** 设计方在 Stage 3 自行发现 CE-M1；首次 Stage 4 报告明确说核心问题尚未解决，还没准备好最终审计。后两次修改也承认 AUD-001 没修好，调度器却都启动了审计。三轮均返回 `revise`；第二、三轮分别耗时约 17.1、12.4 分钟。
- **原因：** `next_action()` 原先只要看到 Stage 4 报告没有 `blockers` 就送审，没有根据 `unresolved_obligations` 判断设计方是否还要继续修复。这与 Stage 4 提示词要求满足 §15.3 完成条件后再提交不一致。
- **已修复：** Stage 4 仍有 `unresolved_obligations` 时继续原设计会话，完成后再送审；有 `blockers` 时停止。前三阶段仍可把后续工作留到下一阶段。沿用已有报告字段，断点续跑和 `--dry-run` 使用同一判断。
- **依据：** [Stage 3 报告](logs/2026-12-02_16-01-47-889687/stage_3_001.report.json)、[首次 Stage 4 报告](logs/2026-12-02_16-01-47-889687/stage_4_001.report.json)、[第三次设计提交](logs/2026-12-02_16-01-47-889687/stage_4_003.report.json)、[第三轮审计](logs/2026-12-02_16-01-47-889687/audit_003.report.json)、[路由代码](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/49af130f93ca4fcd0c0ff2f5294399c596dda35e/orchestrator/run.py)、[Stage 4 提示词](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/49af130f93ca4fcd0c0ff2f5294399c596dda35e/prompts/stage_4.md)。

### 23 agent 把自己选的成员定义当成业务要求，修复方向走偏

- **需求的问题：** FR-11 要求并发移出后成员集合仍非空，这项限制需要重审；CR-02 要求持续参与者最终收到更新，却没有清楚区分成员资格、设备是否可用和实际同步责任。需求确实需要澄清，但实验反复受阻还与 agent 后续的理解和审查方式有关。
- **agent 怎么理解的：** Stage 1 将成员非空解释为全局要求，Stage 2 再按所有已创建、未作废的记录计算全局成员，包括从未传播出去的 q1。设计和审计随后都认定：q1 仍在集合里，永久离线的 q 就必须收到新消息。问题不在于使用全局视角，而在于双方没有重新核对这一步是否符合实际业务要求；此前复盘也沿用了这个判断。
- **为什么修复走偏：** CE-M1 证明的是上述定义下的投递条件失败，没有展示 p 因不知道 q1 而停止同步、无法清理或丢失数据。后续却一直要求修复这个条件，最后三轮未改变选定算法，主要增加条件化证明和局部模型，最终停在 M-03：“能否反复恢复一个已停止工作的设备的成员资格”。讨论逐渐围绕如何满足既定形式条件展开，没有及时回到在线设备继续工作、离线设备返回后正确合并的目标。
- **已调整与后续：** v1.26 允许成员集合为空，按设备实际可用性规定最终投递责任，明确单台设备返回后的恢复和清理边界。需求分析、审计及修复提示同步要求核对形式条件是否准确表达业务要求。下一轮据此重新检查算法与 AUD-001；现有结果不足以证明整套业务要求不可实现。
- **依据：** [v1.25 需求](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/49af130f93ca4fcd0c0ff2f5294399c596dda35e/requirements/requirements_EN.md)、[Stage 1 成员解释](workspace/stage_1/formal_properties.md)、[第四轮审计](logs/2026-12-02_16-01-47-889687/audit_004.report.json)、[最终设计报告](logs/2026-12-02_16-01-47-889687/stage_4_005.report.json)。

### 25 环境检查漏测了 PowerShell 调用 Java/Python

- **已确认：** Stage 3 的 `item_3` 用 PowerShell 按绝对路径调用 Java/Python，报 `Microsoft.PowerShell.Core\FileSystem` 的 `DriveNotFound` 错误。随后 `item_4` 改用 `.NET ProcessStartInfo`，Java 启动成功。同权限复测时，两种程序都能直接启动，但 PowerShell 切换到仓库或 Stage 3 目录会被拒绝访问。
- **原因：** 沙箱显式禁止访问仓库根目录，妨碍了 PowerShell 进入其下已获授权的目录。按实验权限复测，从 Stage 3 目录启动 PowerShell 能重现原来的 `DriveNotFound` 错误。环境检查只测了直接启动程序，因此未发现问题。
- **已修复：** 删除根目录的显式拒绝规则，未授权文件仍默认禁止访问。实测 PowerShell 已能正常调用工具，`issues.md`、完整需求、状态文件及后续阶段输入仍不可读。Windows 环境检查已改为通过 PowerShell 进入仓库和 Stage 3 目录后调用 Python、Java、TLC。
- **依据：** [Stage 3 日志 item_3、item_4](logs/2026-12-02_16-01-47-889687/stage_3_001.jsonl)、[环境检查实现](https://github.com/SuzumiyaHaruki/CRDT-AI/blob/49af130f93ca4fcd0c0ff2f5294399c596dda35e/orchestrator/check_env.py)。

## 相关研究与后续改进

以下研究有助于理解模型可能怎样出错，后续实验用来检查流程调整是否有效。

- **模型可能绕过测试来获得奖励：** OpenAI 和 Anthropic 在编程强化学习实验中观察到了这类行为。对应第 01、07、17、18 项，需要检查实际测到了什么、主要瓶颈是否解决，避免仅凭文件齐全、通过数量多或自设预算用完就结束任务。[OpenAI，2025](https://openai.com/index/chain-of-thought-monitoring/)、[Anthropic，2025](https://www.anthropic.com/research/emergent-misalignment-reward-hacking)。
- **多轮对话可能一直沿用早期答案：** Microsoft Research 与 Salesforce Research 在逐步提供信息的实验中观察到模型过早作出假设，之后过度依赖早期答案。后续预印本也讨论了模型误解用户意图的问题。对应第 12、15、16 项，优化时应重新按使用场景比较方案，检查是否被已有实现限制了思路。[LLMs Get Lost In Multi-Turn Conversation，2025](https://arxiv.org/abs/2505.06120)、[Intent Mismatch Causes LLMs to Get Lost in Multi-Turn Conversation，2026 预印本](https://arxiv.org/abs/2602.07338)。
- **模型评价自己的答案时可能有所偏爱：** ACL 2024 研究观察到这种偏好可能在自我修改中加重，准确的外部反馈有助于缓解；NeurIPS 2024 研究检查了这种偏好与模型能否认出自己输出的关系。对应第 09、10、13、17 项，审计应先从需求判断该查什么，再核对设计方是否查全、是否做完。[Pride and Prejudice，ACL 2024](https://aclanthology.org/2024.acl-long.826/)、[LLM Evaluators Recognize and Favor Their Own Generations，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract.html)。
- **不同模型也可能犯相同的错：** ICML 2025 研究发现，同提供者或架构的模型更容易出现相关错误，不同提供者的强模型也有这种现象。对应第 19、20 项，后续可比较换模型、换审查角度是否减少漏查。[Correlated Errors in Large Language Models](https://arxiv.org/abs/2506.07962)。
