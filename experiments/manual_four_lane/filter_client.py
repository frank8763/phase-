"""Join a cold-reserved lossless journal to the complete original client."""
from pathlib import Path
import types

from experiments.manual_four_lane.client_source import body
from experiments.v2334_four_lane_io.console import Journal, QuotaFile, reserve


def reserve_before_model(quota):
    reserve(quota)


class ClientFactory:
    def __init__(self, quota, output):
        self.quota, self.output = quota, Path(output).absolute()
        self.used = False

    def __call__(self, save, frame):
        if self.used:
            raise ValueError('ONE_PERSISTENT_FILTER_PEER_PER_ASSIGNMENT')
        self.used = True
        # The original OutputBoundary must already be active at this call.
        stream = QuotaFile(self.quota, self.output/'FILTER_NATIVE_CONSOLE.phlog')
        journal = None
        try:
            journal = Journal(stream, sync=stream.sync)
            raw = body()
            name = 'manual_source_bound_original_filter_client'
            module = types.ModuleType(name)
            filename = str(Path(__file__).with_name('client_source.py').absolute())+':client'
            module.__file__ = filename
            # The new production guard must register this exact source/code
            # digest and its producer. No generic exec exemption is installed.
            exec(compile(raw, filename, 'exec', dont_inherit=True), vars(module))
            client = module.Client(save, frame, console=journal)
        except BaseException:
            try:
                if journal is not None and not journal.closed and not journal.poisoned:
                    journal.close()
            finally:
                stream.close()
            raise

        class Owned:
            closed = False

            def query(self, value=None):
                if self.closed:
                    raise ValueError('OWNED_FILTER_CLIENT_CLOSED')
                return client.query(value)

            def close(self):
                if self.closed:
                    return
                self.closed = True
                try:
                    return client.close()
                finally:
                    stream.close()

        return Owned()


def virtual_geometry(source):
 import ast,hashlib
 p=Path(__file__).resolve().parents[2]/'runtime/mk-mini/training/envs/mkmini_real_indoor_phase5_wheel_astar_sac_env.py'
 raw=p.read_bytes()
 if source[str(p.relative_to(Path(__file__).resolve().parents[2]))]!=hashlib.sha256(raw).hexdigest():
  raise ValueError('FILTER_SHARED_VIRTUAL_GEOMETRY_SOURCE')
 init=next(n for n in ast.walk(ast.parse(raw))if isinstance(n,ast.FunctionDef)and n.name=='__init__')
 fields={}
 for n in init.body:
  if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Attribute)and isinstance(n.targets[0].value,ast.Name)and n.targets[0].value.id=='self'and n.targets[0].attr in ('wheel_base','wheel_radius'):
   fields[n.targets[0].attr]=ast.literal_eval(n.value)
 if set(fields)!={'wheel_base','wheel_radius'}or any(type(v)not in (float,int)or v<=0 for v in fields.values()):
  raise ValueError('FILTER_SHARED_VIRTUAL_GEOMETRY_FIELDS')
 return fields['wheel_base'],fields['wheel_radius']
