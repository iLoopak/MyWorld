"""MyWorld • first foothills / native Blender authoring. No third-party data or textures.
Run with: Blender --background --factory-startup --python bake_nature.py [-- preview]
Outputs editable MyWorldNature.blend and Resources/MyWorldNature.bytes next to this file.
"""
import bpy, math, random, struct, os, sys
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi
D = Path(__file__).resolve().parent
root = D / "Resources"; root.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
vec=Vector
T=2*pi
up=vec((0,0,1))
def direction(angle): return vec((cos(angle),sin(angle),0))
def saturate(k): return max(0.,min(1.,k))
# sRGB shade ramps. UVs interpolate shade while hue remains constant across each triangle.
ramps=[
    ("Vlhká kůra","2b271f","95765a"), ("Stříbrná bříza","555752","e3d6b8"),
    ("Smrk stinný","14281e","73915d"), ("Smrk stříbrný","1d2b24","708663"),
    ("Jedle","1b2b1f","8da054"), ("Borovice suchá","22302a","96aa57"),
    ("Buk","1e3426","9fba64"), ("Lípa","2e4026","bbc65c"), ("Bříza","374724","a6b04c"),
    ("Javor","504423","dcc35c"), ("Ostružiní","1c3323","92ad47"),
    ("Ostřice","37402a","c0be68"), ("Čedič","3f4240","a9ad9f"),
    ("Mech","26321d","859452"), ("Řebříček","928564","ffecc5"),
    ("Suché dřevo","63442d","d7a464")]
def color(k,v):
    a=bytes.fromhex(ramps[k][1]); b=bytes.fromhex(ramps[k][2]); t=saturate(v)
    return bytes(round(a[i]*(1-t)+b[i]*t) for i in range(3))
def linear(b): return b/3294.6 if b<=10 else ((b/255.+.055)/1.055)**2.4
mat=bpy.data.materials.new('MyWorld | les a remízky'); mat.use_nodes=True
nodes=mat.node_tree.nodes
att=nodes.new("ShaderNodeVertexColor"); att.layer_name="Tón"
bs=nodes.get("Principled BSDF")
mat.node_tree.links.new(att.outputs["Color"],bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value=.94
bs.inputs["Specular IOR Level"].default_value=.16
models=[]
class Form:
    def __init__(self):
        self.p=[]; self.f=[]; self.tint=[]
    def add(self,p,k,v):
        self.p.append(tuple(p)); self.tint.append((k,saturate(v))); return len(self.p)-1
    def face(self,*idx): self.f.append(idx)
    def bands(self,first,last):
        n=len(first)
        for i in range(n):
            j=(i+1)%n; self.face(first[i],first[j],last[j],last[i])
    def pole(self,start,end,sw,ew,k,n=5,shade=.42):
        w=(end-start).normalized()
        a=(w.cross(up) if abs(w.z)<.95 else w.cross(vec((1,0,0)))).normalized(); b=w.cross(a)
        lo=[]; hi=[]
        for i in range(n):
            ray=a*cos(i*T/n)+b*sin(i*T/n)
            v=shade+.09*sin(i*7.93)
            lo.append(self.add(start+ray*sw,k,v-.12))
            hi.append(self.add(end+ray*ew,k,v+.12))
        self.bands(lo,hi); self.face(*hi)
    def crown(self,centre,rad,k,shade,rng,n=7,cuts=3):
        # Elliptical intersecting lobes; non-coplanar scalloped rims and a half-step twist.
        rx,ry,rz=rad; ang=rng.uniform(0,T)
        top=self.add(centre+up*rz,k,shade+.38)
        bottom=self.add(centre-up*.85*rz,k,shade-.41)
        for j in range(cuts):
            z=-1.+(2.*j+2)/(cuts+1); scale=math.sqrt(max(0,1-z*z))*1.12
            ring=[]
            for i in range(n):
                theta=ang+T*(i+.33*j+rng.uniform(-.19,.19))/n
                rr=rng.uniform(.78,1.19)*scale
                v=vec((rx*rr*cos(theta),ry*rr*sin(theta),rz*(z+rng.uniform(-.20,.20))))
                ring.append(self.add(centre+v,k,shade+.34*v.z/rz+rng.uniform(-.12,.12)))
            if j: self.bands(prior,ring)
            else:
                for i in range(n): self.face(bottom,ring[(i+1)%n],ring[i])
            prior=ring
        for i in range(n): self.face(ring[i],ring[(i+1)%n],top)
    def shoot(self,p,t,l,w,d,sag,k,shade,rng,detail):
        # Linear primary branch. Left/right lateral sprays project below the main
        # plane, alternating in height and length rather than repeating ring wedges.
        sway=rng.uniform(-.16,.16)
        a=direction(t); b=direction(t+pi*.5)
        def spine(u):
            return p+a*(l*u)+b*(l*sway*u*u)+up*(-sag*(.75*u+.39*sin(pi*u))+.18*d*u**5)
        first=self.add(p,k,shade-.22)
        end=self.add(spine(1),k,shade+.21)
        n=4 if detail else 3
        for j in range(3 if detail else 1):
            u=[.24,.49,.79][j] if detail else .43
            ring=[]
            centre=spine(u)
            for i in range(n):
                ph=i*T/n+(0 if detail else pi/2)
                dr=rng.uniform(.78,1.15)*[.64,.92,.57][j] if detail else 1
                q=centre+b*(w*cos(ph)*dr)+up*(d*(sin(ph)-.19*abs(cos(ph)))*dr)+a*l*rng.uniform(-.045,.045)
                ring.append(self.add(q,k,shade+.22*sin(ph)-.09+.10*u+rng.uniform(-.08,.08)))
            if j: self.bands(prior,ring)
            else:
                for i in range(n): self.face(first,ring[(i+1)%n],ring[i])
            prior=ring
        for i in range(n):self.face(ring[i],ring[(i+1)%n],end)
        # A downward comb of air-separated branchlets with a few outside flicks.
        for m in (-1,1):
            cnt=(4 if l>1.3 else 3) if detail else 1
            for j in range(cnt):
                u=(j+.42+rng.uniform(-.12,.12))/cnt*.7+.125
                q=spine(u)+m*b*w*.29
                span=(1-u*.68)*rng.uniform(.72,1.16)
                v=(a*(l*.245)+b*m*w*1.78)*span
                tip=q+v-up*(d*rng.uniform(.85,2.36)*span)
                left=(v.cross(up)).normalized()
                rad=(.33*d+.19*w)*span
                clr=shade+rng.uniform(-.12,.07)
                start=self.add(q-up*d*.24,k,clr-.20)
                low=self.add(q+v*.45-up*d*.65,k,clr-.25)
                high=self.add(q+v*.58+up*d*.28,k,clr+.20)
                side=self.add(q+v*.64+left*rad-up*.17*d,k,clr+.03)
                other=self.add(q+v*.52-left*rad-up*.32*d,k,clr-.08)
                leaf=self.add(tip,k,clr+.1)
                belt=[side,low,other,high]
                for i in range(4):
                    self.face(start,belt[(i+1)%4],belt[i]);self.face(belt[i],belt[(i+1)%4],leaf)
                if detail and j!=0:
                    # An asymmetric fork, visibly lighter and narrower than the hanging tip.
                    fork=self.add(tip+left*rad*rng.uniform(1,1.56)+up*rng.uniform(-.45,.62)*d,k,clr+.09)
                    self.face(high,side,fork);self.face(low,fork,side)
    def sprig(self,p,a,rad,k,shade,rng):
        # Jagged edge clusters break up broadleaf canopies against the sky.
        d=direction(a); b=d.cross(up)
        start=self.add(p,k,shade-.22);tip=self.add(p+d*rad+up*rng.uniform(-.6,.6)*rad,k,shade+.1)
        ring=[]
        for i in range(5):
            phi=i*T/5
            v=sin(phi)
            ring.append(self.add(p+d*rng.uniform(.30,.75)*rad+(b*cos(phi)+up*v)*rad*rng.uniform(.29,.64),k,shade+.26*v))
        for i in range(5):
            self.face(start,ring[i],ring[(i+1)%5]); self.face(ring[(i+1)%5],ring[i],tip)
    def bake(self,name,lod,idx):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.p,[],self.f); mesh.update(); mesh.calc_loop_triangles()
        assert not mesh.validate(), name
        col=mesh.color_attributes.new(name="Tón",type="FLOAT_COLOR",domain="POINT")
        for i,(k,t) in enumerate(self.tint):col.data[i].color=(*map(linear,color(k,t)),1)
        for f in mesh.polygons:f.use_smooth=True
        ob=bpy.data.objects.new(name,mesh); scene.collection.objects.link(ob)
        ob.data.materials.append(mat); ob.location=(idx%4*10.,idx//4*13,0)
        ob.hide_render=lod>0; ob.hide_set(lod>0)
        ob['model_index']=idx; ob['lod']=lod; models.append((ob,self.tint))
        return len(mesh.loop_triangles)
def tree(idx,lod):
    f=Form(); rng=random.Random(65200+idx*177); u=rng.uniform
    needle=idx<4; birch=idx==6; bark=1 if birch else 0
    h=[14.9,18.3,12.5,16.3,12.7,10.6,13.8,11.1][idx]
    radius=[2.6,2.4,2.85,3.3,4.0,3.95,2.55,3.68][idx]
    thick=[.235,.255,.18,.29,.315,.293,.165,.33][idx]
    lean=direction(idx*3.4)*(.12 if needle else .58)
    def centre(t): return up*h*t+lean*(t*t*1.35+.3*sin(t*pi))
    f.pole(centre(-.064),centre(1.015 if needle else .54),thick,.015 if needle else thick*.48,bark,[10,6,4][lod])
    if not lod:
        for i in range(5):
            a=direction(i*1.256+u(-.35,.35))
            f.pole(up*u(.27,.58),a*thick*u(2.4,4)+up*(-.14),thick*.69,thick*.23,bark,5,.31)
    hue=idx+2
    if needle:
        rise=[.15,.22,.115,.305][idx]
        # Distinct populations: broad/dark, tall narrow, light young fir, wind-pruned.
        if lod==2:
            n=7
            for j,(t,wr) in enumerate([(rise-.06,.77),(rise+.08,1.03),(.59,.68),(.79,.34)]):
                ring=[]
                for i in range(n):
                    ring.append(f.add(centre(t+u(-.05,.05))+direction(i*T/n+j*.42)*wr*radius*u(.84,1.16),hue,.33+.38*t+u(-.11,.11)))
                if not j:f.face(*reversed(ring))
                else: f.bands(prior,ring)
                prior=ring
            summit=f.add(centre(1),hue,.87)
            for i in range(n):f.face(ring[i],ring[(i+1)%n],summit)
        else:
            tiers=([16,18,14,13][idx] if lod==0 else 8)
            for j in range(tiers):
                v=(1-(1-j/(tiers-1))**1.26)
                t=rise+v*(.971-rise)
                width=radius*(1-v*.94)**.68*(.93+.26*min(1.,v*4))
                n=([5,4,5,4][idx] if lod==0 else 4); offset=2.4*j+idx*.73
                for i in range(n):
                    a=offset+i*T/n+u(-.24,.24); length=width*u(.65,1.27)
                    p=centre(t+u(-.027,.023)*(1.-v*.5)); drop=u(.14,.37)*length*(1.-v*.37)
                    d=u(.135,.183)*length**.68+.082+.065*v
                    if lod:d*=1.57
                    shade=.403+.18*v+.081*cos(a)+u(-.11,.08)
                    if lod==0 and j<6:
                        f.pole(p,p+direction(a)*length*.72-up*drop*.99,.044,.014,0,4,.28)
                    f.shoot(p,a,length,length*[.26,.41][lod],d,drop,hue,shade,rng,not lod)
            f.crown(centre(.988),(.047*radius,.047*radius,.038*h),hue,.64,rng,6,2)
            if lod==0:
                for i in range(9):
                    a=direction(i*2.39); t=u(.08,.27)
                    f.pole(centre(t),centre(t)+a*u(.34,.72)-up*.17,.038,.007,0,4,.34)
    else:
        # Forks and a high crown; smaller pendulous clumps give the birch a lighter edge.
        n=[11,7,4][lod]
        for j in range(n):
            v=(j+.5)/n; a=j*2.399+idx*.81
            t=.435+v*.40+u(-.04,.04); d=direction(a)
            branch=centre(t)+d*radius*u(.40,.79)*(1-.44*v)
            if lod!=2:
                start=centre(.19+v*.28)
                knot=start+(branch-start)*.55+d*.25-up*.23
                f.pole(start,knot,thick*u(.36,.61),thick*.30,bark,5 if not lod else 3)
                f.pole(knot,branch,thick*.31,.038,bark,4 if not lod else 3)
            r=radius*u(.31,.53)*(1+lod*.16)
            f.crown(branch,(r,r*u(.89,1.15),r*(1.46 if birch else 1.05)),hue,.42+.23*v+u(-.04,.075),rng,[11,6,5][lod],[4,2,1][lod])
            if lod==0:
                for k in range(4):
                    ph=a+1.57*k+u(-.47,.47)
                    q=branch+direction(ph)*r*u(.55,.84)+up*r*u(-.49,.34)
                    h1=r*u(.42,.70)
                    f.crown(q,(h1,h1*u(.83,1.12),h1*(1.68 if birch else u(.82,1.25))),hue,.43+.14*v+u(-.08,.12),rng,8,3)
                    for k1 in range(2):
                        theta=ph+u(-1.3,1.3)
                        f.sprig(q+direction(theta)*h1*.58+up*h1*u(-.53,.56),theta,h1*u(.55,1.1),hue,.43+.13*v+u(-.06,.08),rng)
        f.crown(centre(.81),(radius*.42,radius*.40,h*.16),hue,.66,rng,[11,6,5][lod],[4,2,1][lod])
    return f
def ground(idx,lod):
    f=Form(); rng=random.Random(494+idx); u=rng.uniform
    if idx<10:
        # Hazel and dogwood, not miniature copies of the tree crowns.
        for j in range((8 if idx==8 else 5) if not lod else 3):
            start=vec((0,0,-.12))
            offset=direction(j*2.39+idx)*u(.25,.91)
            t=(1.34 if idx==8 else .76)*u(.55,1.14)
            end=offset+up*t
            if not lod:f.pole(start,end,.045,.009,0,4)
            r=u(.40,.68)*(1+lod*.5)
            f.crown(end,(r,r*.83,r*u(.74,1.24)),10 if idx==8 else 6,u(.45,.72),rng,5,1 if lod else 2)
    if idx==10:
        # Split rock with lighter upper facets and a little moss on the lee side.
        f.crown(vec((0,0,.18)),(.79,.51,.49),12,.48,rng,7,2)
        f.crown(vec((.61,.14,.08)),(.55,.41,.32),12,.39,rng,5,1)
        if not lod:
            f.crown(vec((-.18,-.34,.23)),(.34,.20,.27),13,.4,rng,6,2)
    if idx==11:
        # Fallen section of old beech with dry inner face.
        f.pole(vec((-1.4,.15,.13)),vec((1.45,-.08,.24)),.22,.19,0,7,.31)
        f.pole(vec((1.44,-.08,.24)),vec((1.46,-.08,.24)),.16,.16,15,7,.48)
        f.pole(vec((.64,0,.19)),vec((.48,.19,.68)),.082,.04,0,5,.34)
        f.crown(vec((-1.09,.12,.32)),(.36,.20,.14),13,.49,rng,6,1)
    if idx>=12:
        for i in range([13,5][lod]):
            ang=i*2.39+u(-.36,.36); a=direction(ang); b=direction(ang+pi/2)
            centre=direction(ang+u(-1,1))*u(.03,.31)
            h=u(.22,.62)*(.72 if idx==14 else 1); l=u(.12,.34)
            w=(.066 if idx==12 else .032)*u(.5,1.04)
            k=10 if idx==12 else 11
            base=f.add(centre-up*.086,k,.09); apex=centre+a*.51*l+up*h*.78
            left=f.add(apex-b*w,k,.55); right=f.add(apex+b*w,k,.48)
            edge=f.add(centre+a*l+up*(h*(.56 if idx==12 else 1)),k,.88)
            f.face(base,left,edge,right)
            # Tiny folded underside makes each blade solid on both sides.
            ridge=f.add(apex+up*.012,k,.72)
            f.face(base,right,ridge);f.face(right,edge,ridge);f.face(edge,left,ridge);f.face(left,base,ridge)
            if idx==12 and not lod:
                for j in (-1,1):
                    q=apex+.11*l*a
                    blade=f.add(q+b*w*2.19*j-up*.045,k,.68)
                    f.face(left if j<0 else right,blade,edge)
            if idx==14 and i%3==0:
                f.crown(centre+a*l+up*h,(.062,.044,.036),14,.67,rng,5,1)
    return f
names=["Smrk lesní","Smrk vysoký","Jedle mladá","Borovice horská","Buk","Lípa","Bříza","Javor","Líska","Svída","Kámen","Vývrat","Kapradí","Ostřice","Řebříček"]
for idx,name in enumerate(names):
    tris=[]
    for lod in range(3 if idx<8 else 2):
        f=tree(idx,lod) if idx<8 else ground(idx,lod)
        tris.append(f.bake(name+" · LOD"+str(lod),lod,idx))
    print("Baked",idx,name,tris)
with open(root/'MyWorldNature.bytes','wb') as out:
    out.write(b"MWN2")
    for k in range(16):
        for j in range(16):out.write(color(k,j/15.))
    out.write(struct.pack("<I",len(models)))
    for ob,tint in models:
        mesh=ob.data
        out.write(struct.pack("<4I",ob['model_index'],ob['lod'],len(mesh.vertices),len(mesh.loop_triangles)))
        for v,(k,t) in zip(mesh.vertices,tint):
            x,y,z=v.co; nx,ny,nz=v.normal
            assert v.normal.length>.90 and v.normal.length<1.10, (ob.name,v.index)
            out.write(struct.pack("<8f",x,z,y,nx,nz,ny,(.5+15.*t)/16.,(.5+k)/16.))
        for tri in mesh.loop_triangles:
            a,b,c=tri.vertices
            out.write(struct.pack('<3H',a,c,b))
scene.world=bpy.data.worlds.new("Opar"); scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value=(.48,.62,.78,1)
bg.inputs['Strength'].default_value=.82
bpy.ops.object.light_add(type='SUN',location=(0,0,20))
sun=bpy.context.object; sun.name='Odpoledne';sun.rotation_euler=(.65,-.60,-.18)
sun.data.energy=3.1;sun.data.color=(1,.92,.75);sun.data.angle=.14
bpy.ops.object.camera_add(location=(20,-46,13))
cam=bpy.context.object; scene.camera=cam;cam.data.lens=45
cam.rotation_euler=(vec((15,5,8))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.engine='CYCLES'; scene.cycles.samples=6;scene.cycles.max_bounces=2
scene.render.resolution_x=1184; scene.render.resolution_y=664;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
bpy.ops.wm.save_as_mainfile(filepath=str(D/'MyWorldNature.blend'),compress=True)
if "preview" in sys.argv:
    bpy.ops.mesh.primitive_plane_add(size=160,location=(0,0,0)); lm=bpy.data.materials.new("Louka")
    lm.diffuse_color=(.17,.23,.087,1);bpy.context.object.data.materials.append(lm)
    for ob,col in models:
        if ob['lod']==0 and ob['model_index']>=8:ob.location=((ob['model_index']-8)*2.5+10,-4,0)
    scene.render.filepath=str(D/'nature_study.png')
    bpy.ops.render.render(write_still=True)
    if "glade" in sys.argv:
        cam.location=(.8,-19.,2.15);cam.data.lens=25
        cam.rotation_euler=(vec((-.6,9,7))-cam.location).to_track_quat('-Z','Y').to_euler()
        rng=random.Random(137);u=rng.uniform
        ready=[m[0] for m in models if not m[0]["lod"]]
        for ob in ready:ob.hide_render=True
        for j in range(11):
            for i in range(-5,6):
                if i==0:continue
                idx=rng.randrange(4) if rng.random()<.77 else rng.randrange(4,8)
                ob=ready[idx].copy();scene.collection.objects.link(ob)
                ob.hide_render=False;ob.location=(i*4.85+u(-1.2,1.2), -15.+j*4.6+u(-1.2,1.2),0)
                ob.rotation_euler[2]=u(-3.14,3.14)
                ob.scale=(u(.84,1.22),u(.9,1.20),u(.76,1.12))
        for n in range(280):
            idx=rng.randrange(8,15)
            ob=ready[idx].copy(); scene.collection.objects.link(ob)
            ob.hide_render=False;ob.location=(rng.choice((-1,1))*u(2.4,8.5),u(-19,13),0)
            ob.rotation_euler[2]=u(-3.14,3.14)
        scene.render.filepath=str(D/'nature_glade.png')
        bpy.ops.render.render(write_still=True)

