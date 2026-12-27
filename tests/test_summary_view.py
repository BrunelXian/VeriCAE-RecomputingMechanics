"""独立小样本覆盖演示页面，不读取已归档的运行目录。"""

import copy
from html.parser import HTMLParser
import unittest
from unittest.mock import patch

from src.summary_view import render


def _fixture():
    def beam(value, target):
        ok = value == target
        return {
            "status": {"compare": "done" if ok else "failed"},
            "trigger": not ok, "midpoint_max_mm": 0.00038,
            "measures": {"tip": {"reference": target, "observed": value,
                                 "ratio": value / target, "abs_error": abs(value - target),
                                 "limit": 1e-7, "ok": ok}},
        }

    normal = beam(2.125, 2.125)
    control = beam(8.5, 2.125)
    control["status"]["recheck"] = "done"
    control["corrected"] = normal["measures"]
    control["diagnosis"] = {"inferred_EI_ratio": 0.25}
    control["inputs"] = {"changes": {"b": {"given": 11, "observed": 22},
                                     "h": {"given": 22, "observed": 11}},
                         "EI_ratio": 0.25, "consistent": True}
    first = {"mu": 4, "gamma": 0.5, "delta": 0, "mode": 1, "n": 30, "reference": 1.002,
             "observed": 1.0020001, "error": 1e-7, "ok": True}
    second = dict(first, mode=2, reference=2.34, observed=2.3400031, error=3.1e-6, ok=False)
    return {
        "batch": "demo-test", "started": "10:22", "finished": "10:23", "wall_seconds": 60,
        "workflow_ok": True,
        "beam": {"normal": normal, "control": control, "changed": beam(6.789, 6.789),
                 "generated": {"params": {"q": 1.437, "h": 45.73}}},
        "heat": {"status": {"compare": "done"},
                 "measures": {"T_right": {"reference": 321, "observed": 321, "abs_error": 0,
                                          "limit": 4.21e-8, "ok": True}}},
        "modal": {
            "C1": {"status": {"compare": "done"}, "measures": [first],
                   "passed": 1, "total": 1, "max_error": 1e-7},
            "C2": {"status": {"compare": "failed"}, "measures": [first, second],
                   "passed": 1, "total": 2, "max_error": 3.1e-6},
        },
        "row_regression": [{"same": True}, {"same": False}],
        "C3_print_intervals": [[1, 7, 4], [4, 6, 8], [9, 9, 9]],
        "truncation": {"literal": 3, "inclusive": 5},
        "recovery": {"ok": True, "restart_pid": 8129, "first_receipt_unchanged": True,
                     "recomputed_same_values": True, "late_rejected": "obsolete",
                     "attempts": {"reference": 1, "solve": 2, "compare": 1},
                     "before": {"solve": "running"}, "interrupted": {"solve": "interrupted"},
                     "after": {"solve": "done"}},
    }


class _Markup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.attributes = []
        self.parts = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)

    def handle_data(self, data):
        self.parts.append(data)


class SummaryViewTests(unittest.TestCase):
    def test_keeps_first_failure_and_separate_recheck(self):
        text = "".join(_Markup(render(_fixture())).parts)
        for label in ("流程回归　通过", "初测失败　→　修正后通过", "复测通过",
                      "8.5", "2.125", "b 从 11 mm 变为 22 mm", "EI 比为 0.25",
                      "1.437 N/mm", "45.73 mm", "6.789", "右端温度 / K", "321",
                      "1/2 项通过，1 项超差", "2.340000", "2.3400031", "3.1e-06"):
            self.assertIn(label, text)

    def test_actual_verdict_is_independent_of_expected_outcome(self):
        data = _fixture()
        data["workflow_ok"] = False
        data["beam"]["control"]["status"].update(compare="done", recheck="failed")
        data["recovery"]["ok"] = False
        text = "".join(_Markup(render(data)).parts)
        self.assertIn("流程回归　未通过", text)
        self.assertIn("初测通过　→　修正后失败", text)
        self.assertIn("恢复校验未通过", text)

    def test_optional_fields_follow_the_supplied_summary(self):
        data = _fixture()
        html = render(data)
        self.assertIn("1/2 条与预设结果一致", html)
        self.assertIn("10</th><td>1</td><td>7</td><td>4</td>", html)
        self.assertIn("执行中</td><td>已中断</td><td>完成</td><td>2</td>", html)
        self.assertIn("旧实例迟交被拒收", html)
        for key in ("row_regression", "C3_print_intervals", "recovery"):
            del data[key]
        html = render(data)
        self.assertNotIn("逐项判定回归", html)
        self.assertNotIn("C3", html)
        self.assertNotIn("旧实例迟交被拒收", html)
        self.assertIn("没有中断恢复记录", html)
        self.assertIn("C2 截断扫描", html)

    def test_no_automatic_success_when_recheck_is_missing(self):
        data = _fixture()
        control = data["beam"]["control"]
        del control["status"]["recheck"], control["corrected"]
        html = render(data)
        self.assertIn("复测无记录", html)
        self.assertNotIn('aria-label="修正后复测"', html)

    def test_chart_clips_long_bars_without_hiding_the_numeric_error(self):
        data = _fixture()
        row = data["modal"]["C2"]["measures"][1]
        row.update(observed=2.340013, error=1.3e-5)
        data["modal"]["C2"]["max_error"] = row["error"]
        html = render(data)
        self.assertIn('style="width:100.00%"', html)
        self.assertIn('style="width:2.00%"', html)
        self.assertIn("1.3e-05<span", html)

    def test_escapes_text_and_limits_references(self):
        data = _fixture()
        data["batch"] = '<script>alert("batch")</script>'
        data["recovery"]["late_rejected"] = '<img src="invalid" onerror="alert(1)">'
        data["heat"]["measures"]["<a href='wrong'>"] = {"ok": False}
        html = render(data)
        page = _Markup(html)
        self.assertIn("&lt;script&gt;", html)
        self.assertFalse({"script", "iframe", "object", "embed", "img", "form", "base"} & set(page.tags))
        self.assertFalse(any(k.startswith("on") for k, _ in page.attributes))
        self.assertEqual([(k, v) for k, v in page.attributes if k in ("src", "href", "srcset")],
                         [("href", "summary.json")])
        self.assertNotRegex(html.lower(), r"@import|url\s*\(")

    def test_pure_and_repeatable(self):
        data = _fixture()
        before = copy.deepcopy(data)
        with patch("builtins.open", side_effect=AssertionError), patch("io.open", side_effect=AssertionError):
            html = render(data)
            self.assertEqual(html, render(data))
        self.assertEqual(before, data)


if __name__ == "__main__":
    unittest.main()
