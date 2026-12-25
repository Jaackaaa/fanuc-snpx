import re
import threading
import time
import urllib.request

from .snpx import SNPX

R_CMD, R_ACK, R_STATUS = 80, 82, 83
R_GROUP, R_MODE, R_LINEAR, R_PCT, R_MMS = 84, 85, 87, 88, 89
R_TARGET = 91

MODE_CART, MODE_JOINT = 3, 4
AXES = "XYZWPR"


class Robot:
    def __init__(self, host, max_speed=25, max_step=10.0, timeout=120):
        self.host = host
        self.max_speed = max_speed
        self.max_step = max_step
        self.timeout = timeout
        self._lock = threading.Lock()

    def positions(self):
        url = f"http://{self.host}/MD/CURPOS.DG"
        text = urllib.request.urlopen(url, timeout=2).read().decode(errors="replace")
        groups = {}
        for block in text.split("Group #:")[1:]:
            g = int(block.split()[0])
            info = {"joints": [float(v) for v in re.findall(r"Joint\s+\d+:\s*(-?[\d.]+)", block)]}
            for key, label in (("user", "CURRENT USER FRAME POSITION:"), ("world", "CURRENT WORLD POSITION:")):
                part = block.split(label)
                if len(part) > 1 and "cannot" not in part[1][:80]:
                    info[key] = {k: float(v) for k, v in re.findall(r"\b([XYZWPR]):\s*(-?[\d.]+)", part[1])[:6]}
            groups[g] = info
        return groups

    def _speed(self, pct):
        return max(1, min(self.max_speed, int(pct)))

    def _send(self, values):
        with self._lock, SNPX(self.host) as c:
            count = c.read_reg(R_CMD) + 1
            if count > 32000:
                count = 1
            for reg, val in values.items():
                c.write_reg(reg, val)
            c.write_reg(R_CMD, count)
            start = time.time()
            while time.time() - start < self.timeout:
                if c.read_reg(R_ACK) == count:
                    return "done" if c.read_reg(R_STATUS) == 0 else "robot refused (limits)"
                time.sleep(0.2)
            return "timed out - is JOGM running? (an alarm on the pendant also stops it)"

    def move_xyz(self, x, y, z, w, p, r, speed=10, linear=False):
        target = [float(v) for v in (x, y, z, w, p, r)]
        if any(abs(v) > 2000 for v in target[:3]) or any(abs(v) > 180 for v in target[3:]):
            return "rejected (out of range)"
        pct = self._speed(speed)
        values = {R_GROUP: 1, R_MODE: MODE_CART, R_LINEAR: int(bool(linear)), R_PCT: pct, R_MMS: pct * 2}
        values.update({R_TARGET + i: round(v * 10) for i, v in enumerate(target)})
        return self._send(values)

    def move_joints(self, group, joints, speed=10):
        group = int(group)
        target = [float(v) for v in joints]
        if group not in (1, 2, 3) or len(target) != (6 if group == 1 else 1) or any(abs(v) > 360 for v in target):
            return "rejected (bad request)"
        pct = self._speed(speed)
        values = {R_GROUP: group, R_MODE: MODE_JOINT, R_LINEAR: 0, R_PCT: pct, R_MMS: pct * 2}
        values.update({R_TARGET + i: round(v * 10) for i, v in enumerate(target)})
        return self._send(values)

    def move_rel(self, dx=0, dy=0, dz=0, dw=0, dp=0, dr=0, speed=10, linear=True):
        cur = self.positions()[1]["user"]
        deltas = (dx, dy, dz, dw, dp, dr)
        return self.move_xyz(*(cur[k] + d for k, d in zip(AXES, deltas)), speed=speed, linear=linear)

    def jog(self, group, mode, axis, step, speed):
        group, mode, axis, step = int(group), int(mode), int(axis), float(step)
        bad = (
            group not in (1, 2, 3)
            or mode not in (1, 2)
            or (group != 1 and (mode != 1 or axis != 1))
            or not 1 <= axis <= 6
            or step == 0
            or abs(step) > self.max_step
        )
        if bad:
            return "rejected (bad request)"
        pos = self.positions()[group]
        if mode == 1:
            joints = list(pos["joints"])
            joints[axis - 1] += step
            return self.move_joints(group, joints, speed)
        target = [pos["user"][k] for k in AXES]
        target[axis - 1] += step
        return self.move_xyz(*target, speed=speed, linear=True)
