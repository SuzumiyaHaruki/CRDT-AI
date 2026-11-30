# CRDT 四阶段工作区


| 目录 | 内容 |
|---|---|
| requirements/ | 中英文需求文档 |
| prompts/ | 四阶段提示词 |
| workspace/stage_1/ | 输入材料；将生成 D-01、D-02 |
| workspace/stage_2/ | 输入材料；将生成 D-03、D-04 |
| workspace/stage_3/ | 输入材料；将生成 D-05、D-06、D-07 |
| workspace/stage_4/ | 输入材料；将生成 D-08、D-09、D-10 |
| orchestrator/ | 调度、环境检查和阶段输入生成脚本 |
| logs/开始时间/ | 每次实验独立的日志、阶段报告和重跑前的旧产物 |
| logs/checks/ | 环境检查及离线测试记录 |
| state/ | 当前实验、会话、阶段和待决事项 |

在普通 PowerShell 中运行：

```powershell
cd "C:\Users\23359\Desktop\CRDT"
python orchestrator/run.py --check-env
python orchestrator/run.py --dry-run
python orchestrator/run.py --mode guided
```

- 模型默认值在 orchestrator/config.json；可用 --model 和 --reasoning-effort 覆盖。
- 示例：python orchestrator/run.py --mode guided --model gpt-6-astra --reasoning-effort xhigh。
- 选用的模型和推理强度须得到当前 Codex 账号支持；调度器原样传递，不静默降级。
- 当前实验的模型和推理强度会保存在状态及报告中，恢复时沿用；更换模型做新实验用 --new-run。
- 默认 guided：每阶段结束后，Y 接受并继续，N 提出修改，Q 暂停。
- 再次运行相同命令会继续同一个 Codex 会话。
- --mode auto：无阻碍时自动推进阶段 2、3；阶段 1 和最终结果仍由人确认。
- --status：查看当前状态。
- --reopen 2 --feedback "修改意见"：回到指定阶段重做，后续阶段按顺序重新执行。
- --new-run：将旧实验的输出和状态存入原实验目录，创建全新会话，从 Stage 1 开始。
- --new-run --dry-run：只归档并准备新实验、生成提示词预览，不调用模型。之后直接 --mode guided 开始。

阶段划分依据英文规约第 21 节，不是文档的四个 Part。
每轮只注入当前阶段输入、提示词和调度信息；前序材料通过同一会话及获批文件按需读取。
不使用 notes.md。业务变更直接更新中英文需求文档，再重新生成输入并开始新实验。
每次实验从准备时起使用固定的 logs/开始时间/ 目录，名称采用本地时间 YYYY-MM-DD_HH-MM-SS-微秒。
暂停、恢复和重跑沿用该目录；新实验使用新的时间目录。日志始终留在原处，不再另设 archive 层。
每轮发送的实际业务提示词保存在该目录的 stage_N_运行编号.prompt.md；CLI 仍会加入自身运行规范。
新实验不提供旧实验结果，也不会恢复旧会话；--reopen 则保留当前实验的会话历史。
程序检查报告格式、运行版本及交付文件是否齐全，内容正确性由人工和验证工具判断。
TLC 的命令、配置、结果和算法版本写进阶段 3 的验证报告；程序不自动认定证明成立。

具体业务待决项保存在 pipeline_state.json 的 pending_decisions，默认为空。
待决项解决后清除对应记录；修改意见用 --feedback 传递。
需求文档修改后，运行 python orchestrator/build_inputs.py 更新四阶段 input.md。
版本不一致时程序会拒绝继续；同一版本内的内容修改不自动检测，仍须重新生成输入。

每次实际重跑前，本阶段及后续阶段的旧产物（含额外 TLC 配置和原始输出）会移到
logs/开始时间/stage_N_运行编号/previous_outputs/，input.md 保留。旧文件不参与本轮交付检查。
Codex 只通过最终响应返回四字段 JSON；stage_report.json 由调度器写入，补充实验编号、
模型、推理强度、run_id、requirements_version、algorithm_revision。
算法版本使用阶段 2 的运行编号。第一阶段只生成两份指定 Markdown，不生成哈希、清单或验收脚本。
各阶段报告只列本阶段实际缺项；未来证明任务写入交付物，不把等待下一阶段授权当成缺项。
Stage 4 在追踪矩阵中汇总此前义务的关闭证据，最终报告中仍有未完成事项才标记 provisional。
验证发现算法缺陷时保留反例，用 --reopen 2 --feedback "反例及修改意见" 回到设计阶段，
然后重新验证。暂不增加自动回退循环。

Agent 权限由 orchestrator/runtime.py 生成：当前阶段目录可写，input.md 只读；
前序阶段只读；完整需求、后续阶段、控制状态和旧实验归档不允许读取。
同一实验重跑时，仅允许读取调度器明确提供的旧输出目录。必要的系统运行库、工具目录和临时目录仍可访问。
Agent 运行忽略全局用户配置，关闭插件、Apps、网页搜索及多 agent；ChatGPT 登录保持使用现有账号。
Windows 使用本次调用专用的 MXC 沙箱，不修改全局配置；不支持 MXC 时直接报错，不放宽权限。

TLC 位于 .tools/tla2tools.jar；Python 脚本仅使用标准库。
--check-env 同时检测外层工具及实际阶段权限下的 Python、Java、TLC，整个检查不调用模型。
工作区权限不足时会报告错误，不自动安装依赖或扩权。
同一时间只运行一个调度器。异常退出留下 pipeline.lock 时，确认进程已退出后再删除。

离线检查：python -m unittest discover -s orchestrator/tests -v。
离线测试模拟 Codex 进程；环境和权限探测使用真实本地工具，均不等于算法正确性验证。
