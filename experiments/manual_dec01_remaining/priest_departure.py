"""Map an accelerating PRIEST departure to the unchanged drive setpoint domain."""

from math import atan, cos, isfinite, sin, tan

from experiments.manual_four_lane.priest_projection import KMAX, MIN_ROTATING_SPEED, REST_BODY_LIMIT


AUTHORIZATION = 'runs/manual_dec01_priest_departure_production/AUTHORIZATION.json'
PROFILE_AUTHORIZATION = 'runs/manual_dec01_priest_departure_profile_production/AUTHORIZATION.json'
STRAIGHT_AUTHORIZATION = 'runs/manual_dec01_priest_departure_straight_production/AUTHORIZATION.json'
TRANSITION_ROOT = 'manual_dec01_priest_steering_transition_production'
TRANSITION_SELECTION = 'remaining-priest-steering-transition'
TRANSITION_AUTHORIZATION = f'runs/{TRANSITION_ROOT}/AUTHORIZATION.json'
AUTHORIZATIONS = {AUTHORIZATION, PROFILE_AUTHORIZATION, STRAIGHT_AUTHORIZATION, TRANSITION_AUTHORIZATION}
ORIGIN_REFUSAL_AUTHORIZATIONS = {STRAIGHT_AUTHORIZATION, TRANSITION_AUTHORIZATION}
SOURCE_NAMES = {'manual_dec01_priest_departure_production','manual_dec01_priest_departure_profile_production',
                'manual_dec01_priest_departure_straight_production', TRANSITION_ROOT}
SELECTIONS = {'batch-remaining-priest-departure','batch-remaining-priest-departure-profile',
              'batch-remaining-priest-departure-straight', 'batch-'+TRANSITION_SELECTION}
IDENTITY = 'AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_DEPARTURE_V4'
STRAIGHT_IDENTITY = 'AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_STRAIGHT_DEPARTURE_V5'
TRANSITION_IDENTITY = 'AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_STEERING_TRANSITION_V6'
QUALIFICATION_TASK = 'common_01'
QUALIFICATION_QUERIES = 12
QUALIFICATION_NATIVE = 5 * QUALIFICATION_QUERIES
MINIMUM_FORWARD_DISPLACEMENT_M = 0.001
MINIMUM_FORWARD_SPEED_M_S = 0.001
TRANSITION_QUALIFICATION_TASK = 'common_07'
TRANSITION_QUALIFICATION_QUERIES = 24
WHEELBASE_M = .60
HALF_TRACK_M = .27
STEERING_STEP_PER_SPEED = .02


from experiments.manual_dec01_memory import night
NIGHT_ROOT = night.ROOTS['PRIEST']
NIGHT_AUTHORIZATION = f'runs/{NIGHT_ROOT}/AUTHORIZATION.json'
TRANSITION_ROOTS = {TRANSITION_ROOT, NIGHT_ROOT}
AUTHORIZATIONS.add(NIGHT_AUTHORIZATION)
ORIGIN_REFUSAL_AUTHORIZATIONS.add(NIGHT_AUTHORIZATION)
SOURCE_NAMES.add(NIGHT_ROOT)
SELECTIONS.add('batch-matched-priest')


def qualification(root_name):
    if root_name in TRANSITION_ROOTS:
        return TRANSITION_QUALIFICATION_TASK, TRANSITION_QUALIFICATION_QUERIES
    return QUALIFICATION_TASK, QUALIFICATION_QUERIES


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


def steering_transition(command, native, measured_speed, prior_steering, desired_curvature):
    """Slew the Ackermann setpoint from the last actuator targets to the free curvature knot."""
    if native < QUALIFICATION_NATIVE or abs(command[0]) < MIN_ROTATING_SPEED:
        return [command[0], 0.0, command[2]]
    left, right = prior_steering
    if not all(map(isfinite, (left, right, measured_speed, desired_curvature))) or max(abs(left),abs(right)) > .52:
        raise ValueError('PRIEST_TRANSITION_STEERING_MEMORY_DOMAIN')
    # The constructor uses the original 0.60 m wheelbase and 0.54 m track.
    l, r = tan(left), tan(right)
    previous = atan(WHEELBASE_M*.5*(l/(WHEELBASE_M+HALF_TRACK_M*l)+r/(WHEELBASE_M-HALF_TRACK_M*r)))
    desired = atan(WHEELBASE_M*desired_curvature)
    maximum_step = STEERING_STEP_PER_SPEED*abs(measured_speed)
    target = previous+max(-maximum_step,min(maximum_step,desired-previous))
    curvature = max(-KMAX,min(KMAX,tan(target)/WHEELBASE_M))
    return [command[0],command[0]*curvature,command[2]]


def movement(start, finish, gear):
    """Measure forward displacement in the initial body frame and terminal speed."""
    dx, dy = finish[0] - start[0], finish[1] - start[1]
    forward_distance = gear * (dx * cos(start[2]) + dy * sin(start[2]))
    forward_speed = gear * finish[3]
    return dict(forward_distance_m=forward_distance, forward_speed_m_s=forward_speed,
                passed=bool(abs(start[3]) <= REST_BODY_LIMIT
                            and forward_distance >= MINIMUM_FORWARD_DISPLACEMENT_M
                            and forward_speed >= MINIMUM_FORWARD_SPEED_M_S))
