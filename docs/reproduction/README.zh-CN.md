# 公开复跑指南

[首页](../../README.zh-CN.md) · [English](README.md) · [梁研究报告](../../reports/run001/REPORT.md) · [孔板摘要](../case-studies/plate.zh-CN.md)

完整克隆或解压仓库，在 Windows 的**仓库根目录**打开 PowerShell。使用核验过的 CPython 3.12 和标准库，包括 SQLite 和 venv。离线示例无需密钥、第三方包和论文原件。任何一条命令失败均应停下检查。

## 无求解器交接

```powershell
$py = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $py -B -I -c "import sys, sqlite3, fractions, hashlib, venv, tomllib, unittest; print(sys.executable, sys.version); assert sys.version_info[:2] == (3, 12)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
& $py -I -B -X utf8 tools/ec001.py
```

合成示例会拒收同长度错件，检查场值所在位置，正确结果只签收一次，再用输入换版使旧结果失效。按提示打开 `decision.json` 查看原比较、工单和当前状态。这个入口不运行求解器。出现差异时，先复查来源、转录、版本、单位与观测量，再调查收敛性。

[EC001 操作与改动](../evolution/EC001/README.md) · [账本恢复](../evolution/EC001/ledger.md) · [科研判定](../evolution/EC001/science.md)

## 含数值求解的梁演示

启动器和下方的历史全套测试会运行数值计算，包括有限元检查。公开演示覆盖 run001 的部分环节。孔板研究仅提供摘要。

```powershell
$env:VERICAE_PYTHON = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $env:VERICAE_PYTHON -B -I -c "import sys, venv, sqlite3, fractions, hashlib; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
.\RUN_DEMO.cmd
if ($LASTEXITCODE -ne 0) { throw "Demo failed" }
```

启动器自动创建无 pip 的项目环境，已有环境优先。若已有环境不完整，启动器会保留原状。请在全新副本中使用完好的解释器。后续可直接运行 `.\RUN_DEMO.cmd`。

每次运行都会打印 `runs/` 下的新目录，打开其中的 `index.html` 查看新结果。从本地完整副本可打开[固定离线页面](../../reports/run001/index.html)。研究编号仍是 run001，批次号和首次求解后生成的随机对照会变化。

## 复核已完成批次

演示成功后逐条执行。若多个批次并行，检查前将 `$summary` 指向目标批次的文件。

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -B -I -c "import sys, sqlite3, tomllib, unittest; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
$batch = Get-ChildItem -Directory -Path .\runs -Filter 'demo-*' | Sort-Object Name -Descending | Select-Object -First 1
$summary = Join-Path $batch.FullName 'summary.json'
& $py -B -E -s -X utf8 tools/check_public.py $summary --probe
& $py -B -E -s -X utf8 tools/render_report.py $summary
& $py -B -E -s -X utf8 -m unittest discover -s tests -v
& $py -B -E -s -X utf8 tools/check_registry.py
& $py -B -E -s -X utf8 -m src.catalog
& $py -B -E -s -X utf8 -m src.offline
```

- 探针只在新副本改变表 1 第一阶的参考值。查看失败模态、调查建议及比较记录。原始锁定输入保持不变。
- 报告脚本在内存中重建并比较五份文件，排除易变的执行信息和随机对照。最后三条命令依次检查技术目录、主张索引和离线链接。
- 检查 `summary.json` 中的 `beam.control.status`、`modal.C2.status` 和 `recovery`。流程正常时，注入的比较失败和表 2 六处未决差异都会保留。新批次另有任务输入快照、数值输出与签收记录。
- 公开测试使用可发布的输入和隔离夹具。依赖私有数据库、历史工单、封存件及独立审查附件的测试单独保留。历史意见只约束当时的版本。

## 如何读证据

[模型记录](../../inputs/P01.json)、[表 1](../../inputs/C1.json)和[表 2](../../inputs/C2.json)协议给出了梁参数。表 1 包含 6 个主项和 3 个扩展项。表 2 的 λ 最大绝对差约为 4.413 × 10⁻⁶。另有 158 组模型的 562 阶频率采用连续梁误差判据，不计入印刷值的相容项。

**另行构造的静力基准**将截面宽高交换，梁端挠度从 5.580357 变为 22.321429 mm，力和力矩仍然平衡。原有 3 张工单追加 4 张，共 7 张，另行复查恢复到 5.580357 mm。另设稳态导热对照。[重启测试](../../src/interruption.py)让进程在提交前退出，保留一次参考计算、两次求解尝试和一次比较，拒绝旧进程迟交。[核验数据](../../reports/run001/checks.json)

原梁研究中宿主分派 68 张研究工单，其中 52 张为追加任务。工单数量无法推算模型调用总量或并发量。公开脚本提供持久队列、数值计算、规则驱动的调查和受控重启。原文理解、歧义处理及原生智能体调度仍需要宿主。迁移到另一篇论文时需重新建模、核查来源、制定比较协议。

部分锁定协议仍引用历史材料。[可移植输入](../../inputs/replay/guard.json)提供公开复跑所需数据。原始论文、对话、私有案例记录与原始执行日志未随附。

[证据索引](../../reports/run001/claims.json) · [技术目录](../technology/README.md) · [登记表](../technology/registry.json) · [维护手册](../maintenance/izsha.md) · [论文启动](../maintenance/paper-start.md) · [项目规则](../../AGENTS.md)
