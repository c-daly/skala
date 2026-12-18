import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
from opencr_usb import MAX_REPLY_LINE_BYTES, OpenCR, main


BANNER = (b"skala-track v=1 HELP INFO STAT? POWER? DIAG? IMU ARM DISARM STOP KEEPALIVE TRACK? "
          b"TRACK ENABLE ZERO VEL FB GET SET BAUD REBOOT DISCOVER ASSIGN2 inventory")
STATUS = b"bench disarmed sw1=released sw2=released d8=closed d7=low simulated_stop=clear"


class SerialLineTests(unittest.TestCase):
    def setUp(self):
        self.uart = Mock()
        self.uart.write.side_effect = len
        self.board = OpenCR(self.uart)
        readable = patch("opencr_usb.select.select", return_value=([self.uart], [], []))
        readable.start()
        self.addCleanup(readable.stop)

    def test_info_command_reads_fragmented_banner_and_preserves_adjacent_status(self):
        self.uart.read.side_effect = [BANNER[:128], BANNER[128:] + b"\r", b"\n" + STATUS + b"\r\n"]
        output = io.StringIO()
        with patch("sys.argv", ["opencr_usb.py", "--port", "/simulated", "info"]), \
             patch("opencr_usb.control_connection") as connection, redirect_stdout(output):
            connection.return_value.__enter__.return_value = self.board
            self.assertEqual(main(), 0)
        self.assertEqual(output.getvalue().strip(), BANNER.decode())
        self.assertEqual(self.board.read_status().line, STATUS.decode())
        self.uart.write.assert_called_once_with(b"HELP\n")

    def test_oversized_line_with_valid_looking_tail_is_discarded_through_newline(self):
        noise = [b"X" * 256] * (MAX_REPLY_LINE_BYTES // 256 + 10)
        self.uart.read.side_effect = noise + [STATUS + b"\n" + b"track supported\r\n"]
        for _ in noise:
            self.assertIsNone(self.board.read_line())
            self.assertLessEqual(len(self.board.partial_line), MAX_REPLY_LINE_BYTES)
        self.assertIsNone(self.board.read_line())
        self.assertEqual(self.board.read_line(), b"track supported")

    def test_boundary_with_newline_in_final_chunk(self):
        for extra in (0, 1):
            with self.subTest(extra=extra):
                payload = b"x" * (MAX_REPLY_LINE_BYTES + extra)
                chunks = [payload[i:i + 250] for i in range(0, len(payload), 250)]
                chunks[-1] += b"\nOK\n"
                self.uart.read.side_effect = chunks
                for _ in chunks[:-1]:
                    self.assertIsNone(self.board.read_line())
                self.assertEqual(self.board.read_line(), None if extra else payload)
                self.assertEqual(self.board.read_line(), b"OK")


if __name__ == "__main__":
    unittest.main()
