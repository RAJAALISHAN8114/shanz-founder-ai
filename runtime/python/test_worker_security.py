import hashlib
import json
import os
import tempfile
import unittest

from worker_security import (
    WorkerIdentityError, authenticate_worker, authorize_operation,
    worker_lock, worker_workspace,
)


def registry(worker_id="SHA-0001", role="python_application", token="a" * 48, enabled=True):
    return json.dumps({
        worker_id: {
            "role": role,
            "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
            "enabled": enabled,
        }
    }), token


class WorkerSecurityTests(unittest.TestCase):
    def test_valid_worker_identity(self):
        raw, token = registry()
        worker = authenticate_worker("SHA-0001", token, raw)
        self.assertEqual(worker["role"], "python_application")

    def test_unknown_worker_is_rejected(self):
        raw, token = registry()
        with self.assertRaises(WorkerIdentityError):
            authenticate_worker("SHA-0002", token, raw)

    def test_wrong_token_is_rejected(self):
        raw, _ = registry()
        with self.assertRaises(WorkerIdentityError):
            authenticate_worker("SHA-0001", "b" * 48, raw)

    def test_disabled_worker_is_rejected(self):
        raw, token = registry(enabled=False)
        with self.assertRaises(WorkerIdentityError):
            authenticate_worker("SHA-0001", token, raw)

    def test_invalid_registry_fails_closed(self):
        with self.assertRaises(WorkerIdentityError):
            authenticate_worker("SHA-0001", "a" * 48, "{}")

    def test_role_operation_allowlist(self):
        raw, token = registry(role="python_backend")
        worker = authenticate_worker("SHA-0001", token, raw)
        authorize_operation(worker, "python.execute")
        with self.assertRaises(WorkerIdentityError):
            authorize_operation(worker, "hash.sha256")

    def test_shanz_specialist_profile_roles_are_supported(self):
        roles = [
            "client_acquisition", "customer_support", "data_analytics",
            "defensive_security", "finance_controlled", "general_research",
            "independent_audit", "jarvis_master_control",
            "leadership_coordination", "operations_coordination",
            "publishing_release", "social_media_marketing",
            "software_development",
        ]
        for index, role in enumerate(roles, start=1):
            worker_id = f"SHA-{index:04d}"
            raw, token = registry(worker_id=worker_id, role=role)
            worker = authenticate_worker(worker_id, token, raw)
            authorize_operation(worker, "python.execute")
            self.assertEqual(worker["role"], role)

    def test_worker_workspaces_are_separate_and_private(self):
        with tempfile.TemporaryDirectory() as root:
            first = worker_workspace("SHA-0001", root)
            second = worker_workspace("SHA-0002", root)
            self.assertNotEqual(first, second)
            self.assertEqual(os.stat(first).st_mode & 0o777, 0o700)
            self.assertEqual(os.stat(second).st_mode & 0o777, 0o700)

    def test_worker_locks_are_individual(self):
        self.assertIs(worker_lock("SHA-0001"), worker_lock("SHA-0001"))
        self.assertIsNot(worker_lock("SHA-0001"), worker_lock("SHA-0002"))


if __name__ == "__main__":
    unittest.main()
