"""Future corrected owner-client/readonly-peer entry; no qualification grant."""
import hashlib,importlib.util,json,sys,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
D=Path(__file__).resolve().parent
P=D/'peer.py'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def original():
 from experiments.v2302_integrated_psf_capability import peer
 return peer
def owner_environment(context):
 context.ACTIVE_EXEC_GUARD.pinned(Path(__file__).absolute())
 return original().owner_environment(context)
def command(namespace,output):
 class Selected:
  def command(self,entry,target):
   if entry!=P:raise ValueError('PEER_ENTRY_SEAM')
   return namespace.command(Path(__file__).absolute(),target)
 # Keep original readonly namespace/OSMesa validation.
 return original().command(Selected(),output)
def client_source():
 raw=original().client_source()
 old=b'from experiments.v2302_integrated_psf_capability import peer'
 new=b'from experiments.v2302_integrated_psf_capability import peer_overlay as peer'
 if raw.count(old)!=1:raise ValueError('PEER_CLIENT_SOURCE_SEAM')
 return raw.replace(old,new,1)
class Client:
 def __new__(cls,save,frame):
  m=types.ModuleType('V2315_bound_client');m.__file__=str(Path(__file__).absolute())
  exec(compile(client_source(),str(Path(__file__).absolute())+':client','exec',dont_inherit=True),vars(m))
  return m.Client(save,frame)
def prepare(files,descriptor):
 # Caller must later satisfy native_authority. This only binds definitions.
 for p in (Path(__file__).absolute(),D/'context_overlay.py',P):
  if p.is_symlink()or files.get(str(p.relative_to(R)))!=sha(p.read_bytes()):
   raise ValueError('PEER_ENTRY_SOURCE_SHA:'+str(p.relative_to(R)))
 from experiments.v2302_integrated_psf_capability.context_overlay import select
 context=select(files,descriptor)
 return context,original()
def run():
 sys.path[:0]=[str(D),str(R/'experiments/v2271_joined_initializer_recording_driver'),str(R)]
 from experiments.v2302_integrated_psf_capability import entry
 freeze=entry.read(entry.S/'SOURCE_FREEZE.json')
 p=entry.S/'CONTEXT_BODY_BINDING.json';raw=p.read_bytes()
 if freeze['files'].get(str(p.relative_to(R)))!=sha(raw):
  raise ValueError('PEER_CONTEXT_DESCRIPTOR_UNFROZEN')
 context,peer=prepare(freeze['files'],json.loads(raw))
 context.native_authority() # CPU6/source/qualification/owner binding BEFORE old body.
 return peer.main() # repeats original authority check, then original worker.
if __name__=='__main__':raise SystemExit(run())
