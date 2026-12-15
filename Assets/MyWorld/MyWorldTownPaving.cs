// Planar, cut-to-fit hardscape for the original town. No offsets or decals underfoot.
using System;
using System.Collections.Generic;
using UnityEngine;
using Batch = MyWorld.MyWorldSurface.Batch;
using Finish = MyWorld.MyWorldSurface.Finish;

namespace MyWorld
{
    internal static class MyWorldTownPaving
    {
        const float SidewalkEdge = 5.8f;
        const float BoundsX = 66f, South = -45f, North = 61f;
        const float Eps = .00001f;
        internal readonly struct Tread
        {
            public readonly float Front, Back, Y, Width;
            public Tread(float front,float back,float y,float width) { Front=front;Back=back;Y=y;Width=width; }
        }
        internal readonly struct DoorProfile
        {
            public readonly float BuildingWidth, WallZ, DoorX;
            public readonly float PortalWidth, PortalBack, PortalHeight, ClosedFace;
            public readonly bool OnSquare;
            public readonly Tread[] Treads;
            public Tread Nose => Treads[0];
            public Tread Sill => Treads[Treads.Length-1];
            public DoorProfile(float width,float wallZ,float doorX,bool square,
                float portalWidth,float portalBack,float portalHeight,float closedFace,params Tread[] treads)
            {
                BuildingWidth=width;WallZ=wallZ;DoorX=doorX;OnSquare=square;
                PortalWidth=portalWidth;PortalBack=portalBack;PortalHeight=portalHeight;ClosedFace=closedFace;
                Treads=treads;
            }
        }

        // From door() in ArtSource/make_street.py: first nosing centre -0.579, depth 0.171,
        // upper sill centre -0.24, depth 0.536, measured relative to the facade.
        static DoorProfile Original(float width,float depth,float doorWidth)
        {
            float front=-depth*.5f;
            return new DoorProfile(width,front,0,false,0,front,0,front,
                new Tread(front-.6645f,front-.4935f,.030f,doorWidth+.604f),
                new Tread(front-.508f,front+.028f,.112f,doorWidth+.560f));
        }

        internal static bool Profile(string asset,out DoorProfile profile)
        {
            switch(asset)
            {
                case "Hostinec": profile=Original(16,10,1.700f);return true;
                case "Pekarna": profile=Original(10,9,1.291f);return true;
                case "Drogerie": profile=Original(11,9,1.758f);return true;
                case "Dum": profile=Original(10,9,1.296f);return true;
                // Front plan profiles and nosings measured from ArtSource/make_town2.py.
                // These two recessed portals have no extra hidden sill over their three treads.
                case "Radnice":
                    profile=new DoorProfile(16,-5,0,true,2.882f,-4.35f,3.236f,-4.66f,
                        new Tread(-5.66f,-4.41f,.030f,2.8f),
                        new Tread(-5.35f,-4.41f,.128f,2.62f),
                        new Tread(-5.03f,-4.41f,.223f,2.43f));
                    return true;
                case "RohovyDum":
                    profile=new DoorProfile(10,-4.5f,-2.65f,false,1.794f,-3.963f,2.78f,-4.271f,
                        new Tread(-5.16f,-3.968f,.030f,1.651f),
                        new Tread(-4.884f,-3.968f,.119f,1.617f),
                        new Tread(-4.59f,-3.968f,.191f,1.556f));
                    return true;
                default: profile=default;return false;
            }
        }

        internal readonly struct Frontage
        {
            public readonly string Name;
            public readonly DoorProfile Profile;
            public readonly Vector3 Centre;
            public readonly Quaternion Yaw;
            public Frontage(string asset,DoorProfile profile,Vector3 position,Quaternion rotation)
            { Name=asset;Profile=profile;Centre=position;Yaw=rotation; }
            public Vector3 Local(float x,float y,float z) => Centre + Yaw*new Vector3(x,y,z);
            public Vector3 Out => Yaw*Vector3.back;
            public Vector3 Across => Yaw*Vector3.right;
            // Last point on the fixed facade approach; does not promise interior access.
            public Vector3 Landing => Local(Profile.DoorX,0,Profile.Nose.Front-.045f);
            public int Side => Centre.x<0 ? -1 : 1;
            public Vector3 Mouth(float x)
            {
                var a=Local(x,0,Profile.WallZ);
                var at=a+Out*((Side*SidewalkEdge-a.x)/Out.x);
                at.x=Side*SidewalkEdge;
                return at;
            }
            public List<Vector2> Coverage()
            {
                float half=Profile.BuildingWidth*.5f;
                // Land under the grounded plinth by 8 cm. The convex polygon closes the
                // grass band across the full facade, then softens its mouth by 60 cm.
                var l=Local(-half,0,Profile.WallZ+.08f);
                var r=Local(half,0,Profile.WallZ+.08f);
                var roadL=Mouth(-half+.58f);
                var roadR=Mouth(half-.58f);
                float bevel=Mathf.Min(.68f, Mathf.Min((roadL-l).magnitude,(roadR-r).magnitude)*.2f);
                return Positive(new List<Vector2> {XZ(l),XZ(r),XZ(roadR-Out*bevel+Across*.58f),
                    XZ(roadR),XZ(roadL),XZ(roadL-Out*bevel-Across*.58f)});
            }
        }
        internal static Frontage Register(string asset,DoorProfile profile,Transform building,Transform root)
        {
            var placement=new Frontage(asset,profile,root.InverseTransformPoint(building.position),
                Quaternion.Inverse(root.rotation)*building.rotation);
            foreach(var t in profile.Treads)
            {
                // All proxies end in the solid wall; expose only actual walkable treads.
                float half=t.Width*.5f;
                Box(building,profile.DoorX-half,profile.DoorX+half,-.004f,t.Y,t.Front,t.Back);
            }
            float side=profile.BuildingWidth*.5f;
            if(profile.PortalWidth<=0)
                Box(building,-side,side,0,5.3f,profile.WallZ,-profile.WallZ);
            else
            {
                float a=profile.DoorX-profile.PortalWidth*.5f;
                float b=profile.DoorX+profile.PortalWidth*.5f;
                // The two wings and back preserve a real alcove while the recessed door
                // stops movement at its actual plane. There is still no game interior.
                Box(building,-side,a,0,5.3f,profile.WallZ,profile.PortalBack);
                Box(building,b,side,0,5.3f,profile.WallZ,profile.PortalBack);
                Box(building,a,b,profile.PortalHeight,5.3f,profile.WallZ,profile.PortalBack);
                Box(building,-side,side,0,5.3f,profile.PortalBack,-profile.WallZ);
                Box(building,a,b,profile.Sill.Y,profile.PortalHeight,profile.ClosedFace,profile.PortalBack);
            }
            return placement;
        }
        static void Box(Transform root,float x0,float x1,float y0,float y1,float z0,float z1)
        {
            var col=root.gameObject.AddComponent<BoxCollider>();
            col.center=new Vector3((x0+x1)*.5f,(y0+y1)*.5f,(z0+z1)*.5f);
            col.size=new Vector3(x1-x0,y1-y0,z1-z0);
        }

        static Vector2 XZ(Vector3 p) => new Vector2(p.x,p.z);
        static List<Vector2> Rect(float x0,float z0,float x1,float z1) =>
            new List<Vector2>{new Vector2(x0,z0),new Vector2(x1,z0),new Vector2(x1,z1),new Vector2(x0,z1)};
        static float Cross(Vector2 a,Vector2 b) => a.x*b.y-a.y*b.x;
        static float Area(List<Vector2> p)
        {
            double a=0;
            for(int i=1;i+1<p.Count;i++)
                a+=(double)Cross(p[i]-p[0],p[i+1]-p[0]);
            return (float)(a*.5);
        }
        static List<Vector2> Positive(List<Vector2> p) {if(Area(p)<0)p.Reverse();return p;}
        static bool Contains(List<Vector2> poly,Vector2 p)
        {
            if(poly.Count<3) return false;
            for(int i=0;i<poly.Count;i++)
            {
                var a=poly[i];var b=poly[(i+1)%poly.Count];
                if(Cross(b-a,p-a)<-Eps) return false;
            }
            return true;
        }

        internal sealed class Cell
        {
            public readonly List<Vector2> boundary;
            public readonly Finish finish;
            public readonly Vector2 min,max;
            public Cell(List<Vector2> p,Finish recipe)
            {
                boundary=p;finish=recipe;min=max=p[0];
                foreach(var v in p){min=Vector2.Min(v,min);max=Vector2.Max(v,max);}
            }
            public bool Overlaps(Cell b) => min.x<b.max.x+Eps && max.x>b.min.x-Eps && min.y<b.max.y+Eps && max.y>b.min.y-Eps;
        }

        // A newly painted polygon takes ownership of that area: the replaced material is
        // clipped into disjoint convex remains, not left as a hidden grass collider.
        static void Paint(ref List<Cell> ground,Cell brush)
        {
            var split=new List<Cell>(ground.Count+8);
            foreach(var cell in ground)
            {
                if(cell.finish==brush.finish || !brush.Overlaps(cell)){split.Add(cell);continue;}
                var candidate=cell.boundary;
                for(int i=0;i<brush.boundary.Count && candidate.Count>=3;i++)
                {
                    Vector2 a=brush.boundary[i],b=brush.boundary[(i+1)%brush.boundary.Count];
                    Split(candidate,a,b,out var next,out var rest);
                    if(rest.Count>=3 && Area(rest)>Eps)split.Add(new Cell(rest,cell.finish));
                    candidate=next;
                }
                if(candidate.Count>=3 && Area(candidate)>Eps)split.Add(new Cell(candidate,brush.finish));
            }
            ground=split;
        }

        static void Push(List<Vector2> p,Vector2 v)
        {
            if(p.Count==0 || (v-p[p.Count-1]).sqrMagnitude>1e-10f)p.Add(v);
        }
        static void Trim(List<Vector2> p)
        {
            if(p.Count>1 && (p[0]-p[p.Count-1]).sqrMagnitude<1e-10f)p.RemoveAt(p.Count-1);
        }
        static void Split(List<Vector2> p,Vector2 a, Vector2 b,out List<Vector2> inside,out List<Vector2> outside)
        {
            inside=new List<Vector2>(p.Count+1);outside=new List<Vector2>(p.Count+1);
            Vector2 s=p[p.Count-1];var d=b-a;
            float ds=Cross(d,s-a);
            foreach(var e in p)
            {
                float de=Cross(d,e-a);
                if (ds * de<0)
                {
                    Vector2 c=Vector2.LerpUnclamped(s,e,ds/(ds-de));
                    Push(inside,c);Push(outside,c);
                }
                if(de>=0)Push(inside,e);
                if(de<=0)Push(outside,e);
                s=e;ds=de;
            }
            Trim(inside);Trim(outside);
        }

        internal static List<Cell> Plan(IReadOnlyList<Frontage> frontages)
        {
            var pieces=new List<Cell> {
                new Cell(Rect(-BoundsX,South,-SidewalkEdge,North),Finish.Meadow),
                new Cell(Rect(SidewalkEdge,South,BoundsX,North),Finish.Meadow)
            };
            for(int i=0;i<frontages.Count;i++)
            {
                var f=frontages[i];
                if(f.Centre.y!=0 || f.Out.x*f.Side>-.96f || f.Landing.x*f.Side <= SidewalkEdge+.175f)
                    throw new InvalidOperationException("The frontage needs a surveyed pavement join: "+f.Name);
                var finish=f.Profile.OnSquare ? Finish.Plaza : Finish.Tiles;
                Paint(ref pieces,new Cell(f.Coverage(),finish));
                if(f.Profile.PortalWidth>0)
                {
                    float a=f.Profile.DoorX-f.Profile.PortalWidth*.5f;
                    float b=f.Profile.DoorX+f.Profile.PortalWidth*.5f;
                    float near=f.Profile.WallZ-.06f,back=f.Profile.PortalBack+.02f;
                    var inner=Positive(new List<Vector2>{XZ(f.Local(a,0,near)),XZ(f.Local(b,0,near)),
                        XZ(f.Local(b,0,back)),XZ(f.Local(a,0,back))});
                    Paint(ref pieces,new Cell(inner,finish));
                }
            }
            // Older granite setts of the square meet the normal street tiles at the existing
            // sidewalk. On the civic lot the same paving continues right to the building.
            Paint(ref pieces,new Cell(Rect(-37,-3,-SidewalkEdge,27),Finish.Plaza));
            if(frontages.Count>0)
                Paint(ref pieces,new Cell(Rect(-SidewalkEdge-.16f,-3,-SidewalkEdge,27),Finish.Kerb));
            return pieces;
        }

        internal static bool IsPaved(List<Cell> ground,Vector2 at)
        {
            float x=Mathf.Abs(at.x);
            if(x>=3.58f && x<=SidewalkEdge && at.y>=South && at.y<=North) return true;
            foreach(var cell in ground)
                if (cell.finish!=Finish.Meadow && Contains(cell.boundary,at))return true;
            return false;
        }
        internal static string Audit(IReadOnlyList<Frontage> frontages,List<Cell> ground)
        {
            int steps=0;
            float min=10,maxRiser=0;
            float sum=0;
            for(int c=0;c<ground.Count;c++)sum+=Area(ground[c].boundary);
            if(Mathf.Abs(sum-2*(BoundsX-SidewalkEdge)*(North-South))>.07f)
                throw new InvalidOperationException("Town paving budget: gap or overlapping ownership.");

            foreach(var f in frontages)
            {
                float w=f.Profile.Nose.Width;
                min=Mathf.Min(min,w);
                float y=0;
                foreach(var t in f.Profile.Treads)
                {
                    maxRiser=Mathf.Max(maxRiser,t.Y-y);
                    y=Mathf.Max(y,t.Y);
                }
                var mouth=f.Mouth(f.Profile.DoorX);
                var nose=f.Landing;
                int count=Mathf.CeilToInt((mouth-nose).magnitude/.05f);
                for(int i=1;i<=count;i++)
                {
                    var p=Vector3.Lerp(mouth,nose,(float)i/count);
                    foreach(float half in new[]{-.5f*w, -.31f,0f,.31f,.5f*w})
                    {
                        steps++;
                        if (!IsPaved(ground,XZ(p+f.Across*half)))
                            throw new InvalidOperationException("Broken apron approach around "+f.Name+" at "+p);
                    }
                }
            }
            if(maxRiser>.14f)throw new InvalidOperationException("Town entrance riser exceeds walking contract.");
            return $"MYWORLD TOWN {frontages.Count} entrances; {steps} paved checks; {ground.Count} disjoint areas; "
                +$"minimum nose width {(frontages.Count>0 ? min : 0):0.00} m; tallest riser {maxRiser*100:0.0} cm";
        }

        internal static Batch Geometry(IReadOnlyList<Frontage> frontages)
        {
            var partitions=Plan(frontages);
            UnityEngine.Debug.Log(Audit(frontages,partitions));
            return Mesh(partitions);
        }

        internal static Batch Mesh(List<Cell> parts)
        {
            var mesh=new Batch();
            foreach(var cell in parts)
            {
                var p=cell.boundary;
                int start=mesh.pos.Count;
                foreach(var v in p)
                {
                    Vector2 u;
                    switch(cell.finish)
                    {
                        case Finish.Tiles:   // exactly match the station-based sidewalk texture phase
                            u=new Vector2((v.x+(v.x<0?SidewalkEdge:-3.58f))*.5f, v.y*.5f);break;
                        case Finish.Plaza:   // retain the established square's 3m tile repeat
                            u=new Vector2((v.x+37)/3,(v.y+3)/3);break;
                        case Finish.Kerb:
                            u=new Vector2((v.x+SidewalkEdge+.16f)/.16f,(v.y+3)/.72f);break;
                        default:
                            u=v/11;break;
                    }
                    mesh.Point(new Vector3(v.x,0,v.y),u);
                }
                if(!mesh.faces.TryGetValue(cell.finish,out var tris))
                    mesh.faces.Add(cell.finish,tris=new List<int>());
                for(int i=1;i+1<p.Count;i++)
                {
                    if(Cross(p[i]-p[0],p[i+1]-p[0])<Eps)continue;
                    tris.Add(start);tris.Add(start+i+1);tris.Add(start+i);
                }
            }
            return mesh;
        }
    }
}
