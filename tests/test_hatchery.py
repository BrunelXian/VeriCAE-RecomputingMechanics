"""Offline queue acceptance tests. Every file belongs to a disposable synthetic case."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import time
import unittest

from src import study
from src.dispatch import digest, now, read, write
from src.hatchery import Hatchery
from src.study import step


PARAMS = dict(b=20, h=40, q=1, E=210000, L=1000)
CASE = dict(domain="benchmark", paper="A", claim="B", params=PARAMS,
            units=dict(L="mm", b="mm", h="mm", E="N/mm^2", q="N/mm", tip="mm", force="N",
                       moment="N*mm", I="mm^4"), rtol=1e-8, atol=1e-10, n=4)


def model(**changes):
    return dict(params={**PARAMS, **changes}, n=4)


def stage(h, t, **changes):
    """Simulate an external worker, so submission can be tested independently."""
    out = h.base / t["write_scope"]
    raw = out / "raw.json"
    write(raw, {"b": 20})
    identity = {k: t[k] for k in ("paper", "run", "claim", "task", "attempt", "job", "instance")}
    data = dict(**identity, **study.response({"b": 20}, "fixture", "mm"),
                at=now(), artifacts=["raw.json"],
                commands=[dict(argv=[sys.executable, *sys.orig_argv[1:]], exit_code=0)],
                evidence=dict(inputs=t["inputs"], raw_sha256=digest(raw),
                              source={"study.py": digest(study.__file__)}))
    write(out / "delivery.json", {**data, **changes})
    return out


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[1] / "tmp"
        tmp.mkdir(exist_ok=True)
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="hqa-", dir=tmp)))

    def queue(self, run="R", paper="A"):
        return self.enterContext(Hatchery.create(self.root, paper, run, "B"))

    def static(self, run="R", **changes):
        return self.enterContext(study.create_static(self.root, CASE, model(**changes), run))

    def fault(self):
        h = self.static(b=40, h=20)
        self.assertEqual(study.work_ready(h)["compare"], "failed")
        self.assertTrue(study.react(h))
        self.assertEqual(study.work_ready(h)["inquiry"], "done")
        return h


class EvidenceTests(Sandbox):
    def test_record_rejects_redirect_before_writing(self):
        h = self.static()
        ticket = h.claim("solve")
        altered = dict(ticket, write_scope="outside")
        with self.assertRaises((ValueError, OSError)):
            study.record(h, altered, study.response({}, "fixture", "mm"), ["qa"], 0)
        self.assertFalse((h.base / "outside").exists())
        self.assertEqual(h.snapshot()["status"]["solve"], "running")
        study.work(h, ticket)
        self.assertEqual(h.verify(), [])

    def test_name_collision_cannot_hide_input(self):
        h = self.queue()
        h.put("same", {"b": 20})
        with self.assertRaises(ValueError):
            h.plan([step("same", "limits", "source"),
                    step("use", "limits", "consumer", ["same"], ["same"])], "ambiguous inputs")
        self.assertEqual(h.snapshot()["tasks"], {})

    def test_reimport_missing_input(self):
        h = self.static()
        before = h.snapshot()["inputs"]["model"]
        (h.base / before["path"]).unlink()
        self.assertTrue(h.verify())
        with self.assertRaises((ValueError, OSError)):
            h.claim("solve")
        self.assertEqual(h.put("model", model(q=2), "replace missing input"), ["compare", "solve"])
        after = h.snapshot()["inputs"]["model"]
        self.assertIn("damaged", [event["kind"] for event in h.snapshot()["events"]])
        self.assertEqual(after["version"], before["version"] + 1)
        self.assertNotEqual(after["path"], before["path"])
        self.assertEqual(h.resolve(h.claim("solve"))["model"], model(q=2))

    def test_foreign_task(self):
        h = self.queue()
        for key in ("paper", "run", "claim"):
            with self.subTest(key=key):
                t = dict(step(key, "limits", "scope"), **{key: "Other"})
                with self.assertRaises(ValueError):
                    h.plan([t], "foreign scope")

    def test_reject_wrong_protocol_claim(self):
        h = self.static()
        before = h.snapshot()
        with self.assertRaises(ValueError):
            h.put("protocol", dict(CASE, claim="Other"))
        self.assertEqual(h.snapshot(), before)

    def test_receipt_mutation_from_integer_to_boolean_is_visible(self):
        h = self.static()
        t = h.claim("solve")
        study.work(h, t)
        path = h.base / t["write_scope"] / "delivery.json"
        data = read(path)
        self.assertEqual(data["attempt"], 1)
        path.write_text(json.dumps(dict(data, attempt=True)), encoding="utf8")
        self.assertTrue(h.verify())

    def test_bad_receipt(self):
        for key, patch in {
            "commands": dict(commands=[{}]),
            "evidence": dict(evidence=dict(inputs=[], raw_sha256="0" * 64)),
            "boolean": dict(attempt=True),
            "values": dict(values={"b": 21}),
            "paper": dict(paper="Other"),
            "run": dict(run="Other"),
            "job": dict(job="j-other"),
            "scope": dict(artifacts=["raw.json", "../ticket.json"]),
        }.items():
            with self.subTest(key=key):
                h = self.static(run=key)
                t = h.claim("solve")
                stage(h, t, **patch)
                before = h.snapshot()
                with self.assertRaises(ValueError):
                    h.submit("solve", t["instance"])
                self.assertEqual(h.snapshot(), before)

    def test_damaged_evidence_is_detected(self):
        h = self.static()
        t = h.claim("solve")
        out = stage(h, t)
        model_path = h.base / t["inputs"][0]["path"]
        ticket_path = h.base / t["ticket_path"]
        raw = out / "raw.json"
        for path in (model_path, ticket_path, raw):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    h.submit("solve", t["instance"])
                self.assertEqual(h.snapshot()["status"]["solve"], "running")
                path.write_bytes(original)
        official = h.base / h.submit("solve", t["instance"])
        study.work(h, h.claim("reference"))
        for path in (model_path, ticket_path, raw, out / "delivery.json", official):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(b"{}")
                self.assertTrue(h.verify())
                if path == official:
                    with self.assertRaises(ValueError):
                        h.result("solve")
                    with self.assertRaises(ValueError):
                        h.claim("compare")
                path.write_bytes(original)
        self.assertEqual(h.verify(), [])

    def test_identical_names_in_different_runs_and_papers(self):
        a = self.queue()
        others = [self.queue(run="R2"), self.queue(paper="B")]
        queues = [a, *others]
        for n, h in enumerate(queues):
            h.put("model", model(q=n + 1))
            h.plan([step("solve", "beam", "same task", ["model"])], "isolation")
        tickets = [h.claim("solve") for h in queues]
        for other, t in zip(others, tickets[1:]):
            with self.assertRaises(ValueError):
                other.resolve(tickets[0])
            with self.assertRaises(ValueError):
                a.submit("solve", t["instance"])
        for n, (h, t) in enumerate(zip(queues, tickets)):
            study.work(h, t)
            self.assertAlmostEqual(h.result("solve")["values"]["force"], 1000 * (n + 1))
        (a.base / tickets[0]["write_scope"] / "raw.json").write_bytes(b"{}")
        self.assertTrue(a.verify())
        for other in others:
            self.assertEqual(other.verify(), [])
            self.assertEqual(other.snapshot()["status"], {"solve": "done"})

    def test_reject_bad_paths_and_foreign_paper(self):
        h = self.static()
        before = h.snapshot()
        for name in ("../new", ".", "folder/name", "a\\b", "x:y", "a.", "MODEL"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                h.put(name, model())
        with self.assertRaises(ValueError):
            h.put("source", {"paper": "Other"})
        with self.assertRaises(ValueError):
            Hatchery.create(self.root, "../bad", "R", "B")
        with self.assertRaises(FileExistsError):
            Hatchery.create(self.root, "A", "R", "B")
        self.assertEqual(h.snapshot(), before)


class QueueTests(Sandbox):
    def test_plan_rejected_atomically(self):
        h = self.static()
        before = h.snapshot()
        for invalid in (
            [step("self", "limits", "self", depends=["self"])],
            [step("x", "limits", "x", depends=["y"]), step("y", "limits", "y", depends=["x"])],
            [step("x", "limits", "x", depends=["missing"])],
            [step("x", "limits", "x", uses=["missing"])],
            [step("x", "limits", "x", uses=["model", "model"])],
            [step("x", "limits", "x", failed=["solve"])],
            [step("x", "limits", "x"), step("X", "limits", "x")],
            [step("Solve", "limits", "collision")],
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    h.plan([step("valid", "limits", "valid"), *invalid], "invalid graph")
                self.assertEqual(h.snapshot(), before)

    def test_failure_blocks_normal_dependents_and_preserves_receipt(self):
        h = self.static()
        h.put("model", model(b=0))
        self.assertEqual(h.snapshot()["status"], dict(reference="ready", solve="ready", compare="waiting"))
        with self.assertRaises(ValueError):
            h.claim("compare")
        status = study.work_ready(h)
        self.assertEqual(status, dict(reference="done", solve="failed", compare="blocked"))
        self.assertEqual(h.result("solve")["commands"][0]["exit_code"], 1)
        self.assertFalse(study.react(h))
        self.assertIsNone(h.claim())
        with self.assertRaises(ValueError):
            h.retry("reference", "already done")
        attempts = h.snapshot()["attempts"]
        failed = next(a for a in attempts if a["task"] == "solve")
        h.retry("solve", "retry the same model")
        self.assertEqual(h.snapshot()["status"]["compare"], "waiting")
        with self.assertRaises(ValueError):
            h.result("solve")
        self.assertEqual(study.work_ready(h)["solve"], "failed")
        self.assertEqual(h.result("solve")["attempt"], 2)
        h.put("model", model(), "repair")
        self.assertEqual(study.work_ready(h)["compare"], "done")
        self.assertEqual(h.result("solve")["attempt"], 3)
        self.assertEqual(digest(h.base / failed["artifact"]), failed["digest"])
        self.assertEqual(h.verify(), [])

    def test_selective_invalidation_reuse_and_stale_running_ticket(self):
        h = self.static()
        study.work_ready(h)
        before = h.snapshot()
        self.assertEqual(h.put("model", model()), [])
        self.assertEqual(h.snapshot(), before)
        self.assertEqual(h.put("model", model(q=2)), ["compare", "solve"])
        self.assertEqual(h.snapshot()["status"], dict(reference="done", solve="ready", compare="waiting"))
        old = h.claim("solve")
        stage(h, old)
        self.assertEqual(h.put("model", model(q=3)), ["compare", "solve"])
        for method, args in [(h.resolve, [old]), (h.submit, ["solve", old["instance"]]),
                             (h.result, ["solve"]), (h.result, ["compare"])]:
            with self.assertRaises(ValueError):
                method(*args)
        self.assertEqual(study.work_ready(h)["compare"], "failed")
        self.assertEqual(h.result("solve")["attempt"], 3)
        self.assertAlmostEqual(h.result("solve")["values"]["force"], 3000)
        after = h.snapshot()["attempts"]
        self.assertEqual(after[0], before["attempts"][0])
        self.assertEqual([(a["status"], a["obsolete"]) for a in after if a["task"] == "solve"],
                         [("done", 1), ("interrupted", 1), ("done", 0)])
        self.assertEqual(h.verify(), [])

    def test_expiry_recovery_retry_and_late_submission(self):
        h = self.static()
        for seconds in [True, 0, -1, 1.0, 86401]:
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                h.claim("solve", seconds=seconds)
        live = h.claim("reference")
        old = h.claim("solve", seconds=1)
        stage(h, old)
        expires = datetime.fromisoformat(old["budget"]["expires"])
        remaining = (expires - datetime.now(expires.tzinfo)).total_seconds()
        time.sleep(max(0, remaining) + 0.02)
        with self.assertRaisesRegex(ValueError, "expired"):
            h.submit("solve", old["instance"])
        self.assertEqual(h.recover(), ["solve"])
        missed=[e['detail'] for e in h.snapshot()['events'] if e['kind']=='interrupted']
        self.assertEqual(missed[-1]['trigger'],'lease_expired')
        self.assertEqual(missed[-1]['reason'],'lease expired')
        self.assertEqual(h.recover(), [])
        self.assertEqual(h.snapshot()["status"], dict(reference="running", solve="interrupted", compare="blocked"))
        h.retry("solve", "expired")
        new = h.claim("solve")
        self.assertEqual(new["attempt"], 2)
        for key in ("job", "instance", "write_scope"):
            self.assertNotEqual(new[key], old[key])
        study.work(h, new)
        study.work(h, live)
        self.assertEqual(study.work_ready(h)["compare"], "done")
        before = h.snapshot()
        for t in [old, new]:
            with self.assertRaises(ValueError):
                h.submit("solve", t["instance"])
        self.assertEqual(h.snapshot(), before)
        self.assertEqual(h.result("solve")["instance"], new["instance"])
        self.assertEqual(h.verify(), [])

    def test_recovery_targets_only_the_named_attempt(self):
        h = self.static()
        lost = h.claim("reference")
        live = h.claim("solve")
        h.close()
        with Hatchery(h.base) as resumed:
            self.assertEqual(resumed.recover("unknown"), [])
            with self.assertRaisesRegex(ValueError,'confirmed instance'):
                resumed.recover(reason='early return')
            self.assertEqual(resumed.recover(lost["instance"],reason='early return'), ["reference"])
            event=next(e['detail'] for e in resumed.snapshot()['events'] if e['kind']=='interrupted')
            self.assertEqual(event['trigger'],'confirmed_worker_exit')
            self.assertEqual(event['executor'],lost['executor'])
            self.assertEqual(event['reason'],'early return')
            resumed.retry("reference", "worker exited")
            fresh = resumed.claim("reference")
            self.assertEqual(resumed.recover(lost["instance"]), [])
            study.work(resumed, fresh)
            study.work(resumed, live)
            self.assertEqual(study.work_ready(resumed)["compare"], "done")
            self.assertEqual(resumed.result("solve")["instance"], live["instance"])
            self.assertEqual(resumed.result("reference")["instance"], fresh["instance"])
            self.assertEqual(resumed.verify(), [])

    def test_two_workers_match_serial_results(self):
        serial = self.static("serial", b=40, h=20)
        parallel = self.static("parallel", b=40, h=20)
        study.work_ready(serial)
        barrier = Barrier(2, timeout=10)

        def process_one():
            with Hatchery(parallel.base) as worker:
                ticket = worker.claim()
                barrier.wait()
                study.work(worker, ticket)
                study.work_ready(worker)
                return ticket["task"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(process_one) for _ in range(2)]
            self.assertEqual({f.result(timeout=20) for f in futures}, {"reference", "solve"})
        for h in (serial, parallel):
            self.assertTrue(study.react(h))
            self.assertEqual(study.work_ready(h)["inquiry"], "done")
            self.assertEqual(h.verify(), [])
        self.assertEqual(parallel.snapshot()["status"], serial.snapshot()["status"])
        self.assertEqual(len(parallel.snapshot()["attempts"]), 4)
        for task in ("reference", "solve", "compare", "inquiry"):
            self.assertEqual(parallel.result(task)["values"], serial.result(task)["values"])

    def test_concurrent_claim_and_submit_have_one_winner_each(self):
        h = self.static()

        def race(action):
            barrier = Barrier(3, timeout=10)

            def contender():
                with Hatchery(h.base) as worker:
                    barrier.wait()
                    try:
                        return action(worker)
                    except ValueError:
                        return None

            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = [pool.submit(contender) for _ in range(3)]
                results = [f.result(timeout=20) for f in futures]
            self.assertEqual(results.count(None), 2)
            return next(r for r in results if r is not None)

        t = race(lambda worker: worker.claim("solve"))
        self.assertEqual(len(h.snapshot()["attempts"]), 1)
        stage(h, t)
        path = race(lambda worker: worker.submit("solve", t["instance"]))
        self.assertEqual(h.snapshot()["attempts"][0]["artifact"], path)
        events = [e["kind"] for e in h.snapshot()["events"] if e["task"] == "solve"]
        self.assertEqual(events.count("running"), 1)
        self.assertEqual(events.count("done"), 1)
        self.assertEqual(h.verify(), [])


class BranchTests(Sandbox):
    def test_invalid_limits_are_computation_failures_not_physical_discrepancies(self):
        for run, patch in [("negative", {"atol": -2}), ("boolean", {"rtol": True}),
                           ("overflow", {"rtol": 1e308})]:
            with self.subTest(run=run):
                h = self.static(run)
                h.put("protocol", {**CASE, **patch})
                self.assertEqual(study.work_ready(h)["compare"], "failed")
                result = h.result("compare")
                self.assertEqual(result["commands"][0]["exit_code"], 1)
                self.assertTrue(result["anomalies"])
                self.assertFalse(study.react(h))
                self.assertEqual(h.verify(), [])

    def test_empty_spectrum_cannot_pass(self):
        case = dict(paper="A", claim="B", rows=[], atol=1e-6, rtol=0)
        try:
            h = study.create_spectrum(self.root, case)
        except ValueError:
            return  # Rejection at import is valid too.
        with h:
            state = study.work_ready(h)
            self.assertIn("failed", state.values())
            self.assertIn(state["compare"], ("blocked", "failed"))

    def test_do_not_route_modal_or_thermal_discrepancies_to_beam_inquiry(self):
        spectrum = dict(paper="A", claim="B", atol=1e-6, rtol=0,
                        rows=[dict(mu=0, gamma=0, delta=0, target=[0.5], n=4)])
        params = dict(L=1, k=5, h=2, q=7, T_left=320, T_inf=300)
        thermal = dict(CASE, params=params, units=dict(L="m", k="W/(m*K)", h="W/(m^2*K)",
                       q="W/m^3", T_left="K", T_inf="K", T_right="K", flux_left="W/m²", flux_right="W/m²",
                       balance="W/m²", max_free_residual="W/m²", max_node_error="K", max_mid_error="K"))
        with study.create_spectrum(self.root, spectrum, "modal") as modal, \
             study.create_heat(self.root, thermal, "thermal") as heat:
            heat.put("model", dict(n=thermal["n"], params=dict(params, q=14)))
            for h in (modal, heat):
                with self.subTest(run=h.meta["run"]):
                    state = study.work_ready(h)
                    self.assertEqual(state["compare"], "failed")
                    self.assertTrue(h.result("compare")["values"])
                    self.assertFalse(study.react(h))
                    self.assertNotIn("inquiry", h.snapshot()["tasks"])

    def test_normal_and_load_fault_receive_distinct_plans(self):
        normal = self.static(run="first")
        fault = self.static(run="second", q=2)
        self.assertEqual(normal.snapshot()["tasks"], fault.snapshot()["tasks"])
        self.assertEqual(study.work_ready(normal)["compare"], "done")
        self.assertFalse(study.react(normal))
        self.assertNotIn("inquiry", normal.snapshot()["tasks"])
        self.assertEqual(study.work_ready(fault)["compare"], "failed")
        self.assertTrue(study.react(fault))
        self.assertFalse(study.react(fault))
        decision = [e["detail"] for e in fault.snapshot()["events"] if e["kind"] == "plan"][-1]
        self.assertNotIn("inquiry", decision["before"])
        self.assertIn("inquiry", decision["after"])
        self.assertTrue(decision["reason"])
        self.assertEqual(decision["evidence"], fault.result("compare")["values"])
        t = fault.claim("inquiry")
        self.assertEqual(set(fault.resolve(t)), {"compare"})
        study.work(fault, t)
        self.assertEqual(fault.result("inquiry")["values"]["branch"], "equilibrium")
        self.assertTrue(study.reconcile(fault))
        report = read(fault.base / study.seal(fault))
        self.assertEqual(report["status"]["compare"], "failed")
        self.assertEqual(report["status"]["recheck"], "done")
        self.assertEqual(report["checks"], [])

    def test_corrected_model_retires_obsolete_inquiry(self):
        h = self.fault()
        self.assertTrue(study.reconcile(h))
        before = h.snapshot()["attempts"]
        affected = h.put("model", model(), "restore geometry")
        branch = {"inquiry", "inspect", "rebuild", "recheck"}
        self.assertEqual(set(affected), branch | {"solve", "compare"})
        status = study.work_ready(h)
        self.assertEqual(status["compare"], "done")
        self.assertEqual({status[k] for k in branch}, {"skipped"})
        self.assertEqual(len(h.snapshot()["attempts"]), len(before) + 2)
        self.assertEqual(h.verify(), [])

    def test_section_only_discrepancy(self):
        # Different inertia with compensating modulus leaves the tip unchanged.
        h = self.static(b=40, E=105000)
        self.assertEqual(study.work_ready(h)["compare"], "failed")
        self.assertEqual(h.result("compare")["anomalies"], ["I"])
        self.assertTrue(study.react(h))
        self.assertEqual(study.work_ready(h)["inquiry"], "done")
        self.assertEqual(h.result("inquiry")["values"]["branch"], "section")
        self.assertTrue(study.reconcile(h))
        self.assertEqual(h.snapshot()["status"]["recheck"], "done")

    def test_resume_after_inspect(self):
        h = self.fault()
        h.plan([step("inspect", "section_check", "verify", ["model", "protocol"], ["inquiry"])],
               "inspect before restart")
        self.assertEqual(study.work_ready(h)["inspect"], "done")
        before = h.snapshot()["attempts"]
        h.close()
        with Hatchery(h.base) as restarted:
            self.assertTrue(study.reconcile(restarted))
            state = restarted.snapshot()
            self.assertEqual(state["status"]["recheck"], "done")
            self.assertEqual(state["attempts"][:len(before)], before)
            self.assertFalse(study.reconcile(restarted))
            self.assertEqual(restarted.snapshot(), state)


if __name__ == "__main__":
    unittest.main()
