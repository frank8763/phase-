"""Exact exceptional contact buffers without repeating float-bit hex strings."""

import hashlib
import struct


GEOMS = 53
MAX_CONTACTS = GEOMS*(GEOMS-1)//2*50
BUFFERS = ('raw_contact_before','raw_contact_immediate','raw_contact_final')
KINDS = ('ground_support','robot_obstacle_contact','robot_obstacle_penetration',
         'robot_self_contact','unknown_contact')
RAW = struct.Struct('>BB8s8s8s8s')
APPENDED = struct.Struct('>BBBd')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ids(a,b):
    if not (type(a) is type(b) is int and 0<=a<GEOMS and 0<=b<GEOMS):
        raise ValueError('FAILURE_CONTACT_MODEL_ID')


def bits(text):
    if type(text) is not str or len(text)!=16:
        raise ValueError('FAILURE_CONTACT_FLOAT64_HEX')
    raw = bytes.fromhex(text)
    if raw.hex()!=text:
        raise ValueError('FAILURE_CONTACT_EXACT_HEX_SCHEMA')
    return raw


def pack(metadata):
    result = dict(metadata)
    payload = bytearray()
    sections = []

    def add(key,rows,width):
        if type(rows) is not list or len(rows)>MAX_CONTACTS:
            raise ValueError('FAILURE_CONTACT_COUNT')
        start = len(payload)
        if key in BUFFERS:
            for row in rows:
                if set(row)!={'geom1','geom2','distance_f64_bits','position_f64_bits'} or len(row['position_f64_bits'])!=3:
                    raise ValueError('FAILURE_RAW_CONTACT_SCHEMA')
                a,b = row['geom1'],row['geom2']
                ids(a,b)
                payload.extend(RAW.pack(a,b,bits(row['distance_f64_bits']),*(bits(x) for x in row['position_f64_bits'])))
        else:
            for row in rows:
                a,b,kind,value = row
                ids(a,b)
                if type(value) is not float or type(row) not in (tuple,list) or kind not in KINDS:
                    raise ValueError('FAILURE_APPENDED_CONTACT_SCHEMA')
                code = KINDS.index(kind)+128*int(type(row) is tuple)
                payload.extend(APPENDED.pack(a,b,code,value))
        nbytes = len(rows)*width
        sections.append(dict(key=key,offset=start,rows=len(rows),bytes=nbytes,sha256=digest(payload[start:])))

    for name in BUFFERS:
        if name not in result or 'contacts' not in result[name]:
            continue
        buffer = dict(result[name])
        contacts = buffer['contacts']
        if buffer.get('captured') is not True or buffer.get('ncon')!=len(contacts):
            raise ValueError('FAILURE_CONTACT_BUFFER_COUNT')
        add(name,contacts,RAW.size)
        buffer['contacts'] = None
        result[name] = buffer
    if 'contacts_appended' in result:
        available = result['contacts_appended']
        if type(available) is not list or len(available)>1:
            raise ValueError('FAILURE_CONTACT_APPENDED_FRAME_COUNT')
        result['contacts_appended'] = []
        if available:
            add('contacts_appended',available[0],APPENDED.size)
    return result,sections,bytes(payload)


def restore(metadata,sections,payload):
    """Recover available buffers, in original order with all IEEE-754 bits."""
    result = dict(metadata)
    offset = 0
    last = -1
    for row in sections:
        key = row['key']
        order = (*BUFFERS,'contacts_appended').index(key)
        codec = RAW if key in BUFFERS else APPENDED
        count = row['rows']
        if (order<=last or type(count) is not int or not 0<=count<=MAX_CONTACTS
                or row['offset']!=offset or row['bytes']!=count*codec.size):
            raise ValueError('FAILURE_CONTACT_INDEX')
        end = offset+row['bytes']
        raw = payload[offset:end]
        if len(raw)!=row['bytes'] or digest(raw)!=row['sha256']:
            raise ValueError('FAILURE_CONTACT_BLOCK_SHA')
        decoded = []
        for a,b,*values in codec.iter_unpack(raw):
            ids(a,b)
            if key in BUFFERS:
                d,*position = values
                decoded.append(dict(geom1=a,geom2=b,distance_f64_bits=d.hex(),
                                    position_f64_bits=[x.hex() for x in position]))
            else:
                code,d = values
                if code%128>=len(KINDS):
                    raise ValueError('FAILURE_CONTACT_CATEGORY')
                entry = [a,b,KINDS[code%128],d]
                decoded.append(tuple(entry) if code>=128 else entry)
        if key in BUFFERS:
            if (result[key].get('captured') is not True or result[key].get('ncon')!=len(decoded)
                    or 'contacts' not in result[key] or result[key]['contacts'] is not None):
                raise ValueError('FAILURE_CONTACT_METADATA_COUNT')
            result[key] = dict(result[key],contacts=decoded)
        else:
            if result[key]!=[]:
                raise ValueError('FAILURE_CONTACT_METADATA_DUPLICATE')
            result[key] = [decoded]
        offset,last = end,order
    if offset!=len(payload):
        raise ValueError('FAILURE_CONTACT_TRAILING_BYTES')
    if any(key in result and result[key].get('captured') is True and type(result[key].get('contacts')) is not list for key in BUFFERS):
        raise ValueError('FAILURE_CONTACT_CAPTURED_WITHOUT_EXACT_BYTES')
    return result


def reserved_bytes():
    # Old four complete NPZs, catalog, typed error metadata and block allowances.
    contact_bytes = MAX_CONTACTS*(len(BUFFERS)*RAW.size+APPENDED.size)
    size = contact_bytes+2*1048576+65536+4*262144+8*4096
    return (size+4095)//4096*4096
