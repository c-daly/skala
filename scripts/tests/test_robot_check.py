import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
from opencr_usb import MotorQueryError, OpenCR, Status, control_connection
from robot_check import check_motors, main


class BootResponseTests(unittest.TestCase):
    def test_flash_flag_requires_both_acks_and_the_target_id(self):
        identity = bytes.fromhex("79 01 04 49 79")
        cases = [
            ([b"\x79", identity], "stm32_rom"),
            ([b"", b"\x1f", identity], "stm32_rom"),
            ([b"\x79", identity[:-1]], "unknown"),
            ([b"\x79", bytes.fromhex("79 01 04 50 79")], "unknown"),
            ([b"\x79", b""], "unknown"),
            ([b"", b""], "unknown"),
        ]
        for replies, expected in cases:
            with self.subTest(replies=replies):
                uart = Mock()
                uart.write.side_effect = len
                uart.read.side_effect = replies
                with patch("opencr_usb.time.monotonic", side_effect=[0, 3]):
                    probe = OpenCR(uart).probe_boot(probe_j3=True)
                self.assertEqual(probe.mode, expected)
                self.assertIsNone(probe.sync_attempts)
                self.assertEqual(probe.reply_bytes, sum(map(len, replies)))
                if replies == [b"", b""]:
                    self.assertEqual(probe.sync_replies, (b"", b""))
                    self.assertIsNone(probe.id_reply)
                for call in uart.write.call_args_list:
                    self.assertIn(call.args[0], (b"\x7f", b"\x02\xfd"))

    def test_status_identifies_application_without_sending_binary(self):
        uart = Mock()
        board = OpenCR(uart)
        board.read_status = Mock(return_value=Status(False, True, False, "runtime"))
        probe = board.probe_boot(probe_j3=True)
        self.assertEqual(probe.mode, "application")
        uart.write.assert_not_called()


class ResetWindowTests(unittest.TestCase):
    def simulate(self, responses, seconds):
        now = 0.0
        pending = bytearray()
        writes = []
        uart = Mock()

        def advance(seconds):
            nonlocal now
            now += seconds

        def write(data):
            writes.append((now, data))
            pending.extend(next(responses, b""))
            return len(data)

        def select_uart(readers, writers, errors, timeout):
            if pending:
                return readers, [], []
            advance(timeout)
            return [], [], []

        def read(size):
            # Deliver the ID in fragments, as with a USB serial adapter.
            chunk = bytes(pending[:min(2, size)])
            del pending[:len(chunk)]
            return chunk

        uart.write.side_effect = write
        uart.read.side_effect = read
        with patch("opencr_usb.time.monotonic", side_effect=lambda: now), \
             patch("opencr_usb.time.sleep", side_effect=advance), \
             patch("opencr_usb.select.select", side_effect=select_uart):
            board = OpenCR(uart)
            board.report = Mock()
            probe = board.wait_for_rom(seconds)
        uart.reset_input_buffer.assert_called_once_with()
        return probe, writes, now

    def test_recognizes_reset_after_silence_noise_and_wrong_id(self):
        identity = bytes.fromhex("79 01 04 49 79")
        responses = iter([b"", b"?", b"\x79", bytes.fromhex("79 01 04 50 79"),
                          b"\x79", bytes.fromhex("79 01"), b"\x1f", identity])
        probe, writes, elapsed = self.simulate(responses, 10)
        self.assertEqual(probe.mode, "stm32_rom")
        self.assertEqual(probe.id_reply, identity)
        self.assertEqual(probe.sync_attempts, 5)
        self.assertEqual(probe.sync_replies, (b"?", b"\x79", b"\x79", b"\x1f"))
        self.assertEqual(probe.reply_bytes, 4 + 5 + 2 + 5)
        self.assertEqual([data for _, data in writes],
                         [b"\x7f", b"\x7f", b"\x7f", b"\x02\xfd", b"\x7f", b"\x02\xfd", b"\x7f", b"\x02\xfd"])
        self.assertEqual([round(t, 2) for t, data in writes if data == b"\x7f"], [0, 0.17, 0.34, 0.51, 0.68])
        self.assertAlmostEqual(elapsed, 0.68)

    def test_silent_minute_report_counts_polls_without_empty_hex_entries(self):
        probe, writes, _ = self.simulate(iter([]), 60)
        self.assertEqual(len(writes), 353)
        output = io.StringIO()
        with patch("sys.argv", ["robot-check", "--j3", "--wait-for-reset", "60", "--port", "/simulated"]), \
             patch("robot_check.control_connection") as connection, patch("robot_check.progress"), \
             redirect_stdout(output):
            connection.return_value.__enter__.return_value.wait_for_rom.return_value = probe
            self.assertEqual(main(), 1)
        self.assertEqual(json.loads(output.getvalue())["j3"],
                         {"baud": 38400, "format": "8E1", "sync_rx_hex": [], "get_id_rx_hex": None,
                          "sync_attempts": 353, "reply_bytes": 0})

    def test_deadline_limits_partial_get_id(self):
        probe, _, elapsed = self.simulate(iter([b"", b"\x79", bytes.fromhex("79 01 04 49")]), 0.20)
        self.assertEqual(probe.mode, "unknown")
        self.assertEqual(probe.id_reply, bytes.fromhex("79 01 04 49"))
        self.assertAlmostEqual(elapsed, 0.20)

    def test_j3_open_uses_requested_framing_before_reading(self):
        for baud, expected_baud, parity in [(None, 115200, "N"), (38400, 38400, "E"), (115200, 115200, "E")]:
            with self.subTest(baud=baud), patch("opencr_usb.serial.Serial", return_value=MagicMock()) as uart, \
                 patch("opencr_usb.socket.socket"):
                with control_connection("/simulated", "startup-check", j3_baud=baud):
                    pass
                self.assertEqual(uart.call_args.args, ("/simulated", expected_baud))
                self.assertEqual(uart.call_args.kwargs["parity"], parity)
                self.assertEqual(uart.call_args.kwargs["timeout"], 0)

    def test_cli_rejects_invalid_windows_before_opening_uart(self):
        for flags in [[], ["--motors"], ["--j3", "--wait-for-reset", "nan"],
                      ["--j3", "--wait-for-reset", "inf"], ["--j3", "--wait-for-reset", "0"]]:
            args = flags if "--wait-for-reset" in flags else [*flags, "--wait-for-reset", "1"]
            with self.subTest(args=args), patch("sys.argv", ["robot-check", *args]), \
                 patch("robot_check.control_connection") as connection, redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
            connection.assert_not_called()


class MotorStartupTests(unittest.TestCase):
    expected = [{"id": 1, "baud": 57600, "model": 1060}, {"id": 2, "baud": 57600, "model": 1060}]

    @staticmethod
    def inventory(motor_id, baud):
        registers = {0: 1060, 6: 48, 7: motor_id, 11: 1, 64: 0, 70: 0, 144: 110, 146: 25}
        return [f"inventory id={motor_id} address={address} value={value} alert=0".encode()
                for address, value in registers.items()]

    def test_broadcast_can_miss_a_device_that_unicast_reaches(self):
        board = Mock()
        board.discover.return_value = [b"discovery found baud=57600 id=1 model=1060 firmware=48 status=0"]
        board.inventory.side_effect = self.inventory
        report = {}
        with patch("robot_check.progress"):
            self.assertEqual(check_motors(board, self.expected, report), [])
        self.assertTrue(report["live_motors"]["expected_inventory_verified"])
        self.assertEqual(len(report["live_motors"]["broadcast_replies"]), 1)
        self.assertEqual([r["id"] for r in report["live_motors"]["addressed_checks"]], [1, 2])

    def test_missing_device_and_unexpected_id_are_both_reported(self):
        board = Mock()
        board.discover.return_value = [b"discovery found baud=1000000 id=17 model=1060 firmware=48 status=0"]
        board.inventory.side_effect = [MotorQueryError("inventory error address=0 result=-3001 status=0"),
                                       self.inventory(2, 57600)]
        report = {}
        with patch("robot_check.progress"):
            problems = check_motors(board, self.expected, report)
        self.assertIn("Additional motor IDs replied: [17]", problems)
        self.assertFalse(report["live_motors"]["expected_inventory_verified"])
        self.assertEqual([r["verified"] for r in report["live_motors"]["addressed_checks"]], [False, True])

    def test_operator_disarm_interrupts_the_entire_inventory(self):
        board = Mock()
        board.discover.return_value = []
        board.inventory.side_effect = RuntimeError("Local operator requested DISARM")
        with patch("robot_check.progress"), self.assertRaisesRegex(RuntimeError, "DISARM"):
            check_motors(board, self.expected, {})
        board.inventory.assert_called_once_with(1, 57600)

    def test_empty_bus_reports_no_replies_without_inventing_present_motors(self):
        board = Mock()
        board.discover.return_value = [b"discovery complete"]
        board.inventory.side_effect = MotorQueryError("inventory error address=0 result=-3001 status=0")
        report = {}
        with patch("robot_check.progress"):
            problems = check_motors(board, self.expected, report)
        live = report["live_motors"]
        self.assertEqual(live["broadcast_replies"], [])
        self.assertFalse(live["expected_inventory_verified"])
        self.assertTrue(all("id" not in row and not row["verified"] for row in live["addressed_checks"]))
        self.assertEqual(len(problems), 2)


if __name__ == "__main__":
    unittest.main()
