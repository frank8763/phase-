"""Preserve complete cold metadata on owner transport before local size gating."""
import hashlib,json,os
MAX_MIRROR=1024**2
PREFIX=b'FULL_COLD_REPORT '
def emit(value,path,stream,*,local_cap=32768):
 raw=(json.dumps(value,separators=(',',':'),allow_nan=False)+'\n').encode()
 if len(raw)>MAX_MIRROR:raise ValueError('COLD_REPORT_EXCEEDS_PRECHARGED_OWNER_TRANSPORT')
 packet=PREFIX+raw
 offset=0
 while offset<len(packet):
  n=stream.write(packet[offset:])
  if type(n)is not int or n<=0:raise OSError('COLD_REPORT_TRANSPORT_SHORT_WRITE')
  offset+=n
 stream.flush()
 digest=hashlib.sha256(raw).hexdigest()
 if len(raw)<=local_cap:local=raw
 else:
  local=(json.dumps(dict(closed=True,passed=False,status='COMPLETE_REPORT_ON_OWNER_TRANSPORT',
      full_report_bytes=len(raw),full_report_sha256=digest,models_authorized=False,
      local_file_is_not_full_report=True),separators=(',',':'))+'\n').encode()
 if len(local)>local_cap:raise ValueError('COLD_REPORT_SUMMARY_CAP')
 with path.open('xb')as f:f.write(local);f.flush();os.fsync(f.fileno())
 return dict(full_report_bytes=len(raw),full_report_sha256=digest,
             full_report_mirrored=True,local_file_is_full=len(raw)<=local_cap,
             model_authority=False)
