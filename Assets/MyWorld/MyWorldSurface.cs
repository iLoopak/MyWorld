// Compact, deterministic mountain route. Local coordinates in metres, +Y up, +Z out of town.
// No Terrain.SampleHeight or random noise is ever used to set a driving surface height.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Obj = UnityEngine.Object;

namespace MyWorld
{
    [DisallowMultipleComponent]
    public sealed class MyWorldSurface : MonoBehaviour
    {
        public Transform Spawn {get; private set;}
        public Transform VehicleSpawn {get; private set;}
        public Transform Square {get; private set;}
        public Transform Bridge {get; private set;}
        public Transform Lookout {get; private set;}
        public Transform TrailStart {get; private set;}
        public Transform TrailEnd {get; private set;}
        public float Length => RoadEnd;
        public float TrailLength => path.Length;
        public float BrookLength => river.Length;
        public Pose Road(float metres) => road.At(Mathf.Clamp(metres,0,Length)).Pose;
        public Pose Trail(float metres) => path.At(metres).Pose;
        public Pose Brook(float metres) => river.At(metres).Pose;
        public const float SeaLevel = -6.5f;
        const int RoadEnd = 460;
        const float HalfWidth = 3.4f, Step = .5f;
        const string RootName = "Kamenice | spojitá krajina";
        Route road, path, river;
        Land land;
        readonly List<Obj> owned = new List<Obj>();
        readonly Dictionary<Finish, Material> palette = new Dictionary<Finish, Material>();
        readonly Dictionary<Finish, Batch> details = new Dictionary<Finish, Batch>();
        Shader lit;

        public static MyWorldSurface Build(Transform parent, bool deferTownPaving = false)
        {
            if (parent != null)
            {
                var old = parent.Find(RootName);
                if (old && old.TryGetComponent<MyWorldSurface>(out var same)) return same;
            }
            var go = new GameObject(RootName);
            go.transform.SetParent(parent,false);
            var result = go.AddComponent<MyWorldSurface>();
            result.Initialise(deferTownPaving);
            return result;
        }

        // Height of the built triangles (not a second evaluation of a terrain heightmap).
        // On the bridge, the walkable deck takes precedence over the channel underneath.
        public float GroundY(float x, float z)
        {
            if (Town(x,z)) return 0;
            var r = road.Project(x,z);
            if (r.inside) return r.k.p.y;
            var p = path.Project(x,z);
            return p.inside ? p.k.p.y : land.Height(x,z);
        }

        public bool CanPlant(float x,float z,float clearance=2f)
        {
            float c = Mathf.Max(0,clearance);
            if (Mathf.Abs(x) < 66+c && z > -45-c && z < 61+c) return false;
            if (land.Height(x,z)<SeaLevel+1.6f || road.Project(x,z).gap<c) return false;
            return path.Project(x,z).gap>=c && river.Project(x,z).gap>=c+.9f;
        }

        void Initialise(bool deferTownPaving)
        {
            lit = Shader.Find("Universal Render Pipeline/Lit");
            if (!lit) lit = Shader.Find("Standard");
            if (!lit) throw new InvalidOperationException("Keep the URP Lit shader in this build.");
            road = RoadPlan();
            path = Footway(road);
            river = Stream(path);
            land = new Land(road,path,river);
            Add("Úbočí a břehy",land.Geometry(),true);
            if(!deferTownPaving) CompleteTownPaving(Array.Empty<MyWorldTownPaving.Frontage>());
            BuildRoad();
            BuildBrook();
            BuildEdges();
            foreach (var b in details) Add("Drobné prvky | "+b.Key,b.Value,false);

            Spawn = Mark("Pěšky",new Vector3(4.7f,0,0), Vector3.forward);
            VehicleSpawn = Mark("Autem",new Vector3(1.6f,0,0),Vector3.forward);
            Square = Mark("Náves",new Vector3(-22,0,12),Vector3.right);
            Bridge = Mark("Most",new Vector3(0,0,88),Vector3.forward);
            var view = road.At(437).Side(-10.2f);
            Lookout = Mark("Vyhlídka",view,Square.position-view);
            TrailStart = Mark("Pěšina u mostu",path.nodes[0].p,path.nodes[0].forward);
            TrailEnd = Mark("Pěšina pod vyhlídkou",path.Last.p,-path.Last.forward);
            Debug.Log("[MyWorld] "+Audit(road,path));
        }
        bool townPavingBuilt;
        internal void CompleteTownPaving(IReadOnlyList<MyWorldTownPaving.Frontage> frontages)
        {
            if(townPavingBuilt)throw new InvalidOperationException("Town paving already built; don't duplicate colliders.");
            Add("Náves | dlažba a vstupy",MyWorldTownPaving.Geometry(frontages),true);
            townPavingBuilt=true;
        }
        Transform Mark(string label, Vector3 p, Vector3 along)
        {
            var t = new GameObject(label).transform;
            t.SetParent(transform,false);
            t.localPosition = p;
            t.localRotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(along,Vector3.up),Vector3.up);
            return t;
        }
        T Keep<T>(T obj) where T: Obj { owned.Add(obj); return obj; }
        void OnDestroy()
        {
            foreach (var a in owned)
                if (a) { if (Application.isPlaying) Destroy(a); else DestroyImmediate(a); }
        }

        static bool Town(float x,float z) => Mathf.Abs(x)<=66 && z>=-45 && z<=61;
        static float Ease(float a,float b,float s)
        {
            float t = Mathf.Clamp01((s-a)/(b-a));
            return t*t*t*(10+t*(-15+6*t));
        }

        internal struct Knot
        {
            public Vector3 p, right;
            public float s, leftWidth, rightWidth;
            public Vector3 forward => new Vector3(-right.z,0,right.x);
            public Pose Pose => new Pose(p,Quaternion.LookRotation(forward,Vector3.up));
            public Vector3 Side(float lateral) => p + right*lateral;
            public static Knot Mix(Knot a, Knot b,float t)
            {
                return new Knot{ p = Vector3.LerpUnclamped(a.p,b.p,t), right=Vector3.LerpUnclamped(a.right,b.right,t).normalized,
                    s=Mathf.LerpUnclamped(a.s,b.s,t),leftWidth=Mathf.LerpUnclamped(a.leftWidth,b.leftWidth,t),
                    rightWidth=Mathf.LerpUnclamped(a.rightWidth,b.rightWidth,t)};
            }
        }
        internal struct Hit
        {
            public Knot k;
            public float gap, distance;
            public bool inside;
        }
        internal sealed class Route
        {
            public readonly List<Knot> nodes = new List<Knot>();
            public Knot Last => nodes[nodes.Count-1];
            public float Length => Last.s;
            public Knot At(float s)
            {
                int a=0, b=nodes.Count-1;
                if (s<=nodes[0].s) return nodes[0];
                if (s>=Length) return Last;
                while (b-a>1) { int m=(a+b)/2; if(nodes[m].s<=s) a=m; else b=m; }
                return Knot.Mix(nodes[a],nodes[b],Mathf.InverseLerp(nodes[a].s,nodes[b].s,s));
            }

            // Coarse nearest-station lookup followed by exact segment projection.
            public Hit Project(float x,float z)
            {
                int near=0, count=nodes.Count;
                float d=float.MaxValue, t=0;
                for(int i=0;i<count;i+=10)
                {
                    Vector3 p=nodes[i].p;
                    float e=(x-p.x)*(x-p.x)+(z-p.z)*(z-p.z);
                    if (e<d) {d=e;near=i;}
                }
                int best=0;
                d=float.MaxValue;
                int stop=Math.Min(near+12,count-1);
                for(int i=Math.Max(0,near-12);i<stop;i++)
                {
                    Vector3 p=nodes[i].p, v=nodes[i+1].p-p;
                    float a=x-p.x,b=z-p.z;
                    float u=Mathf.Clamp01((a*v.x+b*v.z)/(v.x*v.x+v.z*v.z));
                    a-=u*v.x;b-=u*v.z;
                    float e=a*a+b*b;
                    if (e<d) {d=e;t=u;best=i;}
                }
                var k=Knot.Mix(nodes[best],nodes[best+1],t);
                float lx=x-k.p.x,lz=z-k.p.z;
                float side=lx*k.right.x+lz*k.right.z;
                float along=lx*k.forward.x+lz*k.forward.z;
                float gap=Mathf.Sqrt(d)-(side<0 ? k.leftWidth : k.rightWidth);
                bool beyond=(best==0 && t<=0 && along<-.0001f) ||
                    (best==count-2 && t>=1 && along>.0001f);
                return new Hit {k=k,gap=gap,distance=Mathf.Sqrt(d),inside=gap<=0 && !beyond};
            }
            public void Curve(Vector3 a,Vector3 b,Vector3 c,Vector3 d)
            {
                int n=Mathf.CeilToInt(((a-b).magnitude+(b-c).magnitude+(c-d).magnitude)/.62f);
                for(int i=nodes.Count==0?0:1;i<=n;i++)
                {
                    float t=(float)i/n,v=1-t;
                    var p=v*v*v*a+3*v*v*t*b+3*v*t*t*c+t*t*t*d;
                    var tangent=(v*v*(b-a)+2*t*v*(c-b)+t*t*(d-c)).normalized;
                    float s=nodes.Count==0 ? 0 : Last.s+(p-Last.p).magnitude;
                    nodes.Add(new Knot {p=p,s=s,right=new Vector3(tangent.z,0,-tangent.x)});
                }
            }
        }

        // Integrate a C2 yaw spline by horizontal chainage. Separate C2 grades give a flat
        // bridge, easing into a sustained climb and back to a flat turning apron.
        static float Yaw(float s) => 1.24f*Ease(119,224,s)-1.96f*Ease(282,413,s);
        static float Grade(float s) => .098f*Ease(103,149,s)*Ease(425,372,s);
        static float Bay(float s) => 7f*Ease(395,425,s)*Ease(460,444,s);
        static float Verge(float s) => Mathf.Lerp(2.4f,.76f,Ease(120,148,s));
        internal static Route RoadPlan()
        {
            var result=new Route();
            Vector3 p=new Vector3(0,0,-45);
            for(float s=-45;s<=RoadEnd;s+=Step)
            {
                float a=Yaw(s);
                float w=HalfWidth+Verge(s);
                result.nodes.Add(new Knot {p=p,s=s,right=new Vector3(Mathf.Cos(a),0,-Mathf.Sin(a)),leftWidth=w+Bay(s),rightWidth=w});
                float m=s+Step*.5f;
                p+=Step*new Vector3(Mathf.Sin(Yaw(m)),Grade(m),Mathf.Cos(Yaw(m)));
            }
            return result;
        }
        static Vector3 XZ(float x,float z) => new Vector3(x,0,z);
        internal static Route Footway(Route road)
        {
            var f=new Route();
            var mouth=road.At(432);
            var exit=mouth.Side(-mouth.leftWidth); exit.y=0;
            f.Curve(XZ(-5.8f,104),XZ(-15,104),XZ(-10,129),XZ(-14,148));
            f.Curve(f.Last.p,XZ(-18,167),XZ(-14,182),XZ(-2,197));
            f.Curve(f.Last.p,XZ(10,212),XZ(27,217),XZ(39,246));
            f.Curve(f.Last.p,XZ(51,275),XZ(61,275),XZ(73,291));
            f.Curve(f.Last.p,XZ(85,307),exit-mouth.right*17,exit);
            float y=0;
            for(int i=1;i<f.nodes.Count;i++)
            {
                var k=f.nodes[i];
                float s=(k.s+f.nodes[i-1].s)*.5f;
                y+=(k.s-f.nodes[i-1].s)*Ease(0,15,s)*Ease(f.Length,f.Length-16,s);
                k.p.y=y;
                f.nodes[i]=k;
            }
            for(int i=0;i<f.nodes.Count;i++)
            {
                var k=f.nodes[i];
                k.p.y=mouth.p.y*k.p.y/y;
                k.leftWidth=k.rightWidth=1.13f+.09f*Mathf.Sin(k.s*.15f);
                f.nodes[i]=k;
            }
            return f;
        }
        internal static Route Stream(Route foot)
        {
            var r=new Route();
            r.Curve(XZ(679,42),XZ(541,60),XZ(506,134),XZ(338,89));
            r.Curve(r.Last.p,XZ(254,66.5f),XZ(164,102),XZ(95,91));
            r.Curve(r.Last.p,XZ(60.5f,85.5f),XZ(42,88),XZ(0,88));
            r.Curve(r.Last.p,XZ(-26,88),XZ(-21,102),XZ(-26,143));
            r.Curve(r.Last.p,XZ(-31,184),XZ(-18,191),XZ(7,222));
            r.Curve(r.Last.p,XZ(32,253),XZ(36,285),XZ(61,299));
            r.Curve(r.Last.p,XZ(86,313),XZ(65,345),XZ(73,372));
            for (int i=0;i<r.nodes.Count;i++)
            {
                var k=r.nodes[i];
                float alpha=Ease(420,535,k.p.x);
                k.p.y=k.p.x>0 && k.p.z<135
                    ? Mathf.Lerp(-2.75f-.0065f*k.p.x,SeaLevel-.08f,alpha)
                    : -2.75f+foot.Project(k.p.x,k.p.z).k.p.y;
                float w=1.83f+.34f*Mathf.Sin(k.s*.094f)+.15f*Mathf.Sin(k.s*.32f)+alpha*7;
                k.rightWidth=k.leftWidth=w;
                r.nodes[i]=k;
            }
            return r;
        }

        internal static string Audit(Route drive, Route walk)
        {
            float grade=0,turn=0,kick=0,previous=0;
            foreach (var route in new[]{drive,walk})
            {
                for(int i=1;i<route.nodes.Count;i++)
                {
                    var a=route.nodes[i-1];var b=route.nodes[i];
                    var delta=b.p-a.p;
                    float d=Mathf.Sqrt(delta.x*delta.x+delta.z*delta.z);
                    if (d<.001f || Mathf.Abs(delta.y/d)>.15f) throw new InvalidOperationException("Bad path grade at "+a.s);
                    if(route!=drive) continue;
                    grade=Mathf.Max(grade,Mathf.Abs(delta.y/d));
                    turn=Mathf.Max(turn,(b.right-a.right).magnitude/d);
                    kick=Mathf.Max(kick,Mathf.Abs(delta.y-previous));
                    previous=delta.y;
                }
            }
            if (grade>.10f || turn>1f/34 || kick>.0015f) throw new InvalidOperationException("Road continuity limit exceeded.");
            return $"Road {drive.Length:0.0} m | rise {drive.Last.p.y:0.00} m | max grade {grade:P2} | min R {1/turn:0.0} m | max second step {kick*1000:0.00} mm | trail {walk.Length:0} m";
        }

        // The small non-uniform lattice has explicit town, footway and plaza boundaries.
        // Cell size grows from one metre beside the road to 20 m on the distant slopes.
        internal sealed class Land
        {
            readonly float[] xs,zs,ys;
            readonly byte[] mask;
            readonly Route drive,walk,water;
            readonly int w,h;
            public Land(Route road,Route trail,Route stream)
            {
                drive=road;walk=trail;water=stream;
                xs=Axis(-1060,-215,-66,-37,-5.8f,5.8f,66,201,326,1210);
                zs=Axis(-913,-168,-45,-3,27,61,73,102,360,485,1250);
                w=xs.Length; h=zs.Length;
                ys=new float[w*h];mask=new byte[w*h];
                for(int j=0;j<h;j++) for(int i=0;i<w;i++)
                    ys[j*w+i]=Sample(xs[i],zs[j],out mask[j*w+i]);
            }
            static float[] Axis(params float[] points)
            {
                var a=new List<float>{points[0]};
                for(int i=1;i<points.Length;i++)
                {
                    float d=points[i]-points[i-1];
                    float step=i==1 || i==points.Length-1 ? 20 : i==2 || i==points.Length-2 ? 4.2f : 1.35f;
                    int n=Mathf.CeilToInt(d/step);
                    for(int j=1;j<=n;j++)
                        a.Add(j==n ? points[i] : points[i-1]+d*j/n);
                }
                return a.ToArray();
            }

            static float Ridge(float x,float z)
            {
                float dx=x-58, dz=z-166;
                float r=Mathf.Sqrt(dx*dx+dz*dz);
                float ripple=45*Mathf.Sin(.014f*x+.004f*z)+27*Mathf.Cos(.026f*z-.006f*x)+15*Mathf.Sin(.048f*x);
                // Open southwestern bay, high country to the north and east.
                float coast=r+ripple-95*Mathf.Sin(.0024f*dz)-52*Mathf.Sin(.0031f*dx);
                float bank=Ease(723,513,coast);
                float ridge=.32f+.68f*Ease(-440,260,dz+.6f*dx);
                float rock=Mathf.Sin(x*.034f+Mathf.Sin(z*.062f))+Mathf.Sin(z*.051f-.007f*x)
                    +.41f*Mathf.Cos(.086f*x+.064f*z)+.2f*Mathf.Sin(.136f*x-.095f*z);
                float high=(109+33*Mathf.Sin(z*.017f+x*.003f)+21*Mathf.Cos(x*.022f-z*.013f)+rock*9)*ridge;
                float near=3.6f+.089f*Mathf.Max(z-93,0)+.079f*Mathf.Abs(dx)+2.7f*rock
                    +4.1f*Mathf.Cos(z*.045f)-8*Ease(158,55,Mathf.Abs(z-119));
                // Keep the view from the lookout to the market roofs clear, not a random
                // crest directly in front of the camera. The two road grades remain independent.
                float panorama=Ease(54,16,Mathf.Abs(x+22-.432f*(z-12)))*Ease(188,241,z)*Ease(327,282,z);
                float crest=.069f*z+.8f*Mathf.Sin(.09f*z);
                float above=near-crest;
                near-=panorama*.5f*(above+Mathf.Sqrt(above*above+7.5f));
                float a=Mathf.Max(-1.6f,Mathf.Lerp(near,high,Ease(174,414,r)));
                return Mathf.Lerp(-14+1.6f*rock,a,bank);
            }
            float Sample(float x,float z,out byte kind)
            {
                kind=0;
                if(Town(x,z))return 0;
                float y=Ridge(x,z);
                if (x< -164 || x>723 || z< -128 || z>485) return y;
                float townDx=Mathf.Max(Mathf.Abs(x)-66,0),townDz=Mathf.Max(Mathf.Max(z-61,-45-z),0);
                float townMix=Ease(0,52,Mathf.Sqrt(townDx*townDx+townDz*townDz));
                y*=townMix;
                bool core=x>=-92 && x<=228 && z>=-82 && z<=420;
                var r=core ? drive.Project(x,z) : default;
                if (core)
                {
                    float g=r.k.p.y-.059f*Ease(61,67,z)-.059f*Ease(-45,-51,z);
                    y=Mathf.Lerp(g,y,Ease(1.9f,31,r.gap));
                    if (r.inside && r.gap<-.08f && (r.k.s<74 || r.k.s>101)) kind=1;
                }

                if(x> -71 && x<706 && z>7 && z<421)
                {
                    var b=water.Project(x,z);
                    float erosion=Ease(-.35f,6.6f,b.gap);
                    float bed=b.k.p.y-.61f+Mathf.Min(.85f,Mathf.Max(0,b.gap+.15f)*.58f);
                    float bank=Mathf.Lerp(Mathf.Min(y,b.k.p.y+3+b.distance*.31f),y,Ease(6,23,b.gap));
                    y=Mathf.Lerp(bed,bank,erosion);
                }
                if (core && x> -50 && x<163 && z>=77 && z<=356)
                {
                    var p=walk.Project(x,z);
                    float low=p.k.p.y-.05f;
                    y=Mathf.Lerp(low,y,Ease(1.75f,9,p.gap));
                    if (p.inside && p.gap<-.09f) kind=2;
                }
                if (core && (r.k.s<75 || r.k.s>101))
                    y=Mathf.Min(y,r.k.p.y-.048f*Ease(61,66,z)+Mathf.Max(0,r.gap-2)*.86f);
                return y;
            }
            static int Cell(float[] table,float x)
            {
                int i=Array.BinarySearch(table,x);
                return Mathf.Clamp(i>=0 ? i : ~i-1,0,table.Length-2);
            }
            public float Height(float x,float z)
            {
                int i=Cell(xs,x),j=Cell(zs,z),a=j*w+i,b=a+w;
                float u=Mathf.InverseLerp(xs[i],xs[i+1],x);
                float v=Mathf.InverseLerp(zs[j],zs[j+1],z);
                return v>=u ? ys[a]*(1-v)+ys[b]*(v-u)+ys[b+1]*u
                    : ys[a]*(1-u)+ys[a+1]*(u-v)+ys[b+1]*v;
            }

            public Batch Geometry()
            {
                var grid=new Batch();
                for(int j=0;j<h;j++)for(int i=0;i<w;i++)
                {
                    int a=j*w+i;float x=xs[i],z=zs[j],y=ys[a];
                    grid.Point(new Vector3(x,y,z),new Vector2(x/11,z/11));
                    if(i==0 || j==0) continue;
                    float mx=(xs[i-1]+x)*.5f,mz=(zs[j-1]+z)*.5f;
                    if (Town(mx,mz)) continue; // flat flanks now tessellated by MyWorldTownPaving
                    int b=a-1,c=a-1-w,d=a-w;
                    if (mask[a]!=0 && mask[a]==mask[b] && mask[a]==mask[c] && mask[a]==mask[d]) continue;
                    float slope=Mathf.Max(Mathf.Abs(y-ys[b])/(x-xs[i-1]),Mathf.Abs(y-ys[d])/(z-zs[j-1]));
                    var finish=y<SeaLevel+1.2f ? Finish.Sand :
                        slope>1.08f ? Finish.Scree : Finish.Meadow;
                    grid.Face(c,b,a,d,finish);
                }
                return grid;
            }
        }

        internal enum Finish
        {
            Road,Kerb,Tiles,Plaza,Gravel,Trail,Meadow,Scree,Sand,Brook,Sea,
            Concrete,Iron,Timber,White,Black,Amber
        }
        // Fixed winding. Each material costs one draw per batch, not one per station/prop.
        internal sealed class Batch
        {
            public readonly List<Vector3> pos=new List<Vector3>();
            public readonly List<Vector2> uv=new List<Vector2>();
            public readonly Dictionary<Finish,List<int>> faces=new Dictionary<Finish,List<int>>();
            public void Point(Vector3 p,Vector2 t){pos.Add(p);uv.Add(t);}
            public void Face(int a,int b,int c,int d,Finish finish)
            {
                if(!faces.TryGetValue(finish,out var f)) faces.Add(finish,f=new List<int>());
                f.Add(a); f.Add(b); f.Add(c); f.Add(a); f.Add(c); f.Add(d);
            }
            public void Quad(Vector3 a,Vector3 b,Vector3 c,Vector3 d,Finish finish,float repeat=1)
            {
                int n=pos.Count;
                Point(a,new Vector2(0,0));Point(b,new Vector2(0,(a-b).magnitude/repeat));
                Point(c,new Vector2((c-b).magnitude/repeat,(a-b).magnitude/repeat));
                Point(d,new Vector2((d-a).magnitude/repeat,0)); Face(n,n+1,n+2,n+3,finish);
            }
            // Cross-section left → right, along increasing station. Horizontal UVs follow
            // the alignment, so the cobbles and aggregate turn together with the path.
            public void Strip(Route plan,Func<Knot,Vector3> left,Func<Knot,Vector3> right,Finish finish,
                              float vRepeat,float uRepeat=0,int first=0,int last=int.MaxValue)
            {
                for(int i=first;i<plan.nodes.Count && i<=last;i++)
                {
                    var k=plan.nodes[i];
                    var a=left(k);var b=right(k);int n=pos.Count;
                    Point(a,new Vector2(0,k.s/vRepeat));
                    Point(b,new Vector2(uRepeat>0 ? (b-a).magnitude/uRepeat : 1,k.s/vRepeat));
                    if (i>first) Face(n-2,n,n+1,n-1,finish);
                }
            }
        }
        void Add(string label,Batch data,bool collide)
        {
            var obj=new GameObject(label);
            obj.transform.SetParent(transform,false);
            var mesh=Keep(new Mesh {name=label});
            if(data.pos.Count>65534) mesh.indexFormat=IndexFormat.UInt32;
            mesh.SetVertices(data.pos);mesh.SetUVs(0,data.uv);
            mesh.subMeshCount=data.faces.Count;
            var materials=new List<Material>();
            foreach(var pair in data.faces)
            {
                mesh.SetTriangles(pair.Value,materials.Count,false);
                materials.Add(MaterialFor(pair.Key));
            }
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            obj.AddComponent<MeshFilter>().sharedMesh=mesh;
            var render=obj.AddComponent<MeshRenderer>();
            render.sharedMaterials=materials.ToArray();
            if (collide)
            {
                var shape=obj.AddComponent<MeshCollider>();
                shape.sharedMesh=mesh;
                if (shape.sharedMesh!=obj.GetComponent<MeshFilter>().sharedMesh)
                    throw new InvalidOperationException("Mesh mismatch: "+label);
            }
            else render.shadowCastingMode=ShadowCastingMode.Off;
        }

        internal static Batch RoadGeometry(Route line)
        {
            var deck=new Batch();
            deck.Strip(line,k=>k.Side(-HalfWidth),k=>k.Side(HalfWidth),Finish.Road,8);
            for (int sign=-1;sign<=1;sign+=2)
            {
                var side=sign;
                Func<Knot,Vector3> inward=k=>k.Side(side*HalfWidth);
                Func<Knot,Vector3> edge=k=>k.Side(side*(side<0 ? k.leftWidth : k.rightWidth));
                Func<Knot,Vector3> kerb=k=>k.Side(side*(HalfWidth+.18f));
                int end=(int)((120+45)/Step);
                deck.Strip(line,side<0?kerb:inward,side<0?inward:kerb,Finish.Kerb,1,0,0,end);
                deck.Strip(line,side<0?edge:kerb,side<0?kerb:edge,Finish.Tiles,2,2,0,end);
                deck.Strip(line,side<0?edge:inward,side<0?inward:edge,Finish.Gravel,3.8f,3.8f,end);
            }
            return deck;
        }
        void BuildRoad()
        {
            Add("02 | souvislá vozovka a chodníky",RoadGeometry(road),true);
            var walk=new Batch();
            walk.Strip(path,k=>k.Side(-k.leftWidth),k=>k.Side(k.rightWidth),Finish.Trail,3.5f);
            Add("Podél potoka | pěšina",walk,true);

            // Thin buried skirt closes the lip between the independent walkable mesh
            // and the unperturbed verges. No duplicate collision outside the deck.
            var taper=new Batch();
            foreach (var line in new[]{road,path}) for(int sign=-1;sign<=1;sign+=2)
            {
                int side=sign;
                Func<Knot,Vector3> inner=k=>k.Side(side<0 ? -k.leftWidth : k.rightWidth);
                Func<Knot,Vector3> outer=k=>{
                    var a=inner(k)+k.right*side*.48f;
                    a.y=Mathf.Clamp(land.Height(a.x,a.z)-.026f,a.y-.22f,a.y-.07f);
                    return a;
                };
                int first=line==road ? (int)((61+45)/Step) : 0;
                taper.Strip(line,side<0?outer:inner,side<0?inner:outer,Finish.Gravel,3.8f,3.8f,first);
            }
            var endK=road.Last;
            taper.Quad(endK.Side(-endK.leftWidth),endK.Side(-endK.leftWidth)+endK.forward*.56f-Vector3.up*.12f,
                endK.Side(endK.rightWidth)+endK.forward*.56f-Vector3.up*.12f,endK.Side(endK.rightWidth),Finish.Gravel,3.8f);
            Add("Zapouštěná krajnice",taper,false);
        }

        void BuildBrook()
        {
            var water=new Batch();
            water.Strip(river,k=>k.Side(-k.leftWidth-.54f),k=>k.Side(k.rightWidth+.54f),Finish.Brook,4,4);
            var banks=new Batch();
            for(int sign=-1;sign<=1;sign+=2)
            {
                int side=sign;
                Func<Knot,Vector3> toe=k=>k.Side(side*k.leftWidth)-Vector3.up*.21f;
                Func<Knot,Vector3> shore=k=>k.Side(side*(k.leftWidth+.29f))+Vector3.up*.10f;
                Func<Knot,Vector3> edge=k=>{
                    var a=k.Side(side*(k.leftWidth+1.6f));
                    a.y=land.Height(a.x,a.z)-.04f;
                    return a;
                };
                banks.Strip(river,side<0?shore:toe,side<0?toe:shore,Finish.Scree,3.2f,3.2f);
                banks.Strip(river,side<0?edge:shore,side<0?shore:edge,Finish.Scree,3.2f,3.2f);
            }
            Add("Údolí | břehy",banks,false);
            Add("Potok",water,false);

            var sea=new Batch();
            sea.Quad(new Vector3(-3600,SeaLevel,-3600),new Vector3(-3600,SeaLevel,3600),
                     new Vector3(3600,SeaLevel,3600),new Vector3(3600,SeaLevel,-3600),Finish.Sea,60);
            Add("Širé moře",sea,false);
        }

        // Boxes here are single-batch construction parts, not hundreds of independent renderers.
        void Beam(Vector3 p,Vector3 q,float width,float height,Finish finish,bool block=false)
        {
            if (!details.TryGetValue(finish,out var b)) details.Add(finish,b=new Batch());
            var d=q-p;
            var axis=Quaternion.LookRotation(d,Vector3.up);
            var x=axis*Vector3.right*(.5f*width);
            var y=axis*Vector3.up*(.5f*height);
            b.Quad(p-x+y,q-x+y,q+x+y,p+x+y,finish);
            b.Quad(p+x-y,q+x-y,q-x-y,p-x-y,finish);
            b.Quad(p-x-y,q-x-y,q-x+y,p-x+y,finish);
            b.Quad(p+x+y,q+x+y,q+x-y,p+x-y,finish);
            b.Quad(p-x-y,p-x+y,p+x+y,p+x-y,finish);
            b.Quad(q+x-y,q+x+y,q-x+y,q-x-y,finish);
            if(block)
            {
                var obj=new GameObject("Zábradlí");
                obj.transform.SetParent(transform,false);
                obj.transform.localPosition=(p+q)*.5f;
                obj.transform.localRotation=axis;
                obj.AddComponent<BoxCollider>().size=new Vector3(width,height,d.magnitude);
            }
        }
        void Post(Vector3 p,float w,float h,float depth,Finish finish)
        {
            var centre=p+Vector3.up*(h*.5f);
            Beam(centre-Vector3.forward*depth*.5f,centre+Vector3.forward*depth*.5f,w,h,finish);
        }
        void BuildEdges()
        {
            var up=Vector3.up;
            // Keep the entire carriageway and both paths on the same road mesh through the bridge.
            Beam(XZ(0,77)-up*.31f,XZ(0,99)-up*.31f,11.63f,.58f,Finish.Concrete);
            foreach(float z in new[]{77,99}) Post(XZ(0,z)-up*3.9f,11.55f,3.84f,1.3f,Finish.Concrete);
            for(int side=-1;side<=1;side+=2)
            {
                float x=5.62f*side;
                var a=XZ(x,77);var b=XZ(x,99);
                Beam(a+up*.117f,b+up*.117f,.31f,.24f,Finish.Concrete,true);
                Beam(a+up*1.04f,b+up*1.04f,.092f,.084f,Finish.Iron,true);
                Beam(a+up*.47f,b+up*.47f,.048f,.055f,Finish.Iron);
                for(int i=0;i<=88;i++)
                {
                    bool main=i%8==0;
                    Post(a+Vector3.forward*(i*.25f)+up*.23f,main?.092f:.029f,.81f,main?.10f:.034f,Finish.Iron);
                }
                foreach(var k in new[]{a,b}) Post(k,.39f,1.13f,.46f,Finish.Concrete);
            }
            // Outside shoulder delineators; no floating or centerline obstacles.
            for(float s=143;s<389;s+=22)
                for(int sign=-1;sign<=1;sign+=2)
                {
                    var r=road.At(s);
                    var p=r.Side(sign*(r.rightWidth-.18f));
                    Post(p,.115f,.78f,.067f,Finish.White);
                    Post(p+.59f*up,.119f,.145f,.071f,Finish.Black);
                    var h=p+.65f*up;
                    Beam(h-r.forward*.055f,h-r.forward*.031f,.068f,.061f,sign>0 ? Finish.Amber : Finish.White);
                }
            // The trail intersects the deck at s432, so leave a generous four-metre gate.
            foreach (var range in new[]{new Vector2(424,429.5f),new Vector2(434.5f,444)})
            {
                var a=road.At(range.x).Side(-11.03f);var b=road.At(range.y).Side(-11.03f);
                Beam(a+.91f*up,b+.91f*up,.128f,.113f,Finish.Timber,true);
                Beam(a+.45f*up,b+.45f*up,.07f,.075f,Finish.Timber);
                int n=Mathf.CeilToInt((a-b).magnitude/2f);
                for(int i=0;i<=n;i++)Post(Vector3.Lerp(a,b,(float)i/n),.118f,.98f,.122f,Finish.Timber);
            }
            var end=road.Last;
            var v=end.forward*1.18f;
            Beam(end.Side(-4)+v+.79f*up,end.Side(4)+v+.79f*up,.12f,.18f,Finish.Timber,true);
            for(int i=-3;i<=3;i+=2) Post(end.Side(i)+v-up*.12f,.16f,1.02f,.16f,Finish.Timber);
        }

        static Color32 Tint(Finish f)
        {
            switch(f)
            {
                case Finish.Road: return new Color32(93,94,96,255);
                case Finish.Kerb: return new Color32(179,176,168,255);
                case Finish.Tiles: return new Color32(180,172,157,255);
                case Finish.Plaza: return new Color32(169,162,154,255);
                case Finish.Gravel: return new Color32(150,140,123,255);
                case Finish.Trail: return new Color32(178,152,115,255);
                case Finish.Meadow: return new Color32(117,144,72,255);
                case Finish.Scree: return new Color32(129,125,109,255);
                case Finish.Sand: return new Color32(184,168,126,255);
                case Finish.Brook: return new Color32(59,130,130,255);
                case Finish.Sea: return new Color32(52,119,145,255);
                case Finish.Concrete: return new Color32(161,157,139,255);
                case Finish.Iron: return new Color32(50,74,75,255);
                case Finish.Timber: return new Color32(126,84,48,255);
                case Finish.White: return new Color32(232,231,211,255);
                case Finish.Amber: return new Color32(255,131,19,255);
                default: return new Color32(52,52,48,255);
            }
        }
        Material MaterialFor(Finish f)
        {
            if(palette.TryGetValue(f,out var mat))return mat;
            mat=Keep(new Material(lit){name="Kamenice | "+f});
            bool isWater=f==Finish.Brook || f==Finish.Sea;
            if(mat.HasProperty("_Smoothness"))mat.SetFloat("_Smoothness",isWater?.77f:(f==Finish.Iron?.38f:.18f));
            if(mat.HasProperty("_Metallic"))mat.SetFloat("_Metallic",f==Finish.Iron?.36f:0);
            if((int)f<=(int)Finish.Sea)
            {
                int n=f==Finish.Road || f==Finish.Meadow ? 512 : 256;
                var tex=Keep(new Texture2D(n,n,TextureFormat.RGBA32,true,false) {
                    name=f+" | metrický vzorek",wrapMode=TextureWrapMode.Repeat,
                    filterMode=FilterMode.Trilinear,anisoLevel=8});
                var data=new Color32[n*n];
                for(int y=0;y<n;y++)for(int x=0;x<n;x++)data[y*n+x]=Pixel(f,x,y,n);
                tex.SetPixels32(data);
                tex.Apply(true,true);
                mat.SetTexture(mat.HasProperty("_BaseMap") ? "_BaseMap" : "_MainTex",tex);
            }
            else mat.SetColor(mat.HasProperty("_BaseColor")?"_BaseColor":"_Color",Tint(f));
            palette.Add(f,mat);
            return mat;
        }

        static float Hash(int x,int y)
        {
            unchecked
            {
                uint h=(uint)x*0x85ebca6bu+(uint)y*0xc2b2ae35u+0x9e3779b9u;
                h=(h^(h>>16))*0x7feb352du;h=(h^(h>>15))*0x846ca68bu;
                return ((h^(h>>16))&65535u)*(1f/65535f)-.5f;
            }
        }
        static float Noise(float u,float v,int n)
        {
            float x=u*n,y=v*n;
            int ix=Mathf.FloorToInt(x),iy=Mathf.FloorToInt(y);
            float a=x-ix,b=y-iy;a=a*a*(3-2*a);b=b*b*(3-2*b);
            int nextX=(ix+1)%n,nextY=(iy+1)%n;
            return Mathf.LerpUnclamped(Mathf.LerpUnclamped(Hash(ix,iy),Hash(nextX,iy),a),
                Mathf.LerpUnclamped(Hash(ix,nextY),Hash(nextX,nextY),a),b);
        }
        static byte Byte(float f) => (byte)Mathf.Clamp(f,0,255);
        internal static Color32 Pixel(Finish f,int x,int y,int n)
        {
            var c=Tint(f);
            float u=(x+.5f)/n,v=(y+.5f)/n;
            float grain=Hash(x,y);
            float macro=Noise(u,v,5);
            float grit=Noise(u,v,45);
            float l=grain*32+macro*15+grit*16;
            if(f==Finish.Road)
            {
                float offset=Mathf.Abs(u-.5f)*6.8f;
                float tire=Mathf.Abs(Mathf.Abs(offset-1.6f)-.78f);
                l-=Ease(.46f,.09f,tire)*7 +Ease(3.05f,3.37f,offset)*11;
                float jitter=.012f*grain+.008f*grit;
                if((offset<.056f+jitter && v>.22f && v<.59f)
                    || Mathf.Abs(offset-3.136f)<.052f+jitter)
                {
                    float paint=133+27*grain+23*grit;
                    l+=grain<-.444f ? paint*.47f:paint;
                    c.b-=12;
                }
            }
            else if(f==Finish.Kerb || f==Finish.Tiles || f==Finish.Plaza)
            {
                int m=f==Finish.Kerb?1:f==Finish.Plaza?16:6;
                int rows=f==Finish.Kerb?1:f==Finish.Plaza?20:8;
                int iy=(int)(v*rows);
                float unit=u*m+(iy&1)*.5f;
                int ix=(int)unit;
                float a=unit-ix,b=v*rows-iy;
                float joint=Mathf.Min(Mathf.Min(a,1-a),Mathf.Min(b,1-b));
                l+=Hash(ix%m,iy)*25;
                l-=Ease(.059f,.006f,joint)*51;
                l+=a<.088f || b<.075f ? 5:0;
            }
            else if(f==Finish.Meadow)
            {
                float patch=Noise(u,v,12);
                c.r=Byte(c.r+patch*27);
                c.b=Byte(c.b-patch*13);
                l+=macro*28+Noise(u,v,112)*29;
            }
            else if (f==Finish.Trail || f==Finish.Gravel)
            {
                l+=Noise(u,v,110)*28;
                if (f==Finish.Trail)
                {
                    float worn=Ease(.26f,.49f,Mathf.Abs(u-.5f)+macro*.13f+grit*.07f);
                    l-=worn*20; c.g=Byte(c.g+worn*16);
                }
            }
            else if(f==Finish.Sea || f==Finish.Brook)
            {
                float wave=Mathf.Sin(6.283185f*(v*42+u*5+macro*.94f+grit*.22f));
                l=grit*9+macro*21+wave*6+grain*5;
                if(f==Finish.Brook && wave>.85f && grit>.15f)l+=31;
            }
            return new Color32(Byte(c.r+l),Byte(c.g+l),Byte(c.b+l),255);
        }
    }
}
