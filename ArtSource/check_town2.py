"""Fresh FBX imports and near-floor entrance probes. No Unity/scene state needed."""
import bpy, json, math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
D=Path(__file__).resolve().parent
models=json.loads((D/'town2-stats.json').read_text())
for name,m in models.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    file=D/'export'/(name+'.fbx')
    assert bpy.ops.import_scene.fbx(filepath=str(file),use_image_search=False)=={'FINISHED'}
    assert len(bpy.context.scene.objects)==1
    o=bpy.context.scene.objects[0]; mesh=o.data
    assert o.name==name and o.location.length<1e-4,(o.name,o.location)
    co=[o.matrix_world@v.co for v in mesh.vertices]
    bbox=([min(v[i] for v in co) for i in range(3)],[max(v[i] for v in co) for i in range(3)])
    for a,b in zip(bbox,(m['blenderMin'],m['blenderMax'])):
        assert (Vector(a)-Vector(b)).length<.001,(a,b)
    assert len(mesh.polygons)==m['tris'],(len(mesh.polygons),m['tris'])
    imported=[slot.name for slot in mesh.materials]
    # Blender may retain an unused (glass) material entry for the solid pump.
    assert imported[:len(m['materials'])]==m['materials'],(name,imported)
    used={p.material_index for p in mesh.polygons}
    assert [imported[i] for i in sorted(used)]==m['materials']
    for i in used:
        texture=next(t for t in mesh.materials[i].node_tree.nodes if t.type=='TEX_IMAGE')
        assert texture.image is not None and texture.image.size[:]==(2048,2048)
    uv=mesh.uv_layers.active.data
    assert len(uv)==3*m['tris']; assert all(0<u.uv.x<1 and 0<u.uv.y<1 for u in uv)
    assert not mesh.validate(),name
    deg=[p.index for p in mesh.polygons if p.area<1e-10]
    assert not deg,(name,deg)
    n=0
    if m['entrance']:
        entry=m['entrance']; target=entry['door'][0]
        tree=BVHTree.FromPolygons(co,[p.vertices[:] for p in mesh.polygons],all_triangles=True)
        for start,end,top,width in entry['treads']:
            # Avoid the geometric edge of a tread. Probe through the clear walk band
            # wide enough for a capsule. The upper throat has a narrower wooden toe.
            for q in (0,-.34,.34):
                clear_end=min(end,entry['door'][2]-(.143 if name=='Radnice' else .112))
                for f in (.044,.18,.33,.60,.77,.953):
                    y=(1-f)*start+f*clear_end
                    p,N,idx,d=tree.ray_cast(Vector((target+q,y,.719)),Vector((0,0,-1)),.77)
                    assert idx is not None and N.z>.98,(name,target+q,y,top,p,N)
                    assert abs(p.z-top)<.001,(name,target+q,y,top,p,N)
                    n+=1
        for x in (target-.34,target+.34):
            for height in (.30,1.10,1.76):
                p,N,idx,d=tree.ray_cast(Vector((x,entry['apron'][2]-.086,height)),Vector((0,1,0)),2.0)
                assert idx is not None and p.y>=entry['wallsFrontZ']+.19,(name,x,height,p)
                n+=1
        zprev=0
        for line in entry['treads']:
            assert 0<line[2]-zprev<.12,(name,line,zprev)
            zprev=line[2]
    print(f'{name}: {len(mesh.polygons):,} triangles; exact physical size and pivot; UV0/materials good; zero degenerate faces; {n} threshold probes.',flush=True)
