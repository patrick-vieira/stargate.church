import concurrent.futures
from contextlib import closing
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from gateway import Denied, Gateway, server, supervise


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "state.sqlite"
        self.calls = []
        self.clock = 1000000

    def transport(self, provider, payload):
        self.calls.append((provider, payload))
        return 200, {"choices": [], "usage": {"total_tokens": 1}}

    def gateway(self, provider="groq", transport=None):
        return Gateway(
            self.state,
            provider,
            "fixture:free",
            transport or self.transport,
            lambda: self.clock,
        )

    def body(self, **kwargs):
        return (
            dict(
                model="fixture:free",
                messages=[{"role": "user", "content": "Oi"}],
                max_tokens=1,
            )
            | kwargs
        )

    def test_twenty_first_denied_after_restart(self):
        for _ in range(20):
            self.gateway().call(self.body())
        with self.assertRaises(Denied):
            self.gateway().call(self.body())
        self.assertEqual(len(self.calls), 20)

    def test_token_ceiling_reserved_before_transport(self):
        g = self.gateway()
        g.call(self.body(messages=[{"role": "user", "content": "x" * 50000}]))
        with self.assertRaises(Denied):
            g.call(self.body(messages=[{"role": "user", "content": "x" * 50000}]))
        self.assertEqual(len(self.calls), 1)

    def test_429_latch_survives_restart_and_day(self):
        def limited(provider, payload):
            self.calls.append(payload)
            return 429, {"error": "SECRET"}

        with self.assertRaises(Denied):
            self.gateway(transport=limited).call(self.body())
        self.clock += 86401
        for _ in range(5):
            with self.assertRaises(Denied):
                self.gateway(transport=limited).call(self.body())
        self.assertEqual(len(self.calls), 1)

    def test_http_retries_exactly_one_upstream_and_no_secret(self):
        def limited(provider, payload):
            self.calls.append(payload)
            return 429, {"error": "SECRET"}

        http = server(self.gateway(transport=limited))
        thread = threading.Thread(target=http.serve_forever)
        thread.start()
        self.addCleanup(http.server_close)
        try:
            logs = io.StringIO()
            with contextlib.redirect_stderr(logs):
                for _ in range(6):
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{http.server_port}/v1/chat/completions",
                        data=json.dumps(self.body()).encode(),
                        headers={"Authorization": "Bearer SECRET"},
                    )
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(req)
                    self.assertEqual(error.exception.code, 400)
                    self.assertNotIn("SECRET", error.exception.read().decode())
            self.assertEqual(logs.getvalue(), "")
        finally:
            http.shutdown()
            thread.join()
        self.assertEqual(len(self.calls), 1)

    def test_paid_model_denied(self):
        with self.assertRaises(ValueError):
            Gateway(self.state, "openrouter", "paid/model", self.transport)
        with self.assertRaises(Denied):
            self.gateway("openrouter").call(self.body(model="paid/model"))
        self.assertEqual(self.calls, [])

    def test_router_privacy_overrides_attempt(self):
        self.gateway("openrouter").call(
            self.body(provider={"allow_fallbacks": True, "data_collection": "allow"})
        )
        policy = self.calls[0][1]["provider"]
        self.assertEqual(
            policy,
            {
                "data_collection": "deny",
                "allow_fallbacks": False,
                "require_parameters": True,
                "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
            },
        )

    def test_fallback_and_remote_fields_denied(self):
        for extra in [
            {"models": ["paid/model"]},
            {"route": "fallback"},
            {"base_url": "https://elsewhere"},
            {"n": 2},
            {"messages": [{"role": "user", "content": [{"type": "image_url"}]}]},
        ]:
            with self.assertRaises(Denied):
                self.gateway().call(self.body(**extra))
        self.assertEqual(self.calls, [])

    def test_missing_usage_keeps_full_reservation(self):
        self.gateway(transport=lambda *args: (200, {})).call(self.body())
        with closing(sqlite3.connect(self.state)) as db:
            count, tokens = db.execute(
                "SELECT count(*),sum(reserved) FROM requests"
            ).fetchone()
        self.assertEqual(count, 1)
        self.assertGreater(tokens, 4096)

    def test_timeout_stops_without_leaking(self):
        def fail(*args):
            raise TimeoutError("SECRET")

        with self.assertRaises(Denied) as err:
            self.gateway(transport=fail).call(self.body())
        self.assertNotIn("SECRET", str(err.exception))
        with self.assertRaises(Denied):
            self.gateway().call(self.body())
        self.assertEqual(self.calls, [])

    def test_inflight_crash_is_fail_closed(self):
        g = self.gateway()
        with closing(sqlite3.connect(self.state)) as db:
            db.execute("UPDATE control SET inflight=1")
            db.commit()
        with self.assertRaises(Denied):
            self.gateway().call(self.body())
        self.assertTrue(g.stopped())

    def test_rolling_day_and_clock_rollback(self):
        g = self.gateway()
        for _ in range(20):
            g.call(self.body())
        self.clock += 86399
        with self.assertRaises(Denied):
            g.call(self.body())
        self.clock += 2
        g.call(self.body())
        self.clock -= 1
        with self.assertRaises(Denied):
            g.call(self.body())
        self.assertEqual(len(self.calls), 21)

    def test_two_clients_cannot_overspend(self):
        self.gateway()

        def run(_):
            try:
                self.gateway().call(self.body())
                return 1
            except Denied:
                return 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            passed = sum(pool.map(run, range(40)))
        self.assertLessEqual(passed, 20)
        self.assertEqual(len(self.calls), passed)

    def test_malformed_state_never_sends(self):
        self.state.write_text("corrupt")
        with self.assertRaises(sqlite3.DatabaseError):
            self.gateway().call(self.body())
        self.assertEqual(self.calls, [])

    def test_supervisor_terminates_only_own_child(self):
        g = self.gateway()
        g.finish("upstream_rate_limit")
        self.assertEqual(
            supervise(
                g,
                [sys.executable, "-c", "import time; time.sleep(20)"],
                self.tmp.name,
                {"PATH": os.defpath},
            ),
            78,
        )

    def test_stream_adapter_preserves_tool_calls(self):
        def complete(provider, payload):
            self.assertFalse(payload["stream"])
            return 200, {
                "id": "test",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "abc",
                                    "type": "function",
                                    "function": {"name": "read", "arguments": "{}"},
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
            }

        http = server(self.gateway(transport=complete))
        thread = threading.Thread(target=http.serve_forever)
        thread.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{http.server_port}/v1/chat/completions",
                data=json.dumps(self.body(stream=True)).encode(),
            )
            with urllib.request.urlopen(req) as response:
                text = response.read().decode()
                self.assertEqual(response.headers["Content-Type"], "text/event-stream")
                self.assertIn("data: [DONE]", text)
                chunk = json.loads(text.splitlines()[0][6:])
                tool = chunk["choices"][0]["delta"]["tool_calls"][0]
                self.assertEqual(tool["index"], 0)
                self.assertEqual(tool["function"]["name"], "read")
        finally:
            http.shutdown()
            thread.join()
            http.server_close()

    def test_nonstreaming_http_guard(self):
        with self.assertRaises(Denied):
            self.gateway().call(self.body(max_tokens=100000))
        with self.assertRaises(Denied):
            self.gateway().call(self.body(max_completion_tokens=1))


if __name__ == "__main__":
    unittest.main()
