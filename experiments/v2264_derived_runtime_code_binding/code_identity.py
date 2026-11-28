"""Canonical structural code identity, independent of marshal reference flags."""
import hashlib,json,struct,types

def constant(v):
    if isinstance(v,types.CodeType):return ['code',identity(v)]
    if v is None:return ['None']
    if v is Ellipsis:return ['Ellipsis']
    if type(v)is bool:return ['bool',v]
    if type(v)is int:return ['int',str(v)]
    if type(v)is str:return ['str',v]
    if type(v)is bytes:return ['bytes',v.hex()]
    if type(v)is float:return ['float64',struct.pack('>d',v).hex()]
    if type(v)is complex:return ['complex128',struct.pack('>dd',v.real,v.imag).hex()]
    if type(v)is tuple:return ['tuple',[constant(x)for x in v]]
    if type(v)is frozenset:return ['frozenset',sorted([constant(x)for x in v],key=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')))]
    raise AssertionError('UNSUPPORTED_CODE_CONSTANT:'+str(type(v)))
def identity(c):
    assert isinstance(c,types.CodeType)
    names=['co_argcount','co_posonlyargcount','co_kwonlyargcount','co_nlocals','co_stacksize','co_flags','co_firstlineno','co_name','co_filename']
    out={n:getattr(c,n)for n in names};out['co_qualname']=getattr(c,'co_qualname',c.co_name)
    for n in ['co_code','co_lnotab','co_linetable','co_exceptiontable']:out[n]=getattr(c,n,b'').hex()
    for n in ['co_names','co_varnames','co_freevars','co_cellvars']:out[n]=list(getattr(c,n))
    out['co_consts']=[constant(v)for v in c.co_consts];return out
def code_sha(c):return hashlib.sha256(json.dumps(identity(c),ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()).hexdigest()
