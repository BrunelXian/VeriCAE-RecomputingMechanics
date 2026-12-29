"""Offline ledger checks on disposable software-only tasks."""
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.dispatch import digest, write
from src.hatchery import Hatchery
from src.ledger import replay


def task(name, *, uses=(), depends=(), **options):
    return dict(id=name, kind="record", objective="Read the supplied record",
                uses=list(uses), depends=list(depends), **options)


def complete(h, name, status="done"):
    ticket = h.claim(name)
    folder = h.output_directory(ticket)
    data = {"lines": 3}
    write(folder / "raw.json", data)
    identity = {k: ticket[k] for k in ("paper", "run", "claim", "task", "job", "attempt", "instance")}
    write(folder / "delivery.json", dict(
        **identity, status=status, values=data, units="1", method="fixture", gaps=[],
        anomalies=[], hypothesis="fixture", assumptions=[], next="none", artifacts=["raw.json"],
        commands=[dict(argv=["fixture"], exit_code=0)],
        evidence=dict(inputs=ticket["inputs"], raw_sha256=digest(folder / "raw.json"))))
    h.submit(name, ticket["instance"])
    return ticket


def renumber(state):
    for index, event in enumerate(state["events"], 1):
        event["id"] = index


class Invalidation(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.h = self.enterContext(Hatchery.create(root, "Sample", "Batch", "Read"))
        self.h.put("source", {"value": 1})
        self.h.plan([task("first", uses=["source"]), task("second", depends=["first"]),
                     task("other")], "offline fixture")

    def rejected(self, state):
        with self.assertRaises(ValueError):
            replay(state)
        self.assertTrue(self.h.verify(state))

    def test_false_affected_declaration(self):
        self.h.put("source", {"value": 2})
        state = self.h.snapshot()
        change = [e for e in state["events"] if e["kind"] == "input"][-1]
        change["detail"]["affected"] = []
        self.rejected(state)

    def test_new_input_with_entire_invalidation_block_lost(self):
        self.h.claim("first")
        before = self.h.snapshot()
        self.h.put("source", {"value": 2})
        after = self.h.snapshot()
        change = [e for e in after["events"] if e["kind"] == "input"][-1]
        before["inputs"] = after["inputs"]
        before["events"].append(dict(change, id=len(before["events"]) + 1))
        self.rejected(before)

    def test_block_order_membership_reason_and_truncation(self):
        self.h.put("source", {"value": 2})
        snapshot = self.h.snapshot()
        first, second = [i for i, e in enumerate(snapshot["events"]) if e["kind"] == "invalidated"]
        for mutation in ("duplicate", "missing", "unrelated", "reason", "order",
                         "split", "truncated", "missing_refresh", "duplicate_refresh"):
            with self.subTest(mutation=mutation):
                state = deepcopy(snapshot)
                events = state["events"]
                if mutation == "duplicate":
                    events.insert(first, deepcopy(events[first]))
                elif mutation == "missing":
                    events.pop(second)
                elif mutation == "unrelated":
                    events[second]["task"] = "other"
                elif mutation == "reason":
                    events[first]["detail"]["reason"] = "different"
                elif mutation == "order":
                    events[first], events[second] = events[second], events[first]
                elif mutation == "split":
                    events.insert(second, events.pop(second+1))
                elif mutation == "truncated":
                    del events[second+1:]
                elif mutation == "missing_refresh":
                    self.assertEqual(events.pop()["kind"], "ready")
                    state["status"]["first"] = "waiting"
                else:
                    events.append(dict(events[-1], detail={"previous": "ready"}))
                renumber(state)
                self.rejected(state)

    def test_diamond_running_repeated_revision_and_unrelated_receipt(self):
        h = self.h
        h.plan([task("left", depends=["first"]), task("merge", depends=["left", "second"])],
               "add a second route")
        other = complete(h, "other")
        for name in ("first", "second", "left"):
            complete(h, name)
        late = h.claim("merge")
        prior = h.snapshot()
        self.assertEqual(h.put("source", {"value": 1}), [])
        self.assertEqual(prior, h.snapshot())
        for value in (2, 3):
            self.assertEqual(h.put("source", {"value": value}), ["first", "left", "merge", "second"])
            self.assertEqual(h.result("other")["instance"], other["instance"])
            with self.assertRaises(ValueError):
                h.result("first")
            with self.assertRaisesRegex(ValueError, "obsolete"):
                h.submit("merge", late["instance"])
            self.assertEqual(h.verify(before=prior), [])
        state = h.snapshot()
        self.assertEqual(replay(state)["obsolete"], 4)
        self.assertEqual(state["attempts"][-1]["status"], "interrupted")
        self.assertEqual(complete(h, "first")["inputs"][0]["version"], 3)
        for name in ("left", "second", "merge"):
            ticket = complete(h, name)
            self.assertTrue(all(ref["version"] == 2 for ref in ticket["inputs"]))
        self.assertEqual(h.verify(before=prior), [])
        self.assertEqual(h.result("merge")["attempt"], 2)

    def test_retry_failure_and_conditional_branch(self):
        h = self.h
        h.plan([task("inspect", depends=["first"], inspect_failed=["first"],
                     only_on_failure=["first"], failure_values=["first"])], "inspect a failure")
        complete(h, "first", "failed")
        complete(h, "inspect")
        before = h.snapshot()
        h.retry("first", "try again")
        state = h.snapshot()
        self.assertEqual(replay(state, before=before)["obsolete"], 2)
        self.assertEqual(state["inputs"], before["inputs"])
        complete(h, "first")
        self.assertEqual(h.snapshot()["status"]["inspect"], "skipped")
        self.assertFalse(h.verify())
        with self.assertRaises(ValueError):
            h.retry("first", "already done")
        broken = deepcopy(state)
        broken["events"] = [e for e in broken["events"]
                            if not (e["kind"] == "invalidated" and e["task"] == "second")]
        renumber(broken)
        self.rejected(broken)

    def test_forged_retry_of_a_waiting_or_ready_task(self):
        state = self.h.snapshot()
        for name in ("first", "second"):
            broken = deepcopy(state)
            broken["events"].append(dict(kind="retry", task=name, detail=dict(reason="no failure")))
            renumber(broken)
            self.rejected(broken)

    def test_batch_interruption_one_refresh_and_resume(self):
        h = self.h
        h.plan([task("join", depends=["first", "other"])], "join two branches")
        a, b = h.claim("first"), h.claim("other")
        # Advance the fixture clock without sleeping or starting a process.
        with patch("src.hatchery.now", return_value=max(t["budget"]["expires"] for t in (a, b))):
            self.assertCountEqual(h.recover(), ["first", "other"])
        state = h.snapshot()
        self.assertEqual(state["status"]["join"], "blocked")
        self.assertEqual(h.verify(), [])
        broken = deepcopy(state)
        self.assertEqual(broken["events"].pop()["task"], "join")
        broken["status"]["join"] = "waiting"
        self.rejected(broken)
        with Hatchery(h.base) as resumed:
            self.assertEqual(resumed.recover(), [])
            for name in ("first", "other"):
                resumed.retry(name, "resume")
                self.assertEqual(complete(resumed, name)["attempt"], 2)
            self.assertEqual(resumed.snapshot()["status"]["join"], "ready")
            self.assertEqual(resumed.verify(before=state), [])
        self.assertEqual(h.result("first")["attempt"], 2)

    def test_independent_prefix_needed_for_self_consistent_edit(self):
        complete(self.h, "first")
        before = self.h.snapshot()
        self.h.put("source", {"value": 2})
        self.assertEqual(self.h.verify(before=before), [])
        for field in ("reason", "started"):
            state = self.h.snapshot()
            if field == "reason":
                state["events"][0]["detail"]["reason"] = "altered note"
            else:
                state["attempts"][0]["started"] = state["created"]
                state["attempts"][0]["started"] += "0"
            replay(state)
            with self.assertRaisesRegex(ValueError, "baseline"):
                replay(state, before=before)
            self.assertTrue(self.h.verify(state, before=before))

    def test_writer_omission_rolls_back_and_stale_database_blocks_intake(self):
        h = self.h
        complete(h, "other")
        before = h.snapshot()
        with patch.object(h, "_invalidate", return_value=[]):
            with self.assertRaisesRegex(ValueError, "affected"):
                h.put("source", {"value": 2})
        self.assertEqual(before, h.snapshot())
        h.put("source", {"value": 2})
        live = h.claim("first")
        with Hatchery(h.base) as other:
            other.db.execute("""UPDATE events SET detail=json_set(detail,'$.affected',json('[]'))
                                WHERE kind='input' AND json_extract(detail,'$.version')=2""")
        self.assertTrue(h.verify())
        with self.assertRaisesRegex(ValueError, "affected"):
            h.result("other")
        with self.assertRaisesRegex(ValueError, "affected"):
            h.submit("first", live["instance"])
        with self.assertRaisesRegex(ValueError, "affected"):
            h.recover(live["instance"])

    def test_noncurrent_input_and_database_pointer(self):
        h = self.h
        old = h.base / h.snapshot()["inputs"]["source"]["path"]
        h.put("source", {"value": 2})
        self.assertFalse(h.verify())
        old.write_bytes(b"{}")
        self.assertTrue(h.verify())
        h.db.execute("UPDATE tasks SET attempt=5 WHERE id='first'")
        self.assertIn("attempt pointer", str(h.verify()))
        with self.assertRaisesRegex(ValueError, "attempt pointer"):
            h.claim("first")
