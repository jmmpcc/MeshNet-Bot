"""Prueba el ciclo agrupado, sin red ni acceso al estado de producción."""
import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias import notifier, storage
from emergencias.config import DEFAULT_CONFIG
from emergencias.datex_incremental import (
    acknowledge_datex_change, plan_datex_changes, retry_datex_change,
)
from emergencias.models import Event
from emergencias.sources.datex2 import Datex2Source
from test_datex_metadata_dgt03a import audited_xml


class IncrementalDatexTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["sources"]["dgt_datex"]["enabled"] = True
        n = self.config["notifications"]
        n["enabled"] = True
        n["inter_message_delay_seconds"] = 0
        n["incremental"]["batch_window_seconds"] = dict.fromkeys(n["routes"], 0)
        for route in n["routes"].values():
            route["meshcore_channel"] = 3
        self.config["areas"] = [{"type": "province", "name": "Huesca"}]
        self.events = Datex2Source("dgt_datex", {}, self.config).parse(audited_xml())
        self.now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        self.state = {}
        self.legacy = {}
        self.plan([])

    def plan(self, events=None, ok=True):
        self.now += timedelta(minutes=1)
        self.state, report = plan_datex_changes(
            self.state, self.legacy, self.events if events is None else events,
            self.config, self.now, source_ok=ok,
        )
        return report

    def ack_all(self):
        for key, item in list(self.state["pending"].items()):
            self.assertTrue(acknowledge_datex_change(
                self.state, key, item["snapshot"]["semantic_hash"], item["change"]))

    def test_five_to_two(self):
        report = self.plan()
        self.assertEqual(report["queued"]["new"], 2)
        self.assertEqual(sorted(len(i["snapshot"]["event_ids"])
                                for i in self.state["pending"].values()), [2, 3])
        self.assertEqual({i["snapshot"]["route"] for i in self.state["pending"].values()},
                         {"meteo", "servicios"})

    def test_restart_and_version_churn(self):
        self.plan()
        original = copy.deepcopy(self.state)
        self.state = json.loads(json.dumps(self.state))
        changed = copy.deepcopy(self.events)
        changed[0].event_id += ":replacement"
        changed[0].metadata.update(datex_record_version="999", missing_fetches=1)
        report = self.plan(changed)
        self.assertEqual(sum(report["queued"].values()), 0)
        for key, item in self.state["pending"].items():
            self.assertEqual(item["not_before"], original["pending"][key]["not_before"])
        self.ack_all()
        self.assertEqual(self.plan(changed)["pending"], 0)

    def test_changed_measure_after_delivery(self):
        self.plan()
        self.ack_all()
        changed = copy.deepcopy(self.events)
        speed = next(e for e in changed if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        speed.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["40"]
        self.assertEqual(self.plan(changed)["queued"]["updated"], 1)

    def test_partial_terminal_is_update(self):
        self.plan()
        self.ack_all()
        changed = copy.deepcopy(self.events)
        changed[0].status = "resolved"
        report = self.plan(changed)
        self.assertEqual(report["queued"]["updated"], 1)
        self.assertEqual(report["queued"]["resolved"], 0)

    def test_all_terminal(self):
        self.plan()
        self.ack_all()
        changed = copy.deepcopy(self.events)
        for event in changed:
            event.status = "resolved"
        self.assertEqual(self.plan(changed)["queued"]["resolved"], 2)
        self.ack_all()
        self.assertEqual(self.plan(changed)["pending"], 0)

    def test_unconfirmed_absence_not_resolution(self):
        self.plan()
        self.ack_all()
        self.assertEqual(self.plan([])["queued"]["resolved"], 0)
        self.assertEqual(self.plan()["pending"], 0)

    def test_source_error_and_other_source_check(self):
        self.plan()
        before = copy.deepcopy(self.state)
        report = self.plan([], ok=False)
        self.assertEqual(report["due"], 0)
        self.assertEqual(self.state, before)

    def test_geography_and_matrix(self):
        self.plan()
        self.config["areas"] = [{"type": "province", "name": "Teruel"}]
        self.assertEqual(self.plan()["pending"], 0)
        self.config["areas"] = [{"type": "province", "name": "Huesca"}]
        self.config["notifications"]["propagation_filter"]["rules"] = {"high": ["snow"]}
        report = self.plan()
        self.assertEqual(report["groups"], 1)
        self.assertEqual(report["queued"]["resolved"], 0)

    def test_independent_filtering(self):
        self.config["notifications"]["propagation_filter"]["rules"] = {"high": ["snow"]}
        self.plan()
        self.assertEqual(len(self.state["pending"]), 1)
        snapshot = next(iter(self.state["pending"].values()))["snapshot"]
        self.assertEqual(snapshot["categories"], ["snow"])
        self.assertEqual(len(snapshot["event_ids"]), 3)

    def test_target_removed(self):
        self.plan()
        self.config["notifications"]["routes"]["meteo"]["meshcore_channel"] = -1
        self.plan()
        self.assertEqual({i["snapshot"]["route"] for i in self.state["pending"].values()},
                         {"servicios"})

    def test_migration_with_old_pending_and_delivery(self):
        self.state = {}
        delivered = {}
        for e in self.events:
            route = notifier.route_event(e, self.config)
            delivered[e.event_id] = notifier._event_snapshot(e, route)
        self.legacy = {"initialized": True, "observed": copy.deepcopy(delivered),
                       "delivered": copy.deepcopy(delivered), "pending": []}
        self.legacy["delivered"].pop(self.events[0].event_id)
        self.legacy["pending"].append({"event_id": self.events[0].event_id})
        before = copy.deepcopy(self.legacy)
        self.plan()
        self.assertEqual(len(self.state["delivered"]), 1)
        self.assertEqual(len(self.state["pending"]), 1)
        self.assertEqual(self.legacy, before)

    def test_retry_and_stale_ack(self):
        self.plan()
        key, item = next(iter(self.state["pending"].items()))
        digest = item["snapshot"]["semantic_hash"]
        self.assertFalse(acknowledge_datex_change(self.state, key, "old", "new"))
        self.assertTrue(retry_datex_change(self.state, key, digest, "new", self.config, self.now))
        self.assertEqual(item["attempts"], 1)
        self.assertEqual(item["not_before"], self.now.timestamp() + 60)
        self.plan()
        self.assertEqual(self.state["pending"][key]["attempts"], 1)

    def test_disabled_then_reenabled(self):
        self.plan()
        self.config["notifications"]["enabled"] = False
        self.assertEqual(self.plan()["pending"], 0)
        self.config["notifications"]["enabled"] = True
        self.legacy = {"initialized": True}
        self.assertEqual(self.plan()["pending"], 0)

    def test_unknown_scope_and_other_source(self):
        changed = copy.deepcopy(self.events[0])
        changed.metadata.pop("datex_locations")
        other = Event("other:1", "municipal_json", "1", "lane_closed", province="Huesca")
        report = self.plan([changed, other])
        self.assertEqual(report["fallback"], 1)
        self.assertEqual(report["groups"], 0)

    def test_notifier_shadow_does_not_change_real_delivery(self):
        self.config["notifications"]["incremental"]["datex_grouping_shadow"] = True
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(storage, "STATE_FILE", Path(directory) / "state.json"), \
                 patch.object(notifier, "_send_message", return_value={"ok": True}) as sender, \
                 patch.object(notifier, "_audit_mesh_delivery"), \
                 patch.object(notifier, "dispatch_secondary_outputs") as secondary:
                notifier.process_incremental([], self.config, self.now, datex_source_ok=True)
                result = notifier.process_incremental(self.events, self.config, self.now, datex_source_ok=True)
                self.assertEqual(result["sent"], 5)
                self.assertEqual(result["datex_grouping_shadow"]["pending"], 2)
                self.assertEqual(sender.call_count, 5)
                secondary.assert_not_called()
                persisted = storage.load_state()["notifications"]
                self.assertEqual(len(persisted["incremental"]["delivered"]), 5)
                self.assertEqual(len(persisted["datex_grouping_shadow"]["delivered"]), 0)

    def test_default_no_shadow_state(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(storage, "STATE_FILE", Path(directory) / "state.json"):
                result = notifier.process_incremental(self.events, self.config, self.now)
                self.assertNotIn("datex_grouping_shadow", result)
                self.assertNotIn("datex_grouping_shadow", storage.load_state()["notifications"])


if __name__ == "__main__":
    unittest.main()
