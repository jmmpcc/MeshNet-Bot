"""Pruebas sin importar el Broker ni Telegram ni instanciar transportes."""
import ast
import asyncio
import json
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source"))
# Extraer exclusivamente las definiciones del anuncio; no importar el Broker.
advert = ModuleType("meshcore_advert")
advert.__dict__.update(asyncio=asyncio, threading=__import__("threading"), time=time)
broker_tree = ast.parse((ROOT / "source/Meshtastic_Broker.py").read_text(encoding="utf-8"))
definitions = [
    node for node in broker_tree.body
    if getattr(node, "name", None) in {"AdvertController", "handle_advert_control"}
    or (isinstance(node, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id.startswith("MC_ADVERT_")
        for target in node.targets
    ))
]
exec(compile(ast.Module(body=definitions, type_ignores=[]), "<synthetic-advert>", "exec"), advert.__dict__)
AdvertController = advert.AdvertController
handle_advert_control = advert.handle_advert_control


def drive(coro):
    """Los dobles async nunca suspenden; no se crea un loop ni socket real."""
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    finally:
        coro.close()
    raise AssertionError("El doble de prueba suspendió inesperadamente")


def fake_submit(coro, _loop):
    return SimpleNamespace(result=lambda **_kw: drive(coro), cancel=coro.close)


def setUpModule():
    global guards
    guards = [
        patch.object(socket, "socket", side_effect=AssertionError("socket prohibido")),
        patch.object(socket, "create_connection", side_effect=AssertionError("red prohibida")),
        patch.object(subprocess, "Popen", side_effect=AssertionError("proceso prohibido")),
    ]
    for guard in guards:
        guard.start()


def tearDownModule():
    for guard in reversed(guards):
        guard.stop()


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.ok_type = object()
        self.event = self.ok_type

        async def send_advert(*, flood):
            self.sent.append(flood)
            return SimpleNamespace(type=self.event)

        self.controller = AdvertController()
        self.engine = SimpleNamespace(
            _mc=SimpleNamespace(commands=SimpleNamespace(send_advert=send_advert)),
            _loop=SimpleNamespace(is_running=lambda: True), _connected=True,
            _advert_controller=self.controller,
        )
        self.clock = patch.object(advert.time, "monotonic", return_value=1000)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        submit = patch.object(advert.asyncio, "run_coroutine_threadsafe", side_effect=fake_submit)
        submit.start()
        self.addCleanup(submit.stop)

    def request(self, mode):
        return handle_advert_control(self.engine, {"mode": mode}, ("127.0.0.1", 1), self.ok_type)

    def test_local(self):
        self.assertTrue(self.request("local")["accepted"])
        self.assertEqual(self.sent, [False])

    def test_flood(self):
        self.assertTrue(self.request("flood")["accepted"])
        self.assertEqual(self.sent, [True])

    def test_status_read_only(self):
        self.assertTrue(self.request("status")["ok"])
        self.assertEqual(self.sent, [])

    def test_cooldown_shared(self):
        self.request("local")
        self.assertEqual(self.request("flood")["error"], "advert_cooldown")
        self.assertEqual(self.sent, [False])
        self.now.return_value = 1060
        self.assertTrue(self.request("flood")["ok"])

    def test_flood_cooldown(self):
        self.request("flood")
        self.now.return_value = 1060
        self.assertTrue(self.request("local")["ok"])
        self.now.return_value = 1120
        self.assertEqual(self.request("flood")["retry_after"], 180)
        self.now.return_value = 1300
        self.assertTrue(self.request("flood")["ok"])

    def test_nonlocal_and_invalid(self):
        for addr in [("192.0.2.1", 1), ("::1", 1), None]:
            self.assertEqual(handle_advert_control(self.engine, {"mode": "flood"}, addr, self.ok_type)["error"], "advert_local_only")
        for params in [{}, {"mode": True}, {"mode": "flood", "retry": 4}, {"mode": "FLOOD"}, {"mode": []}]:
            self.assertEqual(handle_advert_control(self.engine, params, ("127.0.0.1", 1), self.ok_type)["error"], "invalid_mode")
        self.assertEqual(self.sent, [])

    def test_disconnected_and_unsupported(self):
        self.engine._connected = False
        self.assertEqual(self.request("local")["error"], "meshcore_not_connected")
        self.engine._connected = True
        self.engine._mc.commands = None
        self.assertEqual(self.request("local")["error"], "advert_unavailable")
        self.assertEqual(self.sent, [])

    def test_busy(self):
        self.controller._inflight = True
        self.assertEqual(self.request("flood")["error"], "advert_busy")
        self.assertEqual(self.sent, [])

    def test_error_no_retry(self):
        self.event = object()
        self.assertEqual(self.request("flood")["error"], "advert_rejected")
        self.assertEqual(self.request("flood")["error"], "advert_cooldown")
        self.assertEqual(self.sent, [True])
        self.assertEqual(self.request("status")["last_result"], "advert_rejected")

    def test_timeout_unknown_no_retry(self):
        def timeout(coro, loop):
            coro.close()
            return SimpleNamespace(result=Mock(side_effect=TimeoutError), cancel=Mock())
        with patch.object(advert.asyncio, "run_coroutine_threadsafe", side_effect=timeout):
            self.assertEqual(self.request("local")["error"], "advert_unknown")
        self.assertEqual(self.request("local")["error"], "advert_cooldown")
        self.assertEqual(self.sent, [])

    def test_session_replaced_before_dispatch(self):
        def replace_session(coro, loop):
            self.engine._mc = object()
            return fake_submit(coro, loop)
        with patch.object(advert.asyncio, "run_coroutine_threadsafe", side_effect=replace_session):
            self.assertEqual(self.request("flood")["error"], "meshcore_not_connected")
        self.assertEqual(self.sent, [])

    def test_missing_ok_event_never_accepted(self):
        self.assertEqual(self.controller.request(self.engine, "local", None)["error"], "advert_unavailable")
        self.assertEqual(self.sent, [])


class BotTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.messages = []
        self.replies = []

        async def reply(text, **kwargs):
            self.messages.append((text, kwargs))

        async def answer(*args, **kwargs):
            self.replies.append((args, kwargs))

        async def fake_thread(fn, *args):
            return fn(*args)

        def ctrl(*args):
            self.calls.append(args)
            return {"ok": True, "accepted": True}

        src = (ROOT / "source/Telegram_Bot_Broker.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        names = {"_mc_advert_allowed", "_mc_advert_prompt", "_mc_advert_result", "mc_advert_cmd", "mc_advert_cb"}
        code = ast.Module(body=[node for node in tree.body if getattr(node, "name", None) in names], type_ignores=[])
        self.ns = {
            "Update": object, "ContextTypes": SimpleNamespace(DEFAULT_TYPE=object),
            "is_admin": lambda uid: uid == 1, "time": time,
            "InlineKeyboardButton": lambda text, **kw: SimpleNamespace(text=text, **kw),
            "InlineKeyboardMarkup": lambda buttons: buttons,
            "asyncio": SimpleNamespace(to_thread=fake_thread), "_broker_ctrl": ctrl,
        }
        exec(compile(code, "<synthetic-bot>", "exec"), self.ns)
        self.user = SimpleNamespace(id=1)
        self.chat = SimpleNamespace(type="private")
        self.query = SimpleNamespace(data="", answer=answer, edit_message_text=reply)
        self.update = SimpleNamespace(effective_user=self.user, effective_chat=self.chat,
                                      effective_message=SimpleNamespace(reply_text=reply),
                                      callback_query=self.query)
        self.context = SimpleNamespace(args=[], user_data={})

    def command(self, *args):
        self.context.args = list(args)
        drive(self.ns["mc_advert_cmd"](self.update, self.context))

    def click(self, action):
        self.query.data = "mc_advert:" + self.context.user_data["mc_advert_pending"][0] + ":" + action
        drive(self.ns["mc_advert_cb"](self.update, self.context))

    def test_menu_confirm_flood_one_shot(self):
        self.command()
        self.click("flood")
        self.assertEqual(self.calls, [])
        self.click("send")
        self.assertEqual(self.calls[0][1], {"mode": "flood"})
        drive(self.ns["mc_advert_cb"](self.update, self.context))
        self.assertEqual(len(self.calls), 1)

    def test_direct_local_requires_confirmation(self):
        self.command("local")
        self.assertEqual(self.calls, [])
        self.click("send")
        self.assertEqual(self.calls[0][1], {"mode": "local"})

    def test_cancel_expired_forged_and_unauthorized(self):
        self.command("flood")
        self.click("cancel")
        self.assertEqual(self.calls, [])
        self.command("flood")
        nonce, mode, _ = self.context.user_data["mc_advert_pending"]
        self.context.user_data["mc_advert_pending"] = (nonce, mode, 0)
        self.click("send")
        self.command("flood")
        self.query.data = "mc_advert:forged:send"
        drive(self.ns["mc_advert_cb"](self.update, self.context))
        self.user.id = 2
        self.click("send")
        self.command("flood")
        self.assertEqual(self.calls, [])

    def test_group_rejected_and_help_no_transmission(self):
        self.chat.type = "group"
        self.command("flood")
        self.assertNotIn("mc_advert_pending", self.context.user_data)
        self.chat.type = "private"
        self.command("ayuda")
        self.command("flood", "extra")
        self.assertEqual(self.calls, [])

    def test_status(self):
        self.command("estado")
        self.assertEqual(self.calls[0][1], {"mode": "status"})

    def test_unknown_does_not_claim_success(self):
        self.assertNotIn("aceptado", self.ns["_mc_advert_result"]({"ok": False}, "flood"))


class SourceContracts(unittest.TestCase):
    def test_control_dispatch_and_peer(self):
        tree = ast.parse((ROOT / "source/Meshtastic_Broker.py").read_text(encoding="utf-8"))
        server = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "_BacklogServer")
        method = next(node for node in server.body if getattr(node, "name", None) == "_handle_client")
        controller = Mock()
        controller.request.return_value = {"ok": True, "accepted": True}
        ns = {"socket": SimpleNamespace(socket=object), "json": json,
              "MESHCORE_ENGINE": SimpleNamespace(_advert_controller=controller),
              "handle_advert_control": handle_advert_control,
              "_MCEventType": SimpleNamespace(OK="ok")}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "<synthetic-control>", "exec"), ns)
        dispatch = ns["_handle_client"]
        for addr, expected in [(("192.0.2.1", 1), False), (("127.0.0.1", 1), True)]:
            conn = Mock()
            conn.recv.return_value = b'{"cmd":"MESHCORE_ADVERT","params":{"mode":"flood"}}\n'
            dispatch(SimpleNamespace(_client_timeout_sec=10), conn, addr)
            self.assertEqual(json.loads(conn.sendall.call_args.args[0])["ok"], expected)
            conn.close.assert_called_once()
        controller.request.assert_called_once_with(ns["MESHCORE_ENGINE"], "flood", "ok")

    def test_sources_compile_and_routes_registered(self):
        b = (ROOT / "source/Meshtastic_Broker.py").read_text(encoding="utf-8")
        t = (ROOT / "source/Telegram_Bot_Broker.py").read_text(encoding="utf-8")
        compile(b, "broker", "exec")
        compile(t, "bot", "exec")
        self.assertIn('elif cmd == "MESHCORE_ADVERT":', b)
        self.assertIn('self._advert_controller = AdvertController()', b)
        self.assertIn('CommandHandler("mc_advert", mc_advert_cmd)', t)
        self.assertLess(t.index('CallbackQueryHandler(mc_advert_cb'), t.index('CallbackQueryHandler(on_cb)'))


if __name__ == "__main__":
    unittest.main()
