"""Pair a lidar scan with track odometry at its simulation timestamp."""
from collections import deque
import math


class ScanOdometry:
    def __init__(self):
        self.poses = deque(maxlen=128)
        self.pending = None
        self.observation = None

    def add_pose(self, stamp, pose):
        if self.poses and stamp < self.poses[-1][0]:
            self.poses.clear()
            self.pending = self.observation = None
        if self.poses and self.poses[-1][0] == stamp:
            self.poses.pop()
        self.poses.append((stamp, pose))
        if self.pending:
            self._match()

    def add_scan(self, stamp, ranges):
        if self.observation and stamp <= self.observation[0]:
            return
        if self.pending and stamp < self.pending[0]:
            return
        self.pending = (stamp, ranges)
        self._match()

    def _match(self):
        stamp, ranges = self.pending
        if not self.poses or stamp > self.poses[-1][0]:
            return
        self.pending = None
        later = None
        for t, pose in reversed(self.poses):
            if stamp == t:
                self.observation = (stamp, pose, ranges)
                return
            if stamp < t:
                later = (t, pose)
                continue
            if later is None or later[0] - t > 0.15:
                return
            until, end = later
            f = (stamp - t) / (until - t)
            turn = math.remainder(end['heading'] - pose['heading'], math.tau)
            yaw = math.remainder(pose['heading'] + f * turn, math.tau)
            at_scan = {axis: pose[axis] + f * (end[axis] - pose[axis]) for axis in ('x', 'y')}
            self.observation = (stamp, {**at_scan, 'heading': yaw, 'yaw': yaw}, ranges)
            return
