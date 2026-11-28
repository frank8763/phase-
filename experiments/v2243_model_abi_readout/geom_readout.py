"""Conditional packed-array byte parser. No native MuJoCo or simulation call."""
import ast,base64,collections,hashlib,json,math,re,struct,time,xml.etree.ElementTree as ET,zlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=S/'COMPILED_GEOM_BYTE_READOUT.json';assert not out.exists()
    abi_path=S/'MODEL_ABI_READOUT.json';abi=json.loads(abi_path.read_bytes());assert abi['scalar_section_bound']
    constants_path=S/'MODEL_ABI_HEADER_CONSTANTS.json';constants=json.loads(constants_path.read_bytes())
    schema=json.loads(zlib.decompress(base64.b64decode(abi['sdk']['schema_zlib_base64'])));sizes=abi['scalar_values']
    model=R/abi['saved_model']['path'];raw=model.read_bytes();assert sha(model)==abi['saved_model']['sha256']
    widths={'char':1,'float':4,'int':4,'mjtBool':1,'mjtByte':1,'mjtNum':8,'mjtSize':8}
    def dimension(text):
        text=re.sub(r'MJ_M\((\w+)\)',lambda m:str(sizes[m[1]]),text)
        env=dict(sizes,**constants['constants'])
        def value(n):
            if isinstance(n,ast.Constant):assert type(n.value)is int;return n.value
            if isinstance(n,ast.Name):return env[n.id]
            assert isinstance(n,ast.BinOp)and isinstance(n.op,ast.Mult)
            return value(n.left)*value(n.right)
        result=value(ast.parse(text,mode='eval').body);assert result>=0;return result
    layout=[];aligned=0;packed=0
    for kind,name,nr,nc in schema['pointers']:
        rows,cols=dimension(nr),dimension(nc);n=rows*cols*widths[kind]
        aligned+=(-aligned)%64+n;layout.append(dict(kind=kind,name=name,rows=rows,cols=cols,bytes=n,relative=packed));packed+=n
    assert aligned==sizes['nbuffer'],'ALL471_ARRAY_ALIGNED_BUFFER_SIZE_MISMATCH'
    start=len(raw)-packed;scalar_end=20+8*len(schema['sizes']);assert start>scalar_end
    regions={v['name']:v for v in layout};assert len(regions)==len(layout)==471
    def payload(name):
        a=regions[name];b=raw[start+a['relative']:start+a['relative']+a['bytes']];assert len(b)==a['bytes'];return b
    def integers(name):
        assert regions[name]['kind']=='int';b=payload(name);return list(struct.unpack('<'+'i'*(len(b)//4),b))
    names=payload('names')
    def labels(name):
        result=[]
        for address in integers(name):
            if address<0:result.append(None);continue
            assert address<len(names);end=names.index(b'\0',address);result.append(names[address:end].decode()or None)
        return result
    geom_names=labels('name_geomadr');body_names=labels('name_bodyadr')
    kinds=integers('geom_type');contype=integers('geom_contype');affinity=integers('geom_conaffinity');bodies=integers('geom_bodyid');parents=integers('body_parentid')
    assert all(len(v)==sizes['ngeom']for v in [geom_names,kinds,contype,affinity,bodies])and len(body_names)==sizes['nbody']
    assert all(0<=v<sizes['nbody']for v in bodies)
    root=body_names.index('mkmini_base');robot=[]
    for body in range(sizes['nbody']):
        current=body
        for _ in range(sizes['nbody']):
            if current==root:robot.append(body);break
            if current==0:break
            current=parents[current]
        else:raise AssertionError('BODY_PARENT_CYCLE')
    enum=constants['enums']['mjtGeom'];types={v:k for k,v in enum.items()};enabled=[i for i in range(sizes['ngeom'])if contype[i]or affinity[i]]
    robot_types=collections.Counter(types[kinds[i]]for i in enabled if bodies[i]in robot)
    pairs=sum(bool((contype[i]&affinity[j])or(contype[j]&affinity[i]))for i in range(sizes['ngeom'])for j in range(i+1,sizes['ngeom']))
    witnesses=abi['sdk']['public_contact_constant_witnesses'];assert len(witnesses)==1
    maximum=int(re.search(r'mjMAXCONPAIR\s+(\d+)',witnesses[0]['text'])[1])
    xml=model.with_name('PATCHED_ASSEMBLY.xml');tree=ET.parse(xml);world=tree.getroot().find('worldbody');xml_geoms=list(world.iter('geom'))
    compiled_named={n:i for i,n in enumerate(geom_names)if n is not None};differences=[];checked=0
    for g in xml_geoms:
        n=g.get('name')
        if n is None:continue
        checked+=1;i=compiled_named.get(n)
        expected=enum['mjGEOM_'+g.get('type','sphere').upper()]
        if i is None or kinds[i]!=expected or contype[i]!=int(g.get('contype','1'))or affinity[i]!=int(g.get('conaffinity','1')):differences.append(n)
    assert len(xml_geoms)==sizes['ngeom']
    selected_names=['body_parentid','geom_type','geom_contype','geom_conaffinity','geom_bodyid','name_geomadr','name_bodyadr','names']
    result=dict(checks_passed=True,scope='CONDITIONAL_ALL471_PACKED_ARRAY_LAYOUT_AND_COMPILED_GEOM_BYTE_READOUT_NOT_PHYSICAL_AUDIT',
        all471_array_packed_bytes=packed,all471_aligned_buffer_bytes=aligned,saved_nbuffer=sizes['nbuffer'],pointer_data_offset=start,option_visual_statistic_region_bytes=start-scalar_end,
        pointer_layout_matches_saved_nbuffer=True,compiled_geom_arrays_parsed=True,ngeom=sizes['ngeom'],nbody=sizes['nbody'],geom_type_codes=kinds,geom_contype=contype,geom_conaffinity=affinity,geom_body_ids=bodies,geom_names=geom_names,
        enabled_geom_count=len(enabled),compiled_robot_subtree_ids=robot,compiled_enabled_robot_primitive_counts=dict(robot_types),named_XML_checks=checked,named_XML_type_mask_differences=differences,
        conditional_mask_compatible_geom_pairs=pairs,documented_max_contacts_per_pair=maximum,loose_API_contract_contact_ceiling=pairs*maximum,
        loose_ceiling_is_NOT_reachability_or_necessary_storage_lower_bound=True,explicit_pair_count=sizes['npair'],nflex=sizes['nflex'],nplugin=sizes['nplugin'],nconmax=sizes['nconmax'],narena=sizes['narena'],
        native_binary_implementation_API_semantic_equivalence_proven=False,full_future_normal_failure_contact_width_or_physical_admission_proven=False,
        no_model_load_constructor_FFI_Source_NLP_physics_replay_scientific_audit=True,formal_remaining=48,new_global_credit=0,
        selected_array_payload_SHA256={n:hashlib.sha256(payload(n)).hexdigest()for n in selected_names},
        input_SHA256={str(p.relative_to(R)):sha(p)for p in [abi_path,constants_path,xml]},referenced_large_closed_model_SHA256=abi['saved_model'],source_sha256=sha(Path(__file__)),created_unix=time.time())
    output=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(output)<=8192
    with out.open('xb')as f:f.write(output)
    print(json.dumps(dict(pointer_arrays=471,nbuffer_matches=True,ngeom=sizes['ngeom'],robot_primitives=dict(robot_types),mask_pairs=pairs,loose_contacts=pairs*maximum,named_XML_differences=differences,bytes=len(output))))
if __name__=='__main__':main()
