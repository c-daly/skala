"""Exercise the Skala body endpoint without ROS, Talos or a physical device."""

from pathlib import Path
import json
import socket
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/skala_sim"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/skala_body"))
from skala_body.session import BodyServer
from skala_sim.body_adapter import SimulatorBody
from skala_sim.gym_protocol import RequestError

SOFTWARE = Path(__file__).resolve().parents[2] / "software"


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
        self.last_activity = -float("inf")
        self.action_time = 0.0
        self.hold_reads = 0

    def start(self, data, *, disconnected=None):
        if self.owner:
            raise RequestError(409, "already owned")
        self.owner = "private-token"
        self.disconnected = disconnected
        self.sequence = 0
        self.last_activity = time.monotonic()
        return {"session": self.owner}

    def require_owner(self, token):
        if self.owner is None or self.owner != token:
            raise RequestError(409, "lease ended")

    def renew(self, token):
        self.require_owner(token)
        self.last_activity = time.monotonic()

    def stop(self, data):
        self.require_owner(data["session"])
        self.owner = None
        self.disconnected = None
        self.stopped.set()
        return self.state()

    def state(self):
        self.sim_time += 0.2
        if self.hold_reads:
            self.hold_reads -= 1
        elif not self.stale:
            self.scan_odometry.observation = (self.sim_time, None, [1.5] * 36)
        return {
            "ready": True,
            "time": self.sim_time,
            "scan_time": self.scan_odometry.observation[0] if self.scan_odometry.observation else None,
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
        reply = self.state()
        self.action_time = reply["time"]
        if self.open_floor:
            # The browser can acknowledge completion with a scan from during
            # the movement. Leave that capture visible on the first state read.
            capture = self.action_time - 0.05
            self.scan_odometry.observation = (capture, None, [1.5] * 36)
            self.hold_reads = 1
            reply["scan_time"] = capture
        return reply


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

    def send(self, kind, **command):
        self.sequence += 1
        request = {
            "type": kind,
            "entity_id": self.manifest["entity_id"],
            "request_id": self.sequence,
            **command,
        }
        self.socket.sendall(json.dumps(request).encode() + b"\n")

    def exchange(self, kind, **command):
        self.send(kind, **command)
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
        self.assertNotIn("body_id", client.manifest)
        with self.subTest("exclusive session"):
            other = self.client()
            self.assertEqual(other.manifest["status"], "busy")
        current = client.exchange("observe")
        self.assertNotIn("body_id", current)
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

    def test_named_body_reconnects_without_reusing_the_session(self):
        self.server.create_body = lambda: SimulatorBody(
            self.gym, SOFTWARE / "skala_sim", body_id="Skala A"
        )
        first = self.client()
        self.assertEqual(first.manifest["body_id"], "Skala A")
        old_session = first.manifest["entity_id"]
        self.assertNotEqual(old_session, "Skala A")
        sample = first.exchange("observe")
        self.assertEqual(sample["entity_id"], old_session)
        self.assertEqual(sample["body_id"], "Skala A")
        first.close()
        self.assertTrue(self.gym.stopped.wait(2))
        self.assertTrue(self.server.owner.acquire(timeout=2))
        self.server.owner.release()

        second = self.client()
        self.assertEqual(second.manifest["body_id"], "Skala A")
        self.assertNotEqual(second.manifest["entity_id"], old_session)
        fresh = second.exchange("observe")
        self.assertEqual(fresh["body_id"], "Skala A")
        self.assertEqual(fresh["entity_id"], second.manifest["entity_id"])
        self.assertGreater(fresh["capture_time"], sample["capture_time"])
        # A stable name does not authorize requests under a previous lease.
        self.assertIsNone(second.exchange("cmd", entity_id=old_session, track_pulse=[0.1, 0.1, 0.6]))
        self.assertEqual(self.gym.commands, [])

    def test_conflicting_observation_cannot_be_relabelled(self):
        self.server.create_body = lambda: SimulatorBody(
            self.gym, SOFTWARE / "skala_sim", body_id="Skala"
        )
        client = self.client()
        sample = client.exchange("observe")
        corrupted = {key: sample[key] for key in ("observation", "capture_time", "body_time")}
        corrupted["body_id"] = "Other"
        with patch.object(SimulatorBody, "observe", return_value=corrupted):
            answer = client.exchange("observe")
        self.assertEqual(answer["status"], "uncertain")
        self.assertNotIn("observation", answer)
        self.assertIsNone(client.receive())
        self.assertTrue(self.gym.stopped.wait(2))

    def test_changed_manifest_stops_dispatch(self):
        body = SimulatorBody(self.gym, SOFTWARE / "skala_sim", body_id="Skala")
        self.server.create_body = lambda: body
        client = self.client()
        self.assertEqual(client.exchange("observe")["body_id"], "Skala")
        body.manifest["body_id"] = "Other"
        answer = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(self.gym.commands, [])
        self.assertEqual(answer["status"], "unavailable")
        self.assertIsNone(client.receive())

    def test_open_floor_has_same_body_observation(self):
        self.gym.open_floor = True
        client = self.client()
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "ok")
        self.assertLess(result["before"]["capture_time"], result["capture_time"])
        self.assertGreaterEqual(result["capture_time"], self.gym.action_time)

    def test_observation_renews_motion_lease(self):
        client = self.client()
        with self.gym.changed:
            self.gym.last_activity = time.monotonic() - 29
            old_activity = self.gym.last_activity
        result = client.exchange("observe")
        self.assertEqual(result["status"], "ok")
        self.assertGreater(self.gym.last_activity, old_activity + 20)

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

    def test_gym_rejection_leaves_session_usable(self):
        client = self.client()
        pulse = [0.1, 0.1, 0.6]
        with patch.object(self.gym, "action", side_effect=RequestError(400, "private-world")):
            result = client.exchange("cmd", track_pulse=pulse)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], "body rejected the request")
        self.assertEqual(self.gym.commands, [])
        self.assertEqual(client.exchange("cmd", track_pulse=pulse)["status"], "ok")
        self.assertEqual(len(self.gym.commands), 1)

    def test_gym_timeout_after_dispatch_does_not_claim_rejection(self):
        client = self.client()
        dispatch = self.gym.action

        def lose_acknowledgment(data):
            dispatch(data)
            raise RequestError(503, "private-world timed out")

        with patch.object(self.gym, "action", lose_acknowledgment):
            result = client.exchange("cmd", track_pulse=[0.1, 0.1, 0.6])
        self.assertEqual(result["status"], "uncertain")
        self.assertIn("motion may have occurred", result["reason"])
        self.assertNotIn("rejected", result["reason"])
        self.assertNotIn("private-world", result["reason"])
        self.assertTrue(self.gym.stopped.wait(2))
        self.assertIsNone(client.receive())
        self.assertEqual(len(self.gym.commands), 1)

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

    def test_invalid_drive_limits_cannot_be_advertised(self):
        self.gym.spacing = 0
        with self.assertRaisesRegex(ValueError, "invalid body limits"):
            SimulatorBody(self.gym, SOFTWARE / "skala_sim")

    def test_partial_request_cannot_hold_lease_indefinitely(self):
        self.server.request_timeout = 0.35
        client = self.client()
        start = time.monotonic()
        while time.monotonic() - start < 0.6:
            try:
                client.socket.sendall(b" ")
            except OSError:
                break
            time.sleep(0.07)
        self.assertIsNone(client.receive())
        self.assertLess(time.monotonic() - start, 1.5)
        self.assertTrue(self.gym.stopped.wait(2))
        deadline = time.monotonic() + 2
        while self.server.owner.locked() and time.monotonic() < deadline:
            time.sleep(0.01)
        replacement = self.client()
        self.assertEqual(replacement.manifest["type"], "manifest")

    def test_disconnection_visible_while_a_pulse_is_in_flight(self):
        client = self.client()
        moving = threading.Event()
        interrupted = threading.Event()
        dispatch = self.gym.action

        def pulse(data):
            reply = dispatch(data)
            moving.set()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                if self.gym.disconnected and self.gym.disconnected():
                    interrupted.set()
                    raise RequestError(409, "connection ended")
                time.sleep(0.01)
            return reply

        self.gym.action = pulse
        client.send("cmd", track_pulse=[0.1, 0.1, 2.0])
        self.assertTrue(moving.wait(1))
        self.assertFalse(interrupted.is_set())
        client.socket.shutdown(socket.SHUT_WR)
        self.assertTrue(interrupted.wait(1))
        self.assertEqual(client.receive()["status"], "uncertain")
        self.assertTrue(self.gym.stopped.wait(1))
        self.assertIsNone(client.receive())
        self.assertEqual(len(self.gym.commands), 1)

    def test_disconnect_stops_waypoint_drive_before_another_refresh(self):
        try:
            from skala_sim.gym_bridge import WaypointGym
        except ModuleNotFoundError as exc:
            if exc.name != "rclpy":
                raise
            self.skipTest("source Jazzy to exercise the waypoint drive loop")

        class MotionGym(Gym):
            direct = SimpleNamespace(active=False)
            action = WaypointGym.action
            send_until = WaypointGym.send_until
            mode = "gym"
            in_action = False
            last_reply = None
            ack_count = 0

        self.gym = MotionGym()
        client = self.client()
        published = []

        def publish(command):
            velocity = (command.linear.x, command.angular.z)
            published.append(velocity)
            if len(published) == 1:
                WaypointGym.on_applied(self.gym, command)
                client.socket.shutdown(socket.SHUT_WR)
            elif velocity != (0.0, 0.0):
                raise RequestError(503, "drive renewed after disconnect")

        self.gym.drive = SimpleNamespace(publish=publish)
        result = client.exchange("cmd", track_pulse=[0.1, 0.1, 2.0])
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(published, [(0.1, 0.0), (0.0, 0.0)])
        self.assertFalse(self.gym.in_action)
        self.assertEqual(self.gym.sequence, 0)
        self.assertTrue(self.gym.stopped.wait(1))
        self.assertIsNone(client.receive())


class BodyIdentityTests(unittest.TestCase):
    def test_distinct_names_and_case_survive_new_providers(self):
        for name in ("Skala", "skala", "Other", "Skála A"):
            with self.subTest(name=name):
                body = SimulatorBody(Gym(), SOFTWARE / "skala_sim", body_id=name)
                self.assertEqual(body.manifest["body_id"], name)

    def test_invalid_identity_is_rejected_before_acquiring_a_lease(self):
        gym = Gym()
        for name in ("", "  ", " Skala", "Skala ", "Sk\nala", "Sk\x00ala", 5, False):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "body_id"):
                SimulatorBody(gym, SOFTWARE / "skala_sim", body_id=name)
        self.assertIsNone(gym.owner)


if __name__ == "__main__":
    unittest.main()
