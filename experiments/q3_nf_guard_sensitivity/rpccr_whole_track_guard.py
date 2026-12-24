"""A later check may veto an action but cannot cancel a path-level veto."""
def protect(record):
    return dict(record,side_decision=record['refresh'],refresh=bool(record['whole_veto'] or record['refresh']))
