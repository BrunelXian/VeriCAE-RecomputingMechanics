import copy
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src import bundle, field_intake as io
from src.field_identity import compare_field, enforce, Unverified
from src.hatchery import Hatchery
from tools.ec001 import specimen


class IdentityTests(unittest.TestCase):
    def setUp(self):
        model, _, _, self.truth, self.data = specimen()
        self.plan = model["field"]

    def test_order_numbering_and_positions(self):
        self.data["rows"].reverse()
        self.assertEqual(enforce(self.plan, self.truth, self.data)["compared"], 2)
        self.plan["numbering"] = {"11": 2, "22": 1}
        self.data["rows"][0][1], self.data["rows"][1][1] = 22, 11
        enforce(self.plan, self.truth, self.data)
        self.plan["numbering"]["11"] = 1
        with self.assertRaises(ValueError):
            enforce(self.plan, self.truth, self.data)

    def test_plateau_is_not_proof(self):
        for obj in (self.truth, self.data):
            for row in obj["rows"]:
                row[-1] = [7, -1]
        report = compare_field(self.plan, self.truth, self.data)
        self.assertTrue(report["numerically_consistent"])
        self.assertEqual(report["ambiguous"], 2)
        with self.assertRaises(Unverified):
            enforce(self.plan, self.truth, self.data)

    def test_single_point_family(self):
        for header in (self.plan["header"], self.truth["header"], self.data["header"]):
            header["element_type"] = "CST"
        del self.plan["points"]["2"]
        self.truth["rows"].pop()
        self.data["rows"].pop(0)
        enforce(self.plan, self.truth, self.data)

    def test_local_exchange(self):
        a, b = self.data["rows"]
        a[-1], b[-1] = b[-1], a[-1]
        self.assertEqual(compare_field(self.plan, self.truth, self.data)["mismatch"], 2)
        with self.assertRaisesRegex(ValueError, "2 mismatched"):
            enforce(self.plan, self.truth, self.data)

    def test_malformed(self):
        for put in [
            lambda r: r.pop(),
            lambda r: r.__setitem__(1, r[0]),
            lambda r: r[1].__setitem__(1, True),
            lambda r: r[1].__setitem__(2, [0.5]),
            lambda r: r[1][3].reverse(),
            lambda r: r[1][3].pop(),
            lambda r: r[1][3].__setitem__(1, float("nan")),
            lambda r: r[1][3].__setitem__(1, float("inf")),
        ]:
            changed = copy.deepcopy(self.data)
            put(changed["rows"])
            with self.assertRaises(ValueError):
                enforce(self.plan, self.truth, changed)
        for k in self.data["header"]:
            with self.subTest(k=k):
                changed = copy.deepcopy(self.data)
                changed["header"][k] = "wrong"
                with self.assertRaises(ValueError):
                    enforce(self.plan, self.truth, changed)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.h = Hatchery.create(Path(self.tmp.name), "study", "batch", "claim")
        self.addCleanup(self.h.close)
        self.plan, self.src, self.enc, self.ref, observed = specimen()
        self.raw = json.dumps(observed).encode()
        self.wrong = self.raw.replace(b"9.000000001", b"8.000000001")
        self.h.put("field_plan", self.plan)
        self.task = dict(id="measure", kind=io.KIND, objective="axial test",
                         uses=["field_plan"], receipt_check=io.RULE)
        self.h.plan([self.task], "hand off")
        self.t = self.h.claim("measure")

    def ready(self, raw=None):
        a = io.prepare(self.h, self.t, self.src, self.enc)
        io.complete(self.h, self.t, a, raw or self.raw, self.ref, exit_code=0)
        return a

    def test_missing_and_wrong_inputs(self):
        with self.assertRaises(Unverified):
            io.receive(self.h, self.t, self.raw)
        for x, y in ((self.src + b"x", self.enc), (self.src, self.enc + b"x")):
            with self.assertRaises(ValueError):
                io.prepare(self.h, self.t, x, y)
        a = io.prepare(self.h, self.t, self.src, self.enc)
        with self.assertRaises(ValueError):
            io.complete(self.h, self.t, a, self.raw, self.ref, exit_code=3)
        with self.assertRaises(Unverified):
            io.receive(self.h, self.t, self.raw)
        self.assertFalse(list(self.h.base.glob("results/*/*.json")))

    def test_wrong_file_renamed_then_original_moved(self):
        tag = self.ready()
        path = Path(self.tmp.name) / "answer.dat"
        path.write_bytes(self.wrong)
        with self.assertRaisesRegex(ValueError, "different result bytes"):
            io.receive(self.h, self.t, path.read_bytes())
        with self.assertRaises(ValueError):
            io.complete(self.h, self.t, tag, self.wrong, self.ref, exit_code=0)
        self.assertFalse(list(self.h.base.glob("results/*/*.json")))
        path = path.rename(path.with_name("quarantine.dat"))
        self.assertEqual(path.read_bytes(), self.wrong)
        moved = path.with_name("renamed.bin")
        moved.write_bytes(self.raw)
        io.receive(self.h, self.t, moved.read_bytes())
        self.assertEqual(self.h.result("measure")["values"], json.loads(self.raw))
        self.assertEqual(self.h.verify(), [])

    def test_bad_recovery_even_if_output_pinned(self):
        self.ready(self.wrong)
        with self.assertRaisesRegex(ValueError, "mismatched"):
            io.receive(self.h, self.t, self.wrong)
        with self.assertRaises(ValueError):
            self.h.result("measure")

    def test_attempt_and_revision(self):
        self.ready()
        for k in io.IDENTITY:
            with self.subTest(k=k), self.assertRaises(ValueError):
                io.receive(self.h, dict(self.t, **{k: "other"}), self.raw)
        self.h.put("field_plan", dict(self.plan, version="new"), "new observation")
        with self.assertRaises(ValueError):
            io.receive(self.h, self.t, self.raw)
        t = self.h.claim("measure")
        with self.assertRaises(Unverified):
            io.receive(self.h, t, self.raw)

    def test_no_bypass_on_submit(self):
        incomplete = dict(self.task, id="bypass")
        del incomplete["receipt_check"]
        with self.assertRaises(ValueError):
            self.h.plan([incomplete], "no check")
        self.ready()
        with patch.object(self.h, "submit", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                io.receive(self.h, self.t, self.raw)
        with patch("src.field_intake.verify", side_effect=ValueError("required")):
            with self.assertRaisesRegex(ValueError, "required"):
                self.h.submit("measure", self.t["instance"])
        io.receive(self.h, self.t, self.raw)
        self.assertEqual(self.h.verify(), [])
        dest = Path(self.tmp.name)/"review.zip"
        bundle.export(self.h.base, dest)
        bundle.audit(dest)
        terminal = self.h.base / io.producer_paths(self.t)[1]
        terminal.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.h.result("measure")
        self.assertTrue(self.h.verify())

    def test_simultaneous_delivery(self):
        self.ready()

        def post(_):
            try:
                with Hatchery(self.h.base) as h:
                    return io.receive(h, self.t, self.raw)
            except ValueError:
                return None

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(post, range(2)))
        self.assertEqual(sum(bool(x) for x in outcomes), 1)
        self.assertEqual(len(list(self.h.base.glob("results/*/*.json"))), 1)
        self.assertEqual(self.h.verify(), [])
