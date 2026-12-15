"""MyWorld | Podlesí civic square and corner-house exteriors, Blender 4.5+.
Run: Blender -b --factory-startup --python-exit-code 1 -P make_town2.py -- preview
The source reuses the approved street-kit atelier helpers, material slots and tile coordinates.
Set MYWORLD_ATLAS when running from outside ArtSource or without a sibling export atlas.
Generated .blend and FBX outputs are only written beside this script.
"""
import bpy
import math, sys, os, random, json
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix
from math import cos,sin,pi,atan2,hypot,sqrt
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'export'; OUT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.unit_settings.system='METRIC'
S.unit_settings.scale_length=1
S.render.engine='CYCLES'
S.cycles.device='CPU'; S.cycles.samples=9; S.cycles.use_denoising=True
S.cycles.max_bounces=3; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=1
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
S.render.resolution_x=1728; S.render.resolution_y=972; S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGB'
S.render.threads_mode='FIXED'; S.render.threads=4
S.world=bpy.data.worlds.new('Studio sky'); S.world.use_nodes=True
S.world.node_tree.nodes.get('Background').inputs[0].default_value=(.51,.693,.94,1)
S.world.node_tree.nodes.get('Background').inputs[1].default_value=1.04
# Atlas coordinate declarations copy the proven street atlas layout, not the pixels.
# The shared approved texture is never replaced by this kit.
A=2048
tiles={}
def block(tag,x,y,dx,dy,col,kind='',pad=10):
    x*=128;y*=128; w=dx*128;h=dy*128
    tiles[tag]=((x+pad)/A,1-(y+h-pad)/A,(w-2*pad)/A,(h-2*pad)/A)
for args in [
 ('honey',0,0,8,4,'E3B66F','plaster'),('ivory',8,0,8,4,'ECD8B2','plaster'),
 ('sage',0,4,8,4,'A2BCAD','plaster'),('roof',8,4,8,4,'995133','roof'),
 ('stone',0,8,4,2,'887969','stone'), ('brick',4,8,2,2,'A85638','brick'),
 ('oak',6,8,2,2,'906044','grain'),('slate',8,8,8,4,'4A565E','slate'),
 ('glass0',0,10,2,2,'36515F','glass'),('glass1',2,10,2,2,'4A626C','glass'),
 ('glass2',4,10,2,2,'694C35','glass'),('glass3',6,10,2,2,'324347','glass')]:block(*args)
for i,(tag,col) in enumerate({
 'cream':'F3E2C2','chalk':'F6EDD8','stoneCap':'B8A88D','ochre':'C08D47','umber':'653B29','cedar':'4B3025',
 'pine':'234D42','sea':'28636B','forest':'153C35','cocoa':'763D30','gilt':'E3B665','brass':'BD8441',
 'iron':'323C40','zinc':'646B6D','shadow':'23272A','terracotta':'B8583B','red':'AD3935','tile':'8E432D',
 'charcoal':'454B52','fabric':'E5CDA2','lamp':'FFE4A5','leaf':'4F6F39','basil':'77A04F',
 'fern':'365837','petal':'C62446','pink':'F55362','white':'FFD7C1','dough':'C1813B','bun':'EDB764',
 'sun':'FFD16D','grape':'623844','bottle':'70888A','bark':'704936','blue':'436686','paper':'EBDFC2',
 'tin':'B6C5BB','rose':'DB967E','truffle':'9F7652','plum':'855752','silk':'C4B499','teal':'23545D',
 'cement':'938D80','fawn':'B17F4F','night':'122631','carmine':'9B1821','lip':'D98C52','char':'211E1A',
}.items()):block(tag,i%16,12+i//16,1,1,col,('linen' if tag in ('cream','fabric','pine','cocoa') else 'grain' if tag in ('cedar','umber','bark') else ''),16)
import hashlib,shutil
EXPECTED = '71d2cd66394166eb5d30534bd14163cd889c5971'
candidates=[Path(os.getenv('MYWORLD_ATLAS', OUT/'MW_Architecture.png')),
            ROOT.parent/'Assets/Resources/MyWorld/Buildings/MW_Architecture.png']
texture_path=next((x for x in candidates if x.is_file()),None)
if texture_path is None:
    raise FileNotFoundError('Set MYWORLD_ATLAS to the approved MW_Architecture.png.')
assert hashlib.sha1(texture_path.read_bytes()).hexdigest()==EXPECTED,'Atlas layout/checksum differs from the approved version.'
if texture_path.resolve()!=(OUT/'MW_Architecture.png').resolve():
    if not (OUT/'MW_Architecture.png').is_file():shutil.copy2(texture_path, OUT/'MW_Architecture.png')
    else:assert hashlib.sha1((OUT/'MW_Architecture.png').read_bytes()).hexdigest()==EXPECTED
im=bpy.data.images.load(str(OUT/'MW_Architecture.png'))
def material(name,r,m):
    mat=bpy.data.materials.new(name); mat.use_nodes=True
    node=mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Roughness'].default_value=r; node.inputs['Metallic'].default_value=m
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage'); tex.image=im; tex.location=(-320,280)
    mat.node_tree.links.new(tex.outputs['Color'],node.inputs['Base Color'])
    return mat
MATS=[material('MW_Architecture',.80,0),material('MW_ArchGlass',.4,.12)]
R=random.Random(741)
Vec=Vector
v0=Vec((0,0,0))
IDENT=Matrix.Identity(4)
class Sketch:
    """Builder using right-handed metres and wall-relative coordinates.
    Local X = right, local Y = inward, local Z = up."""
    def __init__(self,name):
        self.name=name; self.v=[]; self.f=[]; self.uv=[]; self.m=[]; self.t=IDENT
    def frame(self,p,turn=0):
        self.t=Matrix.Translation(p) @ Matrix.Rotation(turn,4,'Z')
    def part(self,pts,faces,tag,uvs=None):
        ix=len(self.v); self.v.extend([self.t @ Vec(v) for v in pts])
        for i,face in enumerate(faces):
            key=tag if isinstance(tag,str) else tag[i]
            self.f.append(tuple(ix+j for j in face))
            self.m.append(int(key.startswith('glass')))
            a,b,w,h=tiles[key]
            if uvs is not None and uvs[i] is not None:coords=uvs[i]
            elif len(face)==4:coords=((0,0),(1,0),(1,1),(0,1))
            elif len(face)==3:coords=((0,0),(1,0),(.5,1))
            else:coords=[(.5+cos(2*pi*q/len(face))*.47,.5+sin(2*pi*q/len(face))*.47) for q in range(len(face))]
            self.uv.extend((a+w*u,b+h*v) for u,v in coords)
    def make(self):
        mesh=bpy.data.meshes.new(self.name); mesh.from_pydata(self.v,[],self.f)
        assert not mesh.validate(),self.name
        mesh.update()
        for mat in MATS: mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',np.array(self.m,dtype=np.int32))
        uv=mesh.uv_layers.new(name='Atlas'); uv.data.foreach_set('uv',np.asarray(self.uv,np.float32).reshape(-1))
        o=bpy.data.objects.new(self.name,mesh); S.collection.objects.link(o)
        return o

def box(x,y,z,w,d,h,key,rot=None):
    if min(w,d,h)<=0:raise ValueError((w,d,h,key))
    pts=[(.5*w*i,.5*d*j,.5*h*k) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    a=Vec((x,y,z)); pts=[a+(rot@Vec(p) if rot is not None else Vec(p)) for p in pts]
    G.part(pts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)],key)
def beam(a,b,w,d,key):
    v=Vec(b)-Vec(a)
    box(*((Vec(a)+Vec(b))*.5),w,d,v.length,key,v.to_track_quat('Z','Y').to_matrix())
def rod(a,b,r,key,n=8,r2=None):
    A=Vec(a); B=Vec(b); v=(B-A).normalized()
    u=v.orthogonal().normalized(); w=v.cross(u)
    e=[u*cos(2*pi*i/n)+w*sin(2*pi*i/n) for i in range(n)]
    G.part([A+t*r for t in e]+[B+t*(r if r2 is None else r2) for t in e],
           [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+[tuple(reversed(range(n))),tuple(range(n,2*n))],key)
def bead(x,y,z,rx,ry,rz,key,n=6,s=3,tilt=0):
    a=Vec((x,y,z)); m=Matrix.Rotation(tilt,3,'Y')
    p=[a+m@Vec((0,0,-rz))]
    p+=[a+m@Vec((rx*cos(q)*sin(t),ry*sin(q)*sin(t),-rz*cos(t))) for t in (j*pi/s for j in range(1,s)) for q in (i*2*pi/n for i in range(n))]
    p+=[a+m@Vec((0,0,rz))]
    f=[(0,1+(i+1)%n,1+i) for i in range(n)]
    for j in range(s-2):
        a=1+j*n
        f.extend((a+i,a+(i+1)%n,a+n+(i+1)%n,a+n+i) for i in range(n))
    k=1+(s-2)*n;f.extend((len(p)-1,k+i,k+(i+1)%n) for i in range(n))
    G.part(p,f,key)
def panel(x,y,z,w,h,key):
    G.part([(x-w/2,y,z-h/2),(x+w/2,y,z-h/2),(x+w/2,y,z+h/2),(x-w/2,y,z+h/2)],[(0,1,2,3)],key)
def text(label,x,y,z,width,height,key,spacing=1.13,face_name=None,stretch=1.0):
    curve=bpy.data.curves.new('Type','FONT')
    curve.body=label;curve.align_x='CENTER';curve.align_y='CENTER'
    curve.space_character=spacing; curve.resolution_u=4;curve.offset=.009
    local_font=None
    if face_name:
        # Use the system installation to outline only each final word. No font files
        # are shipped or packed into the blend. Set MYWORLD_FONTS on other machines.
        face_dir=Path(os.environ.get('MYWORLD_FONTS','/System/Library/Fonts/Supplemental'))
        face_file=face_dir/face_name
        if not face_file.is_file():
            raise FileNotFoundError(f'Missing local font: {face_file}. Set MYWORLD_FONTS to a directory with the licensed system fonts, or use the included FBX / .blend directly.')
        local_font=bpy.data.fonts.load(str(face_file),check_existing=False)
        curve.font=local_font; curve.offset=0; curve.resolution_u=5
    obj=bpy.data.objects.new('Type',curve); S.collection.objects.link(obj)
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); mesh=ev.to_mesh()
    xx=[v.co.x for v in mesh.vertices]; zz=[v.co.y for v in mesh.vertices]
    cx=(min(xx)+max(xx))*.5; cz=(min(zz)+max(zz))*.5
    scale=min(width/(max(xx)-min(xx)),height*(stretch if face_name else 1.35)/(max(zz)-min(zz)))
    pts=[(x+(a-cx)*scale,y,z+(b-cz)*height/(max(zz)-min(zz))) for a,b in zip(xx,zz)]
    # Font tessellation can emit collinear triangles at overlapping strokes.
    faces=[]
    for p in mesh.polygons:
        face=tuple(p.vertices)
        if len(face)==3:
            a,b,c=(Vec(pts[i]) for i in face)
            if (b-a).cross(c-a).length<1e-8:continue
        faces.append(face)
    G.part(pts,faces,key)
    ev.to_mesh_clear(); bpy.data.objects.remove(obj,do_unlink=True); bpy.data.curves.remove(curve)
    if local_font is not None:bpy.data.fonts.remove(local_font)

# Reusable fittings. In wall coordinates -Y is always outside.
def planter(x,y,z,width,height=.23):
    depth=min(.31,width*.56)
    box(x,y,z,width,depth,height,'terracotta')
    box(x,y,z+height*.37,width+.042,depth+.035,.046,'tile')
    box(x,y,z+height*.51,width-.04,depth-.03,.025,'cedar')
    n=max(3,int(width*7))
    for j in range(n):
        xx=x+width*((j+.5)/n-.5)
        for k in range(2):
            yy=y+R.uniform(-depth*.68,depth*.34)
            zz=z+height*.54+R.uniform(.00,.095)
            bead(xx,yy,zz,.128,.112,.10,R.choice(['fern','leaf','basil']),5,2,R.uniform(-1,1))
        if j%2==0:
            bead(xx,y-depth*.53,z+height*.4,.089,.084,.162,'fern',5,2,.07)
        col=R.choice(['pink','petal','red','pink','petal'])
        for k in range(3):
            bead(xx+R.uniform(-.05,.05),y+R.uniform(-.12,.08),z+height*.5+R.uniform(.15,.26),.05,.051,.056,col,5,2)
def pot(x,y,z,sz=1):
    a=Vec((x,y,z))
    rod(a,a+Vec((0,0,.49*sz)),.194*sz,'tile',11,.26*sz)
    rod((x,y,z+.42*sz),(x,y,z+.5*sz),.275*sz,'terracotta',11)
    rod((x,y,z+.5*sz),(x,y,z+.51*sz),.242*sz,'cedar',11)
    for i in range(17):
        q=i*2.39;r=R.uniform(.06,.206)*sz
        leafHeight=R.uniform(.18,.27)*sz
        bead(x+r*cos(q),y+r*sin(q),z+sz*(.30+1.6*(.27-r/sz))+.32*sz,.124*sz,.128*sz,leafHeight,R.choice(['leaf','fern','basil']),7,4,.41*cos(q))
    for k in range(31):
        a=k*2.39996; rad=.323*sz*sin(k/31*pi)
        zleaf=z+(.58+.65*k/31)*sz
        cx=x+cos(a)*rad; cy=y+sin(a)*rad
        bead(cx,cy,zleaf,.048*sz,.051*sz,.10*sz,'leaf' if k%4 else 'basil',6,2,.77*cos(a))
def window(x,sill,w,h,trim='cream',frame='forest',flags='',offset=0):
    y=offset;z=sill+h*.5
    # Wall reveal: outer margin, inner shaded edge, glazing, projecting woodwork.
    box(x,y-.054,z,w+.31,.11,h+.28,trim)
    box(x,y-.116,z,w+.082,.034,h+.11,'shadow')
    g='glass'+str(R.choice([0,1,1,0,3,2,1]))
    panel(x,y-.135,z,w-.025,h-.025,g)
    if 'c' in flags:
        for i in (-1,1):
            box(x+i*w*.397,y-.145,z-.13,w*.145,.03,h*.74,'silk')
    for s in (-1,1):
        box(x+s*(w*.5-.024),y-.157,z,.064,.073,h,frame)
        box(x,y-.158,z+s*(h*.5-.03),w,.079,.065,frame)
    box(x,y-.164,z+.205*h,w,.086,.073,frame)
    if w>.86:
        box(x,y-.16,z,.056,.08,h-.04,frame)
    if w>1.45:
        for i in (-1,1):box(x+i*.25*w,y-.158,z,.035,.057,h-.04,frame)
    box(x,y-.137,sill-.067,w+.46,.297,.107,trim)
    box(x,y-.17,sill-.007,w+.5,.307,.037,'stoneCap')
    if 'p' in flags:
        box(x,y-.10,sill+h+.19,w+.5,.20,.102,trim)
        box(x,y-.116,sill+h+.25,w+.54,.246,.05,'stoneCap')
        box(x,y-.134,sill+h+.085,.273,.212,.211,trim)
    if 'b' in flags:planter(x,y-.28,sill+.11,w*.88)
    if 's' in flags:
        for d in (-1,1):
            a=x+d*(w*.5+.42)
            box(a,y-.089,z,.475,.107,h+.02,frame)
            box(a,y-.152,z,.383,.052,h-.13,'forest' if frame=='pine' else 'cedar')
            for n in range(8):
                box(a,y-.18,sill+h*(n+1)/9,.348,.03,.067,frame,Matrix.Rotation(-.32,3,'X'))
def downpipe(x,y,h):
    rod((x,y,.17),(x,y,h-.44),.056,'zinc',9)
    rod((x,y,h-.44),(x,y-.31,h-.10),.061,'zinc',9)
    rod((x,y-.31,h-.11),(x,y-.31,h+.046),.075,'zinc',9)
    rod((x,y,.54),(x,y,.11),.072,'iron',9)
    for z in (.64,2.1,3.8,h-1.08):rod((x,y,z-.025),(x,y,z+.025),.069,'iron',9)
def cornice(width,depth,height,gilt='cream'):
    for z,over,h,mat in [(height-.28,.095,.134,gilt),(height-.16,.171,.112,gilt),(height-.062,.255,.087,'stoneCap')]:
        box(0,0,z,width+over*2,depth+over*2,h,mat)
def chimney(x,y,z,h=1.62):
    box(x,y,z+h*.5,.695,.753,h,'brick')
    box(x,y,z+h-.14,.75,.81,.083,'tile')
    box(x,y,z+h,.87,.934,.15,'stoneCap')
    for i in (-1,1):
        rod((x+i*.185,y,z+h+.066),(x+i*.185,y,z+h+.405),.123,'tile')
        rod((x+i*.185,y,z+h+.36),(x+i*.185,y,z+h+.42),.144,'terracotta')
        rod((x+i*.185,y,z+h+.418),(x+i*.185,y,z+h+.429),.104,'shadow')
def roof(w,d,h,rise,key='roof',hip=.01):
    # Ridge runs parallel to X; top planes are pitched toward the street + yard.
    a=w*.5+.485; b=d*.5+.486; c=a-hip
    p=[(-a,-b,h),(a,-b,h),(a,b,h),(-a,b,h),(-c,0,h+rise),(c,0,h+rise)]
    inset=hip/(a*2)
    uv=[(0,0),(1,0),(1-inset,1),(inset,1)]
    G.part(p,[(0,1,5,4),(2,3,4,5)],key,[uv,uv])
    if hip>.1:
        G.part(p,[(1,2,5),(3,0,4)],key)
        G.part(p,[(3,2,1,0)],'cedar')
    else:
        for i in (-1,1):
            box(i*(a-.257),0,h-.065,.511,d+.79,.089,'umber')
        for s in (-1,1):
            box(0,s*(b-.259),h-.044,w+.79,.51,.092,'cedar')
    for s in (-1,1):
        box(0,s*b,h-.083,w+.978,.135,.194,'umber')
        rod((-a,s*b,h-.02),(a,s*b,h-.02),.085,'iron',9)
        for i in (-1,1):
            if hip<.1:beam((a*i,b*s,h-.09),(c*i,0,h+rise-.09),.169,.17,'tile' if key=='roof' else 'charcoal')
            else:rod((a*i,b*s,h),(c*i,0,h+rise),.077,'tile' if key=='roof' else 'charcoal',7)
    rod((-c-.04,0,h+rise),(c+.04,0,h+rise),.116,'tile' if key=='roof' else 'charcoal',9)
    if hip<.1:
        for s in (-1,1):
            p=[(s*w*.5,-b,h-.04),(s*w*.5,b,h-.04),(s*w*.5,0,h+rise-.04)]
            G.part(p,[(0,1,2) if s==1 else (1,0,2)],'ivory')
            # Underside of the 48 cm gable overhang follows both roof planes.
            for j in (-1,1):
                q=[(s*w*.5,j*b,h-.035),(s*a,j*b,h-.035),(s*c,0,h+rise-.035),(s*w*.5,0,h+rise-.035)]
                G.part(q,[(0,1,2,3) if s*j>0 else (3,2,1,0)],'cedar')
def dormer(x,y,z,key='ivory'):
    G.frame((x,y,z))
    # A dormer is lodged into the sloped main roof, not hovering above it.
    box(0,.82,.59,1.66,1.64,1.29,key)
    H=1.192
    G.part([(-.83,-.008,H),(.83,-.008,H),(0,-.008,H+.559)],[(0,1,2)],key)
    box(0,-.019,H+.03,1.66,.08,.096,'cream')
    for side in (-1,1):
        G.part([(side*.982,-.16,H-.065),(side*.982,1.82,H-.065),(0,2.64,H+.588),(0,-.16,H+.588)],
               [(0,1,2,3) if side==1 else (3,2,1,0)],'slate')
        beam((side*.982,-.17,H-.091),(0,-.17,H+.553),.103,.092,'charcoal')
        box(side*.962,.81,H-.09,.06,1.921,.099,'charcoal')
    window(0,.117,.897,.897,'cream','forest')
    G.frame(v0)
def door(x,w,h,mat='pine',arched=False,threshold=True):
    box(x,-.107,h*.5+.058,w+.302,.22,h+.115,'stoneCap')
    box(x,-.226,h*.5+.043,w+.027,.053,h+.05,'shadow')
    if arched:
        z=h+.039
        rod((x,-.225,z),(x,-.261,z),w*.5,'glass3',28)
        for angle in range(0,181,30):
            a=angle*pi/180
            rod((x,-.279,z),(x+w*.5*cos(a),-.279,z+.5*w*sin(a)),.022,'gilt',5)
        for k in range(13):
            r1=w*.5; r2=r1+(.29 if k==6 else .216)
            a=k*pi/13+.008; b=(k+1)*pi/13-.008
            v=[(x+r*cos(q),y,z+r*sin(q)) for y in (-.342,-.011) for r,q in ((r1,a),(r2,a),(r2,b),(r1,b))]
            G.part(v,[(0,1,2,3),(1,5,6,2),(4,0,3,7),(4,5,1,0),(3,2,6,7)],'cream' if k%2==0 else 'stoneCap')
    else:
        box(x,-.216,h+.143,w+.47,.186,.155,'cream')
    for i in (-1,1):
        xx=x+i*w*.243
        box(xx,-.264,h*.5+.087,w*.47,.074,h-.091,mat)
        panel(xx,-.306,h*.64,w*.339,h*.521,'glass0')
        panel(xx,-.309,h*.242,w*.33,h*.159,'umber' if mat=='cedar' else 'forest')
        box(xx,-.321,h*.63,w*.352,.023,.047,'gilt')
        box(xx,-.32,h*.196,w*.301,.034,.042,mat)
        box(x+i*(w*.5+.113),-.18,h*.5+.036,.204,.31,h+.069,'cream')
        box(x+i*(w*.5+.113),-.212,.237,.255,.34,.452,'stoneCap')
        rod((x+i*.092,-.356,.982),(x+i*.092,-.356,1.23),.022,'brass')
    if threshold:
        box(x,-.24,.056,w+.56,.536,.112,'stoneCap')
        box(x,-.579,.015,w+.604,.171,.03,'cement')
def enamel(x,z,number):
    box(x,-.193,z,.351,.061,.262,'chalk');box(x,-.23,z,.327,.019,.24,'red')
    text(str(number),x,-.243,z,.263,.145,'chalk',1.04)
def lamp(x,z):
    box(x,-.145,z+.091,.118,.185,.411,'iron')
    rod((x,-.14,z+.284),(x,-.45,z+.284),.025,'iron')
    rod((x,-.45,z+.31),(x,-.45,z+.163),.026,'iron')
    rod((x,-.45,z+.05),(x,-.45,z+.19),.184,'iron',6,.048)
    rod((x,-.45,z-.251),(x,-.45,z+.05),.102,'lamp',6,.151)
    rod((x,-.45,z-.311),(x,-.45,z-.25),.071,'iron',6,.125)
    for i in range(6):
        a=i*pi/3
        rod((x+.108*cos(a),-.45+.108*sin(a),z-.244),(x+.152*cos(a),-.45+.152*sin(a),z+.071),.011,'iron',4)

# Civic block atelier
def prism(outline,lo,hi,key,top=None):
    """CCW outline, world xy; Blender z marks the height."""
    n=len(outline)
    p=[(x,y,z) for z in (lo,hi) for x,y in outline]
    G.part(p,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+
           [tuple(reversed(range(n))),tuple(range(n,2*n))],[key]*n+[key,top or key])
def paving_step(x,zfront,zback,w,h,key):
    # zfront and zback are y-plan positions here. Floor is always exactly up.
    box(x,(zfront+zback)*.5,h*.5,w,zback-zfront,h,key)
def archivolt(x,y,z,inner,thick,edge='cream',rise=1,keys=11):
    for k in range(keys):
        a=k*pi/keys+.010; b=(k+1)*pi/keys-.010
        outer=inner+thick+(.042 if keys%2 and k==keys//2 else 0)
        p=[(x+r*cos(q),d,z+r*sin(q)*rise) for d in (y-.084,y+.084)
           for r,q in ((inner,a),(outer,a),(outer,b),(inner,b))]
        G.part(p,[(0,1,2,3),(1,5,6,2),(4,0,3,7),(4,5,1,0),(3,2,6,7),(4,7,6,5)],edge if k%4 else 'stoneCap')
def top_arch(x,sill,h,w,y,frame='oak',trim='cream'):
    rad=w*.5; axis=sill+h-rad*.86
    box(x,y-.07,sill+(axis-sill)*.5,w+.11,.141,axis-sill,trim)
    archivolt(x,y-.13,axis,rad-.08,.15,trim,.86)
    p=[(x-rad+.036,y-.165,sill+.042),(x+rad-.036,y-.165,sill+.042)]
    p += [(x+(rad-.035)*cos(i*pi/16),y-.165,axis+(rad-.035)*sin(i*pi/16)*.86) for i in range(17)]
    G.part(p,[tuple(range(len(p)))],'glass3' if x>4 else 'glass0')
    for s in (-1,1):
        a=x+s*(rad-.046); hh=axis-sill
        box(a,y-.178,sill+hh*.5,.073,.092,hh,frame)
        for k in range(8):
            q0=k*pi/8;q1=(k+1)*pi/8
            if s==-1:continue
            beam((x+(rad-.054)*cos(q0),y-.182,axis+.86*(rad-.054)*sin(q0)),
                (x+(rad-.054)*cos(q1),y-.182,axis+.86*(rad-.054)*sin(q1)),.054,.054,frame)
    box(x,y-.18,sill-.003,w+.355,.272,.091,trim)
    box(x,y-.188,sill+.058,w-.069,.085,.077,frame)
    box(x,y-.177,axis+.023,w-.067,.088,.062,frame)
    box(x,y-.181,(sill+axis+rad*.8)*.5,.071,.085,axis+rad*.8-sill,frame)
    for i in (-1,1):box(x+i*w*.25,y-.181,sill+.53*(axis-sill),.053,.066,axis-sill-.03,frame)
def scroll_rosette(x,y,z,size,key='stoneCap'):
    rod((x,y+.027,z),(x,y-.035,z),size*.55,'cream',16)
    rod((x,y-.036,z),(x,y-.062,z),size*.51,key,16)
    for j in range(8):
        q=j*pi*.25
        bead(x+size*.285*cos(q),y-.069,z+size*.285*sin(q),size*.129,size*.062,size*.13,'cream',5,2)
    bead(x,y-.087,z,size*.145,size*.077,size*.145,'gilt',8,3)
def civic_shield(x,y,z):
    p=[(x-.50,y,z+.426),(x+.50,y,z+.426),(x+.49,y,z-.012),(x+.334,y,z-.24),(x,y,z-.472),
       (x-.334,y,z-.24),(x-.49,y,z-.012)]
    G.part(p,[tuple(reversed(range(len(p))))],'stoneCap')
    pp=[(x+(a-x)*.872,y-.023,z+(c-z)*.85) for a,b,c in p]
    G.part(pp,[tuple(reversed(range(len(pp))))],'forest')
    # Original civic motif: hill, fir and a path. Not a real local crest.
    crest=[(x-.329,y-.039,z-.212),(x+.04,y-.039,z-.034),(x+.351,y-.039,z-.216),(x,y-.039,z-.36)]
    G.part(crest,[(0,3,2,1)],'cream')
    for i in range(3):
        q=z+.30-i*.101; r=.119+i*.042
        G.part([(x-r,y-.044,q-.143),(x+r,y-.044,q-.143),(x,y-.044,q)],[(0,1,2)],'gilt')
    box(x,y-.044,z-.025,.056,.014,.196,'gilt')
def clock_face(rz,turn=0):
    G.frame((0,-2.16,0),turn)
    # Rotate first, then move one side of the square drum out from its centre.
    G.t = Matrix.Translation((0,-2.16,0)) @ Matrix.Rotation(turn,4,'Z') @ Matrix.Translation((0,-1.462,0))
    rod((0,.042,rz),(0,-.153,rz),.840,'cream',32)
    rod((0,-.153,rz),(0,-.191,rz),.728,'zinc',32)
    rod((0,-.192,rz),(0,-.209,rz),.685,'cocoa',32)
    rod((0,-.21,rz),(0,-.222,rz),.621,'chalk',32)
    for i in range(60):
        angle=2*pi*i/60
        radius=.567 if i%5 else .525
        h=.027 if i%5 else .082; w=.012 if i%5 else .023
        box(radius*sin(angle),-.228,rz+radius*cos(angle),w,.012,h,'char',Matrix.Rotation(angle,3,'Y'))
    # Slim black hands with gilt pivot. Fixed at 10:11 for this exterior slice.
    for angle,len_,wid,back in [(305.5*pi/180,.353,.068,.084),(66*pi/180,.512,.045,.112)]:
        ux=sin(angle);uz=cos(angle); nx=uz;nz=-ux
        p=[(s*ux+t*nx,-.255,rz+s*uz+t*nz) for s,t in ((-back,-wid*.35),(len_*.77,-wid*.45),(len_,0),(len_*.77,wid*.45),(-back,wid*.35))]
        G.part(p,[tuple(range(5))],'night')
    rod((0,-.243,rz),(0,-.29,rz),.052,'brass',18)
    G.frame(v0)
def chamfer_ring(x,y,z,r,clip):
    c=r*clip
    return [(x+u,y+v,z) for u,v in
            ((-r,-r+c),(-r+c,-r),(r-c,-r),(r,-r+c),(r,r-c),(r-c,r),(-r+c,r),(-r,r-c))]
def profile(x,y,rows,keys,clip=.29,split=.28):
    rings=[chamfer_ring(x,y,z,r,clip) for z,r in rows]
    n=len(rings[0])
    p=sum(rings,[])
    for j,key in enumerate(keys):
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for i in range(n)]
        uv=[((0,0),(split if i%2==0 else .7,0),(split if i%2==0 else .7,1),(0,1)) for i in range(n)]
        G.part(p,faces,key,uv)
    G.part(rings[0],[tuple(reversed(range(n)))],keys[0])
    G.part(rings[-1],[tuple(range(n))],keys[-1])
def belfry():
    # Short square drum on a genuine base member through the hipped roof.
    x=0;y=-2.16
    box(x,y,10.384,2.978,2.978,5.057,'ivory')
    for z,b,t,mat in [(9.29,3.27,.086,'zinc'),(9.389,3.18,.164,'stoneCap'),(11.426,3.147,.178,'cream'),
                     (11.558,3.265,.088,'stoneCap'),(12.688,3.213,.162,'cream'),(12.809,3.377,.129,'stoneCap')]:
        box(x,y,z,b,b,t,mat)
    for s in (-1,1):
        for d in (-1,1):
            box(s*1.371,y+d*1.371,11.132,.29,.29,2.997,'cream')
    for i in range(4):clock_face(11.991,i*pi*.5)
    profile(x,y,[(12.824,1.71),(13.012,1.695),(13.329,1.32),(13.598,1.055)],['charcoal','slate','slate'],.229)
    # Open bronze louvres are seen from the road and do not read as another storey.
    dark=[(a,b) for a,b,c in chamfer_ring(x,y,13.50,.708,.37)]
    prism(dark,13.47,14.496,'shadow')
    for i in range(4):
        G.t=Matrix.Translation((x,y,0)) @ Matrix.Rotation(i*pi*.5,4,'Z') @ Matrix.Translation((0,-.88,0))
        for s in (-1,1):
            box(s*.662,-.002,13.992,.178,.234,1.087,'cedar')
            box(s*.657,-.021,13.569,.234,.285,.145,'zinc')
            box(s*.643,-.016,14.446,.249,.289,.118,'zinc')
        for q in range(7):
            box(0,.098,13.682+q*.111,1.182,.125,.082,'zinc',Matrix.Rotation(-.39,3,'X'))
    G.frame(v0)
    # Distinct Central-European copper belfry silhouette.
    rows=[(14.520,1.041),(14.612,1.116),(14.89,1.083),(15.166,.93),(15.397,.675),(15.73,.364),(16.032,.149)]
    profile(x,y,rows,['zinc']+['sea']*5,.304)
    seams=[chamfer_ring(x,y,z,r,.304) for z,r in rows]
    for j in range(8):
        for i in range(1,len(seams)-1):rod(seams[i][j],seams[i+1][j],.012,'pine',6)
    rods=[(16.00,.116),(16.13,.098),(16.33,.038)]
    for (a,r),(b,q) in zip(rods,rods[1:]):rod((x,y,a),(x,y,b),r,'zinc',10,q)
    bead(x,y,16.297,.071,.071,.083,'brass',11,4)
def radnice():
    """Square-edge town hall with small roof belfry, not a town church."""
    w=16;d=10;h=7.49
    opening=[(-8,-5),(-1.441,-5),(-1.441,-4.35),(1.441,-4.35),(1.441,-5),(8,-5),(8,5),(-8,5)]
    # Continuous footprint except the real ground-floor portal recess.
    prism(opening,.701,3.236,'ivory')
    box(0,0,(3.236+h)*.5,w,d,h-3.236,'ivory')
    stone=[(-8.065,-5.078),(-1.441,-5.078),(-1.441,-4.35),(1.441,-4.35),(1.441,-5.078),(8.065,-5.078),(8.065,5.08),(-8.065,5.08)]
    prism(stone,0,.606,'stone')
    band=[(-8.115,-5.097),(-1.441,-5.097),(-1.441,-4.35),(1.441,-4.35),(1.441,-5.097),(8.115,-5.097),(8.115,5.097),(-8.115,5.097)]
    prism(band,.606,.701,'stoneCap')
    box(0,0,3.448,16.203,10.201,.181,'cream')
    box(0,0,3.572,16.284,10.282,.067,'stoneCap')
    cornice(w,d,h)
    roof(w,d,h,3.552,'roof',2.93)
    chimney(-5.614,.81,9.401,1.371);chimney(5.312,1.24,9.408,1.386)
    belfry()
    # Portal stair treads from the front apron directly into the recessed threshold.
    paving_step(0,-5.66,-4.41,2.80,.030,'cement')
    paving_step(0,-5.350,-4.41,2.62,.128,'stoneCap')
    paving_step(0,-5.03,-4.41,2.43,.223,'stoneCap')
    G.frame((0,-4.35,.103))
    door(0,1.793,1.982,'cedar',True,False)
    G.frame((0,-5,0))
    for k in (-1,1):
        box(k*1.662,-.172,1.720,.408,.358,2.956,'cream')
        box(k*1.657,-.172,.51,.493,.390,.372,'stoneCap')
        box(k*1.661,-.179,.197,.475,.386,.283,'stone')
        box(k*1.661,-.177,.049,.551,.419,.098,'stoneCap')
        box(k*1.647,-.169,3.199,.525,.38,.133,'stoneCap')
        for n in range(8):
            zz=.871+n*.32
            box(k*7.744,-.064,zz,.581 if n%2 else .745,.158,.281,'cream')
        box(k*7.747,-.049,5.39,.457,.15,3.527,'cream')
        # Shallow keystone window treatment concentrated at the real plaza frontage.
        for j in (2.665,5.918):
            top_arch(k*j,.906,1.831,1.348,-.013,'cedar')
            window(k*j,4.421,1.388,1.889,'cream','forest','pc')
        lamp(k*1.99,2.703)
        downpipe(k*7.289,-.157,h)
    box(0,-.071,5.693,3.465,.147,3.612,'cream')
    for s in (-1,1):
        box(s*1.693,-.154,5.716,.196,.181,3.582,'stoneCap')
        box(s*1.675,-.192,4.398,.338,.26,.159,'cream')
    window(0,4.771,1.52,1.674,'cream','forest','c',-.167)
    civic_shield(0,-.155,7.043)
    box(0,-.181,3.967,3.283,.211,.506,'stoneCap')
    box(0,-.299,3.969,3.143,.029,.399,'cream')
    text('OBECNÍ ÚŘAD',0,-.32,3.966,2.681,.215,'char',1.07)
    enamel(-1.948,1.911,'1')
    # Modest enclosed notice case, facing seated height. Fictive blank paper layout.
    box(4.256,-.101,1.651,1.102,.213,.787,'pine')
    box(4.254,-.21,1.65,.964,.033,.663,'cedar')
    for n in range(3):
        xx=3.97+n*.282
        box(xx,-.237,1.665,.223,.018,.462,'paper' if n<2 else 'fabric')
        box(xx,-.249,1.805,.143,.009,.018,'blue')
        for k in range(5):box(xx,-.249,1.724-k*.052,.148-.011*(k%3),.007,.010,'zinc')
    # Only the main front has a door/collision opening.
    for k in (-1,1):
        G.frame((k*8,0,0),k*pi*.5)
        for x in (-3.287,0,3.287):
            window(x,4.421,1.257,1.899,'cream','forest','pc' if x else 'p')
            if x:window(x,.945,1.207,1.712,'cream','cedar','c')
            else:scroll_rosette(0,0,2.298,.564)
        downpipe(-4.693,-.179,h)
    G.frame((0,5,0),pi)
    for x in (-6.145,-3.324,0,3.324,6.145):
        window(x,4.421,1.252,1.889,'cream','forest','p' if x else 'c')
        if x:window(x,.945,1.207,1.712,'cream','cedar')
    G.frame(v0)

def shell_belt(outline,z,width,h,key):
    def offset(r):
        q=[Vec(a) for a in outline]
        n=len(q)
        slopes=[(q[(i+1)%n]-q[i]).normalized() for i in range(n)]
        norm=[Vec((s.y,-s.x)) for s in slopes]
        out=[]
        for i,v in enumerate(q):
            a=norm[i-1];b=norm[i]
            out.append(v+(a+b)*(r/(1+a.dot(b))))
        return out
    a,b=offset(width*.5),offset(-width*.5)
    for i in range(len(a)):
        j=(i+1)%len(a)
        prism([tuple(a[i]),tuple(a[j]),tuple(b[j]),tuple(b[i])],z-h*.5,z+h*.5,key)
def roof_corner(h):
    E=[(-5.372,-4.866),(3.96,-4.866),(5.377,-3.444),(5.377,4.876),(-5.372,4.876)]
    ridge=[(-2.87,.251),(2.771,.251),(2.771,.251),(2.771,.251),(-2.87,.251)]
    Q=[(a,b,h) for a,b in E]; Z=[(a,b,h+2.697) for a,b in ridge]
    n=len(Q)
    for j in range(n):
        k=(j+1)%n
        quad=[Q[j],Q[k],Z[k],Z[j]]
        if ridge[j]==ridge[k]:
            G.part(quad[:3],[(0,1,2)],'slate')
        else:
            G.part(quad,[(0,1,2,3)],'slate')
        rod((E[j][0],E[j][1],h),(E[k][0],E[k][1],h),.072,'iron',10)
        rod(Q[j],Z[j],.074,'zinc',8)
    rod(Z[0],Z[1],.094,'zinc',10)
    G.part(Q,[tuple(reversed(range(n)))],'cedar')
def bay_cap(x,d,footY,z):
    # A divided lead cap follows the three planes of the window bay.
    span=x
    p=[(-span,-footY+.21,z-.064),(-span*.841,-footY-d*.77,z),(.0,-footY-d,z+.087),
       (span*.841,-footY-d*.77,z),(span,-footY+.21,z-.064),
       (-span+.074,footY,z+.39),(span-.074,footY,z+.39),(.0,footY+.012,z+.449)]
    G.part(p,[(0,1,7,5),(1,2,7),(2,3,7),(3,4,6,7)],'zinc')
    for j in range(4):beam(p[j],p[j+1],.052,.064,'charcoal')
    for j in (1,2,3):rod(p[j],p[7],.019,'charcoal',6)
def corner_cell(x,y,z):
    G.frame((x,y,z),pi*.25)
    b=.624; w=.91; low=.38;high=2.163
    section=[(-w,.18),(-w,-.103),(-b,-.513),(b,-.513),(w,-.103),(w,.18)]
    prism(section,.07,high+.197,'cream')
    # One large centre light, two angled quarter-lights.
    window(0,.35,1.06,1.427,'cream','cocoa','c',-.515)
    for s in (-1,1):
        save=G.t
        G.t=save @ Matrix.Translation((s*.764,-.307,0)) @ Matrix.Rotation(s*atan2(.41,.286),4,'Z')
        window(0,.391,.29,1.903-.39,'cream','cocoa','',-.018)
        G.t=save
    for s in (-1,1):
        beam((s*.671,-.377,-.14),(s*.671,-.506,.233),.169,.145,'stoneCap')
    bay_cap(.997,.31,.378,2.204)
    G.frame(v0)
def rohovydum():
    """Chamfered corner with ground-floor stonework and a genuine angled upper bay."""
    h=6.51
    footprint=[(-5,-4.5),(3.79,-4.5),(5,-3.29),(5,4.5),(-5,4.5)]
    cut=[(-5,-4.5),(-3.547,-4.5),(-3.547,-3.963),(-1.753,-3.963),(-1.753,-4.5),(3.79,-4.5),(5,-3.29),(5,4.5),(-5,4.5)]
    prism(cut,.624,2.78,'ivory')
    prism(footprint,2.78,h,'honey')
    prism(cut,0,.544,'stone')
    # Narrow damp stone strip beneath a crisp coping, stopping at the recessed entry.
    prism(cut,.544,.624,'stoneCap')
    shell_belt(footprint,3.183,.213,.16,'cream')
    shell_belt(footprint,3.283,.246,.059,'stoneCap')
    shell_belt(footprint,h-.204,.293,.165,'cream')
    shell_belt(footprint,h-.085,.398,.083,'stoneCap')
    roof_corner(h)
    chimney(-1.47,1.51,7.785,1.806)
    # The stone tread is wider than the oak entrance in a narrow recessed porch.
    paving_step(-2.65,-5.16,-3.968,1.651,.030,'cement')
    paving_step(-2.65,-4.884,-3.968,1.617,.119,'stoneCap')
    paving_step(-2.65,-4.59,-3.968,1.556,.191,'stoneCap')
    G.frame((0,-3.962,.071))
    door(-2.65,1.155,2.271,'cedar',False,False)
    G.frame((0,-4.5,0))
    for k in (-1,1):
        for j in range(8):
            zz=.812+j*.273
            box(k*.923-2.65,-.04,zz,.294 if j%2 else .401,.152,.249,'cream')
    box(-2.65,-.087,2.615,2.357,.244,.181,'cream')
    box(-2.65,-.104,2.731,2.483,.267,.083,'stoneCap')
    lamp(-1.382,2.20)
    enamel(-1.395,1.598,'7')
    panel(-4.383,-.052,.433,.398,.213,'charcoal')
    for k in range(7):box(-4.51+k*.042,-.067,.431,.016,.018,.191,'zinc')
    for x in (-.044,2.473):
        window(x,.991,1.369,1.614,'cream','cedar','c')
        window(x,3.929,1.346,1.736,'cream','cocoa','p' if x>1 else 'pc')
    window(-2.72,3.929,1.311,1.739,'cream','cedar','p')
    pot(3.355,-.361,0,.86)
    downpipe(-4.759,-.166,h)
    corner_cell(4.395,-3.895,3.639)
    G.frame((4.395,-3.895,0),pi*.25)
    window(0,.905,1.21,1.659,'cream','cedar','c',.06)
    rod((-.642,-.148,.889),(.642,-.148,.889),.025,'zinc')
    # Side reads as a lived-in street, not a windowless asset side wall.
    G.frame((5,0,0),pi*.5)
    for i,x in enumerate((-2.287,.531,3.131)):
        window(x,1.004,1.299,1.619,'cream','cedar','c' if i%2 else '')
        window(x,3.924,1.338,1.742,'cream','cocoa','pc' if i%2 else 'p')
    downpipe(4.26,-.175,h)
    G.frame((-5,0,0),-pi*.5)
    for x in (-2.67,.272,3.09):
        window(x,1.008,1.245,1.605,'cream','cedar')
        window(x,3.924,1.329,1.759,'cream','cocoa','c')
    G.frame((0,4.5,0),pi)
    for i,x in enumerate((-3.347,-.233,2.932)):
        window(x,.948,1.342,1.671,'cream','cedar')
        window(x,3.917,1.357,1.743,'cream','cocoa','b' if i%2 else '')
    G.frame(v0)
def bent_tube(points,r,size='iron'):
    for i in range(len(points)-1):
        a,b=points[i],points[i+1]; rod(a,b,r,size,9)
        if i:bead(*a,r,r,r,size,8,3)
def studna():
    # A modest working heritage pump on a flush stone surround, no fake hole.
    # Layered top basalt/stone pavers have modelled joints, not one image stretched across the pad.
    radial=16
    rod((0,0,0),(0,0,.065),.855,'stoneCap',radial,.859)
    mid=(0,-.116,0)
    for row in range(2):
        N=(8,10)[row]
        inner=(.478,.628)[row];outer=(.623,.827)[row]
        for j in range(N):
            a=2*pi*j/N+.019+row*.16; b=2*pi*(j+1)/N-.019+row*.16
            p=[(r*cos(t),r*sin(t)+mid[1]*.03) for r,t in ((inner,a),(outer,a),(outer,b),(inner,b))]
            prism(p,.062,.074+((j*7)%4)*.001,'cement' if j%3 else 'stoneCap')
    # Stone catch trough faces the street; inside is shallow and visibly dished.
    box(0,-.455,.132,.583,.649,.127,'stone')
    outer=[(-.304,-.785),(.304,-.785),(.304,-.134),(-.304,-.134)]
    inside=[(-.222,-.702),(.222,-.702),(.222,-.217),(-.222,-.217)]
    low=[(-.207,-.683),(.207,-.683),(.207,-.236),(-.207,-.236)]
    p=[(x,y,z) for pts,z in ((outer,.191),(outer,.269),(inside,.261),(low,.204)) for x,y in pts]
    G.part(p,[(k*4+i,k*4+(i+1)%4,(k+1)*4+(i+1)%4,(k+1)*4+i) for k in range(3) for i in range(4)],'stoneCap')
    box(0,-.459,.195,.431,.487,.024,'slate')
    for i in range(4):
        box(-.18+i*.123,-.44,.22,.036,.137,.018,'iron')
    px=0;py=.307
    rod((px,py,.073),(px,py,.21),.225,'slate',12,.21)
    rod((px,py,.162),(px,py,.293),.162,'forest',12)
    rod((px,py,.283),(px,py,1.308),.101,'pine',12,.094)
    for i in range(8):
        a=i*pi*.25
        rod((px+.085*sin(a),py+.085*cos(a),.292),(px+.081*sin(a),py+.081*cos(a),1.277),.026,'forest',6)
    for z,b,t in ((.288,.126,.055),(.346,.117,.037),(1.256,.121,.043),(1.308,.143,.073),(1.405,.169,.049)):
        rod((px,py,z-t*.5),(px,py,z+t*.5),b,'forest',12)
        rod((px,py,z+.016),(px,py,z+.041),b+.005,'zinc',12)
    rod((px,py,1.334),(px,py,1.541),.138,'pine',14,.118)
    bead(px,py,1.546,.122,.125,.11,'forest',12,4)
    rod((px-.179,py,1.468),(px+.179,py,1.468),.045,'brass',11)
    # Curved neck bends downward over trough and remains clear of the street.
    bent_tube(((0,py-.061,1.106),(0,.109,1.107),(0,-.125,1.118),(0,-.29,1.084),(0,-.372,1.018),(0,-.405,.937)),.036,'forest')
    rod((0,-.405,.967),(0,-.405,.923),.045,'brass',11)
    rod((0,-.405,.930),(0,-.405,.916),.030,'zinc',11)
    rod((0,-.405,.919),(0,-.405,.914),.019,'shadow',11)
    for s in (-1,1):
        a=s*.137
        bent_tube(((a,py,1.47),(a,.375,1.41),(a,.472,1.214),(a,.569,.99),(a,.664,.873)),.027,'iron')
    rod((-.184,.669,.864),(.184,.669,.864),.031,'cedar',11)
    for s in (-1,1):
        bead(s*.179,.668,.867,.043,.039,.037,'brass',8,3)
    # Visible retaining bolts are recessed into the cast foot.
    for j in range(5):
        a=2*pi*j/5
        zz=.194
        x=px+.177*cos(a); y=py+.177*sin(a)
        rod((x,y,zz),(x,y,zz+.032),.029,'zinc',6)
    G.frame(v0)

layout=[]
layout.append(dict(name='Radnice', build=radnice, translation=(0,0,0),
   footprint=[16,10], entrance=dict(door=[0,.223,-4.58], apron=[0,.03,-5.66], width=2.8,
          wallsFrontZ=-5.0, recessWidth=2.882, recessBackZ=-4.35,
          treads=[[-5.66,-5.35,.03,2.8],[-5.35,-5.03,.128,2.62],[-5.03,-4.41,.223,2.43]]),
   groundCollision=[[-4.7205,2.50,0,6.559,5,10],[4.7205,2.50,0,6.559,5,10],
                    [0,2.50,.325,2.882,5,9.350]]))
layout.append(dict(name='RohovyDum', build=rohovydum, translation=(-14.838,.26,0),
   footprint=[10,9], entrance=dict(door=[-2.65,.191,-4.30], apron=[-2.65,.03,-5.16], width=1.651,
          wallsFrontZ=-4.50,recessWidth=1.794,recessBackZ=-3.963,
          treads=[[-5.16,-4.884,.03,1.651],[-4.884,-4.59,.119,1.617],[-4.59,-3.968,.191,1.556]]),
   groundOutlines=[ [[-5,-4.5],[-3.547,-4.5],[-3.547,4.5],[-5,4.5]],
                    [[-3.547,-3.963],[-1.753,-3.963],[-1.753,4.5],[-3.547,4.5]],
                    [[-1.753,-4.5],[3.79,-4.5],[5,-3.29],[5,4.5],[-1.753,4.5]] ]))
layout.append(dict(name='Studna', build=studna, translation=(-5.11,-8.04,0),
   footprint=[1.718,1.718], entrance=None, relativeSolid=[0,.843,.307,.36,1.55,.36]))
audit={}
for rec in layout:
    name=rec['name'];G=Sketch(name); R=random.Random(741)
    rec['build'](); obj=G.make()
    v=np.asarray(G.v); uv=np.asarray(G.uv)
    assert np.isfinite(v).all() and uv.min()>0 and uv.max()<1
    assert abs(v[:,2].min())<.005,(name,v.min(0))
    mesh=obj.data
    mesh.calc_loop_triangles()
    row={k:v for k,v in rec.items() if k not in ('build','name','translation')}
    row.update(blenderMin=v.min(0).round(4).tolist(),blenderMax=v.max(0).round(4).tolist(),tris=len(mesh.loop_triangles),
           verts=len(mesh.vertices),materials=[m.name for m in MATS if m==MATS[0] or 1 in G.m])
    row['unityMin'] = [row['blenderMin'][0],row['blenderMin'][2],row['blenderMin'][1]]
    row['unityMax'] = [row['blenderMax'][0],row['blenderMax'][2],row['blenderMax'][1]]
    audit[name]=row
    print(name,json.dumps(row,ensure_ascii=False),flush=True)
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        bake_space_transform=True,mesh_smooth_type='OFF',use_triangles=True,add_leaf_bones=False,bake_anim=False,path_mode='RELATIVE')
    obj.select_set(False)
    obj.location=rec['translation']
(ROOT/'town2-stats.json').write_text(json.dumps(audit,indent=2))
im.pack()
bpy.ops.object.light_add(type='SUN',location=(10,-16,18))
sun=bpy.context.object;sun.name='Late afternoon | study';sun.data.energy=3.63
sun.data.angle=math.radians(3.2);sun.data.color=(1,.904,.765)
sun.rotation_euler=Vec((-.54,.572,-.82)).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.013))
stage=bpy.context.object;stage.name='Studio paving (not in FBX)'
floor=bpy.data.materials.new('Studio | pale sandstone setts');floor.use_nodes=True
nodes=floor.node_tree.nodes; link=floor.node_tree.links.new
geo=nodes.new('ShaderNodeNewGeometry');brick=nodes.new('ShaderNodeTexBrick')
brick.offset=.5;brick.offset_frequency=2
brick.inputs['Scale'].default_value=1
brick.inputs['Color1'].default_value=(.235,.218,.193,1)
brick.inputs['Color2'].default_value=(.311,.291,.252,1)
brick.inputs['Mortar'].default_value=(.16,.145,.131,1)
brick.inputs['Mortar Size'].default_value=.0075
brick.inputs['Mortar Smooth'].default_value=.005
brick.inputs['Brick Width'].default_value=.53
brick.inputs['Row Height'].default_value=.37
link(geo.outputs['Position'],brick.inputs['Vector']);link(brick.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
nodes.get('Principled BSDF').inputs['Roughness'].default_value=.875
bump=nodes.new('ShaderNodeBump');bump.invert=True
bump.inputs['Strength'].default_value=.22;bump.inputs['Distance'].default_value=.018
link(brick.outputs['Fac'],bump.inputs['Height']);link(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
stage.data.materials.append(floor)
bpy.ops.object.camera_add(location=(15,-37,10))
cam=bpy.context.object; cam.name='Podlesi | square kit';S.camera=cam
def camera(loc,at,lens):
    cam.location=loc
    cam.rotation_euler=(Vec(at)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
def render(name,size,eye,at,lens,n=9):
    camera(eye,at,lens)
    S.render.resolution_x,S.render.resolution_y=size
    S.cycles.samples=n
    S.render.filepath=str(ROOT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
camera((13,-37,2.82),(-5.861,-.56,6.58),33)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'PodlesiSquare.blend'),compress=True)
if 'preview' in sys.argv:
    render('TownSquare',(1728,972),(13,-37,2.82),(-5.861,-.56,6.58),33)
    render('RadniceFront',(1332,1004),(8.2,-26,2.11),(-.52,-2.16,7.23),34)
    render('RadnicePortal',(1180,800),(4.93,-13.02,1.62),(-.38,-4.7,2.09),43.7,7)
    render('RohovyDum',(1350,966),(-4.796,-20.56,1.98),(-14.69,-.71,4.09),48.5,8)
    render('Studna',(998,840),(-3.77,-11.046,1.35),(-5.119,-8.046,.784),51,7)
