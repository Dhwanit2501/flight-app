"""Local implementation of Casiez, Roussel & Vogel's One Euro equations.

Reference: https://gery.casiez.net/1euro/ (CHI 2012).
No external package or runtime service required. Values here are normalized
tilt, not degrees; beta must be retuned if the input units change.
"""
import math
import json
from collections import defaultdict, deque
import sys


class OneEuro:
    def __init__(self, min_cutoff=1.5, beta=8.0, derivative_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.derivative_cutoff = derivative_cutoff
        self.raw = self.value = self.speed = 0.0
        self.at = None

    @staticmethod
    def alpha(cutoff, dt):
        return 1.0/(1.0+1.0/(2.0*math.pi*cutoff*dt))

    def update(self, value, now):
        if not math.isfinite(value) or not math.isfinite(now):
            return self.value
        dt = .02 if self.at is None else now-self.at
        if dt <= 0:
            return self.value
        if dt > .3:
            # Do not turn a stale sample gap into a fictitious speed spike.
            self.raw, self.speed = value, 0.0
        derivative = (value-self.raw)/dt
        self.speed += self.alpha(self.derivative_cutoff,dt)*(derivative-self.speed)
        cutoff = self.min_cutoff+self.beta*abs(self.speed)
        self.value += self.alpha(cutoff,dt)*(value-self.value)
        self.raw,self.at = value,now
        return self.value


class MotionTiming:
    """Bounded timing and movement diagnostics; no flight/location data."""
    def __init__(self):
        self.samples = defaultdict(lambda: deque(maxlen=512))
        self.last = {}
        self.report_at = None
        self.motion = deque(maxlen=60)
        self.motion_at = None

    def movement(self, now, accel, filtered, command, pose, sent_pose, mode):
        # Five samples/s is enough to compare hand motion and view response;
        # never log at every animation tick or let an idle buffer grow forever.
        if self.motion_at is not None and now-self.motion_at < .2:
            return
        self.motion_at = now
        self.motion.append([
            round(now*1000), *[round(v,4) for v in accel],
            *[round(v,3) for v in filtered], *[round(v,3) for v in command],
            *[round(v,2) for v in pose],
            *([round(v,2) for v in sent_pose] if sent_pose else [None,None]), mode])

    def interval(self, name, now, max_gap=.3):
        previous = self.last.get(name)
        self.last[name] = now
        if previous is not None and 0 < now-previous < max_gap:
            self.samples[name].append((now-previous)*1000)

    def duration(self, name, seconds):
        self.samples[name].append(max(0,seconds)*1000)

    def report(self, now):
        if self.report_at is None:
            self.report_at = now
        if now-self.report_at < 10:
            return
        parts = []
        for name, values in sorted(self.samples.items()):
            if values:
                ordered = sorted(values)
                parts.append(f"{name}_ms[p50/p95/max]={ordered[len(ordered)//2]:.1f}/"
                             f"{ordered[min(len(ordered)-1,int(len(ordered)*.95))]:.1f}/"
                             f"{ordered[-1]:.1f} n={len(ordered)}")
        print("MODEL timing: "+" ".join(parts),file=sys.stderr,flush=True)
        if self.motion:
            print("MODEL motion: "+json.dumps({
                "columns":["mono_ms","ax_g","ay_g","az_g","filtered_x","filtered_y",
                           "command_x","command_y","yaw_deg","pitch_deg",
                           "sent_yaw_deg","sent_pitch_deg","mode"],
                "rows":list(self.motion)},separators=(",",":")),file=sys.stderr,flush=True)
            self.motion.clear()
        self.samples.clear()
        self.report_at = now
