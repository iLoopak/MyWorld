"""Read-only proof of footprints vs pinned town; Unity collision/play still needs native proof."""
import json, math
from pathlib import Path
from pinned_town import ROOT,load_town,norm,sub,xf,box,positive,contains,cross
a=json.loads((ROOT/'furniture-stats.json').read_text())
rows=load_town()
paved=[box(-37,-3,-5.8,27),box(-5.8,-45,-3.58,61),box(3.58,-45,5.8,61)]
paved+=[r.apron() for r in rows if r.width]
door_bands={str(i)+'_'+r.asset:r.corridor() for i,r in enumerate(rows) if r.width}
permanent={str(i)+'_'+r.asset:r.footprint() for i,r in enumerate(rows)}
def project(a,b,p):
    v=sub(b,a)
    t=max(0,min(1,sum(v[i]*(p[i]-a[i]) for i in range(2))/sum(q*q for q in v)))
    return (a[0]+v[0]*t,a[1]+v[1]*t)
def poly_dist(A,B):
    axes=[]
    for P in (A,B):
        axes.extend(sub(b,a) for a,b in zip(P,P[1:]+P[:1]))
    def p1(p,n):return sum(u*v for u,v in zip(p,n))
    for u,v in axes:
        n=(-v,u)
        p=[p1(a,n) for a in A];q=[p1(b,n) for b in B]
        if max(p)<min(q)-1e-6 or max(q)<min(p)-1e-6:break
    else:return 0
    def distances(A,B):
        return [norm(sub(p,project(a,b,p))) for p in A for a,b in zip(B,B[1:]+B[:1])]
    return min(distances(A,B)+distances(B,A))
solids={}
walk=box(-5.8,-45,-4.15,61)
total=0
min_road=float("inf")
min_door=float("inf")
min_slot=float("inf")
min_building=float("inf")
min_object=float("inf")
reports=[]
for f in a['placements']:
    model=a['models'][f['asset']]; ID=f['id']
    def transform(P):return [xf(f['x'],f['z'],f['yaw'],*p) for p in P]
    q=positive(transform(model['lowHullXZ']))
    collision=[]
    for x,y,z,w,h,d in model['physical']:
        collision.append(positive(transform(box(x-.5*w,z-.5*d,x+.5*w,z+.5*d))))
    # Verify both the real projected geometry below 2.12 m and the suggested low collider boxes.
    things=[q]+collision
    pd=[]
    for P in things:
        p=sum(x for x,z in P)/len(P),sum(z for x,z in P)/len(P)
        probes=[p]+P
        for a1,b1 in zip(P,P[1:]+P[:1]):
            for k in range(1,13):
                t=k/13
                e=(a1[0]*(1-t)+b1[0]*t,a1[1]*(1-t)+b1[1]*t)
                probes += [e,(e[0]*.5+p[0]*.5,e[1]*.5+p[1]*.5)]
        for p in probes:
            assert any(contains(A,p) for A in paved),(ID,'grass',p)
        total+=len(probes)
    road=min(-x-3.58 for Q in things for x,z in Q);min_road=min(min_road,road)
    assert road>.13,(ID,'occupied curb road clearance',road)
    door,who=min((poly_dist(q,P),n) for q in things for n,P in door_bands.items())
    assert door>.2,(ID,'close door',who,door)
    min_door=min(min_door,door)
    house,which=min((poly_dist(q,P),n) for q in things for n,P in permanent.items())
    assert house>.10,(ID,'intersects building or pump',which,house)
    min_building=min(min_building,house)
    if f['asset']=='LampaUlice':
        perp=5.8+min(x for Q in things for x,z in Q);min_slot=min(min_slot,perp)
        assert perp>=1.65,(ID,'less than 1.65m clear',perp)
        assert all(poly_dist(Q,walk)>0 for Q in things),(ID,'crosses protected foot line')
    for J,others in solids.items():
        clear=min(poly_dist(A,B) for A in things for B in others)
        assert clear>.29,(ID,'cluster spacing',J,clear)
        min_object=min(min_object,clear)
    solids[ID]=things
    reports.append(dict(id=ID,road=round(road,3),nearestDoor=who,doorClear=round(door,3),nearestStructure=which,structureClear=round(house,3)))
proof=dict(pins=a['baseCommit'],entryCount=len(door_bands),pieceCount=len(solids),pavedProbes=total,nearestRoadEdgeM=round(min_road,3),nearestDoorBandM=round(min_door,3),sidewalkFreeM=round(min_slot,3),nearestStructureM=round(min_building,3),smallestPairM=round(min_object,3),detail=reports)
print(json.dumps(proof,indent=2))
(ROOT/'layout-proof.json').write_text(json.dumps(proof,indent=2))
