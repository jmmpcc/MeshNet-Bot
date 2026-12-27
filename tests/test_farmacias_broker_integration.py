"""Integracion aislada del bloque Farmacias del Broker.

No importa el Broker ni inicializa dispositivos de radio.
"""

import ast
import os
import sys
import time
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "source"))

import farmacias_commands as commands


class InlineThread:
    """Ejecuta el trabajador sin crear hilos reales."""

    def __init__(self, target, **kwargs):
        self.target = target

    def start(self):
        self.target()


def load_broker_handler():
    """Extrae exclusivamente el bloque real de Farmacias."""

    source = (
        ROOT / "source" / "Meshtastic_Broker.py"
    ).read_text(encoding="utf-8")

    tree = ast.parse(source)

    matches = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue

        for child in node.body:
            if not isinstance(child, ast.ImportFrom):
                continue

            if child.module != "farmacias_commands":
                continue

            names = {item.name for item in child.names}

            if "resolve_farmacias_meshcore_source" in names:
                matches.append(node)

    if len(matches) != 1:
        raise AssertionError(
            f"Bloques Farmacias MeshCore: {len(matches)}"
        )

    function = ast.parse(
        "def process(self, data, alias, text_msg, "
        "kind, chan_idx):\n"
        "    pass\n"
    ).body[0]

    function.body = [
        matches[0],
        ast.Return(value=ast.Constant("CONTINUE")),
    ]

    module = ast.Module(
        body=[function],
        type_ignores=[],
    )

    ast.fix_missing_locations(module)

    namespace = {
        "os": os,
        "time": time,
        "threading": SimpleNamespace(
            Thread=InlineThread
        ),
        "_env_truthy": lambda name, default="0": (
            os.getenv(name, default).strip().lower()
            in {"1", "true", "yes", "on"}
        ),
    }

    exec(
        compile(module, "<broker-farmacias>", "exec"),
        namespace,
    )

    return namespace["process"]


class BrokerFarmaciasIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "FARMACIAS_COMMAND_ENABLED": "1",
                "FARMACIAS_MESHCORE_CHANNEL": "4",
                "FARMACIAS_DM_INTER_MESSAGE_DELAY_SECONDS": "0",
                "MESHCORE_LOCAL_NAME": "BOT-TEST",
            },
        )

        self.environment.start()
        self.addCleanup(self.environment.stop)

        self.engine = Mock()
        self.engine._farmacias_contact_prefix.return_value = ""

        self.handler = load_broker_handler()

        self.client = Mock()
        self.client.query.return_value = ["synthetic-response"]

        self.limiter = Mock()
        self.limiter.check_and_record.return_value = (
            True, 0, False
        )

        client_patch = patch.object(
            commands, "_CLIENT", self.client
        )

        limiter_patch = patch.object(
            commands, "_LIMITER", self.limiter
        )

        client_patch.start()
        limiter_patch.start()

        self.addCleanup(client_patch.stop)
        self.addCleanup(limiter_patch.stop)

    def receive(
        self,
        text="farma",
        prefix="",
        alias="NODE-TEST",
        channel=4,
        kind="chan",
    ):
        return self.handler(
            self.engine,
            {
                "pubkey_prefix": prefix,
                "id": "synthetic-packet",
            },
            alias,
            text,
            kind,
            channel,
        )

    def assert_no_transmission(self):
        self.engine.enqueue_send_contact.assert_not_called()
        self.engine.enqueue_send_channel.assert_not_called()
        self.client.query.assert_not_called()

    def test_explicit_destination(self):
        result = self.receive(
            prefix="abcdef123456"
        )

        self.assertIsNone(result)

        self.engine.enqueue_send_contact.assert_called_once_with(
            "abcdef123456",
            "synthetic-response",
        )

        self.engine._farmacias_contact_prefix.assert_not_called()

    def test_known_contact_without_event_prefix(self):

        self.engine._farmacias_contact_prefix.return_value = (
            "abcdef123456"
        )

        result = self.receive()

        self.assertIsNone(result)

        self.engine.enqueue_send_contact.assert_called_once_with(
            "abcdef123456",
            "synthetic-response",
        )

    def test_conflicting_contact_without_event_prefix(self):

        self.engine._farmacias_contact_prefix.return_value = ""

        result = self.receive(
            alias="AMBIGUOUS-CONTACT",
            prefix="",
        )

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_explicit_prefix_with_conflicting_alias(self):
        self.engine._farmacias_contact_prefix.return_value = (
            "fedcba654321"
        )

        result = self.receive(
            prefix="abcdef123456",
            alias="KNOWN-CONTACT",
        )

        self.assertIsNone(result)

        self.engine.enqueue_send_contact.assert_called_once_with(
            "abcdef123456",
            "synthetic-response",
        )

        self.engine._farmacias_contact_prefix.assert_not_called()

    def test_direct_message_without_prefix(self):
        result = self.receive(
            prefix="",
            channel=None,
            kind="contact",
        )

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_unknown_destination_consumed(self):
        result = self.receive()

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_invalid_destination_consumed(self):
        result = self.receive(
            prefix="invalid-prefix"
        )

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_unauthorized_channel(self):
        result = self.receive(
            prefix="abcdef123456",
            channel=2,
        )

        self.assertEqual(result, "CONTINUE")
        self.assert_no_transmission()

    def test_disabled_command(self):
        os.environ["FARMACIAS_COMMAND_ENABLED"] = "0"

        result = self.receive(
            prefix="abcdef123456"
        )

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_direct_message(self):
        result = self.receive(
            prefix="abcdef123456",
            channel=None,
            kind="contact",
        )

        self.assertIsNone(result)

        self.engine.enqueue_send_contact.assert_called_once()

    def test_local_mention(self):
        result = self.receive(
            text="@[BOT-TEST] farmacias zaragoza romareda",
            prefix="abcdef123456",
        )

        self.assertIsNone(result)

        context = self.client.query.call_args.args[0]

        self.assertEqual(
            context.text,
            "farma zaragoza romareda",
        )

    def test_foreign_mention(self):
        result = self.receive(
            text="@[OTHER-BOT] farma",
            prefix="abcdef123456",
        )

        self.assertEqual(result, "CONTINUE")
        self.assert_no_transmission()

    def test_ordinary_message(self):
        result = self.receive(
            text="Hola, buenos dias",
            prefix="abcdef123456",
        )

        self.assertEqual(result, "CONTINUE")
        self.assert_no_transmission()

    def test_duplicate_packet(self):
        self.limiter.check_and_record.return_value = (
            False, 0, True
        )

        result = self.receive(
            prefix="abcdef123456"
        )

        self.assertIsNone(result)
        self.assert_no_transmission()

    def test_rate_limit(self):
        self.limiter.check_and_record.return_value = (
            False, 120, False
        )

        self.receive(
            prefix="abcdef123456"
        )

        self.client.query.assert_not_called()

        args = (
            self.engine.enqueue_send_contact.call_args.args
        )

        self.assertEqual(args[0], "abcdef123456")
        self.assertIn("2 min", args[1])

    def test_all_fragments_preserved(self):
        self.client.query.return_value = [
            f"fragment-{i}" for i in range(10)
        ]

        self.receive(
            prefix="abcdef123456"
        )

        self.assertEqual(
            self.engine.enqueue_send_contact.call_count,
            10,
        )

    def test_api_error(self):
        self.client.query.side_effect = RuntimeError(
            "synthetic-error"
        )

        self.receive(
            prefix="abcdef123456"
        )

        self.engine.enqueue_send_contact.assert_called_once_with(
            "abcdef123456",
            "Servicio de farmacias no disponible temporalmente.",
        )


if __name__ == "__main__":
    unittest.main()
