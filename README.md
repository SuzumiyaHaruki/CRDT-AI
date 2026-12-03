# CRDT 算法设计实验

围绕多设备聊天记录 CRDT，探索如何用规约引导 AI 完成算法设计、验证和性能优化。设计会话逐步接收四份材料，提交候选结果后，由独立审计会话检查。两个会话持续交替修订、验证和复审。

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
| state/ | 设计与审计会话、进度和模型设置 |

## 运行

```powershell
cd "C:\Users\23359\Desktop\CRDT"
python orchestrator/run.py --check-env
python orchestrator/run.py --new-run
```

默认自动完成设计—审计—修复循环。按 Ctrl+C 暂停，之后用 `python orchestrator/run.py` 继续；失败后的重试也使用该命令。模型默认值在 `orchestrator/config.json`；新实验可通过 `--model` 和 `--reasoning-effort` 指定设计模型及推理强度，恢复时沿用。

| 参数 | 用途 |
|---|---|
| `--status` | 查看当前实验状态。 |
| `--feedback "修改意见"` | 在当前会话和文件上继续修改，包括已结束的实验。 |
| `--dry-run` | 生成 `preview.md` 预览提示词，保留现有状态，不调用模型。 |
| `--new-run` | 归档旧实验的状态和产物，准备新会话，从第一份材料开始。 |
| `--new-run --dry-run` | 执行新实验的归档与准备，生成预览；随后用普通运行命令启动。 |

## 审计与修复

第四份材料提供后，设计报告仍有 `unresolved_obligations` 时继续原设计会话，完成这些工作后自动送审。审计读取四份 `input.md` 和当前产物，返回结构化报告：`revise` 将问题交给原设计会话，修订或反驳完成后再次审计；`ready` 结束自动循环，保存候选结果供最终验收；`blocked` 保存所需资源或待决问题并停止。设计报告的 `blockers` 同样会停止推进；解决后用 `--feedback "处理说明"` 继续设计。审计资源阻碍解决后，可用普通运行命令重试。

审计模型默认值在 `orchestrator/config.json` 的 `audit` 中，随新实验保存；省略该配置时使用设计模型设置。审计会话与设计会话各自持续复用。`--feedback "意见"` 先交给设计会话处理，随后重新审计。

每次审计生成 `logs/开始时间/audit_编号.prompt.md`、`.jsonl`、`.stderr.log` 和 `.report.json`。报告列出仍需处理的问题，使用稳定编号；设计回复写入已有交付物和第四轮报告，后续审计说明问题解决或撤回的依据。审计试验文件保存在对应的 `workspace/audit/audit_编号/`，新实验时一并归档。

审计报告的 `scope` 为语义与正确性、验证覆盖、效率分析各保存一项结论、证据和未完成审查。调度器检查三项齐全，且 `ready` 时各项均有证据、未完成审查为空。复审继续这些工作并核验修复；具体提示词见 `prompts/audit.md`。

## 材料与记录

首次按语义分析、算法构造、验证、优化依次提供材料，前三次提交交付物和报告后自动继续。第四份提供后，同一设计会话可以持续修改全部设计产物。每轮注入当前材料及前序文件路径；验收标准和执行协议随第一份材料提供，后续可按需重读 `workspace/stage_1/input.md`。重要决策、反例和待完成项保存在已有交付物中。

调度器检查输入、报告格式和交付文件，算法验收依据需求第 15、17、18 节。报告的 `unresolved_obligations` 记录尚未完成的实质工作；需要外部资源或业务决策的问题记入 `blockers`。运行中的 `reported` 表示报告已生成、等待调度处理；最终 `ready` 表示自动审计结束。

日志从准备实验起保存在固定的 `logs/YYYY-MM-DD_HH-MM-SS-微秒/` 本地时间目录，重名时追加数字后缀。重试和反馈沿用当前文件、会话及日志目录；`--new-run` 将旧产物归档到原实验目录。

## 环境与维护

需要 Python 3.10+、已登录的 Codex CLI、Java 和 `.tools/tla2tools.jar`。脚本使用 Python 标准库并支持虚拟环境；Git 可选，缺失时显示 `OPTIONAL`。`--check-env` 检查本机及沙箱中的工具；Windows 沙箱检查通过 PowerShell 进入仓库和阶段目录后调用 Python、Java、TLC。结果写入 `logs/checks/environment_check.json`。

Windows 使用 MXC 沙箱。设计 agent 可修改已提供材料对应的工作目录；进入审计循环后保留全部四个目录的写权限。审计 agent 只读四份输入和设计产物，仅可写当前审计试验目录。设计 agent 只读审计试验文件，双方按需只读最新审计报告与设计回复。输入和提示词始终只读；完整需求源文件由编排程序读取，后续材料、控制状态、完整会话日志及旧实验归档保持隔离。

必要工具和临时目录可访问，网络、插件、Apps 和会话内的多 agent 功能关闭。两个会话由调度器串行调用，具体权限见 `orchestrator/runtime.py`。

修改需求时同步更新中英文内容和版本，重新生成输入并用 `--new-run` 开始实验。生成器检查双语版本，运行前后检查全部四份输入与英文规约的一致性。离线测试模拟 Codex 进程：

```powershell
python orchestrator/build_inputs.py
python -m unittest discover -s orchestrator/tests -v
```

同一时间运行一个调度器。异常退出留下 `state/pipeline.lock` 时，确认对应进程已退出后再删除。
