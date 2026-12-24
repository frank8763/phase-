"""Track the frozen V2852 decision rights through a closed-loop episode."""

import math

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import BrakeAuthority, STOP_TICKS

DURATIONS = (2100, 1600, 1100, 800, 400, 160, 80, 5)
MOTION_CAP = 24_000
DECISION_CAP = 24
WAIT_TICKS = 500
WAIT_CAP = 4
CERTIFICATE_CAP = 84

SOLVE_CAP = {"RP-CCR": 1, "RP-CCR-AXIS": 1, "RPP": 1, "DWA": 1, "MPPI": 12}


class Episode:
    """The episode ledger advances only by actions with full braking authority."""

    def __init__(self, method, dynamic):
        if not dynamic and method == "RP-CCR-AXIS":
            raise ValueError("The axis ablation has no static assignment")
        self.method = method
        self.reply_cap = SOLVE_CAP[method]
        self.dynamic = dynamic
        self.tick = STOP_TICKS
        self.motion = self.waits = self.decisions = 0
        self.attempts = self.certificates = 0
        self.decision_tick = None
        self.authority = None
        self.finished = False

    def begin(self, tick):
        if self.finished or tick != self.tick or self.decision_tick is not None:
            raise ValueError("Decision requires a new measured root")
        if self.decisions >= DECISION_CAP:
            raise ValueError("Decision budget exhausted")
        self.decisions += 1
        self.attempts = self.certificates = 0
        self.decision_tick = tick

    def note_solver_call(self):
        if self.decision_tick is None or self.attempts >= self.reply_cap:
            raise ValueError("No proposal call is available")
        self.attempts += 1

    def note_candidate(self, duration):
        if (self.decision_tick is None or not self.attempts or self.certificates >= CERTIFICATE_CAP
                or duration not in DURATIONS or self.motion + duration > MOTION_CAP):
            raise ValueError("Candidate exceeds the common decision contract")
        self.certificates += 1

    def _certificate(self, duration, root_sha256, proof):
        if self.decision_tick != self.tick:
            raise ValueError("Certificate must begin at the current decision")
        return BrakeAuthority.from_proof(decision_tick=self.tick, motion_ticks=duration,
            end_tick=self.tick + duration + STOP_TICKS, root_sha256=root_sha256,
            proof=proof, dynamic=self.dynamic)

    def retain_standalone(self, root_sha256, proof):
        self.authority = self._certificate(0, root_sha256, proof)

    def commit_motion(self, commands, root_sha256, proof):
        commands = np.asarray(commands, dtype=float)
        duration = len(commands)
        if (duration not in DURATIONS or self.motion + duration > MOTION_CAP or not self.certificates
                or commands.shape != (duration, 2) or not np.all(np.isfinite(commands))):
            raise ValueError("Invalid or unaccounted motion")
        speeds, yaw = commands.T
        stationary=np.all(commands==0.)
        if stationary:
            if duration not in (800,1100):raise ValueError("Unregistered stationary duration")
        elif (duration==1100 or np.any(abs(speeds)<.005) or np.any(abs(speeds)>.1)
              or np.any(abs(yaw)>abs(speeds)/1.32+1.e-12)
              or not (np.all(speeds>0.) or (duration==800 and np.all(speeds<0.)))):
            raise ValueError("Invalid single-gear motion")
        if not proof['stopped'] or not proof['gear_sign_valid']:raise ValueError("Invalid gear or stop")
        self.authority = self._certificate(duration, root_sha256, proof)
        self.tick += duration
        self.motion += duration
        self.decision_tick = None

    def commit_wait(self, root_sha256, proof):
        if not self.dynamic or self.motion or self.waits >= WAIT_CAP:
            raise ValueError("No shared pre-motion wait is available")
        # Certify the 500 zero ticks and a separate complete 2,200-tick brake.
        self.authority = self._certificate(WAIT_TICKS, root_sha256, proof)
        self.tick += WAIT_TICKS
        self.waits += 1
        self.decision_tick = None

    def stop_ticks(self, tick):
        if self.finished or tick != self.tick or self.authority is None:
            raise ValueError("No retained brake for the measured terminal root")
        remaining = self.authority.remaining(tick, self.authority.root_sha256)
        if remaining != STOP_TICKS:
            raise ValueError("Full terminal brake is unavailable")
        return remaining

    def finish(self, measured_end):
        if self.tick + self.stop_ticks(self.tick) != measured_end:
            raise ValueError("Measured tape lacks the complete terminal stop")
        if measured_end != STOP_TICKS + self.waits * WAIT_TICKS + self.motion + STOP_TICKS:
            raise ValueError("Episode ticks do not reconcile")
        self.tick = measured_end
        self.finished = True


def route_cursor(path, body, cursor):
    x, y, yaw = body[:3]
    rear = np.asarray([x - .30 * math.cos(yaw), y - .30 * math.sin(yaw)])
    closest = int(np.argmin(np.linalg.norm(path[cursor:, :2] - rear, axis=1)))
    return min(cursor + closest, len(path) - 2)


def stopped_goal(body, velocity, task):
    return (math.dist(body[:2], task["goal_xy"]) <= .45
            and abs(math.remainder(body[2] - task["goal_yaw"], math.tau)) <= .15
            and np.linalg.norm(velocity[:2]) <= .03)
