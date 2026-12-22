"""Exercise the Skala body endpoint without ROS, Talos or a physical device."""

from pathlib import Path
import json
import socket
import sys
import threading
from types import SimpleNamespace
import unittest

SOFTWARE = Path(__file__).resolve().parents[2] / "software"
sys.path[:0] = [str(SOFTWARE / "skala_body"), str(SOFTWARE / "skala_sim")]
from skala_body.session import BodyServer
from skala_sim.body_adapter import SimulatorBody
from skala_sim.gym_protocol import RequestError


class Gym:
    max_linear = 0.25
    max_angular = 0.8
    spacing = 0.286

    def __init__(self):
        self.changed = threading.Condition()
        self.owner = None
        self.sequence = 0
        self.sim_time = 0.0
        self.scan_odometry = SimpleNamespace(observation=None)
        self.commands = []
        self.stopped = threading.Event()
        self.stale = False
        self.lose_feedback = False
        self.open_floor = False

    def start(self, data):
        if self.owner:
            raise RequestError(409, "already owned")
        self.owner = "private-token"
        self.sequence = 0
        return {"session": self.owner}

    def require_owner(self, token):
        if self.owner is None or self.owner != token:
            raise RequestError(409, "lease ended")

    def stop(self, data):
        self.require_owner(data["session"])
        self.owner = None
        self.stopped.set()
        return self.state()

    def state(self):
        self.sim_time += 0.2
        if not self.stale:
            self.scan_odometry.observation = (self.sim_time, None, [1.5] * 36)
        return {
            "ready": True,
            "time": self.sim_time,
            "scan_time": None if self.open_floor else self.sim_time,
            "pose": [20, 30, 40],
            "scenario": "private-world",
            "settled": True,
            "command_elapsed": 0.7,
        }

    def action(self, data):
        self.require_owner(data["session"])
        assert data["sequence"] == self.sequence + 1
        self.commands.append(data)
        self.sequence += 1
        if self.lose_feedback:
            self.stale = True
        return self.state()


class Client:
    """Independent wire client for endpoint conformance checks."""

    def __init__(self, address):
        self.socket = socket.create_connection(address, timeout=5)
        self.reader = self.socket.makefile("rb")
        self.manifest = self.receive()
        self.sequence = 0

    def receive(self):
        line = self.reader.readline()
        return json.loads(line) if line else None

    def exchange(self, kind, **command):
        self.sequence += 1
        request = {
            "type": kind,
            "entity_id": self.manifest["entity_id"],
            "request_id": self.sequence,
            **command,
        }
        self.socket.sendall(json.dumps(request).encode() + b"\n")
        return self.receive()

    def close(self):
        self.reader.close()
        self.socket.close()


class BodySessionTests(unittest.TestCase):
    def setUp(self):
        self.gym = Gym()
        self.server = BodyServer(
            ("127.0.0.1", 0),
            lambda: SimulatorBody(self.gym, SOFTWARE / "skala_sim"),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def client(self):
        client = Client(self.server.server_address)
        self.addCleanup(client.close)
        return client

    def test_exclusive_motion_and_filtered_feedback(self):
        client = self.client()
        self.assertEqual(client.manifest["exchange"], "bounded-v1")
        with self.subTest("exclusive session"):
            other = self.client()
            self.assertEqual(other.manifest["status"], "busy")
        current = client.exchange("observe")
        invalid = client.exchange("cmd", track_pulse=[-0.3, 0.3, 0.6])
        self.assertEqual(invalid["status"], "rejected")
        self.assertEqual(self.gym.commands, [])
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "ok")
        self.assertLess(current["capture_time"], result["before"]["capture_time"])
        self.assertLess(result["before"]["capture_time"], result["capture_time"])
        self.assertEqual(set(result["observation"]), {"range_scan"})
        self.assertEqual(set(result["before"]["observation"]), {"range_scan"})
        self.assertNotIn("pose", result)
        self.assertNotIn("scenario", result)
        self.assertEqual(len(self.gym.commands), 1)
        client.close()
        self.assertTrue(self.gym.stopped.wait(2))

    def test_open_floor_has_same_body_observation(self):
        self.gym.open_floor = True
        client = self.client()
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "ok")
        self.assertLess(result["before"]["capture_time"], result["capture_time"])

    def test_stale_observation_before_motion(self):
        client = self.client()
        self.gym.stale = True
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(self.gym.commands, [])
        self.assertTrue(self.gym.stopped.wait(2))
        self.assertIsNone(client.receive())

    def test_lost_feedback_after_motion_ends_session(self):
        client = self.client()
        self.gym.lose_feedback = True
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(len(self.gym.commands), 1)
        self.assertTrue(self.gym.stopped.wait(2))
        self.assertIsNone(client.receive())

    def test_operator_takeover_invalidates_old_observation(self):
        client = self.client()
        with self.gym.changed:
            self.gym.owner = "operator"
        result = client.exchange("observe")
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(client.receive())
        self.assertEqual(self.gym.owner, "operator")

    def test_operator_lease_prevents_body_connection(self):
        self.gym.owner = "operator"
        client = self.client()
        self.assertEqual(client.manifest["status"], "busy")
        self.assertEqual(self.gym.owner, "operator")


if __name__ == "__main__":
    unittest.main()
