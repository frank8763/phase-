"""Map an accelerating PRIEST departure to the unchanged drive setpoint domain."""

from math import cos, sin

from experiments.manual_four_lane.priest_projection import MIN_ROTATING_SPEED, REST_BODY_LIMIT


AUTHORIZATION = 'runs/manual_dec01_priest_departure_production/AUTHORIZATION.json'
PROFILE_AUTHORIZATION = 'runs/manual_dec01_priest_departure_profile_production/AUTHORIZATION.json'
STRAIGHT_AUTHORIZATION = 'runs/manual_dec01_priest_departure_straight_production/AUTHORIZATION.json'
AUTHORIZATIONS = {AUTHORIZATION, PROFILE_AUTHORIZATION, STRAIGHT_AUTHORIZATION}
SOURCE_NAMES = {'manual_dec01_priest_departure_production','manual_dec01_priest_departure_profile_production',
                'manual_dec01_priest_departure_straight_production'}
SELECTIONS = {'batch-remaining-priest-departure','batch-remaining-priest-departure-profile',
              'batch-remaining-priest-departure-straight'}
IDENTITY = 'AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_DEPARTURE_V4'
STRAIGHT_IDENTITY = 'AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_STRAIGHT_DEPARTURE_V5'
QUALIFICATION_TASK = 'common_01'
QUALIFICATION_QUERIES = 12
QUALIFICATION_NATIVE = 5 * QUALIFICATION_QUERIES
MINIMUM_FORWARD_DISPLACEMENT_M = 0.001
MINIMUM_FORWARD_SPEED_M_S = 0.001


def drive_setpoint(command, *, gear, measured_speed):
    """Keep the projected curvature while requesting the smallest nonzero drive.

    The reference acceleration and the plant setpoint have different meanings.
    Only an accelerating departure can be raised to the first active setpoint.
    The shared predictor and supervisor must still admit the exact new command.
    """
    reference_speed = gear * command[0]
    measured = gear * measured_speed
    if (0.0 < reference_speed < MIN_ROTATING_SPEED
            and -REST_BODY_LIMIT <= measured < reference_speed):
        curvature = command[1] / command[0]
        speed = gear * MIN_ROTATING_SPEED
        return [speed, speed * curvature, command[2]]
    return command


def straight_departure(command, native):
    """Keep steering neutral during the first fixed 60 ticks from the reset."""
    if 0 <= native < QUALIFICATION_NATIVE:
        return [command[0], 0.0, command[2]]
    return command


def movement(start, finish, gear):
    """Measure forward displacement in the initial body frame and terminal speed."""
    dx, dy = finish[0] - start[0], finish[1] - start[1]
    forward_distance = gear * (dx * cos(start[2]) + dy * sin(start[2]))
    forward_speed = gear * finish[3]
    return dict(forward_distance_m=forward_distance, forward_speed_m_s=forward_speed,
                passed=bool(abs(start[3]) <= REST_BODY_LIMIT
                            and forward_distance >= MINIMUM_FORWARD_DISPLACEMENT_M
                            and forward_speed >= MINIMUM_FORWARD_SPEED_M_S))
