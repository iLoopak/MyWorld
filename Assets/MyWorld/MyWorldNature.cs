// MyWorld | Les a remízky. Authored, original Blender meshes, no external art.
// Load once after MyWorldSurface.Build. The return route/road/stream own their margins.
using System;
using System.IO;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Obj = UnityEngine.Object;

namespace MyWorld
{
    [DisallowMultipleComponent]
    public sealed class MyWorldNature : MonoBehaviour
    {
        const int Seed = 573103, TreeTypes = 8, CoverTypes = 7;
        const string ResourceName = "MyWorldNature";
        const string RootName = "Kamenice | les a remízky";
        static readonly float[] Radii = { .235f,.255f,.18f,.29f,.315f,.293f,.165f,.33f };
        static readonly float[] Heights = { 15f,18.3f,12.5f,16.3f,12.7f,10.6f,13.8f,11.1f };
        readonly Mesh[,] forms = new Mesh[TreeTypes+CoverTypes,3];
        readonly List<Obj> owned = new List<Obj>();
        readonly Dictionary<int,Cell> cells = new Dictionary<int,Cell>();
        readonly List<Vector2> routes = new List<Vector2>();
        System.Random random;
        MyWorldSurface surface;
        Material foliage;
        Vector2 eye, axis;
        float sight;
        int trees, conifers, distant, cover, hero, capsules, views, batches, highTriangles, lowTriangles;
        public int TreeCount => trees;
        public int GroundCoverCount => cover;
        public int TrunkCount => capsules;
        public int RenderCellCount => cells.Count;

        // Identity world root, metres, +Y up, same as the authored surface.
        public static void Dress(MyWorldSurface surface)
        {
            if (!surface) throw new ArgumentNullException(nameof(surface));
            if (Array.IndexOf(Environment.GetCommandLineArgs(),"-noNature") >= 0 ||
                surface.transform.Find(RootName)) return;
            var bytes = Resources.Load<TextAsset>(ResourceName);
            Shader lit = Shader.Find("Universal Render Pipeline/Lit");
            if (!lit) lit = Shader.Find("Standard");
            if (!bytes || !lit)
            {
                Debug.LogWarning("[Nature] Disabled: Resources/MyWorldNature.bytes or lit shader unavailable.");
                return;
            }
            var go = new GameObject(RootName);
            go.transform.SetParent(surface.transform, false);
            var nature = go.AddComponent<MyWorldNature>();
            try { nature.Populate(surface, bytes.bytes, lit); }
            catch (Exception ex)
            {
                go.SetActive(false);
                if (Application.isPlaying) Destroy(go); else DestroyImmediate(go);
                Debug.LogException(ex);
            }
        }

        void Populate(MyWorldSurface s,byte[] source,Shader lit)
        {
            var clock = System.Diagnostics.Stopwatch.StartNew();
            surface=s;
            ReadKit(source,lit);
            random=new System.Random(Seed);
            eye=XZ(s.Lookout.position);
            axis=XZ(s.Square.position)-eye;
            sight=axis.magnitude;
            axis.Normalize();
            for(float i=0;i<s.Length;i+=5f) routes.Add(XZ(s.Road(i).position));
            for(float i=0;i<s.TrailLength;i+=5f) routes.Add(XZ(s.Trail(i).position));
            // Low branches and stones never dictate where the user can travel.
            for(float z=-91;z<469;z+=5.76f)
            for(float x=-142;x<248;x+=5.76f)
                Tree(x+R(-2f,2f),z+R(-2f,2f),false);
            // Outer ridges keep their silhouette; no camera/fog adjustments or distance cut.
            for(float z=-300;z<725;z+=11.2f)
            for(float x=-476;x<657;x+=11.2f)
            {
                float px=x+R(-4,4),pz=z+R(-4,4);
                if (px< -146 || px>252 || pz< -95 || pz>474) Tree(px,pz,true);
            }
            for(float i=65;i<s.Length;i+=R(1.7f,3.8f)) Verge(s.Road(i),R(6,11));
            for(float i=0;i<s.TrailLength;i+=R(1.1f,2.8f)) Verge(s.Trail(i),R(1.8f,5.6f));
            for(float i=0;i<s.BrookLength;i+=R(1.3f,3.4f)) Verge(s.Brook(i),R(4.1f,8.5f),true);
            foreach(var pair in cells) Build(pair.Value);
            routes.Clear();
            Debug.Log($"[Nature] seed={Seed} trees={trees} (conifers={conifers}, highland={distant}, roadside={hero}) cover={cover} trunks={capsules} cells={cells.Count} retainedSkyGap={views} renderMeshes={batches} detailedTris={highTriangles} farTris={lowTriangles} buildMs={clock.ElapsedMilliseconds}");
        }

        static Vector2 XZ(Vector3 v) => new Vector2(v.x,v.z);
        float R(float min=0,float max=1) => min+(max-min)*(float)random.NextDouble();
        float RouteGap(float x,float z)
        {
            float sq=float.MaxValue;
            for(int i=0;i<routes.Count;i++)
            {
                var a=routes[i];float dx=x-a.x,dz=z-a.y;
                float d=dx*dx+dz*dz;
                if(d<sq)sq=d;
            }
            return Mathf.Sqrt(sq);
        }
        bool ViewCorridor(float x,float z)
        {
            Vector2 diff=new Vector2(x-eye.x,z-eye.y);
            float along=Vector2.Dot(axis,diff);
            if(along< -3 || along>sight+36)return false;
            return Mathf.Abs(diff.x*axis.y-diff.y*axis.x) < 8f+.096f*along;
        }
        static float Pattern(float x,float z) =>
            .52f*Mathf.Sin(.054f*x+.013f*z+1.6f*Mathf.Sin(.029f*z))+
            .31f*Mathf.Sin(.029f*x-.046f*z)+.17f*Mathf.Cos(.143f*x+.117f*z);
        void Tree(float x,float z,bool outer)
        {
            float grove=Pattern(x,z);
            float rate=outer ? .44f+grove*.63f : .52f+grove*.47f;
            if(z<94 && !outer)rate*=.5f;
            if(R()>rate)return;
            if(ViewCorridor(x,z)){views++;return;}
            if(!surface.CanPlant(x,z,2.75f))return;
            float y=surface.GroundY(x,z);
            if(y<MyWorldSurface.SeaLevel+4f)return;
            float gap=outer ? 1000 : RouteGap(x,z);
            bool full=gap<38f;
            bool fir=R()<Mathf.Clamp(.38f+z*.0014f+.19f*grove,.27f,.92f);
            int kind=fir ? random.Next(4) : (R()<.10f ? 7 : random.Next(4,7));
            float w=R(.78f,1.19f), h=R(.76f,1.16f);
            if(outer) { w*=1.24f; h*=1.12f; }
            // Sampled flair: same tree age varies by both latitude and opening in the canopy.
            var p=new Vector3(x,y-.035f,z);
            var shape=new Vector3(w,h,w*R(.84f,1.13f));
            Add(p,kind,shape,full?0:outer?2:1,outer);
            trees++;
            if(fir)conifers++;
            if(full)hero++;
            if(outer){distant++;return;}
            // Static trunk at soil level; never collision from canopies or ground scatter.
            var trunk=new GameObject("Kmen");
            trunk.transform.SetParent(transform,false);
            trunk.transform.localPosition=p;
            var col=trunk.AddComponent<CapsuleCollider>();
            col.height=Heights[kind]*h*(fir?.65f:.36f);
            col.center=new Vector3(0,col.height*.5f-.25f,0);
            col.radius=Radii[kind]*w*.88f;
            capsules++;
            if(gap<54f && R()<.5f)
            {
                int type=R()<.16f ? 10 : random.Next(8,10);
                Plant(x+R(.85f,1.7f),z+R(-1.6f,1.6f),type,R(.71f,1.34f));
                if(R()<.51f)Plant(x-R(.5f,1.2f),z+R(-1,1),12,R(.84f,1.54f));
            }
        }
        void Verge(Pose at,float setback,bool bank=false)
        {
            Vector3 p=at.position+at.rotation*Vector3.right*(R()<.5f?setback:-setback);
            if(p.x< -126 || p.x>239 || p.z<57 || p.z>427)return;
            float r=R();
            int type = r<.19f ? 10 : !bank && r<.23f ? 11 : r<.43f ? random.Next(8,10) :
                r<.57f ? 12 : r<.88f ? 13 : 14;
            Plant(p.x,p.z,type,R(.72f,1.26f));
            int n=random.Next(2,6);
            for(int i=0;i<n;i++)
            {
                float a=R(0,6.2832f), d=R(.28f,1.75f);
                Plant(p.x+Mathf.Cos(a)*d,p.z+Mathf.Sin(a)*d,
                    bank ? 13 : random.Next(12,15), R(.61f,1.35f));
            }
        }
        void Plant(float x,float z,int kind,float size)
        {
            float radius=kind==11 ? 1.6f : kind<10 ? 1.45f : kind==10 ? 1.12f : .48f;
            if(!surface.CanPlant(x,z,radius*size+.18f))return;
            float y=surface.GroundY(x,z);
            if(y<MyWorldSurface.SeaLevel+2.18f)return;
            if(kind<10 && (new Vector2(x,z)-eye).sqrMagnitude<100)return;
            Add(new Vector3(x,y-.035f,z),kind,new Vector3(size,size*R(.78f,1.18f),size),0,false);
            cover++;
        }
        sealed class Cell
        {
            public bool outer;
            public readonly List<Stamp> stamps=new List<Stamp>(64);
        }
        struct Stamp
        {
            public int id, min;
            public Matrix4x4 trs;
        }
        void Add(Vector3 position,int kind,Vector3 scale,int min,bool outer)
        {
            float width=outer ? 167f : 48f;
            int x=Mathf.FloorToInt(position.x/width), z=Mathf.FloorToInt(position.z/width);
            int key=(outer ? 1000000 : 0)+(z+100)*256+x+100;
            if(!cells.TryGetValue(key,out Cell cell))
                cells.Add(key,cell=new Cell {outer=outer});
            cell.stamps.Add(new Stamp {id=kind,min=min,
                trs=Matrix4x4.TRS(position,Quaternion.AngleAxis(R(0,360),Vector3.up),scale)});
        }
        void Build(Cell cell)
        {
            var holder=new GameObject(cell.outer?"Hřeben":"Porost");
            holder.transform.SetParent(transform,false);
            var levels=new List<LOD>(3);
            int start=2;
            foreach(var s in cell.stamps)if(s.min<start)start=s.min;
            var parts=new List<CombineInstance>(cell.stamps.Count);
            const float size=48;
            for(int level=start;level<3;level++)
            {
                parts.Clear();
                int vertices=0;
                foreach(var s in cell.stamps)
                {
                    if(s.id>=TreeTypes && (level==2 || (level==1 && s.id>=12)))continue;
                    Mesh asset=forms[s.id,Mathf.Max(level,s.min)];
                    vertices+=asset.vertexCount;
                    parts.Add(new CombineInstance {mesh=asset,transform=s.trs});
                }
                if(parts.Count==0)continue;
                var mesh=Keep(new Mesh {name="Porost "+level});
                if(vertices>65534)mesh.indexFormat=IndexFormat.UInt32;
                mesh.CombineMeshes(parts.ToArray(),true,true,false);
                int tris=(int)mesh.GetIndexCount(0)/3;
                if(level==start)highTriangles+=tris;
                if(level==2)lowTriangles+=tris;
                mesh.UploadMeshData(true);
                var go=new GameObject("LOD "+level);
                go.transform.SetParent(holder.transform,false);
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                var renderer=go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial=foliage;
                renderer.shadowCastingMode=level==2 ? ShadowCastingMode.Off : ShadowCastingMode.On;
                renderer.lightProbeUsage=LightProbeUsage.Off;
                renderer.reflectionProbeUsage=ReflectionProbeUsage.Off;
                batches++;
                if(level==start)holder.transform.localPosition=Vector3.zero;
                float threshold=level==0?.51f:level==1?.205f:.0001f;
                levels.Add(new LOD(threshold,new Renderer[]{renderer}));
            }
            if(start<2)
            {
                var group=holder.AddComponent<LODGroup>();
                group.SetLODs(levels.ToArray());
                group.localReferencePoint=levels[0].renderers[0].localBounds.center;
                group.size=size;
            }
            cell.stamps.Clear();
        }
        void ReadKit(byte[] bytes,Shader shader)
        {
            using var r=new BinaryReader(new MemoryStream(bytes,false));
            if(r.ReadUInt32()!=0x324E574D)throw new InvalidDataException("Expected MWN2 nature kit");
            var palette=Keep(new Texture2D(16,16,TextureFormat.RGB24,false,false)
                {name="Kamenice | tóny vegetace",filterMode=FilterMode.Bilinear,wrapMode=TextureWrapMode.Clamp});
            palette.LoadRawTextureData(r.ReadBytes(16*16*3));
            palette.Apply(false,true);
            foliage=Keep(new Material(shader){name="Kamenice | les"});
            if(foliage.HasProperty("_BaseMap"))foliage.SetTexture("_BaseMap",palette);
            else foliage.mainTexture=palette;
            if(foliage.HasProperty("_Smoothness"))foliage.SetFloat("_Smoothness",.075f);
            int count=r.ReadInt32();
            if(count!=TreeTypes*3+CoverTypes*2)throw new InvalidDataException("Nature family count");
            for(int i=0;i<count;i++)
            {
                int id=r.ReadInt32(),lod=r.ReadInt32(),nv=r.ReadInt32(),nf=r.ReadInt32();
                if((uint)id>=TreeTypes+CoverTypes || (uint)lod>=(id<TreeTypes?3u:2u) ||
                   nv<3 || nv>65534 || nf<=0 || nf>100000 || forms[id,lod])
                    throw new InvalidDataException("Nature kit record");
                var v=new Vector3[nv];var n=new Vector3[nv];var uv=new Vector2[nv];
                for(int j=0;j<nv;j++)
                {
                    v[j]=new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
                    n[j]=new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
                    uv[j]=new Vector2(r.ReadSingle(),r.ReadSingle());
                }
                var indices=new int[nf*3];
                for(int j=0;j<indices.Length;j++)indices[j]=r.ReadUInt16();
                forms[id,lod]=Keep(new Mesh {name="Les "+id+"/"+lod,vertices=v,normals=n,uv=uv,triangles=indices});
            }
            if(r.BaseStream.Position!=r.BaseStream.Length)throw new InvalidDataException("Trailing nature data");
        }
        T Keep<T>(T obj) where T:Obj {owned.Add(obj);return obj;}
        void OnDestroy()
        {
            foreach(var a in owned)
                if(a){if(Application.isPlaying)Destroy(a);else DestroyImmediate(a);}
        }
    }
}
