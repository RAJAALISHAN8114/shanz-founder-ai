import hashlib
import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import app


class WorkerRuntimeHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.token = "worker-secret-" + ("x" * 40)
        cls.temp = tempfile.TemporaryDirectory()
        cls.previous_registry = os.environ.get("SHANZ_PYTHON_WORKER_REGISTRY")
        cls.previous_root = os.environ.get("SHANZ_PYTHON_WORKSPACE_ROOT")
        os.environ["SHANZ_PYTHON_WORKER_REGISTRY"] = json.dumps({
            "SHA-0001": {
                "role": "python_application",
                "token_sha256": hashlib.sha256(cls.token.encode()).hexdigest(),
                "enabled": True,
            },
            "SHA-0002": {
                "role": "python_backend",
                "token_sha256": hashlib.sha256(("backend-secret-" + ("y" * 40)).encode()).hexdigest(),
                "enabled": True,
            },
        })
        os.environ["SHANZ_PYTHON_WORKSPACE_ROOT"] = cls.temp.name + "/workspaces"
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        if cls.previous_registry is None:
            os.environ.pop("SHANZ_PYTHON_WORKER_REGISTRY", None)
        else:
            os.environ["SHANZ_PYTHON_WORKER_REGISTRY"] = cls.previous_registry
        if cls.previous_root is None:
            os.environ.pop("SHANZ_PYTHON_WORKSPACE_ROOT", None)
        else:
            os.environ["SHANZ_PYTHON_WORKSPACE_ROOT"] = cls.previous_root
        cls.temp.cleanup()

    def post(self, worker_id=None, token=None, operation="python.execute", payload=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Content-Type": "application/json"}
        if worker_id is not None:
            headers["X-Shanz-Worker-ID"] = worker_id
        if token is not None:
            headers["X-Shanz-Worker-Token"] = token
        body = json.dumps({"operation": operation, "payload": payload or {"code": "print('worker ok')"}})
        connection.request("POST", "/v1/run", body=body, headers=headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read().decode("utf-8"))
        connection.close()
        return result

    def test_worker_request_runs_with_its_own_identity(self):
        status, body = self.post("SHA-0001", self.token)
        self.assertEqual(status, 200)
        self.assertEqual(body["worker_id"], "SHA-0001")
        self.assertEqual(body["result"]["stdout"], "worker ok\\n")

    def test_invalid_worker_token_is_denied(self):
        status, body = self.post("SHA-0001", "wrong-token-" + ("z" * 40))
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "worker_credentials_invalid")

    def test_worker_role_cannot_use_unapproved_operation(self):
        token = "backend-secret-" + ("y" * 40)
        status, body = self.post("SHA-0002", token, operation="hash.sha256",
                                 payload={"value": "restricted"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "operation_not_allowed_for_worker_role")

    def test_founder_direct_path_remains_available(self):
        with patch("app.verify_founder", return_value=("ok", "founder-id")):
            status, body = self.post(payload={"code": "print('founder ok')"})
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["stdout"], "founder ok\\n")


if __name__ == "__main__":
    unittest.main()
