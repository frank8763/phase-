import ast
import builtins
import copy
import dataclasses as dc
import hashlib
import gzip
import json
import os
from pathlib import Path
import sys
import threading
import types
R = Path(__file__).resolve().parents[2]
ORIGIN = R / 'runtime/mk-mini/experiments/phase_rpccr_p0b68_v1/hybrid_planner.py'
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()

def code_sha(code):
 from experiments.v2271_joined_initializer_recording_driver.code_identity import code_sha as digest
 return digest(code)

def encode_value(value, cls):
 if value is cls:
  return dict(identity='declared_source_class')
 if value is object:
  return dict(identity='builtins.object')
 if value is dc.FrozenInstanceError:
  return dict(identity='stdlib.FrozenInstanceError')
 if value is dc._HAS_DEFAULT_FACTORY:
  return dict(identity='stdlib.HAS_DEFAULT_FACTORY')
 if value is dc.MISSING:
  return dict(identity='stdlib.MISSING')
 if value in (dict, list, set, tuple, int, float, str, bool) and isinstance(value, type):
  return dict(identity='builtins.' + value.__name__)
 if type(value) is tuple:
  return dict(type='tuple', items=[encode_value(x, cls) for x in value])
 if value is None:
  return dict(type='NoneType', value=None)
 if type(value) in (str, int, bool):
  return dict(type=type(value).__name__, value=value)
 if type(value) is float:
  return dict(type='float', hex=value.hex())
 raise ValueError('UNSUPPORTED_GENERATED_NAMESPACE_VALUE:' + type(value).__name__)

def class_spec(cls):
 if type(cls) is not type or cls.__qualname__ != cls.__name__ or cls.__bases__ != (object,):
  raise ValueError('EXACT_DECLARED_TOPLEVEL_CLASS_REQUIRED')
 p = cls.__dataclass_params__
 flags = {n: getattr(p, n) for n in ['init', 'repr', 'eq', 'order', 'unsafe_hash', 'frozen']}
 rows = []
 for (name, f) in cls.__dataclass_fields__.items():
  if type(f) is not dc.Field or f.default_factory not in (dc.MISSING, dict, list, set, tuple):
   raise ValueError('EXACT_LITERAL_DATACLASS_FIELDS_ONLY')
  rows.append(dict(name=name, type=encode_value(f.type, cls), default=encode_value(f.default, cls), default_factory=encode_value(f.default_factory, cls), init=f.init, repr=f.repr, hash=f.hash, compare=f.compare, kw_only=f.kw_only, metadata=dict(f.metadata)))
 return dict(flags=flags, fields=rows)

def process_class(frame):
 while frame is not None:
  if frame.f_code is dc._process_class.__code__:
   return frame.f_locals['cls']
  frame = frame.f_back
 raise ValueError('ACTUAL_STDLIB_DATACLASS_CLASS_FRAME_REQUIRED')

def prepare_one(origin=ORIGIN, module_name='hybrid_planner', class_name='Config', *, future_annotations=True, allow_existing=False):
 raw = origin.read_bytes()
 tree = ast.parse(raw, filename=str(origin))
 cls = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name))
 if cls.bases or cls.keywords or len(cls.decorator_list) != 1:
  raise ValueError('EXACT_SIMPLE_DECLARED_DATACLASS')
 decorator = cls.decorator_list[0]
 callee = decorator.func if isinstance(decorator, ast.Call) else decorator
 if not isinstance(callee, ast.Name) or callee.id != 'dataclass':
  raise ValueError('EXACT_STDLIB_DATACLASS_DECORATOR')
 if isinstance(decorator, ast.Call) and (decorator.args or any((k.arg not in {'frozen', 'slots', 'kw_only', 'init', 'repr', 'eq', 'order', 'unsafe_hash'} or not isinstance(k.value, ast.Constant) or type(k.value.value) is not bool for k in decorator.keywords))):
  raise ValueError('ONLY_LITERAL_DATACLASS_FLAGS')
 for node in cls.body:
  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
   continue
  if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
   raise ValueError('ONLY_DECLARED_FIELDS_AND_METHODS')
  if node.value is None:
   continue
  try:
   ast.literal_eval(node.value)
   continue
  except (ValueError, TypeError):
   pass
  v = node.value
  if isinstance(v, ast.Call) and isinstance(v.func, ast.Name):
   if v.func.id == 'float' and (not v.keywords) and (len(v.args) == 1) and isinstance(v.args[0], ast.Constant) and (v.args[0].value in {'inf', '-inf'}):
    continue
   if v.func.id == 'field' and (not v.args) and (len(v.keywords) == 1) and (v.keywords[0].arg == 'default_factory') and isinstance(v.keywords[0].value, ast.Name) and (v.keywords[0].value.id in {'dict', 'list', 'set', 'tuple'}):
    continue
  raise ValueError('UNSUPPORTED_DECLARED_DEFAULT_EXPRESSION')
 module = types.ModuleType(module_name)
 module.__file__ = str(origin)
 module.dataclass = dc.dataclass
 module.field = dc.field
 previous = sys.modules.get(module_name)
 if previous is not None and (not allow_existing or type(previous) is not types.ModuleType or Path(previous.__file__).resolve() != origin.resolve()):
  raise ValueError('FRESH_DATACLASS_RECIPE_MODULE_REQUIRED')
 original = builtins.exec
 records = {}
 captured = []

 def execute(code, globals=None, locals=None):
  frame = sys._getframe(1)
  if type(code) is str:
   if frame.f_code is not dc._create_fn.__code__:
    raise ValueError('UNEXPECTED_RECIPE_RAW_EXEC')
   actual = process_class(frame)
   name = frame.f_locals['name']
   if globals is not vars(module) or type(locals) is not dict or locals:
    raise ValueError('RECIPE_GENERATOR_NAMESPACE_CHANGED')
   filename = str(origin) + '::dataclass:' + class_name + ':' + name
   records[name] = dict(name=name, text=code, text_sha256=sha(code.encode()), filename=filename, code_sha256=code_sha(compile(code, filename, 'exec', dont_inherit=True)), namespace={k: encode_value(v, actual) for (k, v) in frame.f_locals['locals'].items()})
   captured.append(class_spec(actual))
  if globals is None:
   globals = frame.f_globals
   if locals is None:
    locals = frame.f_locals
  return original(code, globals, locals)
 futures = [ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0)] if future_annotations else []
 syntax = ast.Module(body=futures + [copy.deepcopy(cls)], type_ignores=[])
 try:
  sys.modules[module_name] = module
  builtins.exec = execute
  exec(compile(ast.fix_missing_locations(syntax), str(origin), 'exec', dont_inherit=True), vars(module))
 finally:
  builtins.exec = original
  if previous is None:
   sys.modules.pop(module_name, None)
  else:
   sys.modules[module_name] = previous
 expected_names = {'__init__', '__repr__', '__eq__'}
 if class_spec(getattr(module, class_name))['flags']['frozen']:
  expected_names.update({'__setattr__', '__delattr__', '__hash__'})
 if set(records) != expected_names:
  raise ValueError('EXACT_DECLARED_GENERATED_FUNCTION_SET')
 spec = class_spec(getattr(module, class_name))
 if any((v != spec for v in captured)):
  raise ValueError('CONFIG_FIELD_SPEC_CHANGED_DURING_GENERATION')
 binding = dict(scope='EXACT_FROZEN_HYBRID_CONFIG_DATACLASS_SOURCE_BINDING_ONLY', origin=str(origin.relative_to(R)), origin_sha256=sha(raw), class_name=class_name, module_name=module_name, class_spec=spec, stdlib_path=dc.__file__, stdlib_sha256=sha(Path(dc.__file__).read_bytes()), stdlib_create_fn_code_sha256=code_sha(dc._create_fn.__code__), stdlib_process_class_code_sha256=code_sha(dc._process_class.__code__), templates=[v for (_, v) in sorted(records.items())], numerical_imports=0, models=0, algorithm_starts=0, full_runtime_qualified=False)
 return binding

def prepare():
 return prepare_one()

def prepare_all():
 paths = [(ORIGIN, 'hybrid_planner'), (R / 'runtime/mk-mini/navigation/phase21/interfaces.py', 'navigation.phase21.interfaces'), (R / 'runtime/mk-mini/envs/phase21/mkmini_phase21_v4_shadow_compare_env.py', 'envs.phase21.mkmini_phase21_v4_shadow_compare_env'), (R / 'runtime/mk-mini/navigation/phase22/continuous_corridor_planner.py', 'navigation.phase22.continuous_corridor_planner'), (R / 'runtime/mk-mini/navigation/phase21/local_planners/phase21_v4_config.py', 'navigation.phase21.local_planners.phase21_v4_config')]
 rows = []
 for (path, name) in paths:
  for node in ast.parse(path.read_bytes()).body:
   if isinstance(node, ast.ClassDef) and node.decorator_list and any(('dataclass' in ast.unparse(d) for d in node.decorator_list)):
    rows.append(prepare_one(path, name, node.name))
 for (relative, cls) in [('experiments/v2247_planned_exception_channel/channel.py', 'Plan'), ('experiments/v2254_normal_support_capture/normal_contract.py', 'Envelope'), ('experiments/v2255_combined_prefix_reservation/combined.py', 'Proposal'), ('experiments/v2333_manual_four_cpu/budget.py', 'GroupBudget')]:
  path = R / relative
  tree = ast.parse(path.read_bytes())
  if any((isinstance(n, ast.ImportFrom) and n.module == '__future__' and any((a.name == 'annotations' for a in n.names)) for n in tree.body)):
   raise ValueError('RECORDING_DECLARATION_FUTURE_FLAGS_CHANGED')
  rows.append(prepare_one(path, relative[:-3].replace('/', '.'), cls, future_annotations=False, allow_existing=True))
 return dict(scope='EXACT_STARTUP_AND_RECORDING_DECLARATIONS_ONLY', classes=rows, numerical_imports=0, models=0, full_runtime_qualified=False)

def descriptor(record):
 encoded = lambda v: json.dumps(v, sort_keys=True, separators=(',', ':')).encode()
 first = record['classes'][0]
 return dict(scope=record['scope'], stdlib={k: first[k] for k in ['stdlib_path', 'stdlib_sha256', 'stdlib_create_fn_code_sha256', 'stdlib_process_class_code_sha256']}, classes=[dict(origin=r['origin'], origin_sha256=r['origin_sha256'], class_name=r['class_name'], module_name=r['module_name'], class_spec_sha256=sha(encoded(r['class_spec'])), templates_sha256=sha(encoded(r['templates']))) for r in record['classes']], numerical_imports=0, models=0, full_runtime_qualified=False)

def approve(guard, text, globals_, locals_, frame):
 if not guard.active or guard.owner != (os.getpid(), threading.get_ident()):
  raise ValueError('GENERATED_CODE_REQUIRES_ACTIVE_OWNED_SOURCE_LEASE')
 container = guard.dataclass_binding
 cls = process_class(frame)
 record = next((r for r in container.get('classes', [container]) if r['module_name'] == cls.__module__ and r['class_name'] == cls.__name__), None)
 if record is None:
  raise ValueError('UNREGISTERED_DECLARED_DATACLASS')
 if type(frame) is not types.FrameType or frame.f_code is not dc._create_fn.__code__ or frame.f_globals is not vars(dc):
  raise ValueError('RAW_EXEC_REQUIRES_EXACT_STDLIB_GENERATOR_FRAME')
 if sha(Path(dc.__file__).read_bytes()) != record['stdlib_sha256'] or code_sha(dc._create_fn.__code__) != record['stdlib_create_fn_code_sha256'] or code_sha(dc._process_class.__code__) != record['stdlib_process_class_code_sha256']:
  raise ValueError('DATACLASS_STDLIB_CHANGED')
 module = sys.modules.get(cls.__module__)
 if cls.__module__ != record['module_name'] or cls.__name__ != record['class_name'] or type(module) is not types.ModuleType or (globals_ is not vars(module)) or (frame.f_locals['globals'] is not globals_) or (type(locals_) is not dict) or locals_ or (class_spec(cls) != record['class_spec']):
  raise ValueError('GENERATED_SOURCE_CLASS_FIELDS_OR_GLOBALS_CHANGED')
 (origin, raw) = guard.pinned(Path(module.__file__))
 if origin != R / record['origin'] or sha(raw) != record['origin_sha256']:
  raise ValueError('EXACT_CANONICAL_CONFIG_MODULE_REQUIRED')
 caller = frame.f_back
 found = False
 while caller is not None:
  if caller.f_code.co_name == '<module>' and caller.f_code.co_filename == module.__file__:
   guard.check_code(caller.f_code)
   found = True
   break
  caller = caller.f_back
 if not found:
  raise ValueError('ACTUAL_PINNED_DECLARING_MODULE_FRAME_REQUIRED')
 name = frame.f_locals['name']
 row = next((v for v in record['templates'] if v['name'] == name), None)
 if row is None or type(text) is not str or sha(text.encode()) != row['text_sha256'] or (text != row['text']) or ({k: encode_value(v, cls) for (k, v) in frame.f_locals['locals'].items()} != row['namespace']):
  raise ValueError('GENERATED_TEXT_OR_TYPED_NAMESPACE_CHANGED')
 if guard.initial_admission(guard.source, guard.recipes) != 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED':
  raise ValueError('GENERATED_CODE_REQUIRES_CURRENT_REAL_ADMISSION')
 return compile(text, row['filename'], 'exec', dont_inherit=True)
