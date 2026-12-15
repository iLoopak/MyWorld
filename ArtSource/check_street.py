"""Offline geometry validation: Blender -b --factory-startup --python-exit-code 1 -P check_street.py"""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
models=json.loads((D/'street-stats.json').read_text())
for name,s in models.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    asset=D/'export'/(name+'.fbx')
    assert bpy.ops.import_scene.fbx(filepath=str(asset), use_image_search=False)=={'FINISHED'}
    assert len(bpy.context.scene.objects)==1
    o=bpy.context.scene.objects[0];m=o.data
    assert o.name==name and o.location.length<1e-4
    c=[o.matrix_world@v.co for v in m.vertices]
    bbox=([min(v[i] for v in c) for i in range(3)],[max(v[i] for v in c) for i in range(3)])
    for a,b in zip(bbox,(s['blenderMin'],s['blenderMax'])):
        assert (Vector(a)-Vector(b)).length<.001,(a,b)
    assert len(m.polygons)==s['tris'],(len(m.polygons),s['tris'])
    assert [mat.name for mat in m.materials]==s['materials']
    for mat in m.materials:
        texture=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
        assert texture.image is not None
        assert texture.image.size[:]==(2048,2048)
    uv=m.uv_layers.active.data
    assert len(uv)==3*s['tris']
    assert all(0<u.uv.x<1 and 0<u.uv.y<1 for u in uv)
    assert not m.validate()
    assert not any(p.area<1e-10 for p in m.polygons),name+': degenerate triangles'
    print(name, 'passed.',len(m.polygons),'triangles; no degenerates, materials and bounds verified.')
