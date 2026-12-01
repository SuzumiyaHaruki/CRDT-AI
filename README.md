# CRDT 算法设计实验

围绕多设备聊天记录 CRDT，探索如何用规约引导 AI 完成算法设计、验证和性能优化。设计工作沿用同一个 Codex 会话，逐步提供四份材料，随后持续修订和验证。可接入独立审计会话，与原设计会话交替检查、修复和优化。

## 目录

| 目录 | 内容 |
|---|---|
| requirements/ | 中英文需求规约及设计任务 |
| prompts/ | 四份设计提示词及审计提示词 |
| workspace/stage_1..4/ | 输入材料及语义分析、算法设计、验证、效率分析产物 |
| workspace/audit/audit_编号/ | 各次审计的测试、模型副本与结果 |
| orchestrator/ | 调度、输入生成、环境检查及测试 |
| logs/开始时间/ | 本次实验的提示词、日志、报告和归档产物 |
| logs/checks/ | 环境检查记录和离线测试临时文件 |
| state/ | 设计与审计会话、进度、模型设置及待决事项 |

## 运行

```powershell
cd "C:\Users\23359\Desktop\CRDT"
python orchestrator/run.py --check-env
python orchestrator/run.py --new-run --mode guided
```

暂停或失败后，用 `python orchestrator/run.py --mode guided` 继续。模型默认值在 `orchestrator/config.json`；新实验可通过 `--model` 和 `--reasoning-effort` 指定账号支持的设置，恢复时沿用。

| 参数 | 用途 |
|---|---|
| `--mode guided` | 默认模式。Y 通过审阅并继续，N 输入修改意见，Q 暂停。 |
| `--mode auto` | 全程不提问；有阻碍或人工待决项时停止。其他未完成工作保留在报告中，继续提供后续材料；第四轮报告生成后停止，结果待审阅。 |
| `--audit` | 接入独立审计；第四轮交付后进入审计与修订循环。接入后普通运行命令也会继续该流程。 |
| `--status` | 查看当前实验状态。 |
| `--feedback "修改意见"` | 在当前会话和文件上继续修改，包括已结束的实验。 |
| `--reopen 2` | 回溯修订指定工作；第四份材料已提供时保留全部材料和写权限。 |
| `--dry-run` | 生成 `preview.md` 预览提示词，保留现有状态，不调用模型。 |
| `--new-run` | 归档旧实验的状态和产物，准备新会话，从第一份材料开始。 |
| `--new-run --dry-run` | 执行新实验的归档与准备，生成预览；随后用普通运行命令启动。 |

## 接续当前实验进行审计

```powershell
python orchestrator/run.py --audit --mode auto
```

当前实验已完成第四轮时，该命令直接启动审计。审计读取四份 `input.md` 和当前产物，返回结构化报告：`revise` 将问题交给原设计会话，修订或反驳后再次审计；`ready` 结束自动循环，提交最终候选结果供人工验收；`blocked` 保存所需资源或待决问题并停止。设计报告中的阻碍或人工待决项也会停止循环。

审计模型默认值在 `orchestrator/config.json` 的 `audit` 中，首次接入时保存，后续恢复沿用；省略该配置时使用设计模型设置。审计会话与设计会话各自持续复用。暂停或失败后执行同一命令继续，`--feedback "意见"` 会先交给设计会话处理。新实验可使用 `--new-run --audit --mode auto`。

每次审计生成 `logs/开始时间/audit_编号.prompt.md`、`.jsonl`、`.stderr.log` 和 `.report.json`。报告列出仍需处理的问题，使用稳定编号；设计回复写入已有交付物和第四轮报告，后续审计说明问题解决或撤回的依据。审计试验文件保存在对应的 `workspace/audit/audit_编号/`，新实验时一并归档。

接续现有规约时，调度器在提示词中明确扩展第 20 节的会话组织方式，保留原有需求、验证和验收要求。预览下一次调用可加 `--dry-run`。

## 材料、审阅与记录

首次按语义分析、算法构造、验证、优化依次提供材料，前三次提交交付物后进入审阅。第四份提供后，同一会话可以持续修改全部工作区产物。每轮注入当前材料及前序文件路径；验收标准和执行协议随第一份材料提供，后续可按需重读 `workspace/stage_1/input.md`。重要决策、反例和待完成项保存在已有交付物中。

调度器检查输入、报告格式和交付文件，算法验收依据需求第 16、18、19 节。报告的 `unresolved_obligations` 记录尚未完成的实质工作，等待人工验收由流程状态表示；最终仍有强制要求未完成时标记 `provisional`。人工待决项保存在 `state/pipeline_state.json` 的 `pending_decisions` 中，解决后清除对应记录。

日志从准备实验起保存在固定的 `logs/YYYY-MM-DD_HH-MM-SS-微秒/` 本地时间目录，重名时追加数字后缀。重试和反馈沿用当前文件、会话及日志目录；`--new-run` 将旧产物归档到原实验目录。

## 环境与维护

需要 Python 3.10+、已登录的 Codex CLI、Java 和 `.tools/tla2tools.jar`。脚本使用 Python 标准库并支持虚拟环境；Git 可选，缺失时显示 `OPTIONAL`。`--check-env` 检查本机及沙箱中的工具，将结果写入 `logs/checks/environment_check.json`。

Windows 使用 MXC 沙箱。设计 agent 可修改已提供材料对应的工作目录；进入审计循环后保留全部四个目录的写权限。审计 agent 只读四份输入和设计产物，仅可写当前审计试验目录。设计 agent 只读审计试验文件，双方按需只读最新审计报告与设计回复。输入和提示词始终只读；完整需求源文件由编排程序读取，后续材料、控制状态、完整会话日志及旧实验归档保持隔离。

必要工具和临时目录可访问，网络、插件、Apps 和会话内的多 agent 功能关闭。两个会话由调度器串行调用，具体权限见 `orchestrator/runtime.py`。

修改需求时同步更新中英文内容和版本，重新生成输入并用 `--new-run` 开始实验。生成器检查双语版本，运行前后检查全部四份输入与英文规约的一致性。离线测试模拟 Codex 进程：

```powershell
python orchestrator/build_inputs.py
python -m unittest discover -s orchestrator/tests -v
```

同一时间运行一个调度器。异常退出留下 `state/pipeline.lock` 时，确认对应进程已退出后再删除。
