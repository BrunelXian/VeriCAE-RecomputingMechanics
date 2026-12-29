# VeriCAE 计算力学复核

[English](README.md) · [run001 结果](reports/run001/REPORT.md) · [离线页面](reports/run001/index.html) · [技术目录](docs/technology/README.md) · [维护手册](docs/maintenance/izsha.md)

## EC001 · 两行数据复跑交接

在仓库根目录打开 PowerShell，把 `$py` 设为已核验的 Python 3.12 绝对路径，执行 `& $py -I -B -X utf8 tools/ec001.py`。只用标准库和合成数据。程序拒收同长度错件，核对场位置，签收正确结果，再通过输入换版使旧结果失效。打开打印的 `decision.json` 可查原判定、工单和当前状态。

[操作和发布说明](docs/evolution/EC001/README.md) · [账本恢复](docs/evolution/EC001/ledger.md) · [科研判定](docs/evolution/EC001/science.md) · [一篇论文一条主线程](docs/maintenance/paper-start.md)

EC001 入口不求解。下方独立的 run001 演示和历史全套测试包含数值求解。遇到超差先查来源、转录、版本、单位和观测量，再决定是否调查模型和收敛性。

## run001 的结果

首个案例检查 [Lai、Chen、Hsu 2008 年论文](https://doi.org/10.3970/cmes.2008.034.087)中的均匀悬臂梁特例。核读者看过参考值，根据原文录入第 105 页 Present 列与参数。求解器从模型重新计算无量纲频率 λ = √Ω。判据为印刷六位小数的半个末位，即绝对差不超过 0.0000005。

- 表 1 的 n = 30 列主项 6/6、扩展 3/3 相容。表 2 仅 9/15 相容，5 项偏低、1 项偏高。[24 项逐格数据](reports/run001/frequencies.csv)保留数值区间和差值。尚缺作者逐阶输出、截断和停机记录，无法确定六处超差的成因。
- 已知故障组把梁截面宽高交换，端挠度从 5.580357 变为 22.321429 mm，支反力和力矩不变。检测后由 3 张工单增至 7 张，另建作业完成修正，首次失败仍可追溯。另有一维稳态导热基准。
- 工作进程在求解结束、提交之前受控退出。重启进程复用解析结果，只重领取一次求解，旧实例迟交被拒。[核验数据](reports/run001/checks.json)保留状态变化。
- 首轮研究由宿主分派 68 张研究工单，其中 52 张为追加任务。工单数量不能推算并行对话数。原文理解、开放式研究决策和原生智能体调用仍依赖宿主。公开演示只执行本地计算和规则驱动的调查。
- 158 组模型的 562 阶频率采用另一套连续梁误差判据，不能与印刷值相容率混计。全篇论文尚未复现。

## 本地复跑

完整克隆或解压仓库，进入项目根目录。使用已核验的 Python 3.12 和标准库。首次运行下面的 PowerShell 命令，按提示输入解释器的完整路径。启动器自动创建无 pip 的项目环境，已有环境优先，损坏的环境会被保留。后续只需运行 `.\RUN_DEMO.cmd`。

```powershell
$env:VERICAE_PYTHON = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $env:VERICAE_PYTHON -B -I -c "import sys, venv, sqlite3, fractions, hashlib; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
.\RUN_DEMO.cmd
if ($LASTEXITCODE -ne 0) { throw "Demo failed" }
```

每次新建一个演示目录，路径打印到终端。打开该目录的 index.html 查看新结果。后生成的随机变参组会变化，正式研究编号仍是 run001。GitHub 直接阅读 Markdown，离线网页请从完整克隆中打开。

## 复查与重建报告

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -B -I -c "import sys, sqlite3, tomllib, unittest; print(sys.executable, sys.version)"
$batch = Get-ChildItem -Directory -Path .\runs -Filter 'demo-*' | Sort-Object Name -Descending | Select-Object -First 1
$summary = Join-Path $batch.FullName 'summary.json'
& $py -B -E -s -X utf8 tools/check_public.py $summary --probe
& $py -B -E -s -X utf8 tools/render_report.py $summary
& $py -B -E -s -X utf8 -m unittest discover -s tests -v
& $py -B -E -s -X utf8 tools/check_registry.py
& $py -B -E -s -X utf8 -m src.catalog
& $py -B -E -s -X utf8 -m src.offline
```

首个脚本直接核对数值判定、签收和恢复记录。附加的 `--probe` 只在新副本改变一阶参考值，检查唯一异常、调查建议和实际证据。频谱超差会给出建议，基准梁异常可自动增派。第二个脚本在内存重建并核对报告，审定后可追加 `--write` 生成公开文件。随后运行公开测试、技术目录、主张索引和链接核验。

公开测试使用可发放的输入或临时夹具。需要私有研究记录、历史数据库和封存件的测试单独保留。历史审查意见仅约束当时的版本。公开树中不附私有记录及论文全文，原文来源、参数、边界与许可见[文献记录](inputs/P01.json)。
