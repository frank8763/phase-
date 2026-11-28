"""Exact original PSF slack gate and conditioned-PCBF command-domain gate."""
from proposal_gate import admissible as pcbf_admissible

def admissible(method,answer):
    assert method in {'PSF','PCBF'}
    if method=='PCBF':return pcbf_admissible(answer)
    return bool(answer.get('passed') and answer.get('original_hard_geometry_passed') and answer.get('maximum_slack',float('inf'))<=1e-7)
