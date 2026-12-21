"""Pruebas del agrupador aislado con la situación DGT auditada."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias.config import DEFAULT_CONFIG
from emergencias.sources.datex2 import Datex2Source, classify_datex_measure
from emergencias.datex_grouping import notification_group_key, group_authorized_events
from test_datex_metadata_dgt03a import audited_xml


class DatexGroupingTests(unittest.TestCase):
    def setUp(self):
        self.events = Datex2Source("dgt_datex", {}, DEFAULT_CONFIG).parse(audited_xml())
        self.event = self.events[0]

    def test_audited_situation(self):
        """Cinco medidas autorizadas se agrupan en dos rutas."""
        routed = []
        for event in self.events:
            category = classify_datex_measure(event.metadata, event.category)["category"]
            routed.append((event, "meteo" if category == "snow" else "servicios"))
        groups = group_authorized_events(routed)
        self.assertEqual(len(groups), 2)
        self.assertEqual(sorted(len(items) for items in groups.values()), [1, 4])
        self.assertTrue(all(key.startswith("dgt_group:") for _, key in groups))

    def test_stable_content_changes(self):
        changed = copy.deepcopy(self.event)
        changed.metadata["datex_record_version"] = "999"
        changed.metadata["datex_restrictions"]["temporarySpeedLimit"] = ["40"]
        changed.severity = "critical"
        self.assertEqual(notification_group_key(self.event, "servicios"),
                         notification_group_key(changed, "servicios"))

    def test_distinct_routes(self):
        self.assertNotEqual(notification_group_key(self.event, "meteo"),
                            notification_group_key(self.event, "servicios"))

    def test_distinct_situations(self):
        changed = copy.deepcopy(self.event)
        changed.metadata["datex_situation_id"] = "different"
        self.assertNotEqual(notification_group_key(self.event, "meteo"),
                            notification_group_key(changed, "meteo"))

    def test_distinct_directions(self):
        changed = copy.deepcopy(self.event)
        location = changed.metadata["datex_locations"][0]
        location["road_directions"] = ["positive"]
        location["segments"][0]["road_directions"] = ["positive"]
        self.assertNotEqual(notification_group_key(self.event, "meteo"),
                            notification_group_key(changed, "meteo"))

    def test_distinct_segments(self):
        changed = copy.deepcopy(self.event)
        changed.metadata["datex_locations"][0]["segments"][0]["to"][0]["kilometre"] += 1
        self.assertNotEqual(notification_group_key(self.event, "meteo"),
                            notification_group_key(changed, "meteo"))

    def test_missing_scope(self):
        for field in ("datex_situation_id", "datex_locations"):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.event)
                changed.metadata.pop(field)
                self.assertEqual(notification_group_key(changed, "meteo"), changed.event_id)

    def test_other_sources(self):
        changed = copy.deepcopy(self.event)
        changed.source = "aemet_cap"
        self.assertEqual(notification_group_key(changed, "meteo"), changed.event_id)

    def test_no_mutation_and_order(self):
        before = [event.to_dict() for event in self.events]
        routed = [(event, "servicios") for event in self.events]
        self.assertEqual(group_authorized_events(routed),
                         group_authorized_events(reversed(routed)))
        self.assertEqual(before, [event.to_dict() for event in self.events])

    def test_only_supplied_records(self):
        groups = group_authorized_events([(self.event, "meteo")])
        self.assertEqual(sum(map(len, groups.values())), 1)


if __name__ == "__main__":
    unittest.main()
