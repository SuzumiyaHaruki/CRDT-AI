# CRDT 四阶段工作区

两份需求文档只修正了两类 SR 引用。EX-02 的未读语义保持原文，等你决定。

| 目录 | 内容 |
|---|---|
| requirements/ | 中英文需求文档 |
| prompts/ | 四阶段提示词 |
| workspace/stage_1/ | 输入材料；将生成 D-01、D-02 |
| workspace/stage_2/ | 输入材料；将生成 D-03、D-04 |
| workspace/stage_3/ | 输入材料；将生成 D-05、D-06、D-07 |
| workspace/stage_4/ | 输入材料；将生成 D-08、D-09、D-10 |
| orchestrator/ | 调度、环境检查和阶段输入生成脚本 |
| logs/ | Codex 原始日志和阶段报告 |
| state/ | 当前会话、阶段、待办及补充说明 |

在普通 PowerShell 中运行：

```powershell
cd "C:\Users\23359\Desktop\CRDT"
python orchestrator/run.py --check-env
python orchestrator/run.py --dry-run
python orchestrator/run.py --mode guided
```

- 默认 guided：每阶段结束后，Y 接受并继续，N 提出修改，Q 暂停。
- 再次运行相同命令会继续同一个 Codex 会话。
- --mode auto：无阻碍时自动推进阶段 2、3；阶段 1 和最终结果仍由人确认。
- --status：查看当前状态。
- --reopen 2 --feedback "修改意见"：回到指定阶段重做，后续阶段按顺序重新执行。

阶段划分依据英文规约第 21 节，不是文档的四个 Part。
每阶段只检查报告格式和交付文件是否齐全，内容正确性由人工和验证工具判断。
TLC 的命令、配置、结果和算法版本写进阶段 3 的验证报告；程序不自动认定证明成立。

未读语义确定后，把决定写入 state/notes.md，清空 pipeline_state.json 中的
pending_decisions，再重做阶段 1。目前可以分析第一阶段，但不能进入第二阶段。
需求文档修改后，运行 python orchestrator/build_inputs.py 更新四阶段 input.md。
已改过的输入或算法不会自动检测，需用 --reopen 从受影响阶段重新执行。

TLC 位于 .tools/tla2tools.jar；Python 脚本仅使用标准库。
工作区权限不足时会报告错误，不自动安装依赖或扩权。
同一时间只运行一个调度器。异常退出留下 pipeline.lock 时，确认进程已退出后再删除。

离线检查：python -m unittest discover -s orchestrator/tests -v。
当前尚未开始正式算法设计。
