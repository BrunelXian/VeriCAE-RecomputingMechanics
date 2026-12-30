# VeriCAE · Recomputing Mechanics

**智能体主导的计算力学复算与验证** · [English](README.md)

[![三篇新研究](docs/figures/nav-studies.zh-CN.svg)](docs/case-studies/run003.zh-CN.md) [![孔板研究](docs/figures/nav-plate.zh-CN.svg)](docs/case-studies/plate.zh-CN.md) [![梁频数据](docs/figures/nav-beam.zh-CN.svg)](reports/run001/frequencies.csv) [![本地复跑](docs/figures/nav-reproduce.zh-CN.svg)](#本地复跑)

## 所有表点都达标，表点之间还会超限吗？

**会。** 用悬臂梁的变形反推载荷，两式在表内 16 个正载点的误差均未超过 0.4%。但在表中未列的端角 **5°** 处，水平投影式高估了 **0.405034%**，竖向挠度式高估了 **0.432191%**。

[![低载段检验。在首个正载表点之前，水平式和竖向式在端角 5° 时均越过 0.4% 虚线。](docs/figures/low-load.zh-CN.svg)](docs/figures/low-load.zh-CN.svg)

*零载时相对误差无定义。原文结合表格讨论精度。我们检验这项表内观察能否推广到首个正载表点以下。* [P04 · 复算 5° 反例](docs/case-studies/run003.zh-CN.md#p04)

**另两项比较** · [P03 · 中心裂纹](docs/case-studies/run003.zh-CN.md#p03)的七项应力强度因子有两项落在印刷取位窗内。[P05 · 移动前沿](docs/case-studies/run003.zh-CN.md#p05)紧贴相似解，但 32 项都未落入 VSG-FEM 的印刷取位窗。

## 仿真越接近论文，就越可靠吗？

揭盲后复查同一块含孔板，三角形单元（CST）算出的应力集中系数与印刷值相差约 0.25%，加密四边形单元（Q8）相差约 2.02%。改用同一理想化模型的连续解估计作参照，**排名反转了**。

[![在孔径比 0.7 下，CST 和 Q8 对印刷值的偏差分别为 0.24949% 和 2.01834%，对连续解估计的偏差分别为 2.21301% 和 0.01018%。](docs/figures/plate-ranking.zh-CN.svg)](docs/figures/plate-ranking.zh-CN.svg)

*两种网格采用相同的双对称端面牵引条件。网格与应力恢复方法均有变化，无法把排名反转单独归因于单元阶次。* [孔板研究与计算依据](docs/case-studies/plate.zh-CN.md)

**首轮预测得到部分支持。** 建模智能体在看到七个参考值前冻结了预测。六项通过 2% 筛查，联合扰动预测值和印刷值后仍有五项稳定相容。改变端部约束也能改变判定，原作者的具体约束仍未知。

## 六项梁频率偏差仍未解释

针对带端部刚体的均匀悬臂梁，智能体重建振动模型，按模态逐项核对所选的 *Present* 列。原文核读者看过目标值。

[![24 项无量纲频率中，表 1 的 9 项均在印刷精度窗内，表 2 的 15 项有 9 项在窗内、5 项偏低、1 项偏高。](docs/figures/beam-residuals.zh-CN.svg)](docs/figures/beam-residuals.zh-CN.svg)

*每点代表一个模态，阴影带为 λ = √Ω 的印刷精度窗 ±0.0000005，即末位的一半。* [24 项逐格数据](reports/run001/frequencies.csv) · [参数与方法](reports/run001/REPORT.md)

**部分支持。** 表 1 在 n = 30 时所选 9 项全部相容。表 2 的 15 项中有 9 项相容，5 项偏低，1 项偏高。缺少作者的逐阶停机记录，无法把差异归因于某个特定错误。

## 智能体如何检验一项主张

研究人员设定问题和边界，宿主调度原生智能体。智能体明确观测量、重建模型、质疑原有假设。数值程序负责计算预测，独立复核者另查来源、输入与结果。

[![从文献主张、观测量、建模与预测冻结，到比较和判定。孔板参考值由另一条路径保管。发现差异后，提出竞争假设并重新检验。](docs/figures/investigation.zh-CN.svg)](docs/figures/investigation.zh-CN.svg)

*孔板研究按协作约定隔离参考值，梁研究的参考值可见。两项研究都允许保留未决差异。* [比较判据](docs/evolution/EC001/science.md)

一次针对孔板的检查只把板长从 200 改为 300 mm，连续解估计就落入了 2% 窗口。仅凭吻合程度，无法反推作者采用的模型。[查看反例](docs/case-studies/plate.zh-CN.md#哪些条件会改变判定)

### 查阅既有经验

复用旧结论前，先核对观测量、单位和排除条件。[项目 Skill](.agents/skills/vericae-evolution/SKILL.md) 支持中英文检索。[使用说明与示例](docs/evolution/usage.md)列出证据缺失、冲突与撤回的处理办法。命中可提示应做的检查，不能作为采纳授权。

盲算时将仓库置于预测工作区以外，由独立协调者只取固定的盲测响应。下方公开检索示例适用于预测冻结之后。

## 证据

| 可用范围 | 可核查内容 |
|---|---|
| 三篇研究 | [悬臂梁低载小例](docs/case-studies/run003.zh-CN.md#p04) · [裂纹与前沿摘要](docs/case-studies/run003.zh-CN.md) · [研究流程](#智能体如何检验一项主张) |
| 直接查看 | [梁研究报告](reports/run001/REPORT.md) · [模型](inputs/P01.json) · [比较记录](reports/run001/checks.json) · [证据索引](reports/run001/claims.json) |
| 本地复跑 | [无求解器交接](docs/evolution/EC001/README.md) · [梁数值演示与测试](docs/reproduction/README.zh-CN.md) |
| 仅有摘要 | [孔板研究](docs/case-studies/plate.zh-CN.md)。完整模型、网格和执行记录未随附，本站各项研究都只核对了论文的部分结果。 |

## 本地复跑

先把 `$py` 设为已核验的 Python 3.12 解释器绝对路径，在仓库根目录用 PowerShell 执行无求解器检查。

```powershell
& $py -I -B -X utf8 tools/low_load.py
& $py -I -B -X utf8 tools/ec001.py
& $py -I -B -X utf8 .agents/skills/vericae-evolution/scripts/experience.py query --stage diagnosis -- '表点全部通过能保证整个范围吗？'
```

第一条命令核对低载反例与双语图。第二条命令演示一次交接。按终端提示打开 `decision.json`，查看输入换版后已签收结果如何失效。第三条命令检索到 EX-009，这是一条关于采样的提示，需另读适用范围。[完整指南](docs/reproduction/README.zh-CN.md)另列数值求解路径，并说明哪些决策仍需宿主参与。

[孔板论文 · Fethallah 与 Deghboudj（2022）](https://doi.org/10.18280/rcma.320503) · [梁论文 · Lai、Chen 与 Hsu（2008）](https://doi.org/10.3970/cmes.2008.034.087)

相关项目 · [VeriCAE 研究框架](https://github.com/BrunelXian/VeriCAE) · [RL-LAM-ScanOpt 增材制造优化](https://github.com/BrunelXian/RL-LAM-ScanOpt)
