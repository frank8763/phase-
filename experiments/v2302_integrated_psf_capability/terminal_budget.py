"""Future-source terminal hold; original atomic writer and hard caps unchanged."""
KEY='original-contract-terminal-metadata'
BYTES=32*1024**2

def reserve_terminal(quota):
 if quota.grant is not None or KEY in quota.holds:
  raise ValueError('TERMINAL_HOLD_REQUIRES_COLD_OWNER')
 quota.hold(KEY,BYTES)

def raw_json_capacity(block=4096):
 return (BYTES-2*block)//2
