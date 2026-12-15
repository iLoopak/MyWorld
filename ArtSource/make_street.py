"""MyWorld | Podlesí street kit. Original geometry, atlas, signs. Blender 4.5+.
Run: Blender -b --factory-startup --python-exit-code 1 -P make_street.py [-- preview]
Outputs deterministic meshes at ground-centre, Blender facade -Y, FBX Y-up.
"""
import bpy
import math, sys, os, random, json, struct, zlib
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
S.cycles.device='CPU'; S.cycles.samples=8; S.cycles.use_denoising=True
S.cycles.max_bounces=3; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=1
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
S.render.resolution_x=1728; S.render.resolution_y=900; S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGB'
S.render.threads_mode='FIXED'; S.render.threads=4
S.world=bpy.data.worlds.new('Studio sky'); S.world.use_nodes=True
S.world.node_tree.nodes.get('Background').inputs[0].default_value=(.51,.693,.94,1)
S.world.node_tree.nodes.get('Background').inputs[1].default_value=1.04
# The atlas is in sRGB; reserve 10px perimeter around every swatch (mip padding).
A=2048
atlas=np.zeros((A,A,3),np.uint8)
tiles={}; rv=np.random.default_rng(814533)
def rgb(h): return np.array([int(h[i:i+2],16) for i in [0,2,4]],float)
def block(tag,x,y,dx,dy,col,kind='',pad=10):
    x*=128;y*=128; w=dx*128;h=dy*128
    tiles[tag]=((x+pad)/A,1-(y+h-pad)/A,(w-2*pad)/A,(h-2*pad)/A)
    YY,XX=np.indices((h,w))
    U=(XX-pad)/(w-2*pad); V=(YY-pad)/(h-2*pad)
    def noise(px,py=None):
        ys=max(1,int(math.ceil(h/(py or px)))); xs=max(1,int(math.ceil(w/px)))
        q=rv.normal(0,1,(ys+1,xs+1))
        tx=np.linspace(0,xs,w,endpoint=False); ty=np.linspace(0,ys,h,endpoint=False)
        ix=tx.astype(int); iy=ty.astype(int)
        fx=tx-ix; fx=fx*fx*(3-2*fx)
        fy=(ty-iy).reshape(-1,1); fy=fy*fy*(3-2*fy)
        hrow=q[:,ix]*(1-fx)+q[:,ix+1]*fx
        return hrow[iy,:]*(1-fy)+hrow[iy+1,:]*fy
    grain=rv.normal(0,1,(h,w))
    v=1+0.022*grain+0.012*noise(7)
    if kind=='plaster':
        v+=0.025*noise(88)+0.014*noise(26)+.017*noise(2.2)
        v-=.15*np.exp(-np.maximum(0,1-V)*14)*(.82+.26*noise(16,54))
        v-=.078*np.exp(-np.maximum(0,V)*12)*(.9+.16*noise(24,56))
        v-=.12*np.maximum(0,1-(1.0-V)*5+.19*noise(26)-.46)*np.maximum(0,noise(15,27))
        v+=.025*np.tanh(2.0*noise(6,18))
    elif kind in ('roof','stone','brick','slate'):
        count,rows={'stone':(12,4),'brick':(19,12),'roof':(66,21),'slate':(58,21)}[kind]
        X=U*count; Y=V*rows
        i=np.floor(Y).astype(int); X+=(i%2)*.5
        j=np.floor(X).astype(int)
        fx=X-j;fy=Y-i
        v+=rv.normal(0,.067,(rows+16,count+16))[i,j]
        if kind in ('roof','slate'):
            v+=.065*np.cos((fx-.18)*2*pi)-.24*np.exp(-fy*9)+.06*fy
            v-=.29*(fx<.064)+.26*(fy<.052)
            v+=.135*((fy>.92)&(fy<.97))
        else:
            seam=(fx<.028+.009*noise(4))|(fy<.064+.017*noise(5))
            v+=.05*noise(6)-.12*np.exp(-fy*12)+.07*np.exp((fy-1)*11)
            v[seam]=(.67 if kind=='stone' else 1.28)+.05*grain[seam]
    elif kind=='grain':
        v+=.055*noise(30,2)+.048*noise(9,.93)+.036*noise(61,10)
    elif kind=='glass':
        v+=.34*np.cos(np.clip(V,0,1)*pi)-.18*np.cos(1.7*U*pi)
        v+=.025*noise(9)-.035*noise(28,85)
        # muted reflection of rooflines, with curtains set behind the glass
        v+=.16*(V<.48+.07*np.cos(5*U)+.05*np.sin(10*U)-.08*(U>.7))
        v+=.08*np.sin(U*66)*((U<.23)|(U>.8))
        v-=.23*np.exp(-np.maximum(0,V)*36)
        v-=.17*np.exp(-np.maximum(0,1-V)*29)
    elif kind=='linen':
        v+=.024*np.cos(U*21*pi)+.013*np.sin(V*108*pi)+.044*noise(13,30)
    p=v[:,:,None]*rgb(col)
    atlas[y:y+h,x:x+w]=np.clip(p,0,255).astype(np.uint8)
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
def png(path,ar):
    def pack(k,b):return struct.pack('!I',len(b))+k+b+struct.pack('!I',zlib.crc32(k+b)&0xffffffff)
    h,w,c=ar.shape
    body=b''.join(b'\x00'+row.tobytes() for row in ar)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+pack(b'IHDR',struct.pack('!IIBBBBB',w,h,8,2,0,0,0))+pack(b'IDAT',zlib.compress(body,5))+pack(b'IEND',b''))
png(OUT/'MW_Architecture.png',atlas)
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
def awning(x,z,w,key='pine',length=.86,offset=.20):
    n=int(round(w/.226))|1
    vertical=.346; step=w/n; long=hypot(length,vertical)
    for i in range(n):
        a=x+step*(i+.5-n*.5)
        mat=key if i%2==0 else 'fabric'
        box(a,-offset-length*.5,z-vertical*.5,step+.00025,long,.033,mat,Matrix.Rotation(atan2(vertical,length),3,'X'))
        # Front valance and folded returns.
        y=-offset-length
        pt=[(a-step*.5,y,z-vertical+.019),(a-step*.5,y,z-vertical-.128),
            (a-step*.29,y,z-vertical-.17),(a+step*.29,y,z-vertical-.17),
            (a+step*.5,y,z-vertical-.128),(a+step*.5,y,z-vertical+.019)]
        G.part(pt,[(0,1,2,3,4,5)],mat)
    for s in (-1,1):
        a=x+s*(w*.5-.046)
        rod((a,-offset+.035,z-.84),(a,-offset-length+.035,z-.375),.019,'iron')
    rod((x-w*.5,-offset,z),(x+w*.5,-offset,z),.055,'iron')
def door(x,w,h,mat='pine',arched=False):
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
def flourish(x,z,sign,kind,key):
    # Small corner motifs are part of the lettering, not new structural signs.
    def face(points,mat=key):
        p=[(x+sign*px,-.294,z+pz) for px,pz in points]
        G.part(p,[tuple(range(len(p))) if sign==1 else tuple(reversed(range(len(p))))],mat)
    if kind=='inn':
        face([(-.355,-.006),(.31,-.014),(.31,.014),(-.355,.006)])
        face([(.326,0),(.392,-.051),(.463,0),(.392,.051)])
        face([(.185,.023),(.261,.023),(.273,.057)])
        face([(.185,-.023),(.273,-.057),(.261,-.023)])
    elif kind=='grain':
        face([(-.481,-.042),(.463,.011),(.468,.029),(-.469,-.022)])
        for k in range(5):
            q=-.111+.111*k; b=-.012+.056*q
            face([(q,b+.009),(q+.066,b+.021),(q+.141,b+.098),(q+.063,b+.076)])
            face([(q,b-.013),(q+.072,b-.069),(q+.151,b-.072),(q+.063,b-.019)])
        face([(.427,.017),(.493,-.006),(.619,.032),(.534,.059)])
def plaque(x,z,w,h,mat,letters,ink='cream'):
    box(x,-.184,z,w,.178,h,mat)
    for i in (-1,1):
        box(x,-.277,z+i*(h*.5-.04),w-.094,.018,.019,ink)
        box(x+i*(w*.5-.05),-.277,z,.019,.018,h-.08,ink)
    if letters in {'HOSTINEC','U JELENA'}:
        text(letters,x,-.298,z,2.978,.301,ink,1.067,'Georgia Bold.ttf',1.117)
        for side in (-1,1):flourish(x+side*1.871,z,side,'inn',ink)
    elif letters=='PEKÁRNA':
        text('Pekárna',x,-.298,z,2.575,.354,ink,1.026,'Trebuchet MS Bold Italic.ttf',1.213)
        for side in (-1,1):flourish(x+side*1.676,z,side,'grain',ink)
    else:
        text(letters,x,-.298,z,3.54,.314,ink,1.111,'Verdana.ttf',1.04)
def bracket(x,z,material='forest'):
    # Projecting enamel sign with a stylised set of golden antlers, legible in profile.
    for a,b in [((x,-.045,z),(x,-1.03,z)),((x,-.045,z-.38),(x,-.485,z))]:
        rod(a,b,.027,'iron')
    for y in (-.52,-.884):
        rod((x,y,z),(x,y,z-.287),.014,'brass')
    rod((x-.049,-.702,z-.473),(x+.049,-.702,z-.473),.36,'gilt',24)
    for s in (-1,1):
        rod((x+s*.047,-.702,z-.473),(x+s*.062,-.702,z-.473),.332,material,24)
        xx=x+s*.066; yy=-.702; zz=z-.49
        for sign in (-1,1):
            for a,b in [((0,-.165),(.153,.026)),((.153,.026),(.183,.191)),((.15,.02),(.076,.124)),((.077,-.064),(.043,.027)),((.156,.084),(.25,.125))]:
                rod((xx,yy+sign*a[0],zz+a[1]),(xx,yy+sign*b[0],zz+b[1]),.0165,'gilt',5)

def chalkboard(x):
    box(x,-.484,.591,.696,.072,.907,'oak')
    box(x,-.529,.587,.616,.026,.813,'iron')
    for s in (-1,1):
        a=x+.322*s
        box(a,-.485,.539,.051,.081,1.078,'umber')
        beam((a,-.219,.02),(a,-.47,.986),.051,.045,'umber')
        box(a,-.361,.217,.015,.254,.017,'brass')
    rod((x-.365,-.473,1.043),(x+.365,-.473,1.043),.021,'brass')
    text('MENU',x,-.545,.825,.432,.126,'cream',1.22)
    for i in range(5):
        row=.685-i*.088
        box(x-.094,-.547,row,.264+i%3*.033,.008,.013,'paper')
        box(x+.175,-.547,row,.103,.008,.012,'gilt')
    box(x,-.547,.282,.363,.008,.009,'paper')

def hostinec():
    w=16; d=10; h=7.12
    box(0,0,h*.5,w,d,h,'honey')
    box(0,0,.273,w+.11,d+.11,.546,'stone')
    box(0,0,.567,w+.23,d+.227,.087,'stoneCap')
    box(0,0,3.636,w+.256,d+.262,.192,'cream')
    box(0,0,3.77,w+.345,d+.345,.069,'stoneCap')
    cornice(w,d,h)
    roof(w,d,h,3.58,'roof',2.92)
    chimney(-4.52,.62,9.43,2.033);chimney(3.8,.61,9.72,1.591)
    for x in (-3.88,3.88):dormer(x,-4.43,7.654)
    G.frame((0,-d*.5,0))
    for sign in (-1,1):
        for i in range(8):
            box(sign*(w*.5-.235),-.07,.77+i*.368,.56 if i%2 else .812,.174,.342,'cream')
        box(sign*(w*.5-.212),-.055,5.47,.495,.12,3.45,'cream')
        for x in (3.4,6.12):
            window(sign*x,.735,1.805,1.958,'cream','forest','c')
            awning(sign*x,2.978,2.25)
        for x in (1.22,3.67,6.12):
            window(sign*x,4.412,1.244,1.797,'cream','pine','pb' if x!=1.22 else 'pc')
        lamp(sign*1.382,2.511)
        downpipe(sign*7.68,-.207,h)
        pot(sign*1.65,-.436,0,.96 if sign==1 else 1.119)
    door(0,1.70,2.144,'cedar',True)
    enamel(-1.39,1.945,'27');bracket(7.191,3.453);chalkboard(-2.218)
    # Inn gallery above the entrance: painted doors, iron balusters, smooth cap.
    box(0,-.619,4.091,4.371,1.31,.172,'cream')
    box(0,-.673,4.183,4.462,1.269,.066,'stoneCap')
    for s in (-1,1):
        beam((s*1.792,-.111,3.294),(s*1.792,-.933,4.074),.136,.129,'cedar')
        box(s*2.114,-.71,5.079,.066,1.153,.071,'iron')
        for j in range(7):
            box(s*2.114,-.273-j*.166,4.626,.031,.034,.902,'iron')
    for n in range(29):
        x=-2.11+4.22*n/28
        box(x,-1.233,4.657,.033,.039,.85,'iron')
        if n%4==0:bead(x,-1.233,4.756,.045,.045,.084,'brass',5,2)
    for z in (4.303,4.986,5.083):box(0,-1.233,z,4.325,.069,.056,'iron')
    for x in (-1.6,1.6):planter(x,-1.31,4.77,.86,.206)
    # Commercial lettering in two parts with everyday Czech cabochons and brass anchors.
    plaque(-4.768,3.284,5.303,.523,'pine','HOSTINEC','gilt')
    plaque(4.768,3.284,5.303,.523,'pine','U JELENA','gilt')
    for i in (-1,1):
        G.frame((i*w*.5,0,0),i*pi*.5)
        for x in (-3.18,0,3.18):
            window(x,4.412,1.235,1.793,'cream','pine','p' if x else 'pb')
            window(x,.821,1.191,1.733,'cream','pine','s')
        downpipe(4.544*i,-.192,h)
    G.frame((0,d*.5,0),pi)
    for x in (-6.14,-3.66,-1.23,1.23,3.66,6.14):
        window(x,4.412,1.245,1.8,'cream','forest','p')
        if abs(x)>2:window(x,.887,1.246,1.681,'cream','pine')
    door(0,1.44,2.223,'umber')
    G.frame(v0)

def storefront(x,w,sill,h,wood,kind):
    z=sill+h*.5
    box(x,-.116,z,w+.137,.232,h+.264,wood)
    box(x,-.243,z,w-.054,.055,h-.024,'shadow')
    panel(x,-.274,z,w-.145,h-.077,'glass3' if kind=='bread' else 'glass0')
    box(x,-.235,sill-.067,w+.212,.329,.123,'stoneCap')
    box(x,-.245,sill+h+.029,w+.18,.291,.092,wood)
    for zz in (sill+.277,sill+.654):
        box(x,-.303,zz-.025,w-.157,.094,.058,'oak' if kind=='bread' else 'tin')
        if kind=='bread':
            n=max(3,int(w/.302))
            for ix in range(n):
                xx=x+(ix-(n-1)*.5)*(w-.352)/n
                if ix%4==0:
                    bead(xx,-.298,zz+.121,.071,.04,.161,'bun',6,3,.532)
                else:
                    bead(xx,-.297,zz+.064,.115,.049,.071,'dough' if ix%2 else 'bun',7,3)
        else:
            n=max(3,int(w/.228));paints=['cream','rose','sea','paper','bottle','gilt']
            for ix in range(n):
                xx=x+(ix-(n-1)*.5)*(w-.311)/n
                tall=R.uniform(.117,.244); k=R.choice(paints)
                box(xx,-.307,zz+tall*.5,.109,.075,tall,k)
                if ix%2==0:box(xx,-.307,zz+tall,.068,.07,.046,'charcoal')
    for a in (-1,1):
        box(x+a*(w*.5-.021),-.355,z,.081,.082,h,wood)
    box(x,-.353,z,w*.021,.091,h-.068,wood)
    box(x,-.35,z+h*.285,w-.076,.082,.077,wood)
    box(x,-.346,z-h*.356,w-.076,.07,.046,wood)

def pekarna():
    w=10;d=9;h=6.474
    box(0,0,h*.5,w,d,h,'ivory')
    box(0,0,.227,w+.112,d+.112,.454,'stone')
    box(0,0,.483,w+.18,d+.18,.073,'stoneCap')
    box(0,0,3.234,w+.225,d+.224,.153,'umber')
    box(0,0,3.352,w+.31,d+.31,.078,'cream')
    cornice(w,d,h)
    G.frame(v0,pi*.5)
    roof(d,w,h,4.167,'roof',0)
    G.frame(v0)
    chimney(-1.28,1.72,8.976,2.225)
    G.frame((0,-d*.5,0))
    for s in (-1,1):
        storefront(s*2.864,3.321,.524,1.964,'cocoa','bread')
        awning(s*2.864,2.679,3.477,'cocoa',.785,.274)
        window(3.115*s,3.998,1.265,1.653,'cream','cedar','sbp')
        downpipe(4.815*s,-.186,h)
        lamp(1.034*s,2.061)
        pot(1.169*s,-.461,0,.873)
    window(0,3.998,1.365,1.653,'cream','cedar','pcb')
    door(0,1.291,2.299,'cocoa')
    plaque(0,2.915,5.551,.517,'cocoa','PEKÁRNA','cream')
    enamel(-1.019,1.584,'28')
    # Czech gable: recessed boarded infill and open shaded loft lights.
    base=6.566; high=10.347
    G.part([(-4.93,-.041,base),(4.93,-.041,base),(0,-.041,high)],[(0,1,2)],'oak')
    for i in range(-19,20):
        x=i*.25; hh=3.73*(1-abs(x)/4.927)
        box(x,-.065,base+hh*.5,.041,.046,hh,'umber')
    for s in (-1,1):
        window(.872*s,6.993,.881,1.212,'cream','cedar','',-.107)
        beam((0,-.115,10.367),(s*4.98,-.115,6.536),.183,.147,'cedar')
    box(0,-.134,6.593,9.822,.189,.173,'cedar')
    rod((0,-.062,9.272),(0,-.188,9.272),.343,'cream',16)
    rod((0,-.192,9.272),(0,-.203,9.272),.254,'shadow',16)
    for i in (-1,0,1):box(0,-.206,9.27+i*.107,.361,.057,.048,'cedar')
    for s in (-1,1):
        G.frame((s*w*.5,0,0),s*pi*.5)
        for x in (-2.875,0,2.875):
            window(x,3.998,1.26,1.656,'cream','cedar','b' if x==0 else '')
            window(x,.884,1.194,1.565,'cream','cedar')
    G.frame((0,d*.5,0),pi)
    for x in (-3.109,0,3.109):
        window(x,3.998,1.242,1.652,'cream','cedar')
        if x:window(x,.908,1.253,1.562,'cream','cedar')
    door(0,1.214,2.216,'cedar')
    window(0,7.224,1.285,1.344,'cream','cedar')
    G.frame(v0)

def drogerie():
    w=11;d=9;h=9.52
    box(0,0,h*.5,w,d,h,'sage')
    box(0,0,.271,w+.116,d+.121,.542,'stone')
    box(0,0,.591,w+.161,d+.161,.088,'stoneCap')
    for z in (3.451,6.309):
        box(0,0,z,w+.221,d+.221,.143,'cream')
        box(0,0,z+.086,w+.276,d+.276,.045,'stoneCap')
    cornice(w,d,h)
    roof(w,d,h,2.512,'slate',3.24)
    chimney(3.71,.718,10.117,1.88)
    G.frame((0,-d*.5,0))
    # Three-storey interwar chemist's shop. Recessed jade frames, gilt sign,
    # narrow fluted middle bay and a stepped gable above the main cornice.
    box(0,-.213,6.553,3.273,.466,6.328,'ivory')
    for z,wid in [(9.62,3.623),(9.822,3.14),(10.036,2.608)]:
        box(0,-.202,z,wid,.552,.222,'cream')
    box(0,-.206,10.168,2.731,.618,.061,'zinc')
    for k in (-1,1):
        for dx in (.007,.14,.278):box(k*(1.243+dx),-.459,6.696,.074,.108,5.862,'cream')
        box(k*5.25,-.086,6.28,.473,.173,5.869,'cream')
        box(k*5.233,-.151,1.696,.506,.314,3.355,'teal')
        downpipe(k*4.906,-.166,h)
        for z in (3.993,6.856):
            window(k*3.322,z,1.819,1.77,'cream','chalk','c')
        storefront(k*3.055,3.642,.66,2.047,'teal','care')
        lamp(4.823*k,2.421)
    for z in (3.997,6.849):
        window(0,z,1.885,1.766,'cream','sea','c',-.454)
        for x in (0,-.59,.59):box(x,-.463,z-.312,.357,.083,.194,'stoneCap')
    door(0,1.758,2.416,'teal')
    box(0,-.293,2.642,2.566,.544,.12,'iron')
    plaque(0,3.029,9.774,.625,'teal','DROGERIE','gilt')
    prev=G.t
    G.t=prev@Matrix.Translation((0,-.196,0))
    enamel(-5.224,1.898,'29')
    G.t=prev
    for s in (-1,1):
        G.frame((s*w*.5,0,0),s*pi*.5)
        for x in (-2.88,0,2.88):
            for z in (3.999,6.856):window(x,z,1.516,1.77,'cream','chalk','c' if x==0 else '')
            window(x,.884,1.515,1.864,'cream','teal')
    G.frame((0,d*.5,0),pi)
    for x in (-4.21,-1.38,1.38,4.21):
        for z in (3.999,6.856):window(x,z,1.505,1.77,'cream','chalk')
        if abs(x)>2:window(x,.931,1.44,1.798,'cream','teal')
    door(0,1.541,2.32,'teal')
    G.frame(v0)

def dum():
    """Unbranded detached home: low eaves, hip roof, raised timber attic and deep porch."""
    w=10; d=9; h=4.37
    box(0,0,h*.5,w,d,h,'ivory')
    box(0,0,.331,w+.11,d+.11,.662,'stone')
    box(0,0,.697,w+.22,d+.22,.094,'stoneCap')
    cornice(w,d,h)
    roof(w,d,h,4.22,'roof',2.21)
    chimney(1.777,1.04,7.127,1.927)
    for x in (-2.32,2.32):dormer(x,-3.627,5.384,'ivory')
    G.frame((0,-d*.5,0))
    for sign in (-1,1):
        for j in range(8):
            box(sign*(w*.5-.172),-.067,1.003+j*.38,.478 if j%2 else .65,.144,.33,'stoneCap')
        window(sign*2.824,1.089,1.51,1.811,'cream','pine','sbp' if sign==1 else 'sc')
        downpipe(sign*4.721,-.186,h)
    door(0,1.296,2.378,'cedar')
    lamp(-1.031,2.011)
    pot(1.156,-.592,0,1.034)
    # Slate canopy with timber knee braces and front bargeboard.
    r=1.332; deep=1.07; spring=2.723; rise=.586
    G.part([(-r,-deep,spring),(r,-deep,spring),(0,-deep,spring+rise)],[(0,1,2)],'oak')
    for s in (-1,1):
        xy=s*1.126
        box(xy,-.129,2.46,.104,.198,.72,'cedar')
        box(xy,-.554,2.697,.112,1.13,.124,'cedar')
        beam((xy,-.211,2.216),(xy,-.844,2.658),.098,.097,'umber')
        box(s*r,-.561,spring,.079,1.209,.103,'cedar')
        beam((s*r,-1.109,spring),(0,-1.109,spring+rise),.072,.081,'cedar')
        p=[(s*r,-1.149,spring+.026),(s*r,.007,spring+.026),(0,.007,spring+rise+.026),(0,-1.149,spring+rise+.026)]
        G.part(p,[(0,1,2,3) if s==1 else (3,2,1,0)],'charcoal')
    for s in (-1,1):
        G.frame((s*w*.5,0,0),s*pi*.5)
        for x in (-2.806,0,2.806):window(x,1.112,1.284,1.792,'cream','pine','pc' if x else 'pb')
    G.frame((0,d*.5,0),pi)
    for x in (-3.119,0,3.119):
        window(x,1.111,1.405,1.812,'cream','pine','s' if x else 'pc')
    for s in (-1,1):downpipe(s*4.719,-.186,h)
    G.frame(v0)

scene_assets=[]
metrics={}
for name,build,pos,foot in [('Hostinec',hostinec,0,(16,10)),('Pekarna',pekarna,-14.35,(10,9)),('Drogerie',drogerie,14.82,(11,9)),('Dum',dum,27.01,(10,9))]:
    G=Sketch(name); build(); obj=G.make()
    v=np.asarray(G.v); uv=np.asarray(G.uv)
    assert np.isfinite(v).all() and uv.min()>0 and uv.max()<1
    assert abs(v[:,2].min())<.005,(name,v.min(0),v[np.argmin(v[:,2])])
    mesh=obj.data
    mesh.calc_loop_triangles()
    metrics[name]={'footprint':foot,'blenderMin':v.min(0).round(4).tolist(),'blenderMax':v.max(0).round(4).tolist(),'tris':len(mesh.loop_triangles),'verts':len(mesh.vertices),'materials':[m.name for m in mesh.materials]}
    print('Model',name,metrics[name],flush=True)
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        bake_space_transform=True,mesh_smooth_type='OFF',use_triangles=True,add_leaf_bones=False,bake_anim=False,path_mode='RELATIVE')
    obj.select_set(False)
    obj.location=(pos,0 if not pos else -.5,0)
    scene_assets.append(obj)
(ROOT/'street-stats.json').write_text(json.dumps(metrics,indent=2))
# Single-source portable art reference: pack original atlas, studio lighting, ground,
# useful camera composition. The stage and lights are deliberately outside FBX.
im.pack()
bpy.ops.object.light_add(type='SUN',location=(10,-16,18))
sun=bpy.context.object;sun.name='Late afternoon | study';sun.data.energy=3.7
sun.data.angle=math.radians(3.2);sun.data.color=(1,.855,.682)
sun.rotation_euler=Vec((-.59,.576,-.82)).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.015))
stage=bpy.context.object;stage.name='Preview floor (not exported)'
floor=bpy.data.materials.new('Studio');floor.use_nodes=True
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.216,.198,.177,1)
stage.data.materials.append(floor)
bpy.ops.object.camera_add(location=(15,-37,10))
cam=bpy.context.object; cam.name='Podlesi | street elevation';S.camera=cam
def camera(loc,at,lens):
    cam.location=loc
    cam.rotation_euler=(Vec(at)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
camera((15,-54,11.38),(7.7,-.7,5.185),31.37)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Podlesi.blend'),compress=True)
if 'signs' in sys.argv:
    S.render.resolution_x=1492;S.render.resolution_y=368;S.cycles.samples=6
    for name,x,z,depth in [('U_Jelena',0,3.13,16.3),('Pekarna',-14.35,2.889,9.3),('Drogerie',14.82,3.11,11.31)]:
        camera((x,-5-depth,z+.122),(x,-5,z),35)
        S.render.filepath=str(ROOT/(name+'.png'));bpy.ops.render.render(write_still=True)
if 'house' in sys.argv:
    camera((20.043,-18.956,4.418),(27,-2.31,3.965),37.7)
    S.render.resolution_x=1056;S.render.resolution_y=667;S.cycles.samples=6
    S.render.filepath=str(ROOT/'Dum.png'); bpy.ops.render.render(write_still=True)
if 'preview' in sys.argv:
    S.render.resolution_x=1728;S.render.resolution_y=900;S.cycles.samples=8
    camera((11,-42,10.17),(1.54,-.7,5.13),32.18)
    scene_assets[-1].hide_render=True
    S.render.filepath=str(ROOT/'Street.png')
    bpy.ops.render.render(write_still=True)
    camera((-9,-19.5,2.52),(-.58,-4.43,4.45),32.7)
    S.render.resolution_x=1440;S.render.resolution_y=920
    S.render.filepath=str(ROOT/'Inn.png')
    bpy.ops.render.render(write_still=True)
