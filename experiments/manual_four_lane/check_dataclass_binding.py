import builtins, hashlib, json, gzip, os
from pathlib import Path
import sys, threading, types
from experiments.manual_four_lane import dataclass_binding as d

def check(u, l):
 f = builtins.exec
 k = types.ModuleType('hybrid_planner')
 k.__file__ = str(d.ORIGIN)
 c = compile(d.ORIGIN.read_bytes(), str(d.ORIGIN), 'exec', dont_inherit=True)
 o = []
 h = []
 np = types.ModuleType('numpy')

 class TestOwner:
  active = True
  owner = (os.getpid(), threading.get_ident())
  dataclass_binding = l
  source = {'software_test_double': True}
  recipes = {'not_actual_source_admission': True}

  def pinned(z, w):
   p = Path(w)
   if p != d.ORIGIN:
    raise ValueError('UNIT_ORIGIN_MISMATCH')
   return (p, p.read_bytes())

  def check_code(z, t):
   if d.code_sha(t) != d.code_sha(c):
    raise ValueError('UNIT_WHOLE_MODULE_CODE_MISMATCH')

  def initial_admission(z, *_):
   return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
 owner = TestOwner()

 def importer(v, *s, **j):
  if v == 'numpy':
   return np
  if v.startswith(('mujoco', 'torch', 'scipy')):
   raise ValueError('NO_NUMERIC_IMPORT_IN_SOFTWARE_TEST')
  return builtins.__import__(v, *s, **j)
 k.__dict__['__builtins__'] = dict(vars(builtins), __import__=importer)

 def execute(t, globals=None, locals=None):
  q = sys._getframe(1)
  if type(t) is str:
   if u == 'bad_text':
    t += '\n# unregistered bytes'
   if u == 'bad_default':
    d.process_class(q).__dataclass_fields__['lower'].default = -6.0
   if u == 'wrong_globals':
    globals = {}
   try:
    b = d.approve(owner, t, globals, locals, q)
   except ValueError as error:
    h.append(str(error))
    raise
   A = next((x for x in l['templates'] if x['name'] == q.f_locals['name']))
   if d.code_sha(b) != A['code_sha256']:
    raise ValueError('UNIT_EMITTED_CODE_SHA_MISMATCH')
   o.append(A['name'])
   t = b
  if globals is None:
   globals = q.f_globals
   if locals is None:
    locals = q.f_locals
  return f(t, globals, locals)
 if 'hybrid_planner' in sys.modules:
  raise ValueError('NO_EXTERNAL_MODULE_TEST_COLLISION')
 try:
  sys.modules['hybrid_planner'] = k
  builtins.exec = execute
  exec(c, vars(k))
 except ValueError:
  if u == 'positive' or not h:
   raise
 finally:
  builtins.exec = f
  sys.modules.pop('hybrid_planner', None)
 if u == 'positive':
  if set(o) != {r['name'] for r in l['templates']}:
   raise ValueError('UNIT_SIX_GENERATORS_NOT_CALLED')
  e = k.Config()
  if e.lower != -5.0 or e.heading_bins != 72:
   raise ValueError('UNIT_DEFAULTS_CHANGED')
  try:
   e.lower = 0.0
  except d.dc.FrozenInstanceError:
   pass
  else:
   raise ValueError('UNIT_FROZEN_CLASS_NOT_FROZEN')
 elif not h:
  raise ValueError('UNIT_NEGATIVE_NOT_REFUSED')
 return dict(mode=u, generated_calls=o, refusals=h)

def main():
 a = d.prepare_all()
 i = json.loads(gzip.decompress((d.HERE / 'DATACLASS_DECLARATION_BINDINGS.json.gz').read_bytes()))
 if i != d.descriptor(a):
  raise ValueError('ACTUAL_PREPARED_BINDINGS_DIFFER')
 g = next((r for r in a['classes'] if r['module_name'] == 'hybrid_planner'))
 y = [check(m, g) for m in ['positive', 'bad_text', 'bad_default', 'wrong_globals']]
 if any((m in sys.modules for m in ['numpy', 'torch', 'mujoco', 'scipy'])):
  raise ValueError('NUMERIC_MODULE_LOADED')
 n = dict(scope='SOFTWARE_ONLY_CONFIG_GENERATOR_BINDING_TEST_WITH_EXPLICIT_DOUBLES', rows=y, source_origin_sha256=hashlib.sha256(d.ORIGIN.read_bytes()).hexdigest(), numerical_imports=0, models=0, actual_native=0, actual_source_or_initializer_once=0, algorithm_starts=0, formal48=0, full_runtime_qualified=False, experimental_result=False, actual_owner_and_numpy_test_doubles_used=True)
 n.update(declared_classes=len(a['classes']), generated_functions=sum((len(r['templates']) for r in a['classes'])))
 w = d.R / 'runs/manual_config_generator_source/qualification/SCCR/DATACLASS_DECLARATION_SOFTWARE_CHECKS.json'
 if w.exists():
  raise ValueError('PRESERVE_FIRST_SOFTWARE_CHECK_RECORD')
 w.write_text(json.dumps(n, sort_keys=True, separators=(',', ':')) + '\n')
 print(json.dumps(n, sort_keys=True))
if __name__ == '__main__':
 main()
