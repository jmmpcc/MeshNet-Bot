"""Regresión de consolidación DGT sin acceso a red ni estado productivo."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias.config import DEFAULT_CONFIG
from emergencias.sources.datex2 import Datex2Source
from emergencias.notifier import route_event
from emergencias.datex_grouping import consolidate_authorized_group
from test_datex_metadata_dgt03a import audited_xml


class ConsolidationTests(unittest.TestCase):
    def setUp(self):
        events = Datex2Source("dgt_datex", {}, DEFAULT_CONFIG).parse(audited_xml())
        self.items = [e for e in events if route_event(e, DEFAULT_CONFIG) == "meteo"]

    def consolidate(self, items=None):
        return consolidate_authorized_group("meteo", self.items if items is None else items)

    def test_three_measures(self):
        result = self.consolidate()
        self.assertEqual(len(result["measures"]), 3)
        self.assertEqual(len(result["event_ids"]), 3)
        self.assertEqual(result["categories"], ["snow"])

    def test_order_and_no_mutation(self):
        before = [e.to_dict() for e in self.items]
        self.assertEqual(self.consolidate(), self.consolidate(reversed(self.items)))
        self.assertEqual(before, [e.to_dict() for e in self.items])

    def test_duplicate_and_new_id(self):
        duplicate = copy.deepcopy(self.items[0])
        duplicate.event_id = "dgt_datex:new"
        duplicate.source_event_id = "new"
        duplicate.metadata["datex_record_version"] = "999"
        original = self.consolidate()
        result = self.consolidate(self.items + [duplicate])
        self.assertEqual(original["semantic_hash"], result["semantic_hash"])
        self.assertEqual(len(result["event_ids"]), 4)
        self.assertEqual(len(result["measures"]), 3)

    def test_replacement_id(self):
        changed = copy.deepcopy(self.items)
        changed[0].event_id = "dgt_datex:replacement"
        changed[0].source_event_id = "replacement"
        self.assertEqual(self.consolidate()["semantic_hash"],
                         self.consolidate(changed)["semantic_hash"])

    def test_speed_change(self):
        changed = copy.deepcopy(self.items)
        speed = next(e for e in changed if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        speed.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["40"]
        self.assertNotEqual(self.consolidate()["semantic_hash"],
                            self.consolidate(changed)["semantic_hash"])

    def test_measure_removed(self):
        self.assertNotEqual(self.consolidate()["semantic_hash"],
                            self.consolidate(self.items[:-1])["semantic_hash"])

    def test_severity(self):
        changed = copy.deepcopy(self.items)
        changed[0].severity = "critical"
        self.assertEqual(self.consolidate(changed)["severity"], "critical")
        self.assertNotEqual(self.consolidate()["semantic_hash"],
                            self.consolidate(changed)["semantic_hash"])

    def test_vehicle_conditions(self):
        changed = copy.deepcopy(self.items)
        changed[0].metadata["datex_vehicle_conditions"] = [{"name": "vehicleType", "value": "bus"}]
        self.assertNotEqual(self.consolidate()["semantic_hash"],
                            self.consolidate(changed)["semantic_hash"])

    def test_different_scope_rejected(self):
        changed = copy.deepcopy(self.items)
        changed[0].metadata["datex_situation_id"] = "different"
        with self.assertRaises(ValueError):
            self.consolidate(changed)

    def test_other_source_rejected(self):
        changed = copy.deepcopy(self.items)
        changed[0].source = "aemet_cap"
        with self.assertRaises(ValueError):
            self.consolidate(changed)

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            self.consolidate([])

    def test_unverified_speed_preserved(self):
        changed = copy.deepcopy(self.items)
        speed = next(e for e in changed if "temporarySpeedLimit" in e.metadata["datex_restrictions"])
        speed.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["1.0"]
        result = self.consolidate(changed)
        self.assertTrue(any(m["metadata"]["datex_restrictions"].get("temporarySpeedLimit") == ["1.0"]
                            for m in result["measures"]))


if __name__ == "__main__":
    unittest.main()
