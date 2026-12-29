# 超差后先查什么

同一个差值可能来自录入、观测量定义、边界条件或数值误差。先锁定哪一格变化，按原单位和原判据保存首判，再读原始记录。没有可区分这些解释的证据时，原因保持未定。

## 从一个观测值开始

在仓库根目录使用已核验的 Python 3.12 和标准库。下例使用自制读数，数值、单位和误差范围都由调用方提供。

```python
from src.scientific import assess

result = assess(
    prediction="10.1", reference="10", observable="tip displacement", unit="mm",
    tolerance="0.01", scale="relative", prediction_relative="0.001",
    reference_half_width="0.005", display_places=2,
    provenance="verified", stability="unknown", evidence="holdout",
    source="synthetic length check, protocol v1", assumptions=["common datum"],
)
print(result["nominal"], result["comparison"], result["support"])
```

中心值的相对差恰好为 1%，包含在容差内。两项扰动合起来使误差区间跨线，输出 `compatible uncertain insufficient`。原读数和精确误差界在 `facts`，协议在 `protocol`。相对差用比例，显示为百分数时另乘 100。传入十进制字符串可保留有效位。浮点数按传入值的十进制表示处理，不能恢复更早损失的精度。

| 要回答的问题 | 字段和解释 |
|---|---|
| 工作是否交齐 | `execution` 可取 `completed`、`failed` 或 `incomplete`。失败和未完成均不作数值判定。 |
| 交付是否可信 | `provenance` 对应输出 `delivery`，默认 `unknown`。必须先在收件流程核对身份、版本、单位和字段再传 `verified`。未知和拒收件保留 `unassessed`。这里不做单位换算，也不验证调用方身份。 |
| 数值是否稳定 | `stability` 取 `unknown`、`stable` 或 `unstable`，从独立检验获取。可传 `quadrature=dict(low="0", high="2/3", unit="1", absolute_tolerance="0.001")` 比较同一积分的两次读数。冲突时保留数值比较，同时强制 `unstable` 与 `support="insufficient"`。相等的读数也可能共同漏峰。 |
| 与参照是否相容 | `nominal` 为中心值，`comparison` 为完整扰动区间。全部在限内为 `compatible`，全部在限外为 `different`，跨线为 `uncertain`。缺值给 `missing`，相对差分母区间含零给 `undefined`。不能只看一项就决定交付是否可用。 |
| 证据支持什么 | `evidence` 可标为单次观测 `observation`、同表调参 `same_table`、独立留出 `holdout` 或有外部区间证书的 `continuous_bound`。相容时 `support` 限于该点及所给证据的用途。调用方需另核留出封存和证书适用域。一个点不会生成全区间证明。`cause` 保持 `undetermined`。 |

`absolute` 比较 |p−r|，容差与观测量同单位。`relative` 比较 |p/r−1|，分母为参照。预测半宽为 |p| 乘 `prediction_relative`，参照半宽为 `reference_half_width`，默认均为零。四角给有符号误差范围，跨零时绝对误差下限取零。这是封闭矩形的敏感性检查。相关扰动、统计置信度、概率模型或重新定义分母均需另定方案。`display_places` 只记录显示位，不会重复追加半末位。

## 核对频谱收件

[研究工位](../../../src/study.py)的 `print_precision` 仍按输入的绝对容差加相对容差乘参照值，对每阶认证区间作比较。新回执在原 `values` 和 `status` 之外给出 `assessment`。例如比较正常执行但发现超差，原有 `status="failed"` 与 `assessment.execution="completed"` 同时成立。这里的 `internally_checked` 只涵盖本次内部计算和区间，未认证作者的转录、模型或停机规则。

[固定探针](../../../tools/check_public.py)在基准之后只改一格参照，核实所有计算读数未改变。输出的 `controlled_comparison` 记录这项受控变化。单独读一张失败回执时，先核对来源、转录、版本、单位和观测量。核过这些，才有依据安排独立模型或收敛调查。未决项单列，需要时收紧数值夹界。旧回执原样保留，历史输出不补签。

小型自检可在仓库根目录执行，`$py` 为已核验的 Python 3.12 绝对路径。

```powershell
& $py -B -E -s -X utf8 -m unittest -v tests.test_scientific tests.test_public_replay
```

[算术对照](../../../tests/test_scientific.py)包含一个排序反例。同一对预测，换用印刷值和独立连续参照后，较近者发生互换。另一个对照用中点与 Simpson 法积分区间 [−1,1] 上的 x²，分别为 0 与 2/3。这些例子验证判定路径，不代表新论文或完整场的收敛研究。
