"""Local, attended Skala pan and tilt alignment. No servo output at startup."""
import argparse
import signal
from pathlib import Path
import sys
import time

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
import camera_servos as head

TOPIC = "/camera/image_raw/compressed"
SERVO = str(Path(head.__file__).resolve())
MAX_AGE = 0.55


class View(W.QWidget):
    measured = C.pyqtSignal(int, int)

    def __init__(self):
        super().__init__()
        self.image = G.QImage()
        self.setMinimumSize(420, 315)
        self.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Expanding)
        self.setCursor(C.Qt.CrossCursor)

    def frame_rect(self):
        size = self.image.size().scaled(self.size(), C.Qt.KeepAspectRatio)
        frame = C.QRect(C.QPoint(), size)
        frame.moveCenter(self.rect().center())
        return frame

    def mousePressEvent(self, event):
        # A click is a ruler, never a movement command.
        if self.image.isNull() or event.button() != C.Qt.LeftButton:
            return
        frame = self.frame_rect()
        if not frame.contains(event.pos()):
            return
        delta = event.pos() - frame.center()
        self.measured.emit(round(delta.x() * self.image.width() / frame.width()),
                           round(delta.y() * self.image.height() / frame.height()))

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.fillRect(self.rect(), G.QColor("#111c26"))
        if self.image.isNull():
            p.setPen(G.QColor("white"))
            p.drawText(self.rect(), C.Qt.AlignCenter, "Waiting for live video…")
            return
        frame = self.frame_rect()
        p.drawImage(frame, self.image)
        x, y = frame.center().x(), frame.center().y()
        p.setClipRect(frame)
        for color, weight in (("#101d24", 3), ("#74ffcf", 1)):
            p.setPen(G.QPen(G.QColor(color), weight))
            for sign in (-1, 1):
                p.drawLine(x + sign * 8, y, x + sign * frame.width() // 2, y)
                p.drawLine(x, y + sign * 8, x, y + sign * frame.height() // 2)
            p.drawEllipse(C.QPoint(x, y), 8, 8)


class Alignment(W.QWidget):
    def __init__(self, *, resume=None):
        super().__init__()
        self.setWindowTitle("Skala · Camera alignment")
        self.resize(1210, 742)
        self.setStyleSheet("""
            QWidget {background:#f1f5f6;color:#18354a;font:16px 'DejaVu Sans'}
            QLabel#title {font-size:25px;font-weight:bold}
            QLabel#axis {font-weight:bold;font-size:18px}
            QLabel#muted {color:#445e70;font-size:14px}
            QLabel#state {background:#dce7eb;padding:10px;border-radius:6px;font-size:15px}
            QPushButton {padding:10px;border:1px solid #a4b8c1;background:white;border-radius:6px}
            QPushButton:hover {border-color:#08685d;background:#e4f6ed}
            QPushButton:pressed {background:#bde2d9}
            QPushButton#enable:enabled {background:#087463;color:white;font-weight:bold}
            QPushButton#stop:enabled {background:#a23728;color:white;font-weight:bold}
            QPushButton:disabled {background:#e6edef;color:#708490;border-color:#d2dee3}
        """)
        self.zero = head.load_trims()
        self.offset = self.zero.copy() if resume is None else head.validate_trims(resume)
        self.applied = set()
        self.armed = False
        self.pending = None
        self.aborted = False
        self.closing = False
        self.fault = False
        self.received = 0
        self.stamp = 0
        self.frames = 0
        self.proc = C.QProcess(self)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.timeout = C.QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(lambda: self.lock("Timed out. Switch the 5 V supply off."))
        outer = W.QHBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(22)
        left, right = W.QVBoxLayout(), W.QVBoxLayout()
        outer.addLayout(left, 1)
        panel = W.QWidget()
        panel.setFixedWidth(356)
        panel.setLayout(right)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        outer.addWidget(panel)
        self.feed = self.label(left, "CAM0   /   Waiting for video", "axis")
        self.view = View()
        left.addWidget(self.view, 1)
        self.ruler = self.label(left, "Click the mark to measure its distance from image center. Clicking never moves the head.", "muted")
        self.view.measured.connect(self.measure)
        self.label(right, "Camera alignment", "title")
        self.label(right, "Secure the base and leave the ribbon slack. Keep hands clear and the 5 V cutoff within reach.", "muted")
        initial = "Locked. No movement on startup."
        if resume is not None:
            initial = "Locked. Unsaved settings restored. No movement on startup."
        elif head.TRIM_PATH.is_file():
            initial = "Locked. Zero is the saved center. No movement on startup."
        self.state = self.label(right, initial, "state")
        self.state.setMinimumHeight(64)
        self.unlock = self.button(right, "Enable adjustments", self.enable, "enable")
        self.stop = self.button(right, "Stop and lock   ·   Esc", self.lock, "stop")
        self.labels, self.buttons = {}, {}
        for axis in head.AXES:
            self.labels[axis] = self.label(right, "", "axis")
            self.buttons[axis] = []
            row = W.QHBoxLayout()
            right.addLayout(row)
            for delta in (-4, -1, 0, 1, 4):
                title = "Apply" if delta == 0 else f"{delta:+d}".replace("-", "−")
                btn = self.button(row, title, lambda a=axis, d=delta: self.command(a, d))
                self.buttons[axis].append((delta, btn))
        self.label(right, "Apply tests the setting. In the upright view, Pan − moves the mark left and + moves it right. Tilt − moves it up and + moves it down. Use ±1 to fine-tune.", "muted")
        right.addStretch()
        self.save = self.button(right, "Save both centers", self.save_trims)
        self.label(right, "Save after testing both axes. Press Esc to stop pulses. Cut servo power if anything binds.", "muted")
        self.refresh()

    @staticmethod
    def label(layout, text, style):
        label = W.QLabel(text)
        label.setObjectName(style)
        label.setWordWrap(True)
        layout.addWidget(label)
        return label

    @staticmethod
    def button(layout, title, callback, style=""):
        b = W.QPushButton(title)
        b.setObjectName(style)
        b.setFocusPolicy(C.Qt.NoFocus)
        b.clicked.connect(lambda: callback())
        layout.addWidget(b)
        return b

    def receive(self, msg):
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if stamp <= self.stamp or abs(time.time() - stamp) > MAX_AGE:
            return
        image = G.QImage.fromData(msg.data.tobytes(), b"JPEG")
        if image.isNull():
            return
        self.received, self.stamp = time.monotonic(), stamp
        self.frames += 1
        if self.frames == 3:
            print(f"CAM0 live at {image.width()} x {image.height()}. Adjustments locked.", flush=True)
        self.view.image = image
        self.view.update()

    def live(self):
        return (self.frames >= 3 and time.monotonic() - self.received <= MAX_AGE
                and abs(time.time() - self.stamp) <= MAX_AGE)

    def measure(self, dx, dy):
        if not self.live() or self.pending:
            return
        horizontal = "centered horizontally" if not dx else f"{abs(dx)} px {'right' if dx > 0 else 'left'}"
        vertical = "centered vertically" if not dy else f"{abs(dy)} px {'below' if dy > 0 else 'above'}"
        self.ruler.setText(f"Last click   ·   {horizontal}, {vertical}   ·   Click again to measure.")
        print(f"Target dx={dx:+d} dy={dy:+d} px", self.offset, flush=True)

    def refresh(self):
        live = self.live()
        if not live and self.armed:
            self.lock("Video lost. Locked. Check the camera.")
            return
        if not live and not self.view.image.isNull():
            self.view.image = G.QImage()
            self.view.update()
        self.feed.setText(f"CAM0   /   LIVE     {self.view.image.width()} × {self.view.image.height()}"
                          if live else "CAM0   /   Waiting for fresh video")
        idle = self.pending is None and not self.fault and not self.closing and live
        self.unlock.setEnabled(idle and not self.armed)
        self.stop.setEnabled(self.armed or self.pending is not None)
        for axis, buttons in self.buttons.items():
            value = self.offset[axis]
            note = ""
            if self.armed and axis not in self.applied:
                note = "   ·   Apply first"
            elif value in (head.TRIM_MIN[axis], head.TRIM_LIMIT):
                note = "   ·   Trim limit"
            elif value <= -head.TRIM_LIMIT:
                note = "   ·   Use ±1"
            # Only the readout is relative. Steps, limits and persisted values
            # always use the original offsets from the nominal servo midpoint.
            relative = value - self.zero[axis]
            shown = f"{relative:+d}" if relative else "0"
            unit = "tick" if abs(relative) == 1 else "ticks"
            self.labels[axis].setText(f"{axis.title()}    {shown} {unit}{note}")
            self.labels[axis].setToolTip(
                f"Commanded offset from servo midpoint {value:+d} ticks. "
                f"Saved center {self.zero[axis]:+d} ticks.")
            for delta, button in buttons:
                button.setEnabled(idle and self.armed and (delta == 0 or axis in self.applied)
                                  and head.valid_step(axis, value, value + delta))
        self.save.setEnabled(idle and self.armed and self.applied == set(head.AXES))

    def enable(self):
        if not self.live() or self.pending or self.fault or self.closing:
            return
        self.armed = True
        self.state.setText("Click Apply to test the displayed setting and unlock that row.")
        print("Enabled. Waiting for Apply.", self.offset, flush=True)
        self.refresh()

    def command(self, axis, delta):
        if (not self.armed or not self.live() or self.pending or self.closing or self.fault
                or (delta and axis not in self.applied)):
            return
        previous = self.offset[axis]
        target = previous + delta
        if not head.valid_step(axis, previous, target):
            return
        self.pending = (axis, target)
        self.aborted = False
        self.state.setText(f"Testing {axis}…")
        self.refresh()
        self.proc.start(sys.executable, [SERVO, "trim", axis, str(previous), str(target)])
        self.timeout.start(2500)

    def lock(self, reason="Locked. Enable again to adjust."):
        self.armed = False
        self.applied.clear()
        if self.pending:
            self.aborted = True
            self.proc.terminate()
            reason = "Stopping. Turn off 5 V if the servo stays active."
        if not self.fault:
            self.state.setText(reason)
        print(self.state.text(), self.offset, flush=True)
        self.refresh()

    def error(self, code):
        if code == C.QProcess.FailedToStart:
            self.finished(1, C.QProcess.CrashExit)

    def finished(self, code, status):
        self.timeout.stop()
        if not self.pending:
            return
        axis, target = self.pending
        self.pending = None
        if code or status != C.QProcess.NormalExit or self.aborted:
            detail = bytes(self.proc.readAllStandardError()).decode(errors="replace").strip()
            print(f"{axis} interrupted or failed. {detail}", file=sys.stderr, flush=True)
            self.fault = True
            self.state.setText("Locked. Switch 5 V off and check the controller before reopening.")
            self.lock()
        else:
            self.offset[axis] = target
            self.applied.add(axis)
            print(f"{axis} offset {target:+d} ticks. Outputs off.", flush=True)
            self.state.setText(f"{axis.title()} tested. Outputs off. Check the image before adjusting.")
            self.refresh()
        if self.closing:
            self.close()

    def save_trims(self):
        if not self.armed or not self.live() or self.pending or self.applied != set(head.AXES):
            return
        try:
            head.save_trims(self.offset)
        except OSError as error:
            self.lock(f"Could not save settings. {error}")
            return
        self.zero = self.offset.copy()
        self.lock("Centers saved on the Pi. Locked.")
        print("Camera centers saved", self.offset, flush=True)

    def keyPressEvent(self, event):
        if event.key() == C.Qt.Key_Escape:
            self.lock()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.closing = True
        if self.pending:
            event.ignore()
            self.lock()
        else:
            event.accept()


def main():
    import rclpy
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from rclpy.signals import SignalHandlerOptions
    from sensor_msgs.msg import CompressedImage
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume-ticks", type=int, nargs=2, metavar=("PAN", "TILT"),
                        help="reopen with tested offsets displayed, without moving or saving")
    args = parser.parse_args()
    resume = None
    if args.resume_ticks is not None:
        try:
            resume = head.validate_trims(dict(zip(("pan", "tilt"), args.resume_ticks)))
        except ValueError as error:
            parser.error(str(error))
    app = W.QApplication([])
    window = Alignment(resume=resume)
    print("Starting locked.", window.offset, flush=True)
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("skala_camera_alignment")
    qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
    node.create_subscription(CompressedImage, TOPIC, window.receive, qos)
    timer = C.QTimer()
    timer.timeout.connect(lambda: rclpy.spin_once(node, timeout_sec=0))
    timer.start(22)
    health = C.QTimer()
    health.timeout.connect(window.refresh)
    health.start(100)
    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: window.close())
    window.show()
    try:
        return app.exec_()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    sys.exit(main())
