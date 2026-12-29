# EC001 · 收件、换版与科研判定

[进化腔](../README.md) · [新论文启动规范](../../maintenance/paper-start.md) · [技术目录](../../technology/README.md) · [完整示例](../../../tools/ec001.py)

## 最短复跑

在仓库根目录用标准库即可。PowerShell 用户可在提示时粘贴已核实的 CPython 3.12 完整路径。以下命令只处理两行合成数据，在本机建立临时测试记录。无需论文、私有数据、求解器或网络。

```powershell
$py = (Resolve-Path -LiteralPath (Read-Host "Python 3.12 executable")).Path
& $py -I -B -c "import sys, sqlite3, fractions, hashlib; assert sys.version_info[:2] == (3,12); print(sys.executable,sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
& $py -I -B -X utf8 tools/ec001.py
if ($LASTEXITCODE -ne 0) { throw "Handoff failed" }
```

可追加 `--out` 和一个**尚不存在**的目录名。默认每次生成独立的 `runs/handoff-…`。程序先拒收一份同长度错件，后接收正确结果，最后把边载从 3 N 改为 4 N。打开打印的 `decision.json` 和旁边两份快照。

| 查看位置 | 预期 | 可追溯到 |
|---|---|---|
| `rejected` | `different result bytes` | 接收字节和生产端完成时的摘要不同 |
| `prior_decision.comparison` | `compatible` | v1 已签收的轴向峰值与 9 MPa 相差约 10⁻⁹ MPa，绝对容差 0.001 MPa |
| `ticket`、`original_receipt` 和 `before.json` | 仍有首版记录 | 本目录下对应票据、原始数据、判定依据与签收 |
| `after_change` 和 `current_result` | `ready` 和 `null` | `after.json` 中旧尝试失效，v2 尚未交付 |
| `replay_errors` | 空列表 | 两版文件和事件的交叉检查 |

## 把接口接到新任务

[TECH-0128](../../../tools/ec001.py) 的 `specimen()` 构造输入，`run(root)` 完成全流程。需要不同算例时先替换输入和独立参照。仓库根目录下可运行以下 Python 片段。每次换版前把 `before` 另外封存在受信目录。

```python
import json
from tempfile import TemporaryDirectory
from src.hatchery import Hatchery
from src import field_intake as field
from tools.ec001 import specimen

plan, source, encoded, witness, observed = specimen()
with TemporaryDirectory() as root, Hatchery.create(root, "Paper", "Example", "Stress") as h:
    h.put("field_plan", plan)
    h.plan([dict(id="read", kind=field.KIND, objective="check axial stress",
                 uses=["field_plan"], receipt_check=field.RULE)], "two-point control")
    ticket = h.claim("read")
    binding = field.prepare(h, ticket, source, encoded)
    raw = json.dumps(observed, allow_nan=False).encode("utf8")
    field.complete(h, ticket, binding, raw, witness, exit_code=0)
    print(field.receive(h, ticket, raw))
    print(h.result("read")["values"]["rows"])
    before = h.snapshot()
    print(h.put("field_plan", dict(plan, version="v2"), "new protocol version"))
    print(h.verify(before=before))
```

### A · [TECH-0126 收件](../../../src/field_intake.py)

1. 操作者在生产前固定 `field_plan`。写入工况、模型、版本、约束、载荷及单位、源文件与转换文件的 SHA-256、场定义。`prepare` 读取两个文件的原始字节核对摘要，把工单、输入版本、实例与尝试绑定。计划中 `kind="field_export_v1"` 必须指定 `receipt_check="field_v1"`。
2. 分开的受信观察者确认该次尝试成功结束，在移交文件前调用 `complete`，记录输出**原始字节**的摘要和独立位置参照。真实使用时应从独立测量或已核实的位移恢复获得参照。接收者不能用刚到的包反向补建这两份记录。将 `field-evidence` 和输入放在交件者无写权限的位置，保留独立可信副本。示例由同一进程扮演各方，只展示调用顺序。摘要无法认证操作者，也无法纠正上游把错误结果和错误参照一起登记的情形。
3. `receive` 接受字节，文件名和目录任意。缺少可信记录、独立参照或点身份不可辨抛出 `Unverified`，应隔离待证。它是 `ValueError` 的子类，先捕获。其他冲突拒收，保留来件和异常到独立目录。数值和文献不相容由后续科研比较单列。禁止把未证来件转作当前结果。
4. 先检查，后写入该尝试的目录。`Hatchery.submit` 再查一次，直接提交也适用。新类型的后续结果读取和归档检查同样核对凭证。只读 `h.result` 判断当前可用性。中断时先检查状态，原尝试仍有效且未签收时可按原字节接续。已签收不要再投。需要支持同卷硬链接的本地文件系统。操作员应隔离未完成的临时文件。

### B · [TECH-0127 场位置](../../../src/field_identity.py)

每个同类单元块各交一份。`plan["field"]` 声明 `header`、单元号、规范点号到局部坐标的 `points`、绝对容差 `atol` 与无量纲相对容差 `rtol`。`part` 必须唯一标识实例。固定求解器、导出器版本、单元族、步、帧、分量顺序及逐分量单位。本例绝对容差 10⁻⁸ MPa。异量纲应拆块或先显式换算。局部坐标按该单元约定精确比对，数据行格式为 `[单元号, 点号, 局部坐标数组, 分量数组]`。不同求解器使用独立约定。单点单元无需九点编号。

`compare_field(plan["field"], witness, observed)` 按键比较，参照用规范点号。若导出编号不同，在计划中明确 `numbering`，例如 `{"5": 1, "6": 2}` 将导出号映射到规范号。映射必须一一对应。完整换行可通过，交换值、重号、漏点、单位不符或非有限值会被发现。逐分量限值为 `atol + rtol × |参照|`。若一行同时符合本单元其他点，`ambiguous` 会计数，收件端不签收。同一组峰值、整体反力与力矩平衡均不足以证明每一行的位置。字段诊断单独调用不会生成签收。

## 版本说明与边界

- 旧的通用收件协议缺少把工况与场位置关联的约定。同规模异工况可能通过形状检查。新协议只用于按上述方式建单的场任务，旧记录保持原等级。参见[换件、重排、平台、重投和中断测试](../../../tests/test_field_intake.py)。
- [C 账本](ledger.md)从当时实际存在的图独立计算应失效的任务。单份日志无法发现所有内部自洽的改写。对照可信早期快照，勿在原数据库就地修订。
- [D 科研判定](science.md)将超差后的第一步改为核来源、版本、单位和观测量。计算没有变化而只动一格参考值时，可以定位那一格，仍不能由此推出历史差异原因。表 1 仍为 9/9，表 2 仍为 9/15。公开证据索引只同步两处程序摘要，保留全部固定观测。相同表格上调整显示规则得到的匹配不等于独立留出验证。
- 这些是工程修复与合成对照。没有新增论文验证，没有变更科学判据。退回时使用对应历史版本和独立工作副本。旧版无法验证新类型的凭证，不要降级签收。

## 只跑本次小型检查

```powershell
& $py -B -E -s -X utf8 -m unittest -v tests.test_field_intake tests.test_invalidation tests.test_scientific
& $py -B -E -s -X utf8 tools/check_registry.py
& $py -B -E -s -X utf8 -m src.offline
```
