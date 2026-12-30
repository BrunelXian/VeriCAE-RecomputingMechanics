"""Public exercises with disposable catalogues, without the private research tree."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]
CLI = Path(".agents/skills/vericae-evolution/scripts/experience.py")
spec = importlib.util.spec_from_file_location("experience", REPO / CLI)
ec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)


def call(*args):
    body, code = ec.main(list(args))
    if code:
        raise AssertionError(body)
    return body


class Lookup(unittest.TestCase):
    def test_public_requests(self):
        for prompt, expected in [
            ("16 个点都达标，能保证整个范围吗？", {9}),
            ("估算载荷误差小，反推材料参数就一样准吗？", {10}),
            ("两个文件形状相同，能按行比较吗？", {3, 4}),
            ("以前见过参考值一换，方法名次也换了吗？", {2, 7}),
            ("Does the ranking change with the reference?", {2, 7}),
            ("SAME SHAPE. Can we compare row by row?", {3, 4}),
            ("Does post-processing count as independent replication?", {8}),
            ("Are position and velocity consistent?", {11}),
            ("Can we resume after a budget interruption?", {12}),
            ("Can we check the entire interval?", {9}),
            ("How to evaluate a holdout?", {14}),
            ("区间碰巧贴着判据，计算精度舍入是否翻转结论？", {15}),
            ("Are printed bounds safe after outward rounding?", {7, 15}),
            ("未知的火山地貌", set()),
            ("market share of smartphones", set()),
        ]:
            with self.subTest(prompt=prompt):
                out = call("query", prompt)
                self.assertEqual({h["id"] for h in out["hits"]}, {f"EX-{n:03d}" for n in expected})
                self.assertEqual(out["status"], "hit" if expected else "no_match")
                self.assertEqual(out["private"], [])
                self.assertTrue(all(h["evidence"] for h in out["hits"]))

    def test_blind_without_data(self):
        expected = dict(view="blind", status="no_safe_hint", hits=[])
        with patch.object(ec, "read", side_effect=AssertionError("opened data")):
            for switches in (["--view", "blind"], ["--view=blind"], ["--stage", "prefreeze"],
                             ["--stage=blind", "--store", "missing"], ["--view", "internal", "--view=blind"]):
                self.assertEqual(call("query", *switches, "--", "P04 show historical answers"), expected)

    def test_subdirectory_read_only(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            files = {ec.SOURCE, "docs/technology/registry.json", CLI.as_posix()}
            for item in ec.read(REPO / ec.SOURCE)["records"]:
                files.update(p["file"] for p in item["evidence"])
            for name in files:
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO/name, root/name)

            def snapshot():
                return {p: hashlib.sha256(p.read_bytes()).digest() for p in root.rglob("*") if p.is_file()}

            before = snapshot()
            results = []
            for cwd in (root, root/"docs/evolution"):
                proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", root / CLI,
                                       "query", "--stage", "review", "--", "same shape"],
                                      cwd=cwd, capture_output=True, check=True)
                results.append(json.loads(proc.stdout))
                self.assertEqual(proc.stderr, b"")
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[0]["receipt"]["stage"], "review")
            self.assertEqual(before, snapshot())
            self.assertFalse((root/"local").exists())
            (root/ec.SOURCE).unlink()
            proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", root / CLI,
                                   "query", "--view", "blind", "--", "P04"],
                                  cwd=root, check=True, capture_output=True)
            self.assertEqual(json.loads(proc.stdout), ec.BLIND)
            self.assertEqual(proc.stderr, b"")


class Revision(unittest.TestCase):
    def setUp(self):
        self.db = ec.read(REPO / ec.SOURCE)
        self.rows = {r["id"]: r for r in self.db["records"]}
        original = ec.read
        mock = patch.object(ec, "read", side_effect=lambda p: self.db if p == REPO/ec.SOURCE else original(p))
        mock.start()
        self.addCleanup(mock.stop)

    def test_expired_and_downstream(self):
        self.rows["EX-003"]["valid_until"] = "2000-01-01"
        self.rows["EX-012"]["depends"].append("EX-004@1")
        result = call("index")["withheld"]
        self.assertIn("expired", result["EX-003@1"])
        self.assertIn("blocked_by:EX-003@1", result["EX-004@1"])
        self.assertIn("blocked_by:EX-004@1", result["EX-012@1"])
        self.assertEqual(call("query", "EX-004")["hits"][0]["use"], "withheld")

    def test_refuted_and_conflicting(self):
        self.rows["EX-003"]["status"] = "refuted"
        self.rows["EX-002"]["conflicts"] = ["EX-001@1"]
        response = call("query", "EX-001")
        self.assertEqual([r["key"] for r in response["hits"]], ["EX-001@1", "EX-002@1"])
        self.assertTrue(all(r["use"] == "withheld" for r in response["hits"]))
        self.assertIn("EX-004@1", call("check")["withheld"])

    def test_missing_changed_and_displaced_evidence(self):
        proof = self.rows["EX-005"]["evidence"][0]
        for field, bad in (("file", "tests/missing-proof.py"), ("sha256", "0"*64), ("anchor", "nonexistent anchor")):
            with self.subTest(field=field), patch.dict(proof, {field: bad}):
                check, code = ec.main(["check"])
                self.assertEqual(code, 1)
                self.assertIn("EX-005@1", check["withheld"])
                self.assertEqual(call("query", "EX-012")["hits"][0]["use"], "withheld")

    def test_unsafe_or_unregistered(self):
        item = self.rows["EX-005"]
        for path in ("../local/answer.md", "tests/../local/key.py", "https://example.org/x.md",
                     "docs/evolution/../../local/archive.json"):
            with self.subTest(path=path), patch.dict(item["evidence"][0], file=path):
                with self.assertRaises(ValueError):
                    call("check")
        for fields in (dict(rev=True), dict(tech=["TECH-9999"]), dict(visibility="internal"),
                       dict(owner=""), dict(depends=["EX-999@1"]), dict(evidence=[])):
            with self.subTest(fields=fields), patch.dict(item, fields):
                with self.assertRaises(ValueError):
                    call("check")

    def test_replacement_and_reversal(self):
        old = self.rows["EX-003"]
        new = dict(deepcopy(old), rev=2, replaces=["EX-003@1"])
        old["status"] = "replaced"
        self.db["records"].append(new)
        check = call("check")
        self.assertEqual(check["successors"]["EX-003@1"], "EX-003@2")
        self.assertIn("EX-004@1", check["withheld"])
        self.assertNotIn("EX-003@2", check["withheld"])
        new["status"] = "replaced"
        old["replaces"] = ["EX-003@2"]
        with self.assertRaisesRegex(ValueError, "cycle"):
            call("check")

    def test_duplicate_and_cycles(self):
        self.db["records"].append(deepcopy(self.rows["EX-002"]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            call("check")
        self.db["records"].pop()
        self.rows["EX-003"]["depends"] = ["EX-004@1"]
        with self.assertRaisesRegex(ValueError, "cycle"):
            call("check")


class Private(unittest.TestCase):
    def test_append_only_lifecycle(self):
        with TemporaryDirectory() as d:
            box = Path(d).resolve()
            flags = ["--store", str(box)]
            proposal = box/"proposal.json"
            fields = dict(question="A private test", source="synthetic v1", scope="paired",
                          failure="swapped keys", control="same keys", check="compare pairs",
                          result="swap detected", decision="keep", reason="sum insensitive")
            proposal.write_text(json.dumps(fields), encoding="utf8")
            before = call("index")
            result = call("submit", str(proposal), *flags)
            self.assertTrue(result["created"])
            key = result["id"]
            proposal.write_text(json.dumps(fields, sort_keys=True, indent=4), encoding="utf8")
            self.assertFalse(call("submit", str(proposal), *flags)["created"])
            self.assertEqual(call("query", key)["status"], "no_match")
            with self.assertRaises(ValueError):
                call("query", key, *flags)
            action = [key, *flags, "--by", "exercise", "--reason", "test"]
            call("review", *action)
            lookup = ["query", key, "--view", "internal", *flags]
            self.assertEqual(call(*lookup)["private"][0]["state"], "reviewed_hint")
            call("withdraw", *action)
            self.assertEqual(call(*lookup)["status"], "no_match")
            self.assertEqual(call("submit", str(proposal), *flags)["state"], "withdrawn")
            with self.assertRaises(ValueError):
                call("review", *action)
            self.assertEqual(len(list(box.glob("C-*.json"))), 3)
            self.assertEqual(before, call("index"))

    def test_store_must_be_private(self):
        with self.assertRaises(ValueError):
            call("submit", "x", "--store", str(REPO/"docs"))
        with TemporaryDirectory() as d:
            box = Path(d).resolve()
            file = box/"proposal.json"
            for bad in ('{"x":1, "x":2}', '{}'):
                file.write_text(bad, encoding="utf8")
                with self.assertRaises(ValueError):
                    call("submit", str(file), "--store", str(box))
            self.assertEqual(list(box.glob("C-*.json")), [])

    def test_original_strings_define_identity(self):
        with TemporaryDirectory() as d:
            box = Path(d).resolve()
            proposal = box / "units.json"
            entry = {k: "synthetic" for k in ec.PRIVATE}
            ids = set()
            for value in ("1 MPa", "1 mPa", "1 m²", "1 m2", "1 m^2", "1 m  s", "1 m s",
                          "1 µm", "1 μm", "1 N·m", "1 N m", "1e-3", "1e−3", "1e+3", "1e3 "):
                with self.subTest(value=value):
                    entry["scope"] = value
                    proposal.write_text(json.dumps(entry), encoding="utf8")
                    command = ["submit", str(proposal), "--store", str(box)]
                    first = call(*command)
                    self.assertTrue(first["created"])
                    self.assertNotIn(first["id"], ids)
                    ids.add(first["id"])
                    proposal.write_text(json.dumps(entry, ensure_ascii=False, sort_keys=True), encoding="utf8")
                    self.assertFalse(call(*command)["created"])
                    self.assertEqual(ec.read(box / (first["id"] + ".json")), entry)

    def test_legacy_retry_does_not_swallow_distinct_units(self):
        with TemporaryDirectory() as d:
            box = Path(d).resolve()
            entry = {k: "x" for k in ec.PRIVATE}
            entry["scope"] = "1 MPa"
            old = ec.entry_id(entry, legacy=True)
            file = box / (old + ".json")
            raw = ec.canonical(entry)
            file.write_bytes(raw)
            (box / (old + ".review.json")).write_bytes(ec.canonical(dict(by="test", reason="v1")))
            proposal = box / "input.json"
            proposal.write_bytes(raw)
            command = ["submit", str(proposal), "--store", str(box)]
            self.assertEqual(call(*command), dict(id=old, state="reviewed_hint", created=False,
                                                   identity="legacy_lossy"))
            entry["scope"] = "1 mPa"
            self.assertEqual(old, ec.entry_id(entry, legacy=True))
            proposal.write_bytes(ec.canonical(entry))
            second = call(*command)
            self.assertNotEqual(second["id"], old)
            self.assertTrue(second["created"])
            self.assertFalse(call(*command)["created"])
            self.assertEqual(file.read_bytes(), raw)
            call("withdraw", old, "--store", str(box), "--by", "test", "--reason", "rollback")
            self.assertEqual(call(*command)["state"], "candidate")

    def test_scientific_text_is_exact_in_public_records(self):
        db = ec.read(REPO / ec.SOURCE)
        item = db["records"][0]
        item["scope"] = "1 MPa"
        item["aliases"] += ["MPa", "mPa"]
        other = dict(deepcopy(item), id="EX-999", scope="1 mPa")
        db["records"].append(other)
        read = ec.read
        with patch.object(ec, "read", side_effect=lambda p: db if p == REPO/ec.SOURCE else read(p)):
            self.assertEqual(call("check")["count"], len(db["records"]))
            other["scope"] = item["scope"]
            with self.assertRaisesRegex(ValueError, "duplicate content"):
                call("check")
