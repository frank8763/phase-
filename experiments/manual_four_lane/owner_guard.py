import hashlib
import os
from pathlib import Path
R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'

def initializer_recipe(context, source, recipes):
 import ast, copy, inspect, io, contextlib, types, __future__
 from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
 result = copy.deepcopy(recipes)
 row = next((x for x in result['recipes'] if x['role'] == 'initializer_planner_FunctionType_code'))

 def read(name):
  p = context.safe_path(R / name)
  raw = p.read_bytes()
  if hashlib.sha256(raw).hexdigest() != source[name]:
   raise ValueError('INITIALIZER_RECIPE_SOURCE_CHANGED')
  return (p, raw)
 (origin, raw) = read(row['origin'])
 (runner, rr) = read(row['transform_source'])
 if hashlib.sha256(raw).hexdigest() != row['origin_sha256'] or hashlib.sha256(rr).hexdigest() != row['transform_source_sha256']:
  raise ValueError('INITIALIZER_RECIPE_ORIGIN_CHANGED')
 module = compile(rr, str(runner), 'exec', dont_inherit=True)
 flags = module.co_flags & __future__.annotations.compiler_flag
 if flags != __future__.annotations.compiler_flag:
  raise ValueError('EXACT_RUNNER_ANNOTATIONS_REQUIRED')
 plan = next((n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == 'plan'))
 text = ''.join(inspect.getblock(raw.decode().splitlines(keepends=True)[plan.lineno - 1:]))
 main = next((n for n in ast.parse(rr).body if isinstance(n, ast.FunctionDef) and n.name == 'main'))
 a = next((i for (i, n) in enumerate(main.body) if isinstance(n, ast.Import) and any((x.name == 're' and x.asname == '_v26_re' for x in n.names))))
 b = next((i for (i, n) in enumerate(main.body) if isinstance(n, ast.Assign) and any((isinstance(t, ast.Name) and t.id == '_v23_compiled' for t in n.targets))))
 tree = ast.fix_missing_locations(ast.Module(body=copy.deepcopy(main.body[a:b + 1]), type_ignores=[]))
 if hashlib.sha256(ast.dump(tree).encode()).hexdigest() != row['source_rewrite_statement_AST_sha256']:
  raise ValueError('INITIALIZER_COMPILER_SLICE_CHANGED')
 codes = []
 for flag in (0, flags):
  scope = dict(_v23_plan_source=text, _v23_original_plan=types.SimpleNamespace(__code__=types.SimpleNamespace(co_filename=str(origin))))
  with contextlib.redirect_stdout(io.StringIO()):
   exec(compile(tree, str(runner), 'exec', flags=flag, dont_inherit=True), scope)
  if hashlib.sha256(scope['_v23_plan_source'].encode()).hexdigest() != row['derived_source_sha256']:
   raise ValueError('INITIALIZER_STRING_EDITS_CHANGED')
  codes.append(next((c for c in scope['_v23_compiled'].co_consts if isinstance(c, types.CodeType) and c.co_name == 'plan')))
 if code_sha(codes[0]) != row['code_sha256']:
  raise ValueError('INITIALIZER_OLD_RECIPE_NOT_REPRODUCED')
 row.update(inherited_code_sha256=row['code_sha256'], code_sha256=code_sha(codes[1]), caller_future_flags=flags)
 return result

def canonical_runtime(path):
 p = Path(path).absolute()
 for (virtual, canonical) in ((Path('/home/linghu/catkin_ws/src/mk-mini'), R / 'runtime/mk-mini'), (Path('/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1'), R / 'runtime/home/mkmini_g11b_budget162_confirmatory_v1_1')):
  if p.is_relative_to(virtual):
   q = canonical / p.relative_to(virtual)
   (a, b) = (p.stat(), q.stat())
   if (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) != (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns):
    raise ValueError('LEGACY_VIEW_NOT_ACTUAL_CANONICAL_PHASE_BIND')
   return q
 return p

def shift_recipe(guard):
 import ast, types, __future__
 from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
 origin = R / 'runtime/home/mkmini_g11b_budget162_confirmatory_v1_1/g11b_budget162_confirmatory_v1.py'
 producer = R / 'runtime/mk-mini/experiments/phase_rpccr_p0b3_v1/pilot.py'
 (_, raw) = guard.pinned(origin)
 (_, pr) = guard.pinned(producer)
 virtual = '/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1/g11b_budget162_confirmatory_v1.py'
 caller = '/home/linghu/catkin_ws/src/mk-mini/experiments/phase_rpccr_p0b3_v1/pilot.py'
 names = {'stable_seed', 'arrhash', 'install_shift_patch'}
 functions = [n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name in names]
 if len(functions) != 3:
  raise ValueError('EXACT_THREE_SHIFT_FUNCTIONS_REQUIRED')
 whole = compile(pr, caller, 'exec', dont_inherit=True)
 flags = whole.co_flags & __future__.annotations.compiler_flag
 loader = next((x for x in whole.co_consts if isinstance(x, types.CodeType) and x.co_name == 'load_shift'))
 code = compile(ast.Module(body=functions, type_ignores=[]), virtual, 'exec', flags=flags, dont_inherit=True)
 row = dict(role='exact_shift_functions', filename=virtual, code_sha256=code_sha(code), origin=str(origin.relative_to(R)), origin_sha256=hashlib.sha256(raw).hexdigest(), transform_source=str(producer.relative_to(R)), transform_source_sha256=hashlib.sha256(pr).hexdigest(), caller_code_sha256=code_sha(loader))
 guard.derived[row['code_sha256']] = row
 return code

def register_wire_fragments(guard):
 import ast,types
 from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
 wire=R/'experiments/v1938_current_causal_solver_wire/wire.py'
 _,wire_raw=guard.pinned(wire)
 module=compile(wire_raw,str(wire),'exec',dont_inherit=True)
 caller=next(c for c in module.co_consts if isinstance(c,types.CodeType) and c.co_name=='extract')
 fragments={
  'experiments/v1694_shared_observation_closure/contract.py':{'native_clock','scan_only','verify_receipt'},
  'experiments/v1922_dwa_five_admission_checked/observation.py':{'verify'},
  'experiments/v1288_baseline_interface/contract.py':{'number','twist','command'},
 }
 for name,functions in fragments.items():
  path=R/name
  _,raw=guard.pinned(path)
  nodes=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name in functions]
  if {n.name for n in nodes}!=functions or len(nodes)!=len(functions):
   raise ValueError('WIRE_FRAGMENT_INVENTORY_CHANGED')
  body=ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[]))
  # Compile the original AST with its original line positions and caller flags.
  derived=compile(body,str(path),'exec',dont_inherit=True)
  digest=code_sha(derived)
  if digest in guard.derived:raise ValueError('DUPLICATE_WIRE_FRAGMENT')
  guard.derived[digest]=dict(role='exact_wire_extraction',filename=str(path),code_sha256=digest,
    origin=name,origin_sha256=hashlib.sha256(raw).hexdigest(),transform_source=str(wire.relative_to(R)),
    transform_source_sha256=hashlib.sha256(wire_raw).hexdigest(),caller_code_sha256=code_sha(caller))


def build(context, source):
 if context.ACTIVE_EXEC_GUARD is not None:
  raise ValueError('FRESH_SOURCE_CHECKER_REQUIRED')
 canonical = R / 'runs/manual_overnight_source_scope/methods' / context.METHOD
 if context.METHOD=='PRIEST':
  # These physical recipes are byte-identical across the three prior methods.
  # The PRIEST optimizer is a separately pinned model-free peer.
  canonical = canonical.parent/'SCCR'
 recipes = context.frozen(canonical / 'DERIVED_CODE_RECIPES.json', source)
 recipes = initializer_recipe(context, source, recipes)
 from experiments.manual_four_lane.production_source import select_bodies
 from experiments.manual_four_lane.method_artifacts import body_binding,body_record
 from experiments.manual_four_lane.lane_source import derive
 raw = (BASE / 'exec_guard.py').read_bytes()
 raw = derive(raw, str(BASE / 'exec_guard.py'), context.METHOD)['raw']
 import types
 import importlib.machinery
 module = types.ModuleType('manual_original_guard_with_assigned_CPU')
 module.__file__ = str(BASE / 'exec_guard.py')
 exec(compile(raw, module.__file__, 'exec', dont_inherit=True), vars(module))

 class Guard(module.ExecGuard):

  def pinned(self, path):
   p = context.safe_path(canonical_runtime(path))
   value = p.read_bytes()
   name = str(p.relative_to(R))
   expected = source.get(name)
   if expected is None:
    raise ValueError('UNREGISTERED_ACTUAL_SOURCE:' + name)
   if expected != hashlib.sha256(value).hexdigest():
    raise ValueError('ACTUAL_PINNED_SOURCE_CHANGED:' + name)
   return (p, value)

  def check_code(self, code):
   filename = Path(code.co_filename)
   if filename.is_absolute() and canonical_runtime(filename) != filename:
    (p, raw) = self.pinned(filename)
    if module.code_sha(code) in self.derived:
     return super().check_code(code)
    if module.code_sha(code) != module.code_sha(compile(raw, str(filename), 'exec', dont_inherit=True)):
     raise ValueError('LEGACY_VIEW_CODE_NOT_EXACT_CANONICAL_MODULE')
    return dict(kind='exact_full_module', path=str(p.relative_to(R)), virtual_filename=str(filename), code_sha256=module.code_sha(code))
   return super().check_code(code)

  def add_body(self, role, raw, filename, origin, transform):
   (_, o) = self.pinned(origin)
   (_, t) = self.pinned(transform)
   code = compile(raw, filename, 'exec', dont_inherit=True)
   digest = module.code_sha(code)
   if digest in self.derived:
    raise ValueError('DUPLICATE_DERIVED_CODE_RECIPE')
   self.derived[digest] = dict(role=role, filename=filename, code_sha256=digest, origin=str(origin.relative_to(R)), origin_sha256=hashlib.sha256(o).hexdigest(), transform_source=str(transform.relative_to(R)), transform_source_sha256=hashlib.sha256(t).hexdigest())

  def install(self, *, admission):
   self.initial_admission = admission
   super().install(admission=admission)
   self.original_get_code = importlib.machinery.SourceFileLoader.get_code
   guard = self
   self.output_callers = set()
   self.output_modules = []

   def get_code(loader, fullname):
    actual = Path(loader.path).absolute()
    mapped = canonical_runtime(actual)
    path = context.safe_path(mapped) if mapped.is_relative_to(R) else None
    if path is not None:
     guard.pinned(actual)
    if path in guard.import_bodies:
     guard.pinned(path)
     return compile(guard.import_bodies[path], str(path), 'exec', dont_inherit=True)
    return guard.original_get_code(loader, fullname)
   self.get_code = get_code
   importlib.machinery.SourceFileLoader.get_code = get_code
   base_execute = self.execute
   from experiments.manual_four_lane.dataclass_binding import approve
   import builtins, sys, types
   previous_loader = self.loader
   output_root = context.O / 'actual'
   pilot = R / 'runtime/mk-mini/experiments/phase_rpccr_p0b3_v1/pilot.py'

   class OwnedPilot(types.ModuleType):

    def __setattr__(self, name, value):
     if name == 'OUT':
      frame = sys._getframe(1)
      if module.code_sha(frame.f_code) not in guard.output_callers:
       raise ValueError('PILOT_OUTPUT_REQUIRES_EXACT_SOURCE_CALLER')
      if Path(value) not in {output_root / 'physics/paired', R / 'runs/v858_nav2_verified'}:
       raise ValueError('UNREGISTERED_LEGACY_OUTPUT_ASSIGNMENT')
      if guard.initial_admission(guard.source, guard.recipes) != 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED':
       raise ValueError('LIVE_OUTPUT_OWNER_REQUIRED')
      if Path(value) == R / 'runs/v858_nav2_verified':
       value = output_root / 'physics/paired'
     return types.ModuleType.__setattr__(self, name, value)

   def loader(instance, loaded):
    value = previous_loader(instance, loaded)
    if canonical_runtime(Path(instance.path).absolute()) == pilot:
     (_, raw) = guard.pinned(pilot)
     original = loaded.write_guard
     expected = next((x for x in compile(raw, str(instance.path), 'exec', dont_inherit=True).co_consts if isinstance(x, types.CodeType) and x.co_name == 'write_guard'))
     if original.__globals__ is not vars(loaded) or module.code_sha(original.__code__) != module.code_sha(expected) or original.__closure__ is not None:
      raise ValueError('EXACT_ORIGINAL_WRITE_GUARD_REQUIRED')
     namespace = {k: original.__globals__[k] for k in original.__code__.co_names if k in original.__globals__}
     namespace.update(OUT=output_root, __builtins__=original.__globals__['__builtins__'], __name__=loaded.__name__)
     bounded = types.FunctionType(original.__code__, namespace, original.__name__, original.__defaults__)

     def write_guard(event, args):
      if namespace['OUT'] != output_root or namespace['Path'] is not Path or namespace['os'] is not os:
       raise ValueError('OWNED_WRITE_GUARD_GLOBALS_CHANGED')
      return bounded(event, args)
     guard.output_modules.append((loaded, type(loaded), original))
     loaded.write_guard = write_guard
     loaded.__class__ = OwnedPilot
    return value
   self.loader = loader
   importlib.machinery.SourceFileLoader.exec_module = loader

   def execute(value, globals=None, locals=None):
    frame = sys._getframe(1)
    if type(value) is str:
     value = approve(guard, value, globals, locals, frame)
    elif isinstance(value, types.CodeType):
     row = guard.derived.get(module.code_sha(value), {})
     if row.get('role', '').startswith('factory_runner_seed_'):
      guard.check_code(value)
      guard.output_callers.update((module.code_sha(x) for x in value.co_consts if isinstance(x, types.CodeType) and x.co_name == 'main'))
     if value.co_filename == str(R / 'experiments/v858_nav2_verified/vehicle.py') and value.co_name == '<module>':
      guard.check_code(value)
      cls = next((x for x in value.co_consts if isinstance(x, types.CodeType) and x.co_name == 'Vehicle'))
      guard.output_callers.update((module.code_sha(x) for x in cls.co_consts if isinstance(x, types.CodeType) and x.co_name == '__init__'))
     if row.get('role') == 'exact_sccr_controller_import':
      from experiments.manual_four_lane_batch.sccr_controller_binding import verify_caller
      verify_caller(row,frame.f_code)
     if row.get('role') == 'exact_shift_functions':
      if module.code_sha(frame.f_code) != row['caller_code_sha256']:
       raise ValueError('SHIFT_FRAGMENT_REQUIRES_EXACT_SOURCE_CALLER')
     if row.get('role') == 'exact_wire_extraction':
      if module.code_sha(frame.f_code) != row['caller_code_sha256']:
       raise ValueError('WIRE_FRAGMENT_REQUIRES_EXACT_SOURCE_CALLER')
     filename = Path(value.co_filename)
     if filename.is_absolute() and canonical_runtime(filename) != filename:
      guard.receipts.append(guard.check_code(value))
    if globals is None:
     globals = frame.f_globals
     if locals is None:
      locals = frame.f_locals
    return base_execute(value, globals, locals)
   self.execute = execute
   builtins.exec = execute
   return self

  def restore(self):
   if importlib.machinery.SourceFileLoader.get_code is not self.get_code:
    raise ValueError('SOURCE_IMPORT_CODE_LOADER_CHANGED')
   importlib.machinery.SourceFileLoader.get_code = self.original_get_code
   for (loaded, original, hook) in self.output_modules:
    loaded.__class__ = original
    loaded.write_guard = hook
   return super().restore()
 guard = Guard(R, source, recipes)
 shift_recipe(guard)
 register_wire_fragments(guard)
 records = body_record(context,source)
 native_prediction=context.native_prediction_selected()
 if records != body_binding(context.METHOD,context.CAPTURE_LAYOUT,native_prediction):
  raise ValueError('ACTUAL_RECOVERED_MANUAL_BODY_DESCRIPTOR_REQUIRED')
 selected = select_bodies(context.METHOD,context.CAPTURE_LAYOUT,native_prediction)
 for row in records['bodies']:
  path = R / row['path']
  guard.add_body('manual_complete_module_' + row['path'], selected[path], str(path), R / row['origin'], R / row['producer'])
 from experiments.manual_four_lane.import_sources import selection, descriptors, uncompilable_inputs, projected_record, import_record
 imports,invalid = selection(context.METHOD, source)
 recovered = projected_record(import_record(context,source),selected)
 if recovered != dict(method=context.METHOD, bodies=descriptors(context.METHOD, source,imports), uncompilable_archival_inputs=invalid):
  raise ValueError('ACTUAL_RECOVERED_TRANSITIVE_IMPORT_BINDING_REQUIRED')
 for (path, raw) in imports.items():
  if path in selected:
   if raw != selected[path]:
    raise ValueError('AMBIGUOUS_RESOURCE_AND_SCIENTIFIC_DERIVATION')
   continue
  from experiments.manual_four_lane.import_sources import RESOURCE
  producer = 'import_sources.py' if str(path.relative_to(R)) == RESOURCE else 'lane_source.py'
  guard.add_body('manual_affinity_import_' + str(path.relative_to(R)), raw, str(path), path, HERE / producer)
 guard.import_bodies = dict(imports)
 if context.CAPTURE_LAYOUT=='PHREC1_BATCH':
  guard.import_bodies.update(selected)
 from experiments.v2333_manual_four_cpu.quota import bodies as quota_bodies, ORIGINAL
 kwargs={}
 from experiments.manual_four_lane_batch.production_capacity import selected as capacity_selected, task_limit,GLOBAL_BYTES
 if capacity_selected(context):
  kwargs=dict(task_cap=task_limit(context.METHOD),global_cap=GLOBAL_BYTES)
 for (name, raw) in quota_bodies(context.METHOD,**kwargs).items():
  guard.add_body('manual_exact_16GiB_lane_quota_' + name, raw, str(R / 'experiments/v2333_manual_four_cpu' / name), ORIGINAL / name, R / 'experiments/v2333_manual_four_cpu/quota.py')
 from experiments.manual_four_lane.client_source import body
 if context.CAPTURE_LAYOUT=='PHREC1_BATCH':
  from experiments.manual_four_lane_batch.console_source import client_body as body
 if context.METHOD in ('PSF', 'PCBF'):
  producer=R/'experiments/manual_four_lane_batch/console_source.py' if context.CAPTURE_LAYOUT=='PHREC1_BATCH' else HERE/'client_source.py'
  guard.add_body('manual_full_filter_client', body(), str(HERE / 'client_source.py') + ':client', BASE / 'native_client.py', producer)
 if context.METHOD=='PRIEST':
  from experiments.manual_dec01_remaining import priest_transport
  guard.add_body('priest_persistent_readonly_client', priest_transport.body(), priest_transport.FILENAME,
                 BASE/'native_client.py', Path(priest_transport.__file__).resolve())
 if context.METHOD in ('PSF','PCBF','SCCR','PRIEST'):
  from experiments.manual_four_lane.sccr_policy import actor_body, ACTOR
  guard.add_body('manual_full_route_frozen_actor', actor_body(), str(ACTOR), ACTOR, HERE / 'sccr_policy.py')
 from experiments.manual_four_lane.dataclass_binding import prepare_all, descriptor
 import gzip, json
 p = HERE / 'DATACLASS_DECLARATION_BINDINGS.json.gz'
 guard.pinned(p)
 binding = json.loads(gzip.decompress(p.read_bytes()))
 prepared = prepare_all()
 if binding != descriptor(prepared):
  raise ValueError('ACTUAL_RECOVERED_DECLARED_GENERATOR_BINDINGS_REQUIRED')
 from experiments.manual_four_lane.sccr_policy import register_sensor_fragments
 register_sensor_fragments(guard)
 if context.METHOD=='SCCR' and context.CAPTURE_LAYOUT=='PHREC1_BATCH':
  from experiments.manual_four_lane_batch.sccr_controller_binding import register
  register(guard)
 guard.dataclass_binding = prepared
 for record in prepared['classes']:
  for row in record['templates']:
   guard.add_body('exact_declared_' + record['class_name'] + '_' + row['name'], row['text'].encode(), row['filename'], R / record['origin'], HERE / 'dataclass_binding.py')
 return guard

def install(context, authority, window, source):
 if authority.get('runtime_exec_binding_admitted') is not True:
  raise ValueError('EXACT_NEW_RUNTIME_AUTHORITY_REQUIRED')
 guard = build(context, source)
 recipes = guard.recipes

 def admitted(actual_source, actual_recipes):
  (a, w, s) = context.admission(context.read(context.O / 'PILOT_TASK.json'))
  if a != authority or w != window or s != source or (actual_recipes != recipes):
   raise ValueError('LIVE_OWNER_AUTHORITY_CHANGED')
  return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
 from experiments.manual_four_lane.production_source import install_timer
 install_timer(context,guard,context.METHOD)
 guard.install(admission=admitted)
 context.ACTIVE_EXEC_GUARD = guard
 return guard
