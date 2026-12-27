import sys
import unittest

from pathlib import Path
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import farmacias_commands as commands


class FarmaciasNormalizationTests(unittest.TestCase):

    def test_original_commands(self):
        for text in (
            "farma",
            "FARMA",
            "Farma",
            "farma ayuda",
            "farma zaragoza",
            "farma zaragoza romareda",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    commands.normalize_farmacias_command(text),
                    text,
                )

    def test_synonyms(self):
        for text in (
            "farmacia",
            "farmacias",
            "/farma",
            "/farmacia",
            "/farmacias",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    commands.normalize_farmacias_command(text),
                    "farma",
                )

    def test_filtered_synonym(self):
        self.assertEqual(
            commands.normalize_farmacias_command(
                "farmacias zaragoza romareda"
            ),
            "farma zaragoza romareda",
        )

    def test_local_mention(self):
        self.assertEqual(
            commands.normalize_farmacias_command(
                "@[BOT-TEST] Farma romareda",
                "bot-test",
            ),
            "Farma romareda",
        )

    def test_foreign_mention(self):
        self.assertEqual(
            commands.normalize_farmacias_command(
                "@[OTRO-BOT] farma",
                "BOT-TEST",
            ),
            "",
        )

    def test_missing_local_identity(self):
        self.assertEqual(
            commands.normalize_farmacias_command(
                "@[BOT-TEST] farma"
            ),
            "",
        )

    def test_ordinary_messages(self):
        for text in (
            "Hola farmacia",
            "farmaceutico",
            "farmaciasXYZ",
            "texto normal",
            "@BOT-TEST farma",
            "",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    commands.normalize_farmacias_command(text),
                    "",
                )


class FarmaciasDestinationTests(unittest.TestCase):

    def test_explicit_prefix_priority(self):
        resolver = Mock(return_value="fedcba654321")

        result = commands.resolve_farmacias_meshcore_source(
            "ABCDEF123456",
            "NODE-TEST",
            resolver,
        )

        self.assertEqual(result, "abcdef123456")
        resolver.assert_not_called()

    def test_known_contact_compatibility(self):
        from unittest.mock import Mock
        from farmacias_commands import (
            resolve_farmacias_meshcore_source,
        )

        resolver = Mock(
            return_value="abcdef123456"
        )

        result = resolve_farmacias_meshcore_source(
            "",
            "NODE-TEST",
            resolver,
        )

        self.assertEqual(
            result,
            "abcdef123456",
        )

        resolver.assert_called_once_with(
            "NODE-TEST"
        )

    def test_unknown_or_ambiguous_contact(self):
        resolver = Mock(return_value="")

        self.assertEqual(
            commands.resolve_farmacias_meshcore_source(
                "",
                "UNKNOWN",
                resolver,
            ),
            "",
        )

    def test_missing_alias(self):
        resolver = Mock()

        self.assertEqual(
            commands.resolve_farmacias_meshcore_source(
                "",
                "",
                resolver,
            ),
            "",
        )

        resolver.assert_not_called()

    def test_invalid_explicit_prefix(self):
        resolver = Mock(return_value="abcdef123456")

        self.assertEqual(
            commands.resolve_farmacias_meshcore_source(
                "invalid-prefix",
                "NODE-TEST",
                resolver,
            ),
            "",
        )

        resolver.assert_not_called()

    def test_invalid_resolved_prefix(self):
        self.assertEqual(
            commands.resolve_farmacias_meshcore_source(
                "",
                "NODE-TEST",
                lambda _: "invalid-prefix",
            ),
            "",
        )


class FarmaciasProcessingTests(unittest.TestCase):

    def make_context(self, **kwargs):
        values = {
            "network": "meshcore",
            "source_id": "abcdef123456",
            "text": "farma",
            "channel": 4,
            "is_direct": False,
            "packet_id": "synthetic-packet",
        }
        values.update(kwargs)
        return commands.FarmaciasCommandContext(**values)

    @patch.dict("os.environ", {
        "FARMACIAS_COMMAND_ENABLED": "1",
        "FARMACIAS_MESHCORE_CHANNEL": "4",
    })
    def test_services_channel(self):
        limiter = Mock()
        limiter.check_and_record.return_value = (
            True, 0, False
        )

        client = Mock()
        client.query.return_value = ["synthetic-response"]

        with patch.object(commands, "_LIMITER", limiter):
            with patch.object(commands, "_CLIENT", client):
                sent = []

                self.assertTrue(
                    commands.handle_farmacias_command(
                        self.make_context(),
                        sent.append,
                    )
                )

                self.assertEqual(
                    sent, ["synthetic-response"]
                )

    @patch.dict("os.environ", {
        "FARMACIAS_COMMAND_ENABLED": "1",
        "FARMACIAS_MESHCORE_CHANNEL": "4",
    })
    def test_unauthorized_channel(self):
        client = Mock()

        with patch.object(commands, "_CLIENT", client):
            sent = []

            self.assertFalse(
                commands.handle_farmacias_command(
                    self.make_context(channel=2),
                    sent.append,
                )
            )

            self.assertEqual(sent, [])
            client.query.assert_not_called()

    @patch.dict("os.environ", {
        "FARMACIAS_COMMAND_ENABLED": "1",
        "FARMACIAS_MESHCORE_CHANNEL": "4",
    })
    def test_duplicate(self):
        limiter = Mock()
        limiter.check_and_record.return_value = (
            False, 0, True
        )

        client = Mock()

        with patch.object(commands, "_LIMITER", limiter):
            with patch.object(commands, "_CLIENT", client):
                sent = []

                self.assertTrue(
                    commands.handle_farmacias_command(
                        self.make_context(),
                        sent.append,
                    )
                )

                self.assertEqual(sent, [])
                client.query.assert_not_called()

    @patch.dict("os.environ", {
        "FARMACIAS_COMMAND_ENABLED": "1",
    })
    def test_api_unavailable(self):
        limiter = Mock()
        limiter.check_and_record.return_value = (
            True, 0, False
        )

        client = Mock()
        client.query.side_effect = RuntimeError(
            "synthetic-error"
        )

        with patch.object(commands, "_LIMITER", limiter):
            with patch.object(commands, "_CLIENT", client):
                sent = []

                commands.handle_farmacias_command(
                    self.make_context(is_direct=True),
                    sent.append,
                )

                self.assertEqual(
                    sent,
                    [
                        "Servicio de farmacias no "
                        "disponible temporalmente."
                    ],
                )


if __name__ == "__main__":
    unittest.main()
