"""Future-only context import correction; closed source bytes stay unchanged."""
import ast,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2]
ORIGINAL=R/'experiments/v2302_integrated_psf_capability/context.py'
def source(raw,expected_sha256):
 if hashlib.sha256(raw).hexdigest()!=expected_sha256:
  raise ValueError('CONTEXT_TRANSFORM_PREIMAGE_SHA')
 old="    from experiments.v2302_integrated_psf_capability.join import (\n        derived_driver, derived_navigation, derived_auditor)"
 new="    from experiments.v2302_integrated_psf_capability.join import (\n        derived_driver, derived_navigation)\n    from experiments.v2302_integrated_psf_capability.lifecycle import derived_auditor"
 text=raw.decode()
 if text.count(old)!=1:raise ValueError('CONTEXT_DISPATCH_SEAM')
 fixed=text.replace(old,new,1).encode()
 before=ast.parse(raw);after=ast.parse(fixed)
 fn=next(n for n in after.body if isinstance(n,ast.FunctionDef)and n.name=='derived')
 imports=[n for n in fn.body if isinstance(n,ast.ImportFrom)]
 if len(imports)!=2 or imports[0].module!='experiments.v2302_integrated_psf_capability.join' or imports[1].module!='experiments.v2302_integrated_psf_capability.lifecycle':
  raise ValueError('CONTEXT_DISPATCH_AST')
 first=next(n for n in before.body if isinstance(n,ast.FunctionDef)and n.name=='derived').body[0]
 fn.body[:2]=[first]
 if ast.dump(before,include_attributes=False)!=ast.dump(after,include_attributes=False):
  raise ValueError('CONTEXT_NONIMPORT_SEMANTICS_CHANGED')
 compile(fixed,str(ORIGINAL),'exec',dont_inherit=True)
 return fixed
