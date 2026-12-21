"""Pruebas de entrega agrupada: broker, auditoría y secundarios simulados."""
import copy
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from emergencias import notifier, storage
from emergencias.config import DEFAULT_CONFIG
from emergencias.datex_formatters import format_datex_group
from emergencias.sources.datex2 import Datex2Source
from test_datex_metadata_dgt03a import audited_xml


class DatexDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(DEFAULT_CONFIG)
        self.cfg["sources"]["dgt_datex"]["enabled"] = True
        self.cfg["areas"] = [{"type": "province", "name": "Huesca"}]
        n = self.cfg["notifications"]
        n.update(enabled=True, inter_message_delay_seconds=0)
        n["incremental"]["datex_grouping_enabled"] = True
        n["incremental"]["batch_window_seconds"] = dict.fromkeys(n["routes"], 0)
        for route in n["routes"].values():
            route.update(meshcore_channel=3, meshtastic_channel=1)
        self.events = Datex2Source("dgt_datex", {}, self.cfg).parse(audited_xml())
        self.now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for name, context in (
            ("path", patch.object(storage, "STATE_FILE", Path(self.tmp.name) / "state.json")),
            ("send", patch.object(notifier, "_send_message", return_value={"ok": True})),
            ("audit", patch.object(notifier, "_audit_mesh_delivery")),
            ("secondary", patch.object(notifier, "dispatch_secondary_outputs",
                                       return_value={"aprs_rf": {}, "aprsis_bulletin": {}})),
        ):
            setattr(self, name, context.start())
            self.addCleanup(context.stop)
        self.run_check([])

    def run_check(self, events=None, ok=True):
        self.now += timedelta(minutes=10)
        return notifier.process_incremental(self.events if events is None else events,
                                            self.cfg, self.now, datex_source_ok=ok)

    def test_five_to_two_real_path(self):
        report = self.run_check()
        self.assertEqual(report["sent"], 2)
        self.assertEqual(self.send.call_count, 2)
        messages = [c.args[2] for c in self.send.call_args_list]
        self.assertTrue(any("30 km/h" in m and "No adelantar" in m and "Cadenas" in m for m in messages))
        self.assertTrue(any("pesados y buses" in m for m in messages))
        self.assertTrue(all(len(m.encode()) <= 140 for m in messages))
        self.assertEqual(self.run_check()["sent"], 0)
        self.secondary.assert_not_called()

    def test_partial_target_failure(self):
        self.cfg["notifications"]["transport"] = "both"
        self.send.side_effect = [{"ok": True}, {"ok": False}, {"ok": True}, {"ok": True}]
        self.assertEqual(self.run_check()["datex_grouping"]["failed"], 1)
        self.send.reset_mock(side_effect=True)
        self.send.return_value = {"ok": True}
        self.run_check()
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(self.send.call_args.args[1]["network"], "meshtastic")

    def test_metadata_change_and_new_id(self):
        self.run_check()
        self.send.reset_mock()
        e = next(e for e in self.events if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        e.event_id += ":new"
        e.metadata["datex_record_version"] = "99"
        self.assertEqual(self.run_check()["sent"], 0)
        e.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["40"]
        self.assertEqual(self.run_check()["sent"], 1)
        self.assertIn("40 km/h", self.send.call_args.args[2])

    def test_partial_terminal_then_restart(self):
        self.run_check()
        self.events[0].status = "resolved"
        self.send.reset_mock()
        self.assertEqual(self.run_check()["sent"], 1)
        self.assertIn("ACTUALIZACIÓN", self.send.call_args.args[2])
        self.assertEqual(self.run_check()["sent"], 0)

    def test_total_terminal(self):
        self.run_check()
        self.send.reset_mock()
        for e in self.events:
            e.status = "resolved"
        self.assertEqual(self.run_check()["sent"], 2)
        self.assertTrue(all("FINALIZADA" in c.args[2] for c in self.send.call_args_list))
        self.assertEqual(self.run_check()["sent"], 0)

    def test_matrix_revoked_while_pending(self):
        self.send.return_value = {"ok": False}
        self.run_check()
        self.cfg["notifications"]["propagation_filter"]["rules"] = {}
        self.send.reset_mock()
        self.run_check()
        self.send.assert_not_called()

    def test_source_error(self):
        self.send.return_value = {"ok": False}
        self.run_check()
        self.send.reset_mock()
        self.run_check([], ok=False)
        self.send.assert_not_called()

    def test_unknown_free_text_fallback(self):
        self.events[0].description = "Aviso adicional no estructurado"
        self.run_check()
        # Las tres medidas meteorológicas conservan salida individual.
        self.assertEqual(self.send.call_count, 4)

    def test_small_limit_fallback(self):
        self.cfg["notifications"]["max_bytes"] = 60
        self.run_check()
        self.assertEqual(self.send.call_count, 5)

    def test_emergencies_secondary_original(self):
        for e in self.events[:2]:
            e.category = "road_closed"
        self.run_check(self.events[:2])
        self.assertEqual(self.secondary.call_count, 2)
        self.assertEqual({c.args[0].event_id for c in self.secondary.call_args_list},
                         {e.event_id for e in self.events[:2]})

    def test_no_synthetic_universal_closure(self):
        members = [e for e in self.events if e.category == "lane_closed"]
        message = format_datex_group(members, "servicios", "new")
        self.assertIn("RESTRICCIÓN VIAL", message)
        self.assertNotIn("CORTE DE TRÁFICO", message)

    def test_pending_reauthorized(self):
        self.send.return_value = {"ok": False}
        self.run_check()
        self.cfg["notifications"]["propagation_filter"]["rules"] = {}
        self.run_check()
        self.cfg["notifications"]["propagation_filter"].pop("rules")
        self.send.reset_mock()
        self.send.return_value = {"ok": True}
        self.assertEqual(self.run_check()["sent"], 2)

    def test_fallback_after_semantic_only_change(self):
        self.run_check()
        event = next(e for e in self.events if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        event.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["1.0"]
        self.send.reset_mock()
        self.assertEqual(self.run_check()["sent"], 3)
        self.assertEqual(self.run_check()["sent"], 0)

    def test_revert_pending_semantic_change(self):
        self.run_check()
        event = next(e for e in self.events if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        event.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["40"]
        self.send.return_value = {"ok": False}
        self.run_check()
        self.cfg["notifications"]["incremental"]["datex_grouping_enabled"] = False
        self.send.return_value = {"ok": True}
        self.assertEqual(self.run_check()["sent"], 3)
        self.assertEqual(self.run_check()["sent"], 0)

    def test_migration_legacy_terminal_pending(self):
        """Cinco FIN históricos sobreviven a la activación y a su ventana."""
        self.cfg["notifications"]["incremental"]["datex_grouping_enabled"] = False
        for event in self.events:
            event.metadata = {}
        self.assertEqual(self.run_check()["sent"], 5)
        self.cfg["notifications"]["incremental"]["batch_window_seconds"] = dict.fromkeys(
            self.cfg["notifications"]["routes"], 1800)
        for event in self.events:
            event.status = "resolved"
            event.raw_hash = event.content_hash()
        self.assertEqual(self.run_check()["pending"], 5)
        self.send.reset_mock()
        self.cfg["notifications"]["incremental"]["datex_grouping_enabled"] = True
        self.assertEqual(self.run_check()["pending"], 5)
        self.send.assert_not_called()
        self.assertEqual(self.run_check()["pending"], 5)
        self.assertEqual(self.run_check()["sent"], 5)
        self.assertEqual(self.run_check()["pending"], 0)
        self.assertEqual(self.send.call_count, 5)
        self.assertTrue(all("FINALIZADA" in c.args[2] for c in self.send.call_args_list))

    def test_migration_metadata_without_replay(self):
        """La primera recogida enriquecida no repite entregas históricas."""
        self.cfg["notifications"]["incremental"]["datex_grouping_enabled"] = False
        historical = copy.deepcopy(self.events)
        for event in historical:
            event.metadata = {}
        self.assertEqual(self.run_check(historical)["sent"], 5)
        self.send.reset_mock()
        self.cfg["notifications"]["incremental"]["datex_grouping_enabled"] = True
        self.assertEqual(self.run_check()["sent"], 0)
        state = storage.load_state()["notifications"]["datex_grouping_active"]
        self.assertEqual(len(state["observed"]), 2)
        self.assertEqual(len(state["delivered"]), 2)
        self.assertFalse(state["pending"])
        self.assertEqual(self.run_check()["sent"], 0)
        self.send.assert_not_called()

    def test_unknown_speed_no_translation(self):
        event = next(e for e in self.events if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        event.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["1.0"]
        self.assertIsNone(format_datex_group([event], "meteo", "new"))


if __name__ == "__main__":
    unittest.main()
