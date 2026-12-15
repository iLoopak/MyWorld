"""Fresh FBX imports, geometry / material / texture validation."""
import bpy, json, hashlib
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
a=json.loads((D/'furniture-stats.json').read_text())
assert hashlib.sha1((D/'export/MW_Architecture.png').read_bytes()).hexdigest()==a['sourceAtlas']
models=a['models']
for name,m in models.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    file=D/'export'/(name+'.fbx')
    assert bpy.ops.import_scene.fbx(filepath=str(file),use_image_search=False)=={'FINISHED'}
    assert len(bpy.context.scene.objects)==1
    o=bpy.context.scene.objects[0]; mesh=o.data
    assert o.name==name and o.location.length<1e-4,(o.name,o.location)
    co=[o.matrix_world@v.co for v in mesh.vertices]
    bbox=([min(v[i] for v in co) for i in range(3)],[max(v[i] for v in co) for i in range(3)])
    for c,b in zip(bbox,(m['blenderMin'],m['blenderMax'])):
        assert (Vector(c)-Vector(b)).length<.001,(c,b)
    assert len(mesh.polygons)==m['tris'],(len(mesh.polygons),m['tris'])
    imported=[slot.name for slot in mesh.materials]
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
    ratio=1
    if 'lodParent' in m:
        parent=models[m['lodParent']]
        ratio=m['tris']/parent['tris']; assert ratio<.45
        for b in ('blenderMin','blenderMax'):assert (Vector(m[b])-Vector(parent[b])).length<.012
    print(f'{name}: {len(mesh.polygons):,} triangles; exact physical size and pivot; approved atlas; UV0/materials good; zero degenerate triangles; LOD ratio {ratio:.2%}.',flush=True)
