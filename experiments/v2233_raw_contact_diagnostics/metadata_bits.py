"""Reversible exceptional metadata only; normal trace and NPZ are untouched."""
import struct

def bits(value):return struct.pack('>d',float(value)).hex()
def unbits(value):
    assert type(value)is str and len(value)==16
    return struct.unpack('>d',bytes.fromhex(value))[0]

def encode(value):
    if type(value)is float:return ['F64',bits(value)]
    if type(value)is tuple:return ['TUPLE',[encode(v)for v in value]]
    if type(value)is list:return ['LIST',[encode(v)for v in value]]
    if type(value)is dict:
        assert all(type(k)is str for k in value)
        return ['DICT',[[k,encode(v)]for k,v in value.items()]]
    if value is None or type(value)in(str,bool,int):return ['VALUE',value]
    raise TypeError('UNSUPPORTED_METADATA_TYPE:'+type(value).__name__)

def decode(value):
    assert type(value)is list and len(value)==2
    tag,data=value
    if tag=='F64':return unbits(data)
    if tag=='TUPLE':return tuple(decode(v)for v in data)
    if tag=='LIST':return[decode(v)for v in data]
    if tag=='DICT':
        assert len({v[0]for v in data})==len(data)
        return{k:decode(v)for k,v in data}
    assert tag=='VALUE'and(data is None or type(data)in(str,bool,int))
    return data
