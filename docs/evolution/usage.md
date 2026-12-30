# 经验查询与回写

[进化腔](README.md) · [项目 Skill](../../.agents/skills/vericae-evolution/SKILL.md) · [唯一公开数据源](experience.json) · [Codex Skills 规范](https://developers.openai.com/codex/skills/)

预测冻结前不向盲算者提供本页或仓库。协调者在隔离区外只取 `query --view blind` 的固定回复。未配置已审清单时无可用提示。若只能约定不读，标为逻辑隔离。

## 首次查询

在授权的公开工作区中用 `$vericae-evolution 两个文件形状相同，能按行比较吗？`。也可直接用 PowerShell。检查一次绝对路径后，可从任意子目录执行。无需第三方包、网络、Git 历史或本机私有数据。

```powershell
$py = (Resolve-Path -LiteralPath (Read-Host 'Python 3.12 executable')).Path
& $py -I -B -X utf8 -c "import sys, argparse, json, hashlib, pathlib, unittest, unicodedata, datetime, re, fractions; print(sys.executable,sys.version); assert sys.version_info[:2]==(3,12)"
if ($LASTEXITCODE -ne 0) { throw 'Interpreter check failed' }
$repo = (Resolve-Path -LiteralPath (Read-Host 'Repository root')).Path
$ec = Join-Path $repo '.agents/skills/vericae-evolution/scripts/experience.py'
& $py -I -B -X utf8 $ec check
& $py -I -B -X utf8 $ec index
& $py -I -B -X utf8 $ec query --stage diagnosis -- '以前见过参考值一换，方法名次也换了吗？'
& $py -I -B -X utf8 $ec query --stage review -- 'Same shape. Can I compare row by row?'
& $py -I -B -X utf8 $ec query --view blind -- 'history'
```

所有查询仅读。公开阶段有 selection、diagnosis、review、close、release。冻结前用 blind 或 prefreeze，只返回固定的 blind、no_safe_hint 和空列表，协调者另存无提示的私有记录。当前没有已批准的通用清单。确定性匹配按词组、别名和 ID，不推断语境或否定词。无命中返回 no_match。用更精确的物理量、同义词或 ID 复查，仍无结果则带着缺口继续研究。check 和 index 退出 1 表示证据漂移，结构或用法错误为 2，正常为 0。query 退出 0 也须检查 use 和 issues。

## 从决定到回退

例中用自制无量纲对照。只在授权的私有位置运行写入步骤，每单独用一个新目录。以下只演示本地记录，审查动作由实际责任人执行，不能代签。命令行参数和输出本身也可能被宿主记录。

```powershell
$privateRoot = (Resolve-Path -LiteralPath (Read-Host 'Private parent outside this clone')).Path
$box = (New-Item -ItemType Directory -Path (Join-Path $privateRoot ([guid]::NewGuid().ToString('N')))).FullName
$q = & $py -I -B -X utf8 $ec query --stage diagnosis --adopt '采用带键复核，怀疑局部对换' --decline '不采用仅比较总量，可能抵消' --plan '交换两值，原序作对照' -- '积分点错位' | ConvertFrom-Json
$q.receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $box 'receipt.json') -Encoding utf8
Push-Location $repo
try {
  & $py -B -E -s -X utf8 -m unittest tests.test_experience_examples.Examples.test_postprocessing_is_not_replication
  if ($LASTEXITCODE -ne 0) { throw 'Record the failure before proceeding' }
} finally { Pop-Location }
$file = Join-Path $box 'proposal.json'
@{
  question='交换两值还能相信总量吗'; source='tests/test_experience_examples.py test_postprocessing_is_not_replication v1'
  scope='合成无量纲二元组'; failure='交换后总量相同'; control='原序带键相同'
  check='比较带序号的二元组'; result='异值可辨，等值不可辨'
  decision='建议补充位置见证'; reason='总量不含顺序'
} | ConvertTo-Json | Set-Content -LiteralPath $file -Encoding utf8
$ticket = & $py -I -B -X utf8 $ec submit $file --store $box | ConvertFrom-Json
$id = $ticket.id
& $py -I -B -X utf8 $ec submit $file --store $box
& $py -I -B -X utf8 $ec review $id --store $box --by '演练者' --reason '已核合成反例，仅作私有提示'
& $py -I -B -X utf8 $ec query --view internal --store $box -- $id
& $py -I -B -X utf8 $ec withdraw $id --store $box --by '演练者' --reason '演练结束，恢复原推荐集'
& $py -I -B -X utf8 $ec query --view internal --store $box -- $id
```

首次 submit 产生 candidate，重复提交同一内容返回原 ID 和 created=false。review 只改为 reviewed_hint，withdraw 后不再命中，旧事件仍在。内部视图需显式指定独立目录，以完整问题或 ID 复查。输入仅接受上述九个非空字符串字段。仅消除 JSON 对象键序、转义写法和结构空白的差别。字符串逐码点保留，大小写、单位、指数、符号和字符串内部或首尾空白不同即分单。检索折叠大小写和兼容字符，不能据命中判断单位等价。新单号 C-v2- 使用精确字段，旧单号 C- 标注 legacy_lossy，仅当存档原文逐字段相等才沿用。旧摘要不能认证原始拼写，既有误合并须从原始提交补录，缺件保持未决。审查旧件先核原始凭据。事件只追加，理由不覆盖。中断造成残件时保留目录，在新目录按完好回执恢复。使用单一写入者、受控目录及外部权限管理，工具不鉴定签署者身份，不自动采纳、改库或发布。

## 记录结构与版本

`experience.json` 的 schema 为 1。index 在内存从 version 和 records 生成摘要及内容指纹。查询回执须含阶段、视图、指纹、命中或空、采纳与拒绝理由、验证计划。未填项由研究者补齐，只留私有区。

| 字段 | 语义 |
|---|---|
| id、rev | 稳定 EX 编号和正整数修订。引用使用 EX-001@1 形式 |
| question、aliases、trigger、scope、exclude | 问题、同义词、触发信号、适用与禁用条件 |
| check、failure、control、open、rollback | 最小验证、原失败或合成反例、正常对照、缺口、撤回办法 |
| evidence、review、tech | 公开相对路径、原始文件 SHA-256、可检索原文片段 anchor 和版本。复核范围与关联 TECH ID 另列 |
| status、visibility、owner、valid_until | 状态、public、evolution_chamber、UTC 有效末日或 null。无日期仍逐次核证 |
| depends、conflicts、replaces | 依赖、冲突、替换的版本键列表。拒绝缺引用、循环替换和多重继任 |

limited 仅限已列条件，hint 只能提示检查。approved 须有 Abathur 决定和独立意见，首版未设此类。candidate 待审，conflict 冲突双方并列，expired 过期，refuted 已被反证，replaced 已替换。以上五类都不推荐。证据缺失、变动、定位失效或上游不再可用时，下游标记 blocked_by 并退出推荐。查看 index 的 withheld，先检查受影响者再决定是否补证。不同意见另列，禁止删除原失败。旧版本标为 replaced，继任者显式引用前版，保留原始证据与旧快照。在新副本回退到受审版本，另核撤回清单，不能恢复已经被推翻的默认建议。

公开摘录仅支持可见的计算。用合成例能检查逻辑，却不能证明具体论文的结果或算法。按关联技术查实现，不据此推断实际生产调用。新增记录由进化腔在隔离副本核实原判、相反证据和授权范围，新增修订与反例，再由未参与实现的 Overseer 复核。科研判据、评分和默认规则交 Abathur，技术登记及发布交 Izsha。
