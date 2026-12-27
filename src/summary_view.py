"""Render one RUN_DEMO summary. No filesystem access, solver calls or scripts."""

from html import escape
from math import isfinite


_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f4f5f1;color:#1c333d;font:16px/1.7 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header>div,footer{max-width:1120px;margin:auto;padding:0 26px}
header{background:#112a34;color:#f3f7f4}
header>div,.line{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px 22px}
header>div{min-height:58px;padding-block:12px;letter-spacing:1px}
a{color:#c2ece2;text-underline-offset:4px;letter-spacing:0}
main a{color:#00685e}
a:focus-visible,.scroll:focus-visible{outline:3px solid #cf8147;outline-offset:3px}
section{padding:28px 0;border-top:1px solid #bfcdc9}
section:first-child{border:none;padding-top:36px}
h1,h2,h3,p{margin:0 0 10px;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.4}
h1{font-size:clamp(29px,4.3vw,44px)}
h2{font-size:clamp(22px,3vw,29px)}
h3{font-size:18px;margin-top:22px}
.label{color:#14655f;font-size:13px;font-weight:700;letter-spacing:1.6px}
.meta,footer{font-size:14px;color:#4d626c;overflow-wrap:anywhere}
.line strong{font-size:20px}
.overview{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:20px 0 12px}
.overview>div{padding:14px 18px;background:white;border-top:3px solid #188477}
.overview p{margin:0}
.overview b{font-size:18px}
.note{padding:12px 18px;background:#fff2e6;border-left:4px solid #c36537;margin:14px 0}
.ok{color:#00695e}.bad{color:#a43719}
.scroll{overflow-x:auto;margin:12px 0 16px}
table{width:100%;border-collapse:collapse;background:#fff;white-space:nowrap;font-size:14px;text-align:right}
th,td{padding:8px 13px;border-bottom:1px solid #dbe3de}
thead th{background:#e6ece8;color:#344d55}
tbody th{font-weight:500}
th:first-child{text-align:left}
tr.alert{background:#fff2e9}
tbody tr:hover{background:#e9f5f2}
.bar{display:inline-block;position:relative;width:94px;height:7px;background:#dce6e3;margin-left:12px;vertical-align:middle}
.bar::after{content:"";position:absolute;left:10%;top:-3px;height:13px;border-left:1px solid #112a34}
.bar i{display:block;height:100%;background:currentColor}
.bar.bad{background:#f3dbcc}
footer{padding-block:20px 35px;border-top:1px solid #bfcdc9}
@media(max-width:720px){
 main,header>div,footer{padding-inline:16px}
 section{padding:22px 0}.overview{grid-template-columns:1fr;gap:9px}
 td,th{padding:8px}.bar{display:none}
}
@media print{
 body,header{background:#fff;color:#112a34;font-size:10pt}
 main,header>div,footer{padding:0}header a{color:#00695e}
 section{padding:12px 0}h1{font-size:22pt}h2{font-size:16pt}
 h1,h2,h3,.label{break-after:avoid}tr,.overview{break-inside:avoid}
 .scroll{overflow:visible}.bar{display:none}table{font-size:8.5pt}td,th{padding:4px}
}
"""

_BEAM = {
    "tip": "端点挠度 / mm", "force": "支座反力 / N",
    "moment": "支座力矩 / N·mm", "I": "惯性矩 I / mm⁴",
}
_HEAT = {
    "T_right": "右端温度 / K", "flux_left": "左端热流密度 / W/m²",
    "flux_right": "右端热流密度 / W/m²", "balance": "热平衡偏差 / W/m²",
    "max_free_residual": "自由节点最大残差 / W/m²",
    "max_node_error": "节点最大温差 / K", "max_mid_error": "单元中点最大温差 / K",
}


def _text(value):
    return escape(str(value)) if value is not None else "—"


def _num(value, fmt=".12g"):
    if type(value) not in (int, float) or not isfinite(value):
        return "—"
    return format(value, fmt)


def _flag(value, yes="通过", no="未通过"):
    if value is True:
        return f'<strong class="ok">{yes}</strong>'
    if value is False:
        return f'<strong class="bad">{no}</strong>'
    return "无记录"


def _status(data, step="compare"):
    code = data.get("status", {}).get(step)
    if code in ("blocked", "running", "waiting", "interrupted"):
        return {"blocked": "阻塞", "running": "执行中", "waiting": "等待",
                "interrupted": "中断"}[code]
    return _flag({"done": True, "failed": False}.get(code), no="失败")


def _table(name, columns, rows):
    """The caller supplies escaped display strings. Keep wide data local to its table."""
    head = "".join(f'<th scope="col">{title}</th>' for title in columns)
    body = []
    for ok, first, *rest in rows:
        attr = ' class="alert"' if ok is False else ""
        cells = "".join(f"<td>{v}</td>" for v in rest)
        body.append(f'<tr{attr}><th scope="row">{first}</th>{cells}</tr>')
    if not body:
        return '<p class="meta">本批次没有对应的量测记录。</p>'
    return (f'<div class="scroll" role="region" aria-label="{name}" tabindex="0">'
            f'<table aria-label="{name}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def _measurements(name, data, labels):
    rows = []
    for key, item in data.items():
        values = [_num(item.get(k)) for k in ("reference", "observed", "abs_error", "limit")]
        ok = item.get("ok")
        rows.append((ok, labels.get(key, _text(key)), *values, _flag(ok, no="超差")))
    return _table(name, ("量测项", "解析参照", "本次实测", "绝对差", "允许上限", "判定"), rows)


def _beam_case(title, data):
    trigger = {True: "已触发调查", False: "未触发调查"}.get(data.get("trigger"), "无调查记录")
    return (f'<h3>{title} · 初测{_status(data)}</h3>'
            f'<p>{trigger}。初测各单元中点的最大绝对偏差为 {_num(data.get("midpoint_max_mm"))} mm。</p>'
            + _measurements(title, data.get("measures", {}), _BEAM))


def _injection(control):
    html = _beam_case("宽高互换", control)
    diag = control.get("diagnosis", {})
    inputs = control.get("inputs", {})
    if diag and inputs:
        changes = inputs.get("changes", {})
        dims = "，".join(f'{k} 从 {_num(changes[k].get("given"))} mm 变为 '
                        f'{_num(changes[k].get("observed"))} mm' for k in ("b", "h") if k in changes)
        if dims:
            html += f"<p>从目标截面到注入模型，{dims}。</p>"
        tip_ratio = control.get("measures", {}).get("tip", {}).get("ratio")
        html += (f'<p>初测端挠度是解析值的 {_num(tip_ratio)} 倍。'
                 f'由响应推算的 EI 比为 {_num(diag.get("inferred_EI_ratio"))}，'
                 f'核对输入得到的 EI 比为 {_num(inputs.get("EI_ratio"))}。'
                 f'两者{_flag(inputs.get("consistent"), "相符", "不符")}。</p>')
    html += f'<h3>按冻结输入重建 · 复测{_status(control, "recheck")}</h3>'
    if control.get("corrected"):
        html += _measurements("修正后复测", control["corrected"], _BEAM)
    return html


def _modal_counts(data):
    passed, total = data.get("passed"), data.get("total")
    if type(passed) is not int or type(total) is not int or not 0 <= passed <= total:
        return "无计数记录"
    return f"{passed}/{total} 项通过，{total - passed} 项超差"


def _spectrum(claim, title, data):
    html = (f'<h3>{claim} · {title} · 比较{_status(data)}</h3>'
            f'<p>{_modal_counts(data)}。最大绝对差为 {_num(data.get("max_error"))}。</p>')
    rows = []
    for item in data.get("measures", []):
        ok, error = item.get("ok"), item.get("error")
        params = " / ".join(_num(item.get(k)) for k in ("mu", "gamma", "delta"))
        if item.get("extension"):
            params += "（扩展）"
        bar = ""
        if type(ok) is bool and type(error) in (int, float) and isfinite(error) and error >= 0:
            width = min(100, 100 * error / 5e-6)
            bar = (f'<span class="bar {"bad" if ok is False else "ok"}" aria-hidden="true">'
                   f'<i style="width:{width:.2f}%"></i></span>')
        rows.append((ok, params, _num(item.get("n")), _num(item.get("mode")),
                     _num(item.get("reference"), ".6f"), _num(item.get("observed")),
                     _num(error, ".7g") + bar, _flag(ok, no="超差")))
    return html + _table(title, ("μ / γ / δ", "n", "阶次", "论文值", "复算值", "绝对差", "判定"), rows)


def _regression(summary):
    html = ""
    if "input_check" in summary:
        html += (f'<p>已核对 {_num(summary["input_check"]["verified"])} 份冻结输入。'
                 '<a href="input-check.json">查看输入摘要</a> · '
                 '<a href="P01/C3/intervals.json">查看表 1 的逐项截断检验</a></p>')
    if "C3_regression" in summary:
        c=summary['C3_regression']
        html += f'<p>表 1 截断记录共 {_num(c["rows"])} 项，逐项摘要{_flag(c["expected"]==c["observed"],"一致","有变化")}。</p>'
    tests = summary.get("row_regression")
    if tests:
        same = sum(t.get("same") is True for t in tests)
        html += f'<p>逐项判定回归中，{same}/{len(tests)} 条与预设结果一致。</p>'
    scan = summary.get("truncation", {})
    if scan:
        html += (f'<p>C2 截断扫描中，最高幂取 n−1 时，{_num(scan.get("literal"))} 个印刷区间含有唯一根。'
                 f'取 n 时有 {_num(scan.get("inclusive"))} 个。</p>')
    counts = summary.get("C3_print_intervals")
    if counts:
        rows = [(None, n, *map(_num, values)) for n, values in zip((10, 20, 30), counts)]
        html += ('<h3>C3 · 表 1 的截断阶次</h3>'
                 '<p>每格给出恰含一个根的印刷区间数。改变最高幂可能改变这一计数。</p>'
                 + _table("C3 印刷区间", ("原表 n", "最高幂 n−1", "最高幂 n", "最高幂 n+1"), rows))
    return html


def _recovery(data):
    if not data:
        return "<p>本批次没有中断恢复记录，无法判定恢复是否成功。</p>"
    labels = {"done": "完成", "running": "执行中", "interrupted": "已中断",
              "blocked": "阻塞", "waiting": "等待", "failed": "失败"}
    rows = []
    for key, name in (("reference", "解析参照"), ("solve", "求解"), ("compare", "比较")):
        states = [labels.get(data.get(stage, {}).get(key), "—")
                  for stage in ("before", "interrupted", "after")]
        rows.append((None, name, *states, _num(data.get("attempts", {}).get(key))))
    reason = data.get("late_rejected")
    late = f'旧实例迟交被拒收（{_text(reason)}）' if reason else "无迟交拒收记录"
    return (f'<p>恢复校验{_flag(data.get("ok"))}。求解进程在计算完成、提交之前退出，'
            f'新进程接续任务，进程号为 {_num(data.get("restart_pid"))}。</p>'
            + _table("中断恢复状态", ("任务", "退出前", "标记中断后", "重启执行后", "尝试次数"), rows)
            + f'<p>首份回执{_flag(data.get("first_receipt_unchanged"), "未变", "已变")}，'
              f'重算结果{_flag(data.get("recomputed_same_values"), "相同", "不同")}。{late}。</p>')


def render(summary: dict) -> str:
    """Format the supplied summary only. Preserve its decisions, including failures."""
    study = _text(summary.get("study_id"))
    batch = _text(summary.get("batch"))
    beam, heat, modal = (summary.get(k, {}) for k in ("beam", "heat", "modal"))
    control = beam.get("control", {})
    params = beam.get("generated", {}).get("params", {})
    c2 = modal.get("C2", {})
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>VeriCAE · {study} · 本次离线复算 · {batch}</title><style>{_CSS}</style></head>
<body><header><div><b>VeriCAE　/　{study}　/　RUN_DEMO</b><a href="summary.json">查看本批次 summary.json</a></div></header>
<main><section>
<p class="label">本地演示　/　{batch}</p>
<div class="line"><h1>本次离线复算</h1><p>流程回归　{_flag(summary.get("workflow_ok"))}</p></div>
<p class="meta">开始 {_text(summary.get("started"))}　结束 {_text(summary.get("finished"))}　耗时 {_num(summary.get("wall_seconds"), ".3f")} 秒</p>
<p>这里仅展示当前目录的计算结果。演示在本机运行求解程序，不重新启动研究智能体。</p>
<div class="overview">
<div><p class="label">B01　/　已知故障注入</p><b>初测{_status(control)}　→　修正后{_status(control, "recheck")}</b></div>
<div><p class="label">P01　/　论文表 2</p><b>{_modal_counts(c2)}</b></div>
</div>
<p>流程回归检查结果是否符合预期。宽高互换应先失败，修正后再通过。论文表 2 预期仍有超差，逐项判定保留在下表中。</p>
</section><section>
<p class="label">01　/　B01　静力基准</p><h2>均布载荷下的悬臂梁</h2>
<p>解析解与三次 Hermite 梁单元分别计算。反力与力矩取幅值。端点吻合时，单元内部仍可能有插值误差。</p>
{_beam_case("基准组", beam.get("normal", {}))}
<p>首轮求解后生成新工况。本批次的线载荷 q = {_num(params.get("q"))} N/mm，截面高度 h = {_num(params.get("h"))} mm。</p>
{_beam_case("新工况", beam.get("changed", {}))}
</section><section>
<p class="label">02　/　B01　故障注入</p><h2>互换截面的宽与高，再按原尺寸重算</h2>
<p>截面惯性矩 I = bh³/12。载荷与跨度相同时，静定反力由平衡条件确定，端挠度还取决于抗弯刚度 EI。</p>
{_injection(control)}
<p class="meta">仅凭端点位移与反力，无法区分弹性模量、截面惯性矩和额外柔度的影响。初测与修正作业分别记录。</p>
</section><section>
<p class="label">03　/　B02　热传导</p><h2>一维稳态导热 · 比较{_status(heat)}</h2>
<p>左端恒温，右端对流。分别检查两端热流、热平衡、节点和单元中点的温度误差。</p>
{_measurements("稳态导热", heat.get("measures", {}), _HEAT)}
</section><section>
<p class="label">04　/　P01　论文频率</p><h2>逐阶核对无量纲频率参数 √Ω</h2>
<p>表值保留六位小数。绝对差不超过半末位（5×10⁻⁷）即通过。判定沿用本批次记录，显示时才舍入。</p>
<p class="meta">横条表示绝对差，竖线标记半末位。各行满格均为 5×10⁻⁶，超过此值时截顶。</p>
<p class="meta">μ、γ、δ 分别为质量比、回转半径与梁长之比、偏心距与梁长之比。n 为原表的截断标记。</p>
{_spectrum("C1", "表 1", modal.get("C1", {}))}
{_spectrum("C2", "表 2", c2)}
{_regression(summary)}
<p class="note">本次只核对选定工况。变号扫描可能漏根，截断扫描也不能确定作者实际采用的停机规则。缺少绝对材料和几何参数，无法换算为 Hz。</p>
</section><section>
<p class="label">05　/　中断恢复</p><h2>求解中断后，哪些任务需要重做？</h2>
{_recovery(summary.get("recovery"))}
</section></main>
<footer>VeriCAE　/　{study}　/　{batch}　·　页面对读数做了舍入，完整精度见本目录的 summary.json。横向滚动可查看宽表。</footer>
</body></html>"""
