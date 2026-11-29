"""Bind the real complete-module recipes to an admitted isolated owner."""
import hashlib
import os
from pathlib import Path

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'


def build(context,source):
    """Construct an INACTIVE checker; this never admits an algorithm/model."""
    if context.ACTIVE_EXEC_GUARD is not None:
        raise ValueError('FRESH_SOURCE_CHECKER_REQUIRED')
    recipes=context.frozen(context.METHOD_SOURCE/'DERIVED_CODE_RECIPES.json',source)
    from experiments.manual_four_lane.production_source import bodies
    from experiments.manual_four_lane.method_artifacts import body_binding
    from experiments.manual_four_lane.lane_source import derive
    raw=(BASE/'exec_guard.py').read_bytes()
    raw=derive(raw,str(BASE/'exec_guard.py'),context.METHOD)['raw']
    # Explicit complete-module binding BEFORE first numerical model call.
    import types
    import importlib.machinery
    module=types.ModuleType('manual_original_guard_with_assigned_CPU')
    module.__file__=str(BASE/'exec_guard.py')
    exec(compile(raw,module.__file__,'exec',dont_inherit=True),vars(module))
    class Guard(module.ExecGuard):
        def pinned(self,path):
            p=context.safe_path(path);value=p.read_bytes()
            name=str(p.relative_to(R));expected=source.get(name)
            if expected is None:raise ValueError('UNREGISTERED_ACTUAL_SOURCE:'+name)
            if expected!=hashlib.sha256(value).hexdigest():
                raise ValueError('ACTUAL_PINNED_SOURCE_CHANGED:'+name)
            return p,value
        def add_body(self,role,raw,filename,origin,transform):
            _,o=self.pinned(origin);_,t=self.pinned(transform)
            code=compile(raw,filename,'exec',dont_inherit=True)
            digest=module.code_sha(code)
            if digest in self.derived:raise ValueError('DUPLICATE_DERIVED_CODE_RECIPE')
            self.derived[digest]=dict(role=role,filename=filename,code_sha256=digest,
                origin=str(origin.relative_to(R)),origin_sha256=hashlib.sha256(o).hexdigest(),
                transform_source=str(transform.relative_to(R)),transform_source_sha256=hashlib.sha256(t).hexdigest())
        def install(self,*,admission):
            super().install(admission=admission)
            self.original_get_code=importlib.machinery.SourceFileLoader.get_code
            guard=self
            def get_code(loader,fullname):
                path=context.safe_path(loader.path)if Path(loader.path).absolute().is_relative_to(R)else None
                if path in guard.import_bodies:
                    guard.pinned(path)
                    return compile(guard.import_bodies[path],str(path),'exec',dont_inherit=True)
                return guard.original_get_code(loader,fullname)
            self.get_code=get_code
            importlib.machinery.SourceFileLoader.get_code=get_code
            return self
        def restore(self):
            if importlib.machinery.SourceFileLoader.get_code is not self.get_code:
                raise ValueError('SOURCE_IMPORT_CODE_LOADER_CHANGED')
            importlib.machinery.SourceFileLoader.get_code=self.original_get_code
            return super().restore()
    guard=Guard(R,source,recipes)
    records=context.frozen(context.METHOD_SOURCE/'MANUAL_BODY_BINDING.json',source)
    if records!=body_binding(context.METHOD):
        raise ValueError('ACTUAL_RECOVERED_MANUAL_BODY_DESCRIPTOR_REQUIRED')
    selected=bodies(context.METHOD)
    for row in records['bodies']:
        path=R/row['path']
        guard.add_body('manual_complete_module_'+row['path'],selected[path],str(path),
                       R/row['origin'],HERE/'production_source.py')
    from experiments.manual_four_lane.import_sources import bodies as import_bodies,descriptors,uncompilable_inputs
    imports=import_bodies(context.METHOD,source)
    recovered=context.frozen(context.METHOD_SOURCE/'IMPORT_BODY_BINDING.json',source)
    if recovered!=dict(method=context.METHOD,bodies=descriptors(context.METHOD,source),
                       uncompilable_archival_inputs=uncompilable_inputs(context.METHOD,source)):
        raise ValueError('ACTUAL_RECOVERED_TRANSITIVE_IMPORT_BINDING_REQUIRED')
    for path,raw in imports.items():
        if path in selected:
            if raw!=selected[path]:raise ValueError('AMBIGUOUS_RESOURCE_AND_SCIENTIFIC_DERIVATION')
            continue
        from experiments.manual_four_lane.import_sources import RESOURCE
        producer='import_sources.py'if str(path.relative_to(R))==RESOURCE else 'lane_source.py'
        guard.add_body('manual_affinity_import_'+str(path.relative_to(R)),raw,str(path),
                       path,HERE/producer)
    guard.import_bodies=imports
    from experiments.v2333_manual_four_cpu.quota import bodies as quota_bodies,ORIGINAL
    for name,raw in quota_bodies(context.METHOD).items():
        guard.add_body('manual_exact_16GiB_lane_quota_'+name,raw,
            str(R/'experiments/v2333_manual_four_cpu'/name),ORIGINAL/name,
            R/'experiments/v2333_manual_four_cpu/quota.py')
    from experiments.manual_four_lane.client_source import body
    if context.METHOD in ('PSF','PCBF'):
        guard.add_body('manual_full_filter_client',body(),str(HERE/'client_source.py')+':client',
                       BASE/'native_client.py',HERE/'client_source.py')
    elif context.METHOD=='SCCR':
        from experiments.manual_four_lane.sccr_policy import actor_body, ACTOR
        guard.add_body('manual_full_route_frozen_actor',actor_body(),str(ACTOR),
                       ACTOR,HERE/'sccr_policy.py')
    return guard


def install(context,authority,window,source):
    if authority.get('runtime_exec_binding_admitted')is not True:
        raise ValueError('EXACT_NEW_RUNTIME_AUTHORITY_REQUIRED')
    guard=build(context,source)
    recipes=guard.recipes
    def admitted(actual_source,actual_recipes):
        a,w,s=context.admission(context.read(context.O/'PILOT_TASK.json'))
        if a!=authority or w!=window or s!=source or actual_recipes!=recipes:
            raise ValueError('LIVE_OWNER_AUTHORITY_CHANGED')
        return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
    guard.install(admission=admitted)
    context.ACTIVE_EXEC_GUARD=guard
    return guard
