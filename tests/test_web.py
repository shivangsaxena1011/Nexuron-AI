from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from nexuron_agent.web import create_server


class TestWorkbenchHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(host="127.0.0.1", port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_index_and_api_scenarios(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("Glass-Box Enterprise Intelligence Agent", html)

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/scenarios") as resp:
            scenarios = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(scenarios), 8)

    def test_api_run_scenario_and_ask(self) -> None:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/run_scenario",
            data=json.dumps({"scenario_id": "S06"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(resp.status, 200)
            self.assertGreaterEqual(len(body["primary_trace"]["security_alerts"]), 2)


if __name__ == "__main__":
    unittest.main()
