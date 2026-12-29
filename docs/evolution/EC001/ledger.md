# 输入换版和工单恢复

[账本回放](../../../src/ledger.py) · [工单入口](../../../src/hatchery.py) · [离线测试](../../../tests/test_invalidation.py)

在仓库根目录使用已核验的 Python 3.12 绝对路径。下面的测试只在临时目录写小型 JSON 和 SQLite 文件，不调用求解器、宿主或外部队列。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_invalidation.py -v
```

## 在自己的副本上换版

下面的例子可以直接保存为仓库根目录下的临时脚本。输入和记录数均无量纲。生产使用时应将换版前的快照保存在独立可信的位置。

```python
from tempfile import TemporaryDirectory
from src.hatchery import Hatchery
from src.ledger import replay

with TemporaryDirectory() as folder, Hatchery.create(folder, "Example", "Batch", "Check") as h:
    h.put("sample", {"count": 1})
    h.plan([
        dict(id="read", kind="record", objective="Read the sample", uses=["sample"]),
        dict(id="report", kind="record", objective="Summarize it", depends=["read"]),
        dict(id="control", kind="record", objective="Independent control"),
    ], "local check")
    h.claim("read")
    before = h.snapshot()
    print(h.put("sample", {"count": 2}, "correct count"))
    after = h.snapshot()
    print(replay(after, before=before))
    errors = h.verify(after, before=before)
    if errors:
        raise ValueError(errors)
```

预期影响 `['read', 'report']`。旧尝试中断，`obsolete` 为 1。此时 `read` 与 `control` 就绪，`report` 等待。旧实例再提交会被拒绝。重建时依次领取、交付 `read` 和 `report`，每次保留新工单中的输入版本和前置签收引用。同一份完整输入重复写入不会产生新事件。原文件损坏后补入相同内容会记录 `damaged` 和新版本，旧文件仍缺失时完整文件核验会报错。

## 何时可以接续

1. 在自有工作副本上用 `h.verify()` 查所有历史输入、工单、附件、签收及回放。空列表表示未发现冲突。有错误就保留原件，回到可信副本调查。文件核验和任务完成状态分开看。
2. 输入修订请用 `h.put`。旧签收保留供审计，`h.result(task)` 只读有效签收。查看 `h.snapshot()["status"]`，仅处理就绪任务。没有有效签收时 `h.result` 抛出 `ValueError`。
3. 进程异常退出后，用 `h.recover()` 批量回收到期租约。只在已独立确认退出时传入具体实例。检查返回的任务名，确认重做理由后用 `h.retry(task, reason)` 重试失败或中断的任务。其后继也会失效。重试不会增加输入版本，已完成且不相关的任务无需重做。
4. 仅查历史时，`state = Hatchery.inspect_image(path.read_bytes())` 在内存读取已封存的独立 SQLite 镜像。再用 `replay(state, before=older)` 检查结构。无可信早期快照时省略 `before`。需要核验文件时使用带原有相对目录结构的独立副本。

## 如何判定

旧回放按已经出现的失效行更新状态。清空影响清单或整组遗漏失效行，可能留下看似一致的旧状态。现在每次计划只登记当时已有的依赖边。遇到一组连续的 `invalidated` 行，先保留原状态，到紧随其后的 `input` 或 `retry` 时再核对。

- 换版从直接使用输入的任务开始，重试从原本失败或中断的任务开始。沿后继找到全部受影响任务，包括尚未领取的任务和多个分支的汇合点。按现有写入器的任务名升序核对失效行和输入的 `affected` 清单，逐项检查次数、原因和前序版本。标识、版本、尝试号和状态须完全相符，计数单位为次，容差为零。
- 检查旧尝试、当前可见性与后继的状态刷新。批量回收允许先连续记录中断再统一刷新。回放只复查状态可能改变的待办项。每次修订遍历受影响子图并排序，完整回放还包括既有计划、引用和工单检查。
- `replay` 返回事件、任务、尝试、失效尝试和各状态计数，冲突抛出 `ValueError`。`Hatchery.verify` 返回错误列表，宿主任务的签收检查和归档核验复用同一回放。换版、重试和实际回收在提交事务前复查结构。重新打开或发现其他写入后，下一次领取、提交或直接读取结果时复查账本。文件核验结果不会缓存。

单份快照无法发现内部自洽的改写或无痕删掉一整段末尾历史。独立保存的 `before` 可比对上下文、既有事件和尝试中的固定字段，保护范围截至该快照。单独调用 `replay(state)` 没有票据和测量正文，无法判定依赖具体测量值的失败分支是否正确。结构通过也不能认证操作者身份、计算过程或科研结论。

本次沿用原事件和数据库格式，无须迁移和重签。需要复查旧版行为时，在另一份副本上使用对应版本的代码和环境，保留当前核验报告。旧版曾放行的冲突记录仍须隔离。
