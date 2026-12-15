"""Small reproducible read-only view of the 460d5c1 MyWorld town for staging/proof."""
import math, os, re, subprocess
from pathlib import Path
from dataclasses import dataclass
from math import hypot, sin, cos, radians

ROOT=Path(__file__).resolve().parent
PROJECT=Path(os.environ.get('MYWORLD_PROJECT', str(Path.home()/'Projects'/'MyWorld')))
PIN='460d5c1'
def pinned(path):
    return subprocess.check_output(['git','-C',str(PROJECT),'show',f'{PIN}:{path}'])
def rect(x0,z0,x1,z1):
    return [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
def add(a,b):return (a[0]+b[0],a[1]+b[1])
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def mul(a,q):return (a[0]*q,a[1]*q)
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def norm(a):return hypot(*a)
def box(x0,z0,x1,z1):
    return [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
def contains(poly,p):
    k=[cross(sub(b,a),sub(p,a)) for a,b in zip(poly,poly[1:]+poly[:1])]
    return min(k)>-1e-6 or max(k)<1e-6
def positive(poly):
    a=sum(cross(a,b) for a,b in zip(poly,poly[1:]+poly[:1]))*.5
    return poly if a>=0 else list(reversed(poly))
def xf(x,z,yaw,u,v):
    a=radians(yaw)
    return (x+cos(a)*u+sin(a)*v,z-sin(a)*u+cos(a)*v)
def bounds_width(x,z,yaw,local_poly):
    return [xf(x,z,yaw,*p) for p in local_poly]

@dataclass
class Building:
    asset:str
    x:float
    z:float
    yaw:float
    width:float=0
    wall:float=0
    door:float=0
    nose_front:float=0
    nose_w:float=0
    on_square:bool=False
    def map(self,u,v):return xf(self.x,self.z,self.yaw,u,v)
    @property
    def out(self):return sub(self.map(0,-1),self.map(0,0))
    @property
    def across(self):return sub(self.map(1,0),self.map(0,0))
    def mouth(self,u):
        edge=-5.8 if self.x<0 else 5.8
        pos=self.map(u,self.wall)
        return add(pos,mul(self.out,(edge-pos[0])/self.out[0]))
    def apron(self):
        h=self.width*.5
        a=self.map(-h,self.wall+.08); b=self.map(h,self.wall+.08)
        L=self.mouth(-h+.58); R=self.mouth(h-.58)
        bevel=min(.68, .2*min(norm(sub(L,a)),norm(sub(R,b))))
        c=add(sub(R,mul(self.out,bevel)),mul(self.across,.58));d=sub(sub(L,mul(self.out,bevel)),mul(self.across,.58))
        return positive([a,b,c,R,L,d])
    def corridor(self):
        m=sub(self.mouth(self.door),mul(self.out,-.08)); t=self.map(self.door,self.nose_front+.03)
        half=max(.825, .5*self.nose_w)+.08
        q=mul(self.across,half)
        return positive([sub(m,q),add(m,q),add(t,q),sub(t,q)])
    def footprint(self):
        if self.asset=='Studna':return bounds_width(self.x,self.z,self.yaw,box(-.85,-.85,.85,.85))
        half=self.width/2
        if self.asset=='RohovyDum':return bounds_width(self.x,self.z,self.yaw,[(-5,-4.5),(3.79,-4.5),(5,-3.29),(5,4.5),(-5,4.5)])
        return bounds_width(self.x,self.z,self.yaw,box(-half,self.wall,half,-self.wall))
def load_town():
    places=pinned('Assets/MyWorld/MyWorldEntry.cs').decode()
    source=pinned('Assets/MyWorld/MyWorldTownPaving.cs').decode()
    fl=rf'(-?\d+(?:\.\d+)?)f?'
    expr=rf'Place\("([A-Za-z]+)",\s*{fl},\s*{fl},\s*{fl}\);'
    rows=[]
    for name,x,z,yaw in re.findall(expr,places):
        host=Building(name,float(x),float(z),float(yaw))
        if name!='Studna':
            scheme=re.search(rf'case "{name}":\s*profile=Original\({fl},{fl},{fl}\);',source)
            if scheme:
                w,d,p=map(float,scheme.groups()); host.width=w;host.wall=-d/2
                host.nose_front=host.wall-.6645;host.nose_w=p+.604
            else:
                scheme=re.search(rf'case "{name}":\s*profile=new DoorProfile\({fl},{fl},{fl},(true|false),[^;]+\n\s*new Tread\({fl},{fl},\.\d+f,{fl}\)',source)
                if not scheme:raise RuntimeError('No profile for '+name)
                w,wall,u,square,nose,back,width=scheme.groups()
                host.width=float(w);host.wall=float(wall);host.door=float(u)
                host.on_square=square=='true';host.nose_front=float(nose);host.nose_w=float(width)
        rows.append(host)
    assert len(rows)==9 and sum(bool(r.width) for r in rows)==8
    assert 'Rect(-37,-3,-SidewalkEdge,27)' in source
    assert 'SidewalkEdge = 5.8f' in source and 'x>=3.58f' in source
    return rows
