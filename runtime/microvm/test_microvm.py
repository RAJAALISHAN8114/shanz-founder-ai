import os
import socket
import unittest

import guest_agent
import host


class GuestAgentTests(unittest.TestCase):
    def test_runs_real_cpython_and_captures_output(self):
        result = guest_agent.execute("print('shanz-microvm-test')\n")
        self.assertEqual(result["stdout"], "shanz-microvm-test\n")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["execution_mode"], "firecracker_microvm_cpython")
        self.assertFalse(result["timed_out"])

    def test_caps_captured_output(self):
        result = guest_agent.execute("print('x' * 30000)\n")
        self.assertTrue(result["output_truncated"])
        self.assertLessEqual(len(result["stdout"].encode("utf-8")), guest_agent.OUTPUT_LIMIT)

    def test_wall_timeout_kills_job_process_group(self):
        original = guest_agent.JOB_TIMEOUT
        guest_agent.JOB_TIMEOUT = 0.2
        try:
            result = guest_agent.execute("while True:\n    pass\n")
        finally:
            guest_agent.JOB_TIMEOUT = original
        self.assertTrue(result["timed_out"])

    def test_rejects_oversized_source(self):
        with self.assertRaises(ValueError):
            guest_agent.execute("x = 1\n" * 9000)


class HostProtocolTests(unittest.TestCase):
    def test_vsock_line_reader(self):
        left, right = socket.socketpair()
        try:
            right.sendall(b'{"ok":true}\n')
            self.assertEqual(host.recv_line(left, 128), b'{"ok":true}')
        finally:
            left.close()
            right.close()

    def test_vsock_line_reader_rejects_oversize(self):
        left, right = socket.socketpair()
        try:
            right.sendall(b"x" * 40)
            right.shutdown(socket.SHUT_WR)
            with self.assertRaises(RuntimeError):
                host.recv_line(left, 16)
        finally:
            left.close()
            right.close()


if __name__ == "__main__":
    unittest.main()
