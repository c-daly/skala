import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
from openrb_drive import MotorBus, OpenRBDrive, WATCHDOG, ZERO


class FakeBus:
    def __init__(self):
        self.events = []
        self.state = {motor: dict(torque=0, error=0, watchdog=0, goal=265, velocity=0,
                                  pwm=0, load=0, position=1000, decivolts=110, temp_c=30)
                      for motor in (1, 2)}
        self.bad_id = None
        self.fail_read = False
        self.fail_stop = False

    def verify_identity(self, motor):
        self.events.append(("identity", motor))
        if self.bad_id == motor:
            raise ValueError("wrong model or motor config")

    def feedback(self, motor):
        self.events.append(("feedback", motor))
        if self.fail_read:
            raise OSError("USB lost")
        return self.state[motor].copy()

    def close(self):
        self.events.append(("close",))

    def write_pair(self, address, width, values):
        self.events.append((address, values))
        field = {64: "torque", 98: "watchdog", 104: "goal"}[address]
        for motor, value in enumerate(values, 1):
            self.state[motor][field] = value

    def checked_pair(self, address, width, values):
        self.write_pair(address, width, values)

    def stop_both(self):
        self.events.append(("stop",))
        if self.fail_stop:
            raise OSError("torque-off unconfirmed")
        self.checked_pair(64, 1, ZERO)
        self.checked_pair(98, 1, ZERO)
        self.checked_pair(104, 4, ZERO)


class OpenRBDriveTests(unittest.TestCase):
    def setUp(self):
        self.now = 20.0
        self.bus = FakeBus()
        self.drive = OpenRBDrive("mock", lambda _: None, bus_factory=lambda _: self.bus,
                                 clock=lambda: self.now)

    def tick(self, step=0.01):
        self.now += step
        self.drive.tick(None, self.now)

    def enable(self):
        self.tick()
        self.drive.arm(None, None, self.now)
        self.tick()
        self.tick()
        self.assertEqual(self.drive.phase, "ready")

    def forward(self):
        self.drive.command(1.0, 0.0, (), self.now, self.now)
        self.tick(0.05)

    def test_startup_and_idle_only_read(self):
        self.tick()
        self.tick(1.0)
        self.assertTrue(self.drive.connected)
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertEqual(self.drive.last_feedback[2]["goal"], 265)
        self.assertFalse(any(isinstance(e[0], int) for e in self.bus.events))

    def test_positive_preflight_and_pair_stop(self):
        self.enable()
        self.assertLess(self.bus.events.index((104, ZERO)), self.bus.events.index((98, WATCHDOG)))
        self.assertLess(self.bus.events.index((98, WATCHDOG)), self.bus.events.index((64, (1, 1))))
        self.forward()
        self.assertEqual(self.drive.last_feedback[1]["goal"], -9)
        self.assertEqual(self.drive.last_feedback[2]["goal"], 9)
        self.drive.disarm("L1 released")
        for state in self.drive.last_feedback.values():
            self.assertEqual((state["goal"], state["torque"], state["watchdog"]), (0, 0, 0))

    def test_unexpected_model_prevents_any_write(self):
        self.bus.bad_id = 2
        self.tick()
        self.assertFalse(self.drive.connected)
        self.assertFalse(any(isinstance(e[0], int) for e in self.bus.events))
        self.drive.arm(None, None, self.now)
        self.assertEqual(self.drive.phase, "disarmed")

    def test_voltage_preflight_refuses_arming(self):
        self.bus.state[1]["decivolts"] = 85
        self.tick()
        self.drive.arm(None, None, self.now)
        self.tick()
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertNotIn((64, (1, 1)), self.bus.events)

    def test_operator_deadline_expires_while_regular_feedback_continues(self):
        self.enable()
        self.forward()
        for _ in range(4):
            self.tick(0.05)
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertIn("expired", self.drive.reason)
        self.assertEqual(self.bus.state[1]["goal"], 0)

    def test_late_callback_cannot_refresh_deadline_or_transmit(self):
        self.enable()
        self.forward()
        previous = self.now
        self.now += 0.3
        self.drive.command(1.0, 0.0, (), previous, previous)
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertEqual(self.bus.state[2]["torque"], 0)
        self.drive.tick(None, previous)
        self.assertEqual(self.drive.phase, "disarmed")

    def test_late_tick_disarms_before_motion(self):
        self.enable()
        self.drive.command(1.0, 0.0, (), self.now, self.now)
        old_now = self.now
        self.now += 0.16
        self.drive.tick(None, old_now)
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertNotIn((104, (-9, 9)), self.bus.events)

    def test_stale_before_arm_and_future_stamps_cannot_start_motion(self):
        self.enable()
        for stamp in (self.drive.enabled_since - 0.001, self.now + 0.01, float("nan")):
            self.drive.command(1, 0, (), stamp, self.now)
            self.assertEqual(self.drive.goal, ZERO)

    def test_delayed_older_packet_cannot_override_a_fresher_zero(self):
        self.enable()
        sent = self.now
        self.forward()
        self.drive.command(0, 0, (), self.now, self.now)
        self.drive.command(1, 0, (), sent, self.now)
        self.assertEqual(self.drive.goal, ZERO)

    def test_feedback_blocking_past_deadline_disables_before_return(self):
        self.enable()
        read = self.bus.feedback
        def slow_read(motor):
            self.now += 0.12
            return read(motor)
        self.bus.feedback = slow_read
        self.forward()
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertEqual(self.bus.state[2]["torque"], 0)

    def test_restart_clears_interrupted_watchdog_and_never_resumes(self):
        self.bus.state[2].update(torque=1, watchdog=255)
        self.tick()
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertEqual(self.drive.last_feedback[2]["torque"], 0)
        self.assertEqual(self.drive.last_feedback[2]["watchdog"], 0)

    def test_usb_fault_closes_and_observes_watchdog_silence(self):
        self.enable()
        self.forward()
        self.bus.fail_read = self.bus.fail_stop = True
        self.tick(0.06)
        self.assertFalse(self.drive.connected)
        self.assertIn("unconfirmed", self.drive.reason)
        self.assertEqual(self.drive.last_feedback, {})
        length = len(self.bus.events)
        self.tick(0.5)
        self.assertEqual(len(self.bus.events), length)
        self.bus.fail_read = self.bus.fail_stop = False
        self.tick(2.0)
        self.assertTrue(self.drive.connected)
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertEqual(self.drive.last_feedback[1]["torque"], 0)

    def test_stuck_goal_feedback_disarms(self):
        self.enable()
        self.bus.write_pair = lambda *args: None
        self.forward()
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertIn("feedback mismatch", self.drive.reason)


class StopTests(unittest.TestCase):
    def test_failure_on_first_torque_off_still_attempts_second_without_clearing_watchdog(self):
        bus = MotorBus.__new__(MotorBus)
        bus.port = Mock()
        bus.packet = Mock()
        bus.packet.write1ByteTxRx.side_effect = [OSError("ID 1 offline"), (0, 0)]
        bus.write_pair = Mock(side_effect=OSError("broadcast failed"))
        bus.block = Mock(return_value=b"\x00")
        bus.checked_pair = Mock()
        with self.assertRaisesRegex(OSError, "torque-off unconfirmed"):
            bus.stop_both()
        self.assertEqual(bus.packet.write1ByteTxRx.call_count, 2)
        bus.block.assert_called_once_with(2, 64, 1)
        bus.checked_pair.assert_not_called()

    def test_decodes_signed_encoder_and_velocity(self):
        bus = MotorBus.__new__(MotorBus)
        data = bytearray(83)
        data[64:68] = (-9).to_bytes(4, "little", signed=True)
        data[68:72] = (-1200).to_bytes(4, "little", signed=True)
        data[80:82] = (110).to_bytes(2, "little")
        bus.block = Mock(return_value=bytes(data))
        state = bus.feedback(1)
        self.assertEqual((state["velocity"], state["position"], state["decivolts"]), (-9, -1200, 110))


if __name__ == "__main__":
    unittest.main()
