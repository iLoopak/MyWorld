"""MyWorld | Small-town furniture, Blender 4.5+. Original, neutral Czech designs.
Run headlessly from the source directory with MYWORLD_ATLAS set to the project atlas
if the script is outside ArtSource. Existing files are read-only; outputs are local.
Playback: optional staging reads 460d5c1 building FBXs from MYWORLD_PROJECT.
"""
import bpy
import math, sys, os, random, json
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix
from math import cos,sin,pi,atan2,hypot,sqrt,radians
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'export'; OUT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.unit_settings.system='METRIC'
S.unit_settings.scale_length=1
S.render.engine='CYCLES'
S.cycles.device='CPU'; S.cycles.samples=9;S.cycles.adaptive_threshold=.055; S.cycles.use_denoising=True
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
            ROOT.parent/'Assets/Resources/MyWorld/Buildings/MW_Architecture.png',
            ROOT.parent.parent/'Assets/Resources/MyWorld/Buildings/MW_Architecture.png']
texture_path=next((x for x in candidates if x.is_file()),None)
if texture_path is None:
    raise FileNotFoundError('Set MYWORLD_ATLAS to the approved MW_Architecture.png.')
assert hashlib.sha1(texture_path.read_bytes()).hexdigest()==EXPECTED,'Atlas layout/checksum differs from the approved version.'
if texture_path.resolve()!=(OUT/'MW_Architecture.png').resolve():
    if not (OUT/'MW_Architecture.png').is_file():shutil.copy2(texture_path, OUT/'MW_Architecture.png')
    else:assert hashlib.sha1((OUT/'MW_Architecture.png').read_bytes()).hexdigest()==EXPECTED
im=bpy.data.images.load(str(OUT/'MW_Architecture.png'))
tiles['lensWarm']=tiles['lamp']
tiles['lensCool']=tiles['chalk']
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
        self.name=name; self.v=[]; self.f=[]; self.uv=[]; self.m=[]; self.smooth=[]; self.t=IDENT
    def frame(self,p,turn=0):
        self.t=Matrix.Translation(p) @ Matrix.Rotation(turn,4,'Z')
    def part(self,pts,faces,tag,uvs=None,smooth=False):
        ix=len(self.v); self.v.extend([self.t @ Vec(v) for v in pts])
        for i,face in enumerate(faces):
            key=tag if isinstance(tag,str) else tag[i]
            self.f.append(tuple(ix+j for j in face))
            self.m.append(int(key.startswith(('glass','lens'))))
            self.smooth.append(bool(smooth))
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
        mesh.polygons.foreach_set('use_smooth',np.asarray(self.smooth,dtype=np.bool_))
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

# Edge profiles preserve designed bevels and narrow metal fitting shadows at eye height.
def around(x,y,z,r,n,rot):
    return [Vec((x+r*cos(rot+2*pi*i/n),y+r*sin(rot+2*pi*i/n),z)) for i in range(n)]
def lathe(x,y,rows,key,n=16,rot=pi/16,smooth=True,caps=True):
    """Rows are (height,radius), with optional different material for each band."""
    rings=[around(x,y,z,r,n,rot) for z,r in rows]
    for j in range(len(rings)-1):
        faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        G.part(rings[j]+rings[j+1],faces,key if isinstance(key,str) else key[j],smooth=smooth)
    if caps:
        G.part(rings[0],[tuple(reversed(range(n)))],key if isinstance(key,str) else key[0])
        G.part(rings[-1],[tuple(range(n))],key if isinstance(key,str) else key[-1])
def tube(nodes,r,mat='iron',n=10,caps=True):
    """Swept circular tube along the plane of a curved arm, without elbow gaps."""
    pts=[Vec(p) for p in nodes]
    tangent=[]
    for j in range(len(pts)):
        tangent.append((pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized())
    p=[]
    for j,v in enumerate(tangent):
        axis=Vec((1,0,0)) if abs(v.x)<.999 else Vec((0,0,1))
        u=(axis-v*v.dot(axis)).normalized(); w=v.cross(u)
        p.extend(pts[j]+r*(u*cos(2*pi*i/n)+w*sin(2*pi*i/n)) for i in range(n))
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(pts)-1) for i in range(n)]
    G.part(p,faces,mat,smooth=True)
    if caps:
        G.part(p[:n],[tuple(reversed(range(n)))],mat)
        G.part(p[-n:],[tuple(range(n))],mat)
def rod(a,b,r,key,n=10,r2=None):
    A=Vec(a); B=Vec(b); v=(B-A).normalized()
    u=v.orthogonal().normalized(); w=v.cross(u)
    e=[u*cos(2*pi*i/n)+w*sin(2*pi*i/n) for i in range(n)]
    p=[A+t*r for t in e]+[B+t*(r if r2 is None else r2) for t in e]
    G.part(p,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],key,smooth=True)
    G.part(p,[(*(reversed(range(n))),),tuple(range(n,2*n))],key)
def edge_box(x,y,z,w,d,h,b,key,rot=None):
    """Eight to twelve mm softened corners, not a Unity cube surrogate."""
    b=min(b,h*.33,d*.35,w*.35)
    q=[(-d*.5,-h*.5+b),(-d*.5+b,-h*.5),(d*.5-b,-h*.5),(d*.5,-h*.5+b),
       (d*.5,h*.5-b),(d*.5-b,h*.5),(-d*.5+b,h*.5),(-d*.5,h*.5-b)]
    p=[]
    for ix,k in enumerate((-w*.5,-w*.5+b,w*.5-b,w*.5)):
        for yy,zz in q:
            if ix==0 or ix==3:
                yy*=1-2*b/d*.72; zz*=1-2*b/h*.72
            delta=Vec((k,yy,zz)) if rot is None else rot@Vec((k,yy,zz))
            p.append(Vec((x,y,z))+delta)
    start=.028+.20*R.random() if key=='oak' else 0
    rel=.72+.08*R.random() if key=='oak' else 1
    us=[0,b/w,1-b/w,1]
    add_uv=[]
    fs=[]
    for j in range(3):
        for i in range(8):
            k=(i+1)%8
            fs.append((j*8+i,j*8+k,(j+1)*8+k,(j+1)*8+i))
            add_uv.append(((us[j],start),(us[j],start+rel),(us[j+1],start+rel),(us[j+1],start)))
    G.part(p,fs,key,add_uv)
    G.part(p[:8],[tuple(reversed(range(8)))],'umber' if key=='oak' else key)
    G.part(p[-8:],[tuple(range(8))],'umber' if key=='oak' else key)
def slab_profile_quad(centre,rows,keys,bevel=.024):
    x,y=centre
    rings=[]
    for z,rx,ry in rows:
        c=min(bevel,rx*.26,ry*.26)
        rings.append([(x+a,y+b,z) for a,b in
          ((-rx,-ry+c),(-rx+c,-ry),(rx-c,-ry),(rx,-ry+c),(rx,ry-c),(rx-c,ry),(-rx+c,ry),(-rx,ry-c))])
    for j in range(len(rings)-1):
        faces=[(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]
        G.part(rings[j]+rings[j+1],faces,keys if isinstance(keys,str) else keys[j])
    G.part(rings[0],[tuple(reversed(range(8)))],keys if isinstance(keys,str) else keys[0])
    G.part(rings[-1],[tuple(range(8))],keys if isinstance(keys,str) else keys[-1])
def hex_top(x,y,z,r=.013):
    lathe(x,y,[(z-.003,1.22*r),(z,1.22*r),(z+.003,r),(z+.013,r)],['iron','zinc','zinc'],6,smooth=False)
def hardwood(x,y,z,w,d,h,angle=0):
    edge_box(x,y,z,w,d,h,.007,'oak',Matrix.Rotation(angle,3,'X') if angle else None)
def foot_bolts(points,z=.061,r=.012):
    for x,y in points:hex_top(x,y,z,r)

def lampa_navsi(lod=False):
    """Original tapered cast column with square lantern and spoked gussets."""
    n=9 if lod else 20
    lathe(0,0,[(0,.195),(.022,.196),(.049,.179),(.065,.151),(.082,.151),(.093,.125)],
          ['iron','iron','zinc','iron','forest'],n)
    lathe(0,0,[(.063,.133),(.146,.134),(.177,.110),(.605,.100),(.688,.090),(.763,.073),(.823,.069),
               (1.201,.055),(2.780,.047),(3.274,.050),(3.318,.067),(3.383,.111)],
          ['forest','iron','forest','forest','iron','forest','forest','forest','forest','iron','forest'],n)
    if not lod:
        for i in range(8):
            t=2*pi*i/8
            a,b=cos(t),sin(t)
            rod((.121*a,.121*b,.144),(.091*a,.091*b,.591),.011,'iron',7,.007)
        foot_bolts([(i*.117,j*.117)for i in (-1,1) for j in (-1,1)],z=.043,r=.012)
        for z,r,hi in ((.706,.084,.025),(.8,.079,.023),(3.304,.073,.028)):
            lathe(0,0,[(z,r*.93),(z+.004,r),(z+hi*.7,r),(z+hi,r*.88)],'zinc',16)
    slab_profile_quad((0,0),[(3.335,.099,.099),(3.418,.149,.149),(3.449,.179,.179),(3.482,.178,.178)],
          ['forest','iron','zinc'])
    bottom,top=3.478,3.962
    for i in range(4):
        G.frame(v0,i*pi*.5)
        p=[(-.153,-.149,bottom),(.153,-.149,bottom),(.221,-.22,top),(-.221,-.22,top)]
        G.part(p,[(0,1,2,3)],'lensWarm')
        beam((-.159,-.158,bottom),(-.227,-.224,top+.018),.028,.028,'forest')
        if not lod:
            beam((0,-.153,bottom+.01),(0,-.222,top-.014),.016,.016,'zinc')
            beam((-.174,-.177,3.674),(.18,-.177,3.674),.017,.02,'forest')
            beam((-.134,-.16,bottom+.024),(-.193,-.205,3.784),.012,.013,'iron')
    G.frame(v0)
    slab_profile_quad((0,0),[(3.947,.24,.24),(3.984,.272,.272),(4.016,.273,.273),
        (4.064,.231,.231),(4.164,.127,.127),(4.201,.071,.071)],['iron','zinc','forest','forest','iron'])
    lathe(0,0,[(4.186,.066),(4.21,.074),(4.239,.046),(4.270,.033),(4.291,.006)],'zinc',n if lod else 12)

def lampa_ulice(lod=False):
    """Narrow footway lamp with offset cowl; ±0.169 m foot keeps 1.665 m free."""
    n=8 if lod else 16
    lathe(0,0,[(0,.160),(.014,.168),(.037,.166),(.064,.139),(.092,.124),(.107,.112)],
          ['iron','iron','zinc','forest','iron'],n,.0)
    lathe(0,0,[(.081,.108),(.132,.093),(.492,.081),(.527,.067),(.546,.067),
               (1.023,.050),(2.75,.038),(3.414,.0335)],['forest','forest','forest','zinc','iron','iron','iron'],n)
    if not lod:
        foot_bolts([(.101,.091),(-.101,.091),(.101,-.091),(-.101,-.091)],.033,.010)
        # Flush service hatch follows the post rather than a random floating stripe.
        edge_box(0,-.072,.314,.09,.012,.22,.006,'zinc')
        edge_box(0,-.079,.315,.061,.006,.181,.002,'iron')
        for z in (.248,.382):rod((0,-.083,z),(0,-.091,z),.009,'zinc',6)
        lathe(0,0,[(.543,.062),(.554,.067),(.577,.062)],'zinc',14)
    points=[]
    for i in range(6 if lod else 12):
        t=i/((6 if lod else 12)-1)
        # Cubic curve transitions tangentially to the horizontal gear housing.
        p0=(0,0,3.391);p1=(0,0,3.859);p2=(0,-.459,3.899);p3=(0,-.701,3.899)
        points.append(tuple((1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d for a,b,c,d in zip(p0,p1,p2,p3)))
    tube(points,.0335,'forest',7 if lod else 12)
    at=-.654
    lathe(0,at,[(3.632,.141),(3.673,.251),(3.728,.278),(3.746,.277),(3.763,.259)],
          ['lensCool','lensCool','lensCool','zinc'],n)
    lathe(0,at,[(3.737,.268),(3.762,.287),(3.795,.286),(3.841,.241),
        (3.883,.164),(3.899,.085),(3.908,.049)],['iron','iron','forest','forest','forest','forest'],n)
    if not lod:
        for a in range(4):
            q=a*pi*.5+.28
            rod((.249*cos(q),at+.249*sin(q),3.782),(.249*cos(q),at+.249*sin(q),3.80),.015,'zinc',6)

def lavicka():
    """Back and armrests; a light stop at the edge of the square."""
    for side in (-1,1):
        x=side*.755
        # The sideways silhouette copies no catalog furniture. Feet flared only at ground.
        edge_box(x,-.183,.017,.127,.163,.034,.005,'zinc')
        edge_box(x,.188,.017,.127,.172,.034,.005,'zinc')
        if side==-1:foot_bolts([(x-.043,-.195),(x+.043,.209)],.033,.009)
        else:foot_bolts([(x+.043,-.195),(x-.043,.209)],.033,.009)
        tube(((x,-.183,.025),(x,-.154,.154),(x,-.095,.296),(x,-.073,.417)),.026,'forest',10)
        tube(((x,.184,.023),(x,.215,.199),(x,.202,.347),(x,.166,.437),
              (x,.231,.589),(x,.265,.753),(x,.275,.869)),.025,'forest',11)
        tube(((x,-.204,.432),(x,-.119,.439),(x,.037,.435),(x,.161,.432),(x,.233,.42)),.029,'iron',10)
        # Actual caps and armrest supports separate the wood and steel volumes.
        tube(((x,-.124,.417),(x,-.129,.545),(x,-.104,.629),(x,-.057,.661),
              (x,.060,.665),(x,.159,.654),(x,.226,.621)),.018,'forest',10)
        edge_box(x,.036,.676,.074,.178,.042,.007,'oak',Matrix.Rotation(-.032,3,'X'))
        for q in (-.033,.089):
            rod((x,q,.697),(x,q,.702),.009,'zinc',7)
    edge_box(0,.068,.361,1.467,.040,.044,.008,'iron')
    for j in range(4):
        y=-.186+j*.115
        angle=.021 if j else .038
        hardwood(0,y,.453,1.944,.105,.049,angle)
        for x in (-.756,.756):
            rod((x,y,.478),(x,y,.483),.0105,'zinc',7)
    for i in range(3):
        zh=.578+i*.124
        yy=.212+.137*(zh-.57)
        hardwood(0,yy,zh,1.926,.047,.107,-.186)
        for x in (-.755,.755):
            rod((x,yy-.026,zh),(x,yy-.031,zh),.0115,'zinc',8)

def lavicka_bez():
    """Backless low bench; people can sit facing either side."""
    for x in (-.639,.639):
        slab_profile_quad((x,0),[(0,.16,.265),(.019,.169,.265),(.059,.161,.250),
           (.112,.132,.224),(.36,.129,.222),(.416,.148,.247)],['stone','stoneCap','cement','stone','stoneCap'])
        edge_box(x,0,.411,.28,.509,.049,.008,'iron')
    edge_box(0,0,.351,1.318,.065,.044,.003,'iron')
    for j in range(5):
        y=-.222+j*.111
        hardwood(0,y,.463,1.711,.103,.057,.006*(j-2))
        for x in (-.642,.642):rod((x,y,.491),(x,y,.496),.0098,'zinc',7)

def kos():
    """Small municipal bin, with an inset removable liner and a rain cap."""
    n=18
    lathe(0,0,[(0,.144),(.019,.145),(.045,.127),(.058,.098),(.235,.077)],
          ['iron','zinc','forest','iron'],12)
    foot_bolts([(s*.094,t*.065) for s in (-1,1) for t in (-1,1)],.031,.009)
    lathe(0,0,[(.206,.111),(.216,.165),(.262,.181),(.316,.184)],['iron','forest','zinc'],n)
    # Interior is a real inset well, not a black decal. No transparent hole in the bottom.
    lathe(0,0,[(.278,.145),(.63,.159),(.68,.178),(.723,.186),(.731,.173),
               (.688,.161),(.474,.142),(.460,.136)],
          ['shadow','iron','iron','zinc','iron','shadow','shadow'],n,caps=False)
    lathe(0,0,[(.449,.137),(.462,.137)],'shadow',n)
    for i in range(18):
        t=i*pi/9
        s=sin(t); c=cos(t)
        x=.184*c; y=.184*s
        G.frame((x,y,.489),t-pi*.5)
        edge_box(0,0,0,.046,.026,.376,.004,'pine' if i not in (4,8,11,15) else 'forest',
                 Matrix.Rotation(.024,3,'X'))
        for z in (-.144,.137):
            rod((0,.011,z),(0,.017,z),.007,'zinc',6)
    G.frame(v0)
    for z,rad in ((.298,.188),(.661,.206)):
        lathe(0,0,[(z-.018,rad-.003),(z-.013,rad),(z+.013,rad),(z+.018,rad-.004)],'zinc',n)
    for s in (-1,1):
        tube(((s*.156,.103,.683),(s*.157,.131,.813),(s*.112,.114,.827)),.0175,'iron',8)
    lathe(0,.004,[(.799,.193),(.814,.224),(.835,.223),(.856,.192),(.886,.12),(.892,.064)],
          ['iron','zinc','forest','pine','forest'],18)
    tube(((-.055,.084,.884),(-.058,.084,.915),(-.039,.084,.938),(.039,.084,.938),(.058,.084,.915),(.055,.084,.884)),.008,'zinc',8)

layout = [
  {'id':'bench-pump-side','asset':'Lavicka','x':-28.10,'z':19.65,'yaw':0.0,'purpose':'Seat faces the pump and civic view'},
  {'id':'bin-bench-side','asset':'Kos','x':-29.80,'z':19.57,'yaw':0.0,'purpose':'To the side of the bench, not in legroom'},
  {'id':'lamp-north-west','asset':'LampaNavsi','x':-31.95,'z':21.10,'yaw':13.0,'purpose':'Character on the north edge, outside the portal axis'},
  {'id':'lamp-south-east','asset':'LampaNavsi','x':-14.10,'z':4.35,'yaw':-30.0,'purpose':'Near the mouth of the square, clear of the north-facing crossing'},
  {'id':'bench-south','asset':'LavickaBez','x':-24.10,'z':2.0,'yaw':180.0,'purpose':'Low seat, no interference with sight of town hall; can face either way'},
  {'id':'lamp-bakery','asset':'LampaUlice','x':-3.965,'z':-13.25,'yaw':-90.0,'purpose':'Pole on furnishing strip only; overhang above standing head and toward road'},
  {'id':'bin-bakery','asset':'Kos','x':-6.70,'z':-4.60,'yaw':-90.0,'purpose':'Inside the connected bakery apron wing, not on the door axis'},
]
models=[
    ('LampaNavsi',lampa_navsi,False,[(0,1.67,0,.24,3.34,.24),(0,.048,0,.388,.096,.388)],(0,3.688,0)),
    ('LampaUlice',lampa_ulice,False,[(0,1.535,0,.212,3.07,.212),(0,.049,0,.329,.098,.329)],(0,3.682,-.654)),
    ('Lavicka',lavicka,False,[(0,.27,.005,1.94,.533,.513),(0,.665,.237,1.928,.52,.138)],None),
    ('LavickaBez',lavicka_bez,False,[(0,.261,0,1.711,.522,.561)],None),
    ('Kos',kos,False,[(0,.568,0,.416,.664,.420),(0,.113,0,.27,.225,.27)],None),
    ('LampaNavsi_LOD1',lampa_navsi,True,[],None),
    ('LampaUlice_LOD1',lampa_ulice,True,[],None)
]
def planar_hull(pts):
    v=sorted(set((round(float(p[0]),6),round(float(p[1]),6)) for p in pts))
    def c(a,b,o):return (b[0]-a[0])*(o[1]-a[1])-(b[1]-a[1])*(o[0]-a[0])
    def half(h):
        line=[]
        for p in h:
            while len(line)>1 and c(line[-2],line[-1],p)<=1e-8:line.pop()
            line.append(p)
        return line[:-1]
    return half(v)+half(v[::-1])
audit={'baseCommit':'460d5c1','walkHeight':2.12,'sourceAtlas':EXPECTED,'models':{},'placements':layout}
catalog={}
for i,(name,build,lod,collision,socket) in enumerate(models):
    G=Sketch(name);R=random.Random(1379872)
    if name.startswith('Lampa'):build(lod)
    else:build()
    obj=G.make(); mesh=obj.data
    v=np.asarray(G.v); uv=np.asarray(G.uv)
    assert np.isfinite(v).all() and uv.min()>0 and uv.max()<1
    assert abs(v[:,2].min())<.005,(name,v.min(0))
    mesh.calc_loop_triangles()
    rec=dict(tris=len(mesh.loop_triangles),verts=len(mesh.vertices),blenderMin=v.min(0).round(5).tolist(),blenderMax=v.max(0).round(5).tolist(),
        unityMin=v.min(0)[[0,2,1]].round(5).tolist(),unityMax=v.max(0)[[0,2,1]].round(5).tolist(),
        lowHullXZ=planar_hull(v[v[:,2]<=2.12,:2]),physical=collision,materials=[m.name for m in MATS if m==MATS[0] or 1 in G.m])
    if socket:rec.update(emitter=socket,emitterForward=[0,-1,0])
    if lod:rec['lodParent']=name.split('_LOD1')[0]
    audit['models'][name]=rec
    print(name,rec['tris'],rec['unityMin'],rec['unityMax'],flush=True)
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        bake_space_transform=True,mesh_smooth_type='OFF',use_triangles=True,add_leaf_bones=False,bake_anim=False,path_mode='RELATIVE')
    obj.select_set(False)
    obj.location=[(-3.55,.64,0),(-1.41,.84,0),(.66,0,0),(3.00,-.03,0),(4.33,.81,0),
                  (-3.55,5.75,0),(-1.41,5.76,0)][i]
    if lod:obj.hide_render=True
    catalog[name]=obj
(ROOT/'furniture-stats.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False))
im.pack()
bpy.ops.object.light_add(type='SUN',location=(10,-16,18))
sun=bpy.context.object;sun.name='Late afternoon | study';sun.data.energy=3.63
sun.data.angle=math.radians(3.2);sun.data.color=(1,.904,.765)
sun.rotation_euler=Vec((-.54,.572,-.82)).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(6,-17,3.2))
cam=bpy.context.object;cam.name='Podlesi | furniture study';S.camera=cam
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
def StageMaterial(name,kind,colors):
    mat=bpy.data.materials.new(name); mat.use_nodes=True
    nodes=mat.node_tree.nodes; link=mat.node_tree.links.new
    geo=nodes.new('ShaderNodeNewGeometry'); node=nodes.get('Principled BSDF')
    node.inputs['Roughness'].default_value=.84
    node.inputs['Base Color'].default_value=colors[0]
    if kind=='slabs':
        tex=nodes.new('ShaderNodeTexBrick')
        tex.offset=.0;tex.offset_frequency=2
        tex.inputs['Scale'].default_value=1
        tex.inputs['Color1'].default_value=colors[0];tex.inputs['Color2'].default_value=colors[1]
        tex.inputs['Mortar'].default_value=colors[2]
        tex.inputs['Mortar Size'].default_value=.0047
        tex.inputs['Mortar Smooth'].default_value=.0028
        tex.inputs['Brick Width'].default_value=.39
        tex.inputs['Row Height'].default_value=.34
        link(geo.outputs['Position'],tex.inputs['Vector']);link(tex.outputs['Color'],node.inputs['Base Color'])
        bump=nodes.new('ShaderNodeBump');bump.invert=True
        bump.inputs['Strength'].default_value=.22;bump.inputs['Distance'].default_value=.017
        link(tex.outputs['Fac'],bump.inputs['Height']);link(bump.outputs['Normal'],node.inputs['Normal'])
    elif kind=='noise':
        tex=nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=1.6
        line=nodes.new('ShaderNodeValToRGB')
        line.color_ramp.elements[0].color=colors[0];line.color_ramp.elements[1].color=colors[1]
        link(geo.outputs['Position'],tex.inputs['Vector']);link(tex.outputs['Fac'],line.inputs[0]);link(line.outputs[0],node.inputs['Base Color'])
    return mat
Floor=StageMaterial("Studio outside | warm grey sett","slabs",((.29,.271,.237,1),(.225,.216,.20,1),(.143,.13,.117,1)))
TownFoot=StageMaterial("Stage | cut limestone flag","slabs",((.316,.286,.24,1),(.264,.245,.21,1),(.16,.143,.126,1)))
Road=StageMaterial("Stage | paved carriageway","noise",((.062,.062,.060,1),(.102,.102,.097,1)))
Grass=StageMaterial("Stage | green nature substrate","noise",((.149,.215,.091,1),(.225,.262,.111,1)))
Bright=StageMaterial("Stage | limestone road line","solid",((.75,.725,.68,1),))
Grey=StageMaterial("Stage | broached kerb","solid",((.36,.355,.333,1),))
def plane(name,pts,z,mat):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([(x,y,z) for x,y in pts],[],[tuple(range(len(pts)))])
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(name,mesh); S.collection.objects.link(obj)
    return obj
def rect(name,x0,z0,x1,z1,y,mat):
    return plane(name,[(x0,z0),(x1,z0),(x1,z1),(x0,z1)],y,mat)
stage=rect('Study floor only',-110,-85,110,85,-.004,Floor)
camera((4.69,-13.6,2.86),(-.08,.40,2.138),41)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'MestskeDetaily.blend'),compress=True)
if 'preview' in sys.argv:
    render('FurnitureLineup',(1570,972),(3.42,-14.169,2.87),(-.31,.24,2.123),45.2)
    render('Finishes',(1580,840),(3.21,-4.40,1.25),(2.36,.206,.49),43,12)

if 'stage' in sys.argv:
    # Plain, accurately placed Blender comparison. Does not ship buildings or ground again.
    sys.path.insert(0,str(ROOT))
    from pinned_town import load_town,pinned
    stage.hide_render=True
    for o in catalog.values():o.hide_render=True
    town=load_town()
    folder=ROOT/'stage-cache';folder.mkdir(exist_ok=True)
    target=folder/'MW_Architecture.png'
    if not target.is_file():shutil.copy2(OUT/'MW_Architecture.png',target)
    ctx={}
    for b in town:
        if b.asset not in ctx:
            f=folder/(b.asset+'.fbx')
            f.write_bytes(pinned('Assets/Resources/MyWorld/Buildings/'+b.asset+'.fbx'))
            old=set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(f),use_image_search=False)
            ob=next(o for o in set(bpy.data.objects)-old if o.type=='MESH')
            for i,slot in enumerate(ob.material_slots):
                slot.material=MATS[int('Glass' in slot.name)]
            ob.hide_render=True
            ctx[b.asset]=(ob,ob.matrix_world.copy())
        src,mesh_transform=ctx[b.asset]
        obj=src.copy(); S.collection.objects.link(obj)
        obj.hide_render=False;obj.name='Pinned 460d5c1 / '+b.asset+' / '+str(b.z)
        obj.matrix_world=Matrix.Translation((b.x,b.z,0)) @ Matrix.Rotation(-radians(b.yaw),4,'Z') @ mesh_transform
    rect('Stage turf, only for a quick composition',-155,-61,155,87,-.047,Grass)
    rect('Stage road strip, not topology',-3.4,-45,3.4,61,-.006,Road)
    for s in (-1,1):
        a,b=sorted((s*3.4,s*3.58));rect('Stage kerb',a,-45,b,61,-.005,Grey)
        a,b=sorted((s*3.58,s*5.8));rect('Stage roadside pavement',a,-45,b,61,-.004,TownFoot)
        a,b=sorted((s*3.162,s*3.259));rect('Stage white edge',a,-45,b,61,-.003,Bright)
    for zz in range(-42,57,6):
        rect('Stage dashed centre stripe',-.054,zz,.054,zz+2.55,-.003,Bright)
    for b in town:
        if not b.width:continue
        plane('Pinned apron outline',b.apron(),-.006 if b.on_square else -.012,Floor if b.on_square else TownFoot)
    rect('Town square setts',-37,-3,-5.8,27,-.004,Floor)
    rect('Town square street edge',-5.96,-3,-5.8,27,-.003,Grey)
    dressed=[]
    for f in layout:
        src=catalog[f['asset']]
        o=src.copy();S.collection.objects.link(o)
        o.hide_render=False;o.name='Candidate / '+f['id']
        o.location=(f['x'],f['z'],0)
        o.rotation_euler.z=-radians(f['yaw'])
        dressed.append(o)
    lens=36/(2*(1440/810)*math.tan(radians(61/2)))
    square=((-7.30,6.30,2.12),(-26.90,15.2,1.85))
    bakery=((4.12,-17,2.19),(-8.1,-8.60,1.43))
    for o in dressed:o.hide_render=True
    render('SquareBaselineBlender',(1440,810),*square,lens)
    for o in dressed:o.hide_render=False
    render('SquareStudyBlender',(1440,810),*square,lens)
    render('BakeryStudyBlender',(1440,810),*bakery,lens)
    render('PumpRimBlender',(1440,810),(-21.75,16.477,1.692),(-32.999,20.33,1.52),27)
