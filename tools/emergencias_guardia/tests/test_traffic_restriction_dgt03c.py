"""Valida la nueva categoría sin enviar mensajes ni modificar configuración."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias.config import DEFAULT_CONFIG, _merge
from emergencias.models import Event, VALID_CATEGORIES, VALID_SEVERITIES
from emergencias.notifier import route_event


class TrafficRestrictionTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.event = Event("dgt_datex:test", "dgt_datex", "test",
                           "traffic_restriction", severity="high")
        self.propagation = self.config["notifications"]["propagation_filter"]

    def test_category(self):
        self.assertIn("traffic_restriction", VALID_CATEGORIES)
        self.assertEqual(self.event.category, "traffic_restriction")

    def test_default_denied(self):
        self.assertNotIn(self.event.category, self.propagation["categories"])
        self.assertIsNone(route_event(self.event, self.config))

    def test_missing_categories_denied(self):
        self.propagation.pop("categories")
        self.assertIsNone(route_event(self.event, self.config))

    def test_explicit_legacy_authorization(self):
        self.propagation["categories"].append(self.event.category)
        self.assertEqual(route_event(self.event, self.config), "servicios")

    def test_matrix_all_severities(self):
        for severity in VALID_SEVERITIES:
            with self.subTest(severity=severity):
                self.event.severity = severity
                self.propagation["rules"] = {key: [] for key in VALID_SEVERITIES}
                self.assertIsNone(route_event(self.event, self.config))
                self.propagation["rules"][severity].append(self.event.category)
                self.assertEqual(route_event(self.event, self.config), "servicios")

    def test_matrix_precedence(self):
        self.propagation["categories"].append(self.event.category)
        self.propagation["rules"] = {"high": []}
        self.assertIsNone(route_event(self.event, self.config))

    def test_legacy_config_preserved(self):
        supplied = {"notifications": {"propagation_filter": {
            "categories": ["snow", "wildfire"], "rules": {"high": ["snow"]}}}}
        merged = _merge(DEFAULT_CONFIG, supplied)
        self.assertEqual(merged["notifications"]["propagation_filter"]["categories"],
                         ["snow", "wildfire"])
        self.assertEqual(merged["notifications"]["propagation_filter"]["rules"],
                         {"high": ["snow"]})

    def test_expired_event_denied(self):
        self.propagation["rules"] = {"high": [self.event.category]}
        self.event.status = "resolved"
        self.assertIsNone(route_event(self.event, self.config))

    def test_existing_routes(self):
        for category, route in (("snow", "meteo"), ("wildfire", "emergencias"),
                                ("lane_closed", "servicios")):
            with self.subTest(category=category):
                event = Event("test:1", "test", "1", category, severity="high")
                self.assertEqual(route_event(event, self.config), route)


if __name__ == "__main__":
    unittest.main()
