# 技术目录

[项目首页](../../README.md) · [记录与证据摘要](registry.json) · [维护手册](../maintenance/izsha.md)

## 从一次离线交接开始

在仓库根目录使用已核验的 Python 3.12 绝对路径。下面的示例只用自制的两点场，不调用求解器。

```powershell
& $py -I -B -X utf8 tools/ec001.py
```

先看 [TECH-0128](#tech-0128) 的输出。它用 [场收件](#tech-0126) 拒绝错件，按[位置与分量](#tech-0127) 核对正常件，再对已签收的旧版读数做[数值判定](#tech-0125)。最后[换版](#tech-0003)，用[账本](#tech-0006)确认旧结果不再可用。

## 检索与复算

公开阶段用 [TECH-0130](#tech-0130) 查经验和撤回条件，按[使用说明](../evolution/usage.md)选择视图。冻结前由隔离区外的协调者只取固定盲测响应。经授权后用 [TECH-0131](#tech-0131) 在私有目录留存候选。复算悬臂梁低载图见 [TECH-0129](#tech-0129)。

## 按目标查找

在仓库根目录按首页准备 Python 3.12。以下 PowerShell 示例中的 `$py` 是虚拟环境解释器的绝对路径，`$summary` 指向按首页演示生成的 summary.json。下方另列的 run001 历史实验和测试可能发起本地数值求解。只做离线交接时使用上面的单条命令。

**调度**　[按依赖派工](#tech-0001) · [核验宿主交付](#tech-0002) · [修订输入与失效传播](#tech-0003) · [复查追加调查的依据](#tech-0004) · [进程中断恢复与迟交拒收](#tech-0005) · [重建事件账本](#tech-0006) · [测量收件与事后重算](#tech-0007) · [校验单位与数值声明](#tech-0008)

**基准**　[算静力梁端挠度与反力](#tech-0009) · [按异常触发调查和复测](#tech-0010) · [算一维稳态导热](#tech-0011) · [反演热参数的可行区间](#tech-0012) · [分析载荷与根部弹簧](#tech-0013) · [选择辨识测点](#tech-0014)

**频谱**　[均匀悬臂梁特征根](#tech-0015) · [逐阶判定印刷值](#tech-0016) · [复查均匀梁截断阶数](#tech-0017) · [生成变截面梁有限级数](#tech-0018) · [隔离正实根与检查搜索尾部](#tech-0019) · [分派根簇加密](#tech-0020) · [复根圆盘计数](#tech-0021) · [连续梁 Ritz 频窗](#tech-0022) · [从模型映射到印刷表](#tech-0023) · [物理上界筛查](#tech-0024) · [结合步间差与真误差窗停机](#tech-0025) · [识别缺阶并换端重算](#tech-0026) · [重建收件与核对覆盖](#tech-0027) · [区分粗端和细端展开](#tech-0028) · [用 Frobenius 级数独立夹根](#tech-0029)

**判别实验**　[跟踪有限根序跳变](#tech-0030) · [辨别谱碰撞与连续模态](#tech-0031) · [比较停机和报告滞后](#tech-0032) · [构造停机规则判别工况](#tech-0033) · [检验共同支承假设](#tech-0034) · [检查端惯性候选](#tech-0035) · [核验楔形梁振型残差](#tech-0036) · [估计振型一致性](#tech-0037) · [有理区间显示与舍入](#tech-0038)

**图表**　[从图框标定网格](#tech-0039) · [复算图 6 对数轴假设](#tech-0040) · [核对网格上的变化方向](#tech-0041) · [图 4 参数反演与半径边界](#tech-0042)

**交付**　[打包和离线核验](#tech-0043) · [锁定复跑协议及原始字节](#tech-0044) · [运行离线演示与报告](#tech-0045) · [从主张追到公开证据](#tech-0046) · [验证单点扰动与失败判据](#tech-0047) · [由复跑摘要生成公开报告](#tech-0048) · [核对技术登记与变更](#tech-0049)

**独立算法**　[重建有限特征式并数根](#tech-0050) · [用分段余项界核对连续根序](#tech-0051) · [证明人工质量族第五阶上界](#tech-0052)

**离线交接与判定**　[区分交付、稳定性与数值相容](#tech-0125) · [绑定场导出与工单尝试](#tech-0126) · [按位置核验场值和分量](#tech-0127) · [复跑合成场交接与换版](#tech-0128)

**离线观测复算**　[核对悬臂梁低载反例](#tech-0129)

**项目经验**　[检索带证据的项目经验](#tech-0130) · [留存和撤回待审经验](#tech-0131)

## 如何解读

共 59 项公开能力。未列的历史编号继续保留。每项摘要覆盖所列源码、示例和验证文件。验证说明的范围限于所列版本与场景。run001 的历史结果不代表 EC001 重新求解。宿主提供原生委派，研究者核读原文和选择主张。签收成功、数值相容和论文主张获得支持分别判断。

<a id="tech-0001"></a>
### TECH-0001　按依赖派工

为可恢复的研究任务提供按依赖派工能力。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为带任务 ID、输入版本和追加理由的依赖图。输出为每个目录独立的 SQLite 队列及票据。
- 调用 `src/hatchery.py:Hatchery.plan`。源码见 [hatchery.py](../../src/hatchery.py)、[study.py](../../src/study.py)、[dispatch.py](../../src/dispatch.py)、[cli.py](../../src/cli.py)、[__init__.py](../../src/__init__.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[ledger.md](../../docs/evolution/EC001/ledger.md)
- 验证　[test_hatchery.py](../../tests/test_hatchery.py)、[test_flow.py](../../tests/test_flow.py)、[__init__.py](../../tests/__init__.py)、[test_invalidation.py](../../tests/test_invalidation.py)。依赖图、独立支线和换版检查见 test_invalidation，用本地事务登记领取。失败判据为缺依赖、重复键或越权角色被接受。
- 范围　通用流程。每个研究单元独立建目录，定义角色和计算处理器。单机事务队列，不发起模型调用。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_invalidation
```

<a id="tech-0002"></a>
### TECH-0002　核验宿主交付

为可恢复的研究任务提供核验宿主交付能力。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为宿主任务单、实例、产物及原单位。输出为受理结果、摘要和签收快照。
- 调用 `src/mission.py:collect`。源码见 [mission.py](../../src/mission.py)、[host.py](../../src/host.py)、[brief.py](../../src/brief.py)。
- 最小示例　[B01.json](../../inputs/B01.json)
- 验证　[test_mission.py](../../tests/test_mission.py)、[test_host.py](../../tests/test_host.py)。本次 test_mission.py 回归通过，覆盖所列入口。失败判据为接纳错实例、越界文件或缺项交付。
- 范围　通用流程。先登记输入和任务，由宿主真实派发再收件。宿主身份和可见范围需外部核实。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_mission.py
```

<a id="tech-0003"></a>
### TECH-0003　修订输入与失效传播

为可恢复的研究任务提供修订输入与失效传播能力。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为命名输入、版本内容和修订理由，任务图含 uses 与 depends。输出为当前版本和失效后继，旧尝试留存供审计。
- 调用 `src/hatchery.py:Hatchery.put`。源码见 [hatchery.py](../../src/hatchery.py)、[units.py](../../src/units.py)、[study.py](../../src/study.py)、[ledger.py](../../src/ledger.py)。
- 最小示例　[B02.json](../../inputs/B02.json)、[ledger.md](../../docs/evolution/EC001/ledger.md)
- 验证　[test_revisions.py](../../tests/test_revisions.py)、[test_revised_terms.py](../../tests/test_revised_terms.py)、[test_invalidation.py](../../tests/test_invalidation.py)。对照同值写入、级联换版和在途旧尝试，保留无关支线。失败判据为清单与按事件时点重新推导的失效集合不同，或旧结果仍可用。
- 范围　通用流程。先声明变更影响范围再修订副本。版本变更和失败重试分别核验。旧库只读回查，不就地升级。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_invalidation
```

<a id="tech-0004"></a>
### TECH-0004　复查追加调查的依据

为可恢复的研究任务提供复查追加调查的依据能力。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为测量引用及前后两次签收。输出为失效前提、调查建议和审阅状态。
- 调用 `src/renewal.py:changes`。源码见 [renewal.py](../../src/renewal.py)、[mission.py](../../src/mission.py)。
- 最小示例　[B01.json](../../inputs/B01.json)
- 验证　[test_premises.py](../../tests/test_premises.py)、[test_renewal.py](../../tests/test_renewal.py)。本次 test_premises.py 回归通过，覆盖所列入口。失败判据为依据替换后仍沿用旧建议。
- 范围　通用流程。为每个调查登记触发它的测量。研究决策和实际委派依赖宿主。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_premises.py
```

<a id="tech-0005"></a>
### TECH-0005　进程中断恢复与迟交拒收

为可恢复的研究任务提供进程中断恢复与迟交拒收能力。已实现 · 隔离回放与自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为含实例号和租期的静力梁队列。输出为领取次数、首张签收摘要、迟交结果。
- 调用 `src/interruption.py:demonstrate`。源码见 [interruption.py](../../src/interruption.py)、[hatchery.py](../../src/hatchery.py)、[ledger.py](../../src/ledger.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[ledger.md](../../docs/evolution/EC001/ledger.md)
- 验证　[interruption.py](../../src/interruption.py)、[test_hatchery.py](../../tests/test_hatchery.py)、[test_invalidation.py](../../tests/test_invalidation.py)。run001 隔离回放保留原解析、两次求解尝试记录和一次比较，合成测试另查恢复与迟交。失败判据为首张签收改变、迟交被接纳或次数偏离 1/2/1。
- 范围　通用流程。用新目录演练，在确认进程退出后恢复准确实例。受控进程退出和租期回收分开验证，未覆盖整机断电。该命令只测合成恢复。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_invalidation
```

<a id="tech-0006"></a>
### TECH-0006　重建事件账本

为可恢复的研究任务提供重建事件账本能力。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为事件序列、任务图、尝试及快照，可选独立可信的早期快照 before。输出为replay 返回各项计数，冲突抛出 ValueError。Hatchery.verify 返回错误列表。
- 调用 `src/ledger.py:replay`。源码见 [ledger.py](../../src/ledger.py)、[lineage.py](../../src/lineage.py)、[hatchery.py](../../src/hatchery.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[ledger.md](../../docs/evolution/EC001/ledger.md)
- 验证　[test_ledger.py](../../tests/test_ledger.py)、[test_lineage.py](../../tests/test_lineage.py)、[test_invalidation.py](../../tests/test_invalidation.py)。test_invalidation 的 10 项通过，包括漏失效、无关分支、重复换版和前缀核对。失败判据为清空影响清单、漏记失效或旧尝试仍可见却通过。
- 范围　通用流程。需要核历史文件时传读取函数或调用 Hatchery.verify，可信前缀须在变更前另行保留。内部自洽的历史改写可能无法辨认。前缀不能证明后续事件完整或签发人身份。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_invalidation
```

<a id="tech-0007"></a>
### TECH-0007　测量收件与事后重算

为可恢复的研究任务提供测量收件与事后重算能力。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为任务指定的模型、网格和带单位测量。输出为逐任务核查与原协议评估。
- 调用 `src/measurement.py:verify`。源码见 [measurement.py](../../src/measurement.py)、[recheck.py](../../src/recheck.py)、[receipt_checks.py](../../src/receipt_checks.py)、[assessment.py](../../src/assessment.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[B02.json](../../inputs/B02.json)
- 验证　[test_measurement.py](../../tests/test_measurement.py)、[test_receipt_checks.py](../../tests/test_receipt_checks.py)、[test_field_intake.py](../../tests/test_field_intake.py)。保留梁与热工位，对新增场规则另检缺件、错件和直接提交。失败判据为错网格、伪造观测或错方向通过。
- 范围　通用流程。为工位声明独立测量校验。场导出使用 TECH-0126 和 TECH-0127。仅覆盖已编码的观测量和约定。历史无绑定结果不得补签。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_field_intake
```

<a id="tech-0008"></a>
### TECH-0008　校验单位与数值声明

为可恢复的研究任务提供校验单位与数值声明能力。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为输入字段、单位拼写和数值文本。输出为通过契约的输入或明确异常。
- 调用 `src/units.py:validate`。源码见 [units.py](../../src/units.py)、[dispatch.py](../../src/dispatch.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[B02.json](../../inputs/B02.json)、[C1.json](../../inputs/C1.json)
- 验证　[test_units.py](../../tests/test_units.py)、[test_numeric_window.py](../../tests/test_numeric_window.py)。本次 test_units.py 回归通过，覆盖所列入口。失败判据为接纳不相容单位、歧义数字或非有限量。
- 范围　通用流程。给新观测添加输入与输出单位契约。不提供任意量纲换算。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_units.py
```

<a id="tech-0009"></a>
### TECH-0009　算静力梁端挠度与反力

在可比较的工程算例中算静力梁端挠度与反力。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为长度和截面 mm、弹模 N/mm²、均布载荷 N/mm。输出为挠度 mm、力 N、力矩 N·mm 和节点场。
- 调用 `src/beam.py:solve`。源码见 [beam.py](../../src/beam.py)、[pilot.py](../../src/pilot.py)。
- 最小示例　[B01.json](../../inputs/B01.json)
- 验证　[test_beam.py](../../tests/test_beam.py)。本次正常挠度约 5.580357 mm，受控换宽高约 22.321429 mm。失败判据为超过 B01 绝对限加相对限。
- 范围　工程基准。仅在相同物理假设下替换几何、载荷和网格。线性小变形 Euler–Bernoulli 悬臂梁。

```powershell
& $py -B -E -s -X utf8 -m src.pilot inputs/B01.json
```

<a id="tech-0010"></a>
### TECH-0010　按异常触发调查和复测

在可比较的工程算例中按异常触发调查和复测。已实现 · 历史回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为原协议、实测场和受控干预。输出为初判、调查、复测及独立评估。
- 调用 `src/study.py:react`。源码见 [study.py](../../src/study.py)、[assessment.py](../../src/assessment.py)、[ambiguity.py](../../src/ambiguity.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[AMB.json](../../inputs/AMB.json)
- 验证　[test_assessment.py](../../tests/test_assessment.py)、[test_flow.py](../../tests/test_flow.py)。run001 基线 test_assessment.py 回归通过，覆盖所列入口。失败判据为未超差即增派、吞掉首次失败或复测仍错。
- 范围　工程基准。为新模型声明可观测量和鉴别实验。力与力矩一致不能排除截面方向错误。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_assessment.py
```

<a id="tech-0011"></a>
### TECH-0011　算一维稳态导热

在可比较的工程算例中算一维稳态导热。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为长度 m、导热率 W/(m·K)、源项 W/m³、温度 K。输出为节点温度 K、边界热流 W/m²。
- 调用 `src/heat.py:solve`。源码见 [heat.py](../../src/heat.py)。
- 最小示例　[B02.json](../../inputs/B02.json)
- 验证　[test_heat.py](../../tests/test_heat.py)。本次 test_heat.py 回归通过，覆盖所列入口。失败判据为违反边界、平衡或 B02 容差。
- 范围　工程基准。换材料与网格后重核能量平衡。左定温右对流且截面恒定。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_heat.py
```

<a id="tech-0012"></a>
### TECH-0012　反演热参数的可行区间

在可比较的工程算例中反演热参数的可行区间。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为指定读数箱及 SI 制热边界。输出为导热率、换热系数和温度的有理界。
- 调用 `src/thermometry.py:corners`。源码见 [thermometry.py](../../src/thermometry.py)、[enclosure.py](../../src/enclosure.py)。
- 最小示例　[B02.json](../../inputs/B02.json)
- 验证　[test_numeric_window.py](../../tests/test_numeric_window.py)。本次 test_numeric_window.py 回归通过，覆盖所列入口。失败判据为读数约束或单调性证书不成立。
- 范围　工程基准。替换观测箱并重新推导消元与单调性。读数箱写在函数中，B02 提供物理背景。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_numeric_window.py
```

<a id="tech-0013"></a>
### TECH-0013　分析载荷与根部弹簧

在可比较的工程算例中分析载荷与根部弹簧。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为多项式分布载荷、根部弹簧和网格，N 与 mm。输出为位移和反力。
- 调用 `src/probe_beam.py:solve`。源码见 [probe_beam.py](../../src/probe_beam.py)、[probe.py](../../src/probe.py)。
- 最小示例　[B01.json](../../inputs/B01.json)、[PROBE.json](../../inputs/PROBE.json)
- 验证　[test_probe_beam.py](../../tests/test_probe_beam.py)。本次 test_probe_beam.py 回归通过，覆盖所列入口。失败判据为精确载荷解与装配结果超出测试限。
- 范围　工程基准。按边界设定平移和转动刚度。端部观测通常无法唯一归因。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_probe_beam.py
```

<a id="tech-0014"></a>
### TECH-0014　选择辨识测点

在可比较的工程算例中选择辨识测点。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为测点坐标、通道、响应及读数精度。输出为格林函数响应与系数约束。
- 调用 `src/sensor.py:row`。源码见 [sensor.py](../../src/sensor.py)、[probecheck.py](../../src/probecheck.py)、[probe.py](../../src/probe.py)。
- 最小示例　[PROBE.json](../../inputs/PROBE.json)
- 验证　[test_sensor.py](../../tests/test_sensor.py)。本次 test_sensor.py 回归通过，覆盖所列入口。失败判据为预测区间排除独立观测或矩阵奇异。
- 范围　工程基准。重新给出候选载荷和测量分辨率。只适用指定线性梁模型。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_sensor.py
```

<a id="tech-0015"></a>
### TECH-0015　均匀悬臂梁特征根

从物理条件和数值判据出发均匀悬臂梁特征根。已实现 · 历史回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为无量纲端质量、回转半径及偏心距。输出为按阶排列的 λ＝√Ω。
- 调用 `src/modal.py:roots`。源码见 [modal.py](../../src/modal.py)、[study.py](../../src/study.py)。
- 最小示例　[C1.json](../../inputs/C1.json)、[C2.json](../../inputs/C2.json)
- 验证　[test_research.py](../../tests/test_research.py)、[test_public_replay.py](../../tests/test_public_replay.py)。run001 基线 test_research.py 回归通过，覆盖所列入口。失败判据为根次错配或检索精度不足。
- 范围　模型方法。逐项重建边界并检查零端块极限。扫描本身不保证没有漏根。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_research.py
```

<a id="tech-0016"></a>
### TECH-0016　逐阶判定印刷值

从物理条件和数值判据出发逐阶判定印刷值。已实现 · 隔离回放与自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为印刷 λ、阶次和绝对限 5×10⁻⁷。输出为逐阶相容、超差或未决。
- 调用 `src/spectral_window.py:judge`。源码见 [spectral_window.py](../../src/spectral_window.py)、[modal.py](../../src/modal.py)、[enclosure.py](../../src/enclosure.py)、[study.py](../../src/study.py)、[scientific.py](../../src/scientific.py)。
- 最小示例　[C1.json](../../inputs/C1.json)、[C2.json](../../inputs/C2.json)
- 验证　[test_numeric_window.py](../../tests/test_numeric_window.py)、[test_public_replay.py](../../tests/test_public_replay.py)、[test_scientific.py](../../tests/test_scientific.py)。run001 隔离复查表 1 选列 9/9，表 2 选列 9/15，保留六处超差和未定原因。失败判据为未决被计为通过或错阶匹配。
- 范围　模型方法。换论文时先冻结原表列、精度和舍入约定。印刷相容与连续梁 Ω 精度分开统计。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_numeric_window.py
```

<a id="tech-0017"></a>
### TECH-0017　复查均匀梁截断阶数

从物理条件和数值判据出发复查均匀梁截断阶数。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为位移最高幂、端参数与印刷区间。输出为各截断的区间根数分类。
- 调用 `src/series.py:scan`。源码见 [series.py](../../src/series.py)。
- 最小示例　[C3.json](../../inputs/C3.json)、[truncation.json](../../inputs/truncation.json)
- 验证　[test_demo_lock.py](../../tests/test_demo_lock.py)、[test_series_orders.py](../../tests/test_series_orders.py)。本次 test_demo_lock.py 回归通过，覆盖所列入口。失败判据为预期唯一根的区间无根或结论未决。
- 范围　run001 专项。区分项数与最高幂，独立指定截断约定。同一印刷窗相符不能识别作者算法。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_demo_lock.py
```

<a id="tech-0018"></a>
### TECH-0018　生成变截面梁有限级数

从物理条件和数值判据出发生成变截面梁有限级数。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为无量纲截面比、支承、轴力和最高幂。输出为按 z＝Ω² 升幂的特征多项式。
- 调用 `src/taylor.py:Expansion.determinants`。源码见 [taylor.py](../../src/taylor.py)、[degree.py](../../src/degree.py)、[cases.py](../../src/cases.py)。
- 最小示例　[DEG.json](../../inputs/DEG.json)
- 验证　[test_series_orders.py](../../tests/test_series_orders.py)。本次 test_series_orders.py 回归通过，覆盖所列入口。失败判据为与独立构造冲突或数值条件超出范围。
- 范围　模型方法。根据新系数与边界重建递推。只表示有限截断模型。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_series_orders.py
```

<a id="tech-0019"></a>
### TECH-0019　隔离正实根与检查搜索尾部

从物理条件和数值判据出发隔离正实根与检查搜索尾部。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为有理多项式、根数、窗口和位数。输出为互不重叠的根区间及尾部判定。
- 调用 `src/isolation.py:isolate`。源码见 [isolation.py](../../src/isolation.py)、[root_tail.py](../../src/root_tail.py)。
- 最小示例　[DEG_bounds.json](../../inputs/DEG_bounds.json)
- 验证　[test_tail.py](../../tests/test_tail.py)、[test_series_orders.py](../../tests/test_series_orders.py)。本次 test_tail.py 回归通过，覆盖所列入口。失败判据为聚簇仍未分开、目标阶不足或尾部未排除。
- 范围　模型方法。按阶次设置搜索上界与精度。仅限给定多项式，未决不可强行排序。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_tail.py
```

<a id="tech-0020"></a>
### TECH-0020　分派根簇加密

从物理条件和数值判据出发分派根簇加密。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为根隔离失败证据和加密限制。输出为仅对未决根簇追加的任务与回执。
- 调用 `src/cluster.py:schedule`。源码见 [cluster.py](../../src/cluster.py)、[isolation.py](../../src/isolation.py)。
- 最小示例　[C2_refine.json](../../inputs/C2_refine.json)、[cluster.json](../../inputs/replay/cluster.json)
- 验证　[test_cluster.py](../../tests/test_cluster.py)。本次 test_cluster.py 回归通过，覆盖所列入口。失败判据为已解决项重复领取或失败来源不明。
- 范围　run001 专项。声明哪些失败允许提高精度。提高精度未必能分开重根。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_cluster.py
```

<a id="tech-0021"></a>
### TECH-0021　复根圆盘计数

从物理条件和数值判据出发复根圆盘计数。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为有限特征式、复圆心和半径。输出为圆盘根数或未决。
- 调用 `src/disk.py:count`。源码见 [disk.py](../../src/disk.py)。
- 最小示例　[BAND_local.json](../../inputs/BAND_local.json)
- 验证　[test_physical_window.py](../../tests/test_physical_window.py)。本次 test_physical_window.py 回归通过，覆盖所列入口。失败判据为严格计数条件不满足。
- 范围　模型方法。单独选择圆盘并检查边界。只约束所选复圆盘。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_physical_window.py
```

<a id="tech-0022"></a>
### TECH-0022　连续梁 Ritz 频窗

从物理条件和数值判据出发连续梁 Ritz 频窗。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为无量纲梁模型、基底阶数、目标根序与单位。输出为λ 或 Ω 的同阶上下界。
- 调用 `src/ritz.py:certify`。源码见 [ritz.py](../../src/ritz.py)、[cases.py](../../src/cases.py)。
- 最小示例　[BAND_models.json](../../inputs/BAND_models.json)
- 验证　[test_research.py](../../tests/test_research.py)、[test_adaptive.py](../../tests/test_adaptive.py)。本次 test_research.py 回归通过，覆盖所列入口。失败判据为两端计数不能夹住目标阶。
- 范围　模型方法。验证正性与余项假设，逐级增加基底。模型系数误差不在数值界内。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_research.py
```

<a id="tech-0023"></a>
### TECH-0023　从模型映射到印刷表

从物理条件和数值判据出发从模型映射到印刷表。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为表号、组号、观测量及边界方案。输出为模型映射、原始值与逐组对照。
- 调用 `src/cases.py:cases`。源码见 [cases.py](../../src/cases.py)、[tabledata.py](../../src/tabledata.py)、[extended.py](../../src/extended.py)、[penalty.py](../../src/penalty.py)。
- 最小示例　[EXT.json](../../inputs/EXT.json)、[targets.json](../../inputs/targets.json)、[PEN.json](../../inputs/PEN.json)、[DEG_PEN.json](../../inputs/DEG_PEN.json)
- 验证　[test_series_orders.py](../../tests/test_series_orders.py)、[test_replication.py](../../tests/test_replication.py)。本次 test_series_orders.py 回归通过，覆盖所列入口。失败判据为缺行、单位错位或参数映射错误。
- 范围　run001 专项。按新论文逐表转录并独立复核参数。表 5 使用 Ω，其他表按各自协议。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_series_orders.py
```

<a id="tech-0024"></a>
### TECH-0024　物理上界筛查

从物理条件和数值判据出发物理上界筛查。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为正性条件、模态序号和无量纲梁参数。输出为变分上界及单侧排除证据。
- 调用 `src/band.py:bubble`。源码见 [band.py](../../src/band.py)。
- 最小示例　[BAND_models.json](../../inputs/BAND_models.json)
- 验证　[test_physical_window.py](../../tests/test_physical_window.py)。本次 test_physical_window.py 回归通过，覆盖所列入口。失败判据为候选超出上界或稳定性前提不满足。
- 范围　模型方法。换模型后重新证明试函数可容许性。未超出上界仍需同阶验证。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_physical_window.py
```

<a id="tech-0025"></a>
### TECH-0025　结合步间差与真误差窗停机

从物理条件和数值判据出发结合步间差与真误差窗停机。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为相邻 Ω、声明误差限和惯性计数。输出为按序列选择的候选及拒收原因。
- 调用 `src/guard.py:certify`。源码见 [guard.py](../../src/guard.py)、[guard_all.py](../../src/guard_all.py)、[screen.py](../../src/screen.py)、[ordercheck.py](../../src/ordercheck.py)。
- 最小示例　[CHANGE_guard.json](../../inputs/CHANGE_guard.json)、[guard.json](../../inputs/replay/guard.json)、[CHANGE_streak.json](../../inputs/CHANGE_streak.json)、[CHANGE_draw.json](../../inputs/CHANGE_draw.json)、[CHANGE_predict.json](../../inputs/CHANGE_predict.json)、[streak.json](../../inputs/reference/streak.json)
- 验证　[test_adaptive.py](../../tests/test_adaptive.py)。本次 test_adaptive.py 回归通过，覆盖所列入口。失败判据为候选越界或主元未决。
- 范围　模型方法。分别约定步间阈值与物理误差限。连续三次步差小也可能超差。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_adaptive.py
```

<a id="tech-0026"></a>
### TECH-0026　识别缺阶并换端重算

从物理条件和数值判据出发识别缺阶并换端重算。已实现 · 历史回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为锁定协议、158 组无量纲梁参数及缺阶清单。输出为首轮交付、失败记录和反向补算任务。
- 调用 `src/adaptive.py:schedule`。源码见 [adaptive.py](../../src/adaptive.py)、[adaptive_check.py](../../src/adaptive_check.py)、[guard.py](../../src/guard.py)、[receipt_checks.py](../../src/receipt_checks.py)。
- 最小示例　[CHANGE_auto.json](../../inputs/CHANGE_auto.json)、[BAND_models.json](../../inputs/BAND_models.json)、[CHANGE_blind.json](../../inputs/CHANGE_blind.json)
- 验证　[test_adaptive.py](../../tests/test_adaptive.py)、[test_receipt_checks.py](../../tests/test_receipt_checks.py)。run001 基线测试单阶缺失、拒收错误方向和不应补发的分支。失败判据为缺阶不全、误收同名错方向任务或输入摘要漂移。
- 范围　模型方法。新论文需重建范围和摘要，变参使用独立修订分支。本次只复测分支和输入，不宣称重算全部 562 阶。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_adaptive.py
```

<a id="tech-0027"></a>
### TECH-0027　重建收件与核对覆盖

从物理条件和数值判据出发重建收件与核对覆盖。已实现 · 历史回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为按模型、变体和阶次索引的参照窗。输出为模型与物理根序集合、逐项复核数据。
- 调用 `src/adaptive_check.py:reference`。源码见 [adaptive_check.py](../../src/adaptive_check.py)、[adaptive.py](../../src/adaptive.py)。
- 最小示例　[CHANGE_auto.json](../../inputs/CHANGE_auto.json)、[BAND_models.json](../../inputs/BAND_models.json)、[holdout.json](../../inputs/replay/holdout.json)、[bounds.json](../../inputs/reference/bounds.json)、[penalty.csv](../../inputs/reference/penalty.csv)、[known_primary.json](../../tests/fixtures/known_primary.json)
- 验证　[test_public_replay.py](../../tests/test_public_replay.py)、[test_adaptive.py](../../tests/test_adaptive.py)。run001 基线核对 562 个不同物理阶次及 68 个同模型别名。失败判据为缺阶、重复映射或非法区间。
- 范围　run001 专项。另存独立参照并在求解后加入。覆盖核对本身不能确认每个频率准确。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_public_replay.py
```

<a id="tech-0028"></a>
### TECH-0028　区分粗端和细端展开

从物理条件和数值判据出发区分粗端和细端展开。已实现 · 接口抽验 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为截面比、支承和端体参数。输出为变换后的物理模型及谱尺度。
- 调用 `src/reverse.py:reverse`。源码见 [reverse.py](../../src/reverse.py)、[late.py](../../src/late.py)、[taylor.py](../../src/taylor.py)。
- 最小示例　[REVERSE.json](../../inputs/REVERSE.json)、[LATE.json](../../inputs/LATE.json)
- 验证　[reverse.py](../../src/reverse.py)、[test_series_orders.py](../../tests/test_series_orders.py)。本次表 6 首组反向变换通过内部比例校验，尺度为 6/5。失败判据为端体质量或刚度缩放关系不成立。
- 范围　run001 专项。逐一验证反向变换和原标度。表 6 变换要求等比锥度且无轴力和地基。

```powershell
& $py -B -E -s -X utf8 -c "from src import reverse,degree; print(reverse.reverse(next(degree.models([6])))[1])"
```

<a id="tech-0029"></a>
### TECH-0029　用 Frobenius 级数独立夹根

从物理条件和数值判据出发用 Frobenius 级数独立夹根。已实现 · 接口抽验 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为表 6 截面比 2、端质量与惯量。输出为前三个变号候选有理区间。
- 调用 `src/frobenius.py:brackets`。源码见 [frobenius.py](../../src/frobenius.py)。
- 最小示例　[BAND_models.json](../../inputs/BAND_models.json)
- 验证　[frobenius.py](../../src/frobenius.py)、[test_research.py](../../tests/test_research.py)。本次示例 m＝1/5、j＝0，得到三个分离的变号区间。失败判据为不足三个分离区间。
- 范围　run001 专项。新截面需另推级数和余项。另需独立计数排除间隙漏根。

```powershell
& $py -B -E -s -X utf8 -c "from fractions import Fraction as Q; from src.frobenius import brackets; print(brackets(Q(1,5),Q(0)))"
```

<a id="tech-0030"></a>
### TECH-0030　跟踪有限根序跳变

为区分不同模型解释而跟踪有限根序跳变。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为人工扰动的质量比、有限截断和候选区间。输出为临界比区间、根序和换端复核。
- 调用 `src/fold.py:critical`。源码见 [fold.py](../../src/fold.py)、[origin.py](../../src/origin.py)、[origin_precision.py](../../src/origin_precision.py)。
- 最小示例　[CHANGE_origin.json](../../inputs/CHANGE_origin.json)、[origin.json](../../inputs/replay/origin.json)、[CHANGE_sample.json](../../inputs/CHANGE_sample.json)
- 验证　[test_origin.py](../../tests/test_origin.py)。本次 test_origin.py 回归通过，覆盖所列入口。失败判据为候选根序或窗口无法确认。
- 范围　run001 专项。重建质量参数族及临界条件。117 次幂试验源自表 8 人工扰动。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_origin.py
```

<a id="tech-0031"></a>
### TECH-0031　辨别谱碰撞与连续模态

为区分不同模型解释而辨别谱碰撞与连续模态。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为低阶有限多项式与无量纲端质量。输出为临界参数及碰撞判别。
- 调用 `src/collision.py:critical`。源码见 [collision.py](../../src/collision.py)、[root_tail.py](../../src/root_tail.py)。
- 最小示例　[C2_collision.json](../../inputs/C2_collision.json)
- 验证　[test_tail.py](../../tests/test_tail.py)。本次 test_tail.py 回归通过，覆盖所列入口。失败判据为根间隙或独立连续界不支持判别。
- 范围　run001 专项。重新建立连续模型对照。低阶碰撞不能外推为实际连续谱。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_tail.py
```

<a id="tech-0032"></a>
### TECH-0032　比较停机和报告滞后

为区分不同模型解释而比较停机和报告滞后。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为逐阶区间、阈值和报告位置。输出为可行阈值带与停止标签。
- 调用 `src/latency.py:bands`。源码见 [latency.py](../../src/latency.py)、[lag_transfer.py](../../src/lag_transfer.py)、[joint.py](../../src/joint.py)。
- 最小示例　[C2_latency.json](../../inputs/C2_latency.json)、[C2_transfer.json](../../inputs/C2_transfer.json)、[JOINT.json](../../inputs/JOINT.json)
- 验证　[test_latency.py](../../tests/test_latency.py)、[test_joint.py](../../tests/test_joint.py)。本次 test_latency.py 回归通过，覆盖所列入口。失败判据为区间不相交、缺阶或标签冲突。
- 范围　run001 专项。先定义首停与返回位置再留出其他表验证。事后拟合不证明历史停机程序。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_latency.py
```

<a id="tech-0033"></a>
### TECH-0033　构造停机规则判别工况

为区分不同模型解释而构造停机规则判别工况。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为无量纲频谱、候选首停规则及质量比。输出为规则预测与可区分条件。
- 调用 `src/probe_lag.py:stop`。源码见 [probe_lag.py](../../src/probe_lag.py)、[ordercheck.py](../../src/ordercheck.py)。
- 最小示例　[C2_probe.json](../../inputs/C2_probe.json)、[probe_lag.json](../../inputs/replay/probe_lag.json)
- 验证　[test_probe_lag.py](../../tests/test_probe_lag.py)。本次 test_probe_lag.py 回归通过，覆盖所列入口。失败判据为预测区间重叠或对输入精度不稳。
- 范围　run001 专项。保留与原表独立的判别参数。缺作者逐阶记录，不能据此作因果归因。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_probe_lag.py
```

<a id="tech-0034"></a>
### TECH-0034　检验共同支承假设

为区分不同模型解释而检验共同支承假设。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为表中两个频率区间与支承参数域。输出为共同支承可行性及局部边界。
- 调用 `src/pair.py:exclude`。源码见 [pair.py](../../src/pair.py)、[flexwindow.py](../../src/flexwindow.py)、[joint.py](../../src/joint.py)。
- 最小示例　[C2_pair.json](../../inputs/C2_pair.json)、[JOINT_range.json](../../inputs/JOINT_range.json)、[pair.json](../../inputs/replay/pair.json)
- 验证　[test_pair.py](../../tests/test_pair.py)、[test_joint.py](../../tests/test_joint.py)。本次 test_pair.py 回归通过，覆盖所列入口。失败判据为区间符号或覆盖无法确认。
- 范围　run001 专项。重建支承方程及搜索域。局部区间的结论不能推广到所有支承。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_pair.py
```

<a id="tech-0035"></a>
### TECH-0035　检查端惯性候选

为区分不同模型解释而检查端惯性候选。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为端质量矩阵、阶次和印刷 λ。输出为正定条件与惯性计数结论。
- 调用 `src/inertial.py:check_window`。源码见 [inertial.py](../../src/inertial.py)。
- 最小示例　[C2.json](../../inputs/C2.json)
- 验证　[test_certificates.py](../../tests/test_certificates.py)。本次 test_certificates.py 回归通过，覆盖所列入口。失败判据为非半正定矩阵、主元未决或舍入不符。
- 范围　run001 专项。用新的端体动能重建矩阵。只验证给定候选。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_certificates.py
```

<a id="tech-0036"></a>
### TECH-0036　核验楔形梁振型残差

为区分不同模型解释而核验楔形梁振型残差。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为归一化位移、端斜率和 Ω。输出为级数余项、边界残差与敏感度。
- 调用 `src/shape_tail.py:solve`。源码见 [shape_tail.py](../../src/shape_tail.py)、[shape.py](../../src/shape.py)、[wedge.py](../../src/wedge.py)。
- 最小示例　[SHAPE.json](../../inputs/SHAPE.json)、[wedge_print.json](../../inputs/reference/wedge_print.json)
- 验证　[test_numeric_window.py](../../tests/test_numeric_window.py)、[test_series_orders.py](../../tests/test_series_orders.py)。本次 test_numeric_window.py 回归通过，覆盖所列入口。失败判据为残差区间排除零或余项超限。
- 范围　run001 专项。换边界后重建初值与归一化。文中楔形示例与表 8 需分开。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_numeric_window.py
```

<a id="tech-0037"></a>
### TECH-0037　估计振型一致性

为区分不同模型解释而估计振型一致性。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为印刷振型多项式、弱式和谱隙。输出为模态夹角和相关性界。
- 调用 `src/mac.py:loss`。源码见 [mac.py](../../src/mac.py)、[wedge.py](../../src/wedge.py)。
- 最小示例　[MAC.json](../../inputs/MAC.json)
- 验证　[test_mac.py](../../tests/test_mac.py)。本次回归核验弱式、相关性尺度不变性和印刷舍入界。失败判据为无有效谱隙或能量界。
- 范围　模型方法。按质量内积与独立谱隙重算。单一相关性不能验证完整模型。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_mac.py
```

<a id="tech-0038"></a>
### TECH-0038　有理区间显示与舍入

为区分不同模型解释而有理区间显示与舍入。已实现 · 回归实测 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为非负有理上下界和显示位数。输出为可确定的小数位和争议标记。
- 调用 `src/display.py:confirmed`。源码见 [display.py](../../src/display.py)、[display_audit.py](../../src/display_audit.py)、[origin_precision.py](../../src/origin_precision.py)。
- 最小示例　[C2.json](../../inputs/C2.json)
- 验证　[test_display.py](../../tests/test_display.py)。本次 test_display.py 回归通过，覆盖所列入口。失败判据为区间跨越舍入分界。
- 范围　模型方法。先声明位数与半末位规则。显示值不可代替原始区间。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_display.py
```

<a id="tech-0039"></a>
### TECH-0039　从图框标定网格

沿论文图表的读数和参数从图框标定网格。已实现 · 接口抽验 · 可按条件复用 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为图元坐标 pt、图框和来源摘要。输出为grid.csv 和投影标定残差。
- 调用 `src/digitize.py:digitize`。源码见 [digitize.py](../../src/digitize.py)、[plotcheck.py](../../src/plotcheck.py)。
- 最小示例　[P01.json](../../inputs/P01.json)、[plot_points.json](../../inputs/plot_points.json)
- 验证　[digitize.py](../../src/digitize.py)、[test_field_decisions.py](../../tests/test_field_decisions.py)。本次六组图框均通过半点残差检验。失败判据为来源不符或框线残差超过半点。
- 范围　模型方法。换图需重新取得可使用的顶点与轴锚点。原文核读和图元提取仍需外部步骤。

```powershell
& $py -B -E -s -X utf8 -m src.digitize --save ("runs/grid-" + [guid]::NewGuid().ToString("N"))
```

<a id="tech-0040"></a>
### TECH-0040　复算图 6 对数轴假设

沿论文图表的读数和参数复算图 6 对数轴假设。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为刻度号、无量纲弹簧参数和网格映射。输出为修订坐标与新边缘点。
- 调用 `src/newedge.py:axes`。源码见 [newedge.py](../../src/newedge.py)、[shift.py](../../src/shift.py)、[surface.py](../../src/surface.py)。
- 最小示例　[FIG.json](../../inputs/FIG.json)、[FIG_shift.json](../../inputs/FIG_shift.json)、[FIG_v2.json](../../inputs/FIG_v2.json)
- 验证　[test_field_decisions.py](../../tests/test_field_decisions.py)。本次 test_field_decisions.py 回归通过，覆盖所列入口。失败判据为端点越界、重复计算或原网格证据失配。
- 范围　run001 专项。保留原判，再独立校验刻痕。未标端点属推断，完整分析需先生成对应队列。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_field_decisions.py
```

<a id="tech-0041"></a>
### TECH-0041　核对网格上的变化方向

沿论文图表的读数和参数核对网格上的变化方向。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为整数网格、特征值区间和惯性签名。输出为共享顶点和有限差分方向。
- 调用 `src/fieldcheck.py:parse`。源码见 [fieldcheck.py](../../src/fieldcheck.py)、[surface.py](../../src/surface.py)。
- 最小示例　[FIG_grid.json](../../inputs/FIG_grid.json)
- 验证　[test_field_decisions.py](../../tests/test_field_decisions.py)。本次 test_field_decisions.py 回归通过，覆盖所列入口。失败判据为签名无效或区间重叠导致方向未决。
- 范围　run001 专项。先声明步长、坐标约定与预期方向。网格方向不证明域内处处单调。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_field_decisions.py
```

<a id="tech-0042"></a>
### TECH-0042　图 4 参数反演与半径边界

沿论文图表的读数和参数图 4 参数反演与半径边界。已实现 · 接口抽验 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为读图区间、轴力和端质量。输出为候选参数集与弱式界。
- 调用 `src/inverse.py:case`。源码见 [inverse.py](../../src/inverse.py)、[radiuscheck.py](../../src/radiuscheck.py)、[nodal.py](../../src/nodal.py)。
- 最小示例　[INV.json](../../inputs/INV.json)、[NODE.json](../../inputs/NODE.json)
- 验证　[inverse.py](../../src/inverse.py)、[test_certificates.py](../../tests/test_certificates.py)。本次只核查零载模型构造和有理矩阵子程序，未重跑全域反演。失败判据为消元块非正定或采样点不全。
- 范围　run001 专项。重新验证消元条件并冻结观测误差。图 4 的特定支承和正拉力假设。

```powershell
& $py -B -E -s -X utf8 -c "from src.inverse import case; print(case(0,0))"
```

<a id="tech-0043"></a>
### TECH-0043　打包和离线核验

在交付前打包和离线核验。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为单个任务目录和已登记证据。输出为载荷清单、校验结论与交付包。
- 调用 `src/bundle.py:audit`。源码见 [bundle.py](../../src/bundle.py)、[brief.py](../../src/brief.py)。
- 最小示例　[B01.json](../../inputs/B01.json)
- 验证　[test_flow.py](../../tests/test_flow.py)、[test_ledger.py](../../tests/test_ledger.py)、[test_mission.py](../../tests/test_mission.py)、[test_field_intake.py](../../tests/test_field_intake.py)。合成场签收后导出并审计。另核输入换版时的当前可见性。失败判据为路径越界、摘要不符或出现未登记证据。
- 范围　通用流程。先核实所有输入和允许分发范围。场任务按原版本带入绑定和终态记录。包内一致性不认证签发者。仍须独立保密审查。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_field_intake
```

<a id="tech-0044"></a>
### TECH-0044　锁定复跑协议及原始字节

在交付前锁定复跑协议及原始字节。已实现 · 隔离回放与自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为模型与协议文件、已登记的 SHA-256。输出为冻结输入或版本不符异常。
- 调用 `src/replay_inputs.py:load`。源码见 [replay_inputs.py](../../src/replay_inputs.py)、[regression.py](../../src/regression.py)、[reproduce.py](../../src/reproduce.py)。
- 最小示例　[decisions.json](../../inputs/decisions.json)、[cluster.json](../../inputs/replay/cluster.json)、[guard.json](../../inputs/replay/guard.json)、[holdout.json](../../inputs/replay/holdout.json)、[origin.json](../../inputs/replay/origin.json)、[pair.json](../../inputs/replay/pair.json)、[probe_lag.json](../../inputs/replay/probe_lag.json)
- 验证　[test_public_replay.py](../../tests/test_public_replay.py)、[test_demo_lock.py](../../tests/test_demo_lock.py)、[test_replication.py](../../tests/test_replication.py)。隔离回放核查输入锁，test_public_replay 四项均通过。失败判据为更换协议和清单后仍被接受。
- 范围　通用流程。登记新基线并保留可信仓库版本。摘要依赖代码和初始基线可信。

```powershell
& $py -B -E -s -X utf8 -m unittest discover -s tests -p test_public_replay.py
```

<a id="tech-0045"></a>
### TECH-0045　运行离线演示与报告

在交付前运行离线演示与报告。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为工程基准、论文选列与冻结断言。输出为新批次摘要、对照结果和离线页面。
- 调用 `src/demo.py:run_demo`。源码见 [demo.py](../../src/demo.py)、[summary_view.py](../../src/summary_view.py)、[regression.py](../../src/regression.py)、[edition.py](../../src/edition.py)、[cli.py](../../src/cli.py)、[RUN_DEMO.cmd](../../RUN_DEMO.cmd)。
- 最小示例　[B01.json](../../inputs/B01.json)、[B02.json](../../inputs/B02.json)、[C1.json](../../inputs/C1.json)、[C2.json](../../inputs/C2.json)、[C3.json](../../inputs/C3.json)
- 验证　[test_summary_view.py](../../tests/test_summary_view.py)、[test_demo_lock.py](../../tests/test_demo_lock.py)。本次演示保留受控失败与表 2 超差。失败判据为初次故障消失、比较状态变动或恢复失败。
- 范围　run001 专项。为新模型添加最小输入与逐项断言。包含随机新工况，目录和耗时会变。

```powershell
& $py -B -E -s -X utf8 -m src.cli demo
```

<a id="tech-0046"></a>
### TECH-0046　从主张追到公开证据

在交付前从主张追到公开证据。已实现 · 历史回归与登记核对 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为主张清单、文件摘要和相对链接。输出为可查验的证据链及断链报告。
- 调用 `src/catalog.py:verify`。源码见 [catalog.py](../../src/catalog.py)、[offline.py](../../src/offline.py)、[edition.py](../../src/edition.py)。
- 最小示例　[P01.json](../../inputs/P01.json)、[claims.json](../../reports/run001/claims.json)
- 验证　[test_public_replay.py](../../tests/test_public_replay.py)、[test_certificates.py](../../tests/test_certificates.py)。run001 历史核对公开主张和断链负例。EC001 更改实现后按对应版本复核主张映射。失败判据为缺失记录、摘要错位、失效锚点或活动内容。
- 范围　通用流程。为每项主张写清缺失证据及范围。静态检查不代表浏览器渲染通过。

```powershell
& $py -B -E -s -X utf8 -m src.offline
```

<a id="tech-0047"></a>
### TECH-0047　验证单点扰动与失败判据

在交付前验证单点扰动与失败判据。已实现 · 隔离回放与自检 · 固定案例 · 公开

- 来源　项目自研，run001，EC001 修订。维护者 Izsha-001。
- 输入为新生成摘要和临时改动的一阶参考值。输出为单阶异常、调查建议及签收位置。
- 调用 `tools/check_public.py:probe`。源码见 [check_public.py](../../tools/check_public.py)、[study.py](../../src/study.py)、[scientific.py](../../src/scientific.py)。
- 最小示例　[C1.json](../../inputs/C1.json)、[checks.json](../../reports/run001/checks.json)
- 验证　[check_public.py](../../tools/check_public.py)、[test_public_replay.py](../../tests/test_public_replay.py)、[test_scientific.py](../../tests/test_scientific.py)。单改一阶参照，计算读数不变且唯一异常仍保留。调查先查参照与转录版本。失败判据为漏报、多报、改动计算读数，或在无独立证据时归因于数值截断。
- 范围　run001 专项。替换观测对象后重新设计负对照。只测试明确的比较规则。

```powershell
& $py -B -E -s -X utf8 tools/check_public.py $summary --probe
```

<a id="tech-0048"></a>
### TECH-0048　由复跑摘要生成公开报告

在交付前由复跑摘要生成公开报告。已实现 · 回归实测 · 固定案例 · 公开

- 来源　项目自研，run001。维护者 Izsha-001。
- 输入为已核验摘要、研究编号和公开输入。输出为Markdown、离线 HTML 及证据索引。
- 调用 `tools/render_report.py:main`。源码见 [render_report.py](../../tools/render_report.py)、[edition.py](../../src/edition.py)。
- 最小示例　[C1.json](../../inputs/C1.json)、[C2.json](../../inputs/C2.json)、[checks.json](../../reports/run001/checks.json)
- 验证　[render_report.py](../../tools/render_report.py)。本次按新批次核查五个文件的内容。失败判据为摘要未核验、断链或主张与输入不符。
- 范围　run001 专项。更换模板中的来源、表号和协议。历史研究结论需人工核对出处。

```powershell
& $py -B -E -s -X utf8 tools/render_report.py $summary
```

<a id="tech-0049"></a>
### TECH-0049　核对技术登记与变更

在交付前核对技术登记与变更。已实现 · 目录自检 · 可按条件复用 · 公开

- 来源　项目自研，run001，EC001 与 EC002 修订。维护者 Izsha-001。
- 输入为技术记录、已分配编号上限、保留号段、角色、项目 Skill、实现、测试及示例。输出为漏登记、路径与内容一致性检查。
- 调用 `tools/check_registry.py:check`。源码见 [check_registry.py](../../tools/check_registry.py)。
- 最小示例　[izsha.toml](../../.codex/agents/izsha.toml)、[evolution_chamber.toml](../../.codex/agents/evolution_chamber.toml)
- 验证　[check_registry.py](../../tools/check_registry.py)、[test_registry_scope.py](../../tests/test_registry_scope.py)。静态检查覆盖稳定编号、退役替代关系、角色、源码、技能文件、示例和本地链接。失败判据为漏登记、未知 Skill 文件、编号重复或丢失、占用保留号、退役替代无效、摘要不符或断链。
- 范围　通用流程。新能力分配未占用的下一编号并同步 issued_through，退役保留原号，替代项须为有效条目或 null。角色配置检查不验证宿主加载。摘要用于一致性核对，无法认证发布者或科研结论。

```powershell
& $py -B -E -s -X utf8 tools/check_registry.py
```

<a id="tech-0050"></a>
### TECH-0050　重建有限特征式并数根

从独立计算路径重建有限特征式并数根。已实现 · 接口抽验 · 可按条件复用 · 公开

- 来源　run001 第八审数值算法移植，公开版自行回归。维护者 Izsha-001。
- 输入为表 1 首组端参数、位移最高幂 30 和 λ 窗口。输出为z＝λ⁴ 的有理多项式、前缀和窗内根数。
- 调用 `tools/technology_verifier.py:series`。源码见 [technology_verifier.py](../../tools/technology_verifier.py)。
- 最小示例　[C1.json](../../inputs/C1.json)
- 验证　[technology_verifier.py](../../tools/technology_verifier.py)。本次原窗只有一根，人工上移 0.0001 后无根。失败判据为前方仍有根、窗口边界为根或窗内根数偏离 1。
- 范围　模型方法。换模型需重新推导状态方程和端部条件。历史第八审算法移植，此次为首阶自检。

```powershell
& $py -B -E -s -X utf8 tools/technology_verifier.py
```

<a id="tech-0051"></a>
### TECH-0051　用分段余项界核对连续根序

从独立计算路径用分段余项界核对连续根序。已实现 · 接口抽验 · 可按条件复用 · 公开

- 来源　run001 第八审数值算法移植，公开版自行回归。维护者 Izsha-001。
- 输入为正截面、非负地基、无量纲 z 和分段试函数。输出为有理余项界修正后的上下惯性计数。
- 调用 `tools/technology_verifier.py:pairtest`。源码见 [technology_verifier.py](../../tools/technology_verifier.py)。
- 最小示例　[C1.json](../../inputs/C1.json)
- 验证　[technology_verifier.py](../../tools/technology_verifier.py)。本次原窗两端计数为 0、1，两套界一致，扰动后均为 1。失败判据为试函数端迹不符、零主元或夹界计数不一致。
- 范围　模型方法。核对正性、能量型和边界后再选择试点。仅复查一个已知频窗，不继承历史版本的独立签收。

```powershell
& $py -B -E -s -X utf8 tools/technology_verifier.py
```

<a id="tech-0052"></a>
### TECH-0052　证明人工质量族第五阶上界

从独立计算路径证明人工质量族第五阶上界。已实现 · 接口抽验 · 固定案例 · 公开

- 来源　run001 第八审数值算法移植，公开版自行回归。维护者 Izsha-001。
- 输入为表 8 人工扰动模型，μ 在 0.6671 到 0.9173。输出为多项式试空间中第五阶 λ 小于 13.2 的证据。
- 调用 `tools/technology_verifier.py:captest`。源码见 [technology_verifier.py](../../tools/technology_verifier.py)。
- 最小示例　[CHANGE_sample.json](../../inputs/CHANGE_sample.json)
- 验证　[technology_verifier.py](../../tools/technology_verifier.py)。本次九次试多项式已得到五个负主元。失败判据为未找到五个负主元或质量族不符。
- 范围　run001 专项。换几何与支承需重建试空间和质量单调性。只适用于此人工质量族，不能归于论文原工况。

```powershell
& $py -B -E -s -X utf8 tools/technology_verifier.py
```

<a id="tech-0125"></a>
### TECH-0125　区分交付、稳定性与数值相容

对同一观测量分别记录执行、收件、稳定性、相容性和证据支持范围。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，EC001。维护者 Izsha-001。
- 输入为预测与参照、共同单位、容差和扰动范围。相对容差用比例，绝对容差沿观测量单位。输出为中心值、误差区间、状态、证据范围和下一项核查，原因可保持未定。
- 调用 `src/scientific.py:assess`。源码见 [scientific.py](../../src/scientific.py)、[study.py](../../src/study.py)。
- 最小示例　[science.md](../../docs/evolution/EC001/science.md)
- 验证　[test_scientific.py](../../tests/test_scientific.py)、[test_public_replay.py](../../tests/test_public_replay.py)。8 项合成自检通过，包括闭边界、零分母、缺证据、同表拟合和求积冲突。失败判据为把缺证据写成相容、把跨线区间写成确定，或用同表拟合替代独立判断。
- 范围　同量纲、同定义的单点比较。另有 spectral_assessment 用于逐阶复核。先声明参照分母、阈值和来源。quadrature_check 按同一单位核对两档求积读数。调用者独立提供可信度、稳定性和证据类型。两档一致不证明积分已收敛。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_scientific
```

<a id="tech-0126"></a>
### TECH-0126　绑定场导出与工单尝试

核对生产前登记和本次完成记录，拒收同规模错件并保留缺证据状态。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，EC001。维护者 Izsha-001。
- 输入为field_plan、活动工单、原始与转换输入字节、成功终态、独立点参照和结果字节，单位由各分量约定。输出为签收记录，证据不足抛出 Unverified，其他内容冲突抛出 ValueError。
- 调用 `src/field_intake.py:receive`。源码见 [field_intake.py](../../src/field_intake.py)、[hatchery.py](../../src/hatchery.py)、[receipt_checks.py](../../src/receipt_checks.py)、[bundle.py](../../src/bundle.py)、[field_identity.py](../../src/field_identity.py)。
- 最小示例　[ec001.py](../../tools/ec001.py)
- 验证　[test_field_intake.py](../../tests/test_field_intake.py)。6 项收件测试通过，包括改名、同规模错件、并发重复交付、恢复和归档。失败判据为缺少终态、不同结果、过期尝试或绕开必检规则后仍获得当前签收。
- 范围　field_export_v1 任务，计划指定 field_v1，文件系统须支持硬链接。先 prepare，再由可信生产方 complete，移交后 receive。先捕获 Unverified，再处理其父类 ValueError。受信记录须独立保护。摘要不认证生产方，收件时不能倒填历史凭据。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_field_intake.DeliveryTests
```

<a id="tech-0127"></a>
### TECH-0127　按位置核验场值和分量

用独立场参照核对单元、局部点、分量和数值，允许整行合法重排。已实现 · 合成样本自检 · 可按条件复用 · 公开

- 来源　项目自研，EC001。维护者 Izsha-001。
- 输入为单元族、部件、步、帧、点坐标、编号双射、分量与单位、独立参考行和导出行。输出为比较行数、首个错位键、错配数、不可辨数和数值一致性，enforce 负责拦截。
- 调用 `src/field_identity.py:compare_field`。源码见 [field_identity.py](../../src/field_identity.py)、[field_intake.py](../../src/field_intake.py)。
- 最小示例　[ec001.py](../../tools/ec001.py)
- 验证　[test_field_intake.py](../../tests/test_field_intake.py)。5 项位置测试通过，含双射、单点单元、局部交换、同值平台与畸形输入。失败判据为拒绝合法重排，放行错位、缺点、重号或错分量，或将同值平台当作身份已证。
- 范围　每个单元族一个同构数据块。键和坐标精确匹配，分量绝对差限为 atol + rtol × 参考绝对值。分别声明物理点与导出编号映射。atol 用对应数值单位，rtol 无量纲。同一块采用相同容差参数。没有独立点参照或多个位置同样匹配时身份待证。诊断本身不签收。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_field_intake.IdentityTests
```

<a id="tech-0128"></a>
### TECH-0128　复跑合成场交接与换版

在新目录串联错件拒收、合法签收、旧版数值判定、输入换版和账本核查。已实现 · 合成样本自检 · 交接示例 · 公开

- 来源　项目自研，EC001。维护者 Izsha-001。
- 输入为内置的两点合成场，分量为 MPa，边载从 3 N 改为 4 N，可用 --out 指定不存在的目录。输出为decision.json、before.json 和 after.json，保留原始工单与签收位置。
- 调用 `tools/ec001.py:run`。源码见 [ec001.py](../../tools/ec001.py)、[field_intake.py](../../src/field_intake.py)、[field_identity.py](../../src/field_identity.py)、[scientific.py](../../src/scientific.py)、[hatchery.py](../../src/hatchery.py)、[ledger.py](../../src/ledger.py)。
- 最小示例　[ec001.py](../../tools/ec001.py)
- 验证　[test_field_intake.py](../../tests/test_field_intake.py)、[test_invalidation.py](../../tests/test_invalidation.py)、[test_scientific.py](../../tests/test_scientific.py)。错件被拒，峰值与 9 MPa 的绝对差在 0.001 MPa 内，换版后为 ready 且当前结果为空。失败判据为错件写入、正常件失败、换版后仍返回旧结果，或回放出现错误。
- 范围　无求解器的交接示例，同一进程扮演不同角色。以 specimen 的结构替换为本案例计划、独立见证和预定判据。实际生产须分开控制证据。不证明独立签发或新载荷下的物理结果，旧判定只对应 v1。

```powershell
& $py -I -B -X utf8 tools/ec001.py
```

<a id="tech-0129"></a>
### TECH-0129　核对悬臂梁低载反例

在同一构形上比较两个反算载荷与给定参照，复生成双语低载图。已实现 · 冻结观测复算及负例 · 低载示例 · 公开

- 来源　项目自研，run003 P04 观测与 EC002 离线小例。维护者 Izsha-001。
- 输入为19 个冻结构形，含端角（rad）、无量纲载荷 q、水平投影 X 与竖向挠度 Y。输出为两项带符号的相对误差（%）与双语 SVG 核对结果，--write 另行覆盖两张图。
- 调用 `tools/low_load.py:replay`。源码见 [low_load.py](../../tools/low_load.py)。
- 最小示例　[low-load.csv](../../inputs/low-load.csv)、[run003.md](../../docs/case-studies/run003.md)、[run003.zh-CN.md](../../docs/case-studies/run003.zh-CN.md)、[low-load.svg](../../docs/figures/low-load.svg)、[low-load.zh-CN.svg](../../docs/figures/low-load.zh-CN.svg)
- 验证　[test_low_load.py](../../tests/test_low_load.py)。端角 5° 时两式分别高估 0.405034% 和 0.432191%，7 项测试通过。失败判据为输入字节或位置异常、反例缺失、任一误差绝对值未超过 0.4% 或图文失配。
- 范围　同一悬臂构形的非零载荷，用已存观测检验连续外推。复用时另行确定变量、定义域、相对误差分母和取位规则，重建样本及独立校验值。不重求平衡、不重核整张表、不估计全域最大值。

```powershell
& $py -I -B -X utf8 tools/low_load.py
```

<a id="tech-0130"></a>
### TECH-0130　检索带证据的项目经验

核对公开记录及依赖，按阶段和问题查询，标明适用域、禁用条件与证据漂移。已实现 · 检索与反例测试 · 按条件检索 · 公开

- 来源　项目自研，EC002。维护者 Izsha-001。
- 输入为项目经验库、技术目录中有效的 TECH 编号、公开证据、阶段、视图和检索词。单位沿用各条记录。输出为JSON 格式的命中、限制、证据与回执。冻结前只给固定空响应。
- 调用 `.agents/skills/vericae-evolution/scripts/experience.py:catalogue`。源码见 [experience.py](../../.agents/skills/vericae-evolution/scripts/experience.py)、[experience.json](../../docs/evolution/experience.json)、[SKILL.md](../../.agents/skills/vericae-evolution/SKILL.md)、[openai.yaml](../../.agents/skills/vericae-evolution/agents/openai.yaml)。
- 最小示例　[usage.md](../../docs/evolution/usage.md)、[README.md](../../docs/evolution/README.md)、[AGENTS.md](../../AGENTS.md)、[paper-start.md](../../docs/maintenance/paper-start.md)、[izsha.md](../../docs/maintenance/izsha.md)
- 验证　[test_experience.py](../../tests/test_experience.py)、[test_experience_examples.py](../../tests/test_experience_examples.py)。15 条记录中 8 条有限适用、7 条提示，公开中英文检索、盲测固定响应、冲突及失效传播均有测试。失败判据为证据漂移未降级、关系错误未拒绝、盲测泄露普通内容或只读查询写入文件。
- 范围　逻辑隔离下的公开检索。需按原证据区分有限适用与待核提示。新条目补来源和正常对照，按版本指明前提、撤回条件与依赖，发布前执行 check。匹配不判断单位或上下文。命中不授权采用、发布或接触隔离材料，宿主自动发现另验。

```powershell
& $py -I -B -X utf8 .agents/skills/vericae-evolution/scripts/experience.py query --stage release -- "发布前如何核对撤回？"
```

<a id="tech-0131"></a>
### TECH-0131　留存和撤回待审经验

在显式指定的独立私有目录记录候选、审阅与撤回事件，按原字段区分重试与新提交。已实现 · 私有事件演练 · 按条件记录 · 公开

- 来源　项目自研，EC002。维护者 Izsha-001。
- 输入为克隆外的受控绝对目录、九个非空文本字段或已有候选 ID 与事件依据。物理量与单位按原文保留。输出为私有追加事件、候选标识、是否新建和当前状态。示例仅在临时目录写演练件。
- 调用 `.agents/skills/vericae-evolution/scripts/experience.py:record_event`。源码见 [experience.py](../../.agents/skills/vericae-evolution/scripts/experience.py)。
- 最小示例　[usage.md](../../docs/evolution/usage.md)
- 验证　[test_experience.py](../../tests/test_experience.py)。临时目录演练覆盖重复提交、原始单位差异、历史格式兼容、审阅和撤回。失败判据为不同单位被合并、相同重试重写、撤回后仍返回、无效或库内路径获准。
- 范围　单一写入者管理的私有待审单，不改公开经验库。在已授权的独立目录使用 submit、review 和 withdraw，保留初判与撤回理由。旧格式摘要不能认证原拼写，工具不核实身份、不代签或改变科研判据。

```powershell
& $py -B -E -s -X utf8 -m unittest tests.test_experience.Private.test_append_only_lifecycle
```
