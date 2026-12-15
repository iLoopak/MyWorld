using System;
using UnityEngine;
using Obj = UnityEngine.Object;

namespace MyWorld
{
    // One staged layout; coordinates and collider recipes match ArtSource/furniture-stats.json.
    // No carving, probes on moving bodies, or Light components are needed for this daylight pass.
    internal static class MyWorldTownFurniture
    {
        const string GroupName = "Náves | mobiliář";
        const string Prefix = "MyWorld/Furniture/";
        readonly struct At
        {
            public readonly string Name, Asset;
            public readonly float X, Z, Yaw;
            public At(string name, string asset, float x, float z, float yaw)
            { Name=name; Asset=asset; X=x; Z=z; Yaw=yaw; }
        }

        static readonly At[] Layout = {
            new At("bench-pump-side","Lavicka",-28.10f,19.65f,0),
            new At("bin-bench-side","Kos",-29.80f,19.57f,0),
            new At("lamp-north-west","LampaNavsi",-31.95f,21.10f,13),
            new At("lamp-south-east","LampaNavsi",-14.10f,4.35f,-30),
            new At("bench-south","LavickaBez",-24.10f,2.0f,180),
            new At("lamp-bakery","LampaUlice",-3.965f,-13.25f,-90),
            new At("bin-bakery","Kos",-6.70f,-4.60f,-90)
        };

        internal static void Build(MyWorldSurface surface, Material masonry, Material glass)
        {
            if (surface.transform.Find(GroupName)) return;
            var group = new GameObject(GroupName).transform;
            group.SetParent(surface.transform,false);
            int placed=0;
            foreach (var a in Layout)
            {
                var prefab=Resources.Load<GameObject>(Prefix+a.Asset);
                if (!prefab)
                {
                    Debug.LogWarning("MyWorld: missing furniture prefab "+a.Asset);
                    continue;
                }

                var spot=new GameObject(a.Name).transform;
                spot.SetParent(group,false);
                spot.localPosition=new Vector3(a.X,surface.GroundY(a.X,a.Z),a.Z);
                spot.localRotation=Quaternion.Euler(0,a.Yaw,0);
                var mesh=Obj.Instantiate(prefab,spot,false);
                mesh.name=a.Asset;
                var renderers=MaterialSlots(mesh,masonry,glass);

                switch(a.Asset)
                {
                    case "LampaNavsi":
                        Solid(spot,0,1.67f,0,.24f,3.34f,.24f);
                        Solid(spot,0,.048f,0,.388f,.096f,.388f);
                        Socket(spot,3.688f,0);
                        LampLod(spot,a.Asset,renderers,masonry,glass);
                        break;
                    case "LampaUlice":
                        Solid(spot,0,1.535f,0,.212f,3.07f,.212f);
                        Solid(spot,0,.049f,0,.329f,.098f,.329f);
                        Socket(spot,3.682f,-.654f);
                        LampLod(spot,a.Asset,renderers,masonry,glass);
                        break;
                    case "Lavicka":
                        Solid(spot,0,.270f,.005f,1.94f,.533f,.513f);
                        Solid(spot,0,.665f,.237f,1.928f,.52f,.138f);
                        break;
                    case "LavickaBez":
                        Solid(spot,0,.261f,0,1.711f,.522f,.561f);
                        break;
                    case "Kos":
                        Solid(spot,0,.568f,0,.416f,.664f,.420f);
                        Solid(spot,0,.113f,0,.270f,.225f,.270f);
                        break;
                }
                placed++;
            }
            Debug.Log($"MYWORLD TOWN FURNITURE {placed}/{Layout.Length}; lamps unlit.");
        }

        static MeshRenderer[] MaterialSlots(GameObject model,Material masonry,Material glass)
        {
            var renderers=model.GetComponentsInChildren<MeshRenderer>(true);
            foreach (var r in renderers)
            {
                var slots=r.sharedMaterials;
                for(int i=0;i<slots.Length;i++)
                {
                    string label=slots[i]?slots[i].name:string.Empty;
                    if(glass && label.IndexOf("Glass",StringComparison.OrdinalIgnoreCase)>=0)
                        slots[i]=glass;
                    else if(masonry && masonry.GetTexture("_BaseMap"))
                        slots[i]=masonry;
                }
                r.sharedMaterials=slots;
            }
            return renderers;
        }

        static void Solid(Transform root,float x,float y,float z,float w,float h,float d)
        {
            var c=root.gameObject.AddComponent<BoxCollider>();
            c.center=new Vector3(x,y,z);
            c.size=new Vector3(w,h,d);
        }

        static void Socket(Transform root,float y,float z)
        {
            var socket=new GameObject("LightEmitter").transform;
            socket.SetParent(root,false);
            socket.localPosition=new Vector3(0,y,z);
            socket.localRotation=Quaternion.LookRotation(Vector3.down,Vector3.forward);
        }

        static void LampLod(Transform root,string name,Renderer[] lod0,Material masonry,Material glass)
        {
            // Optional prefabs: keep the complete asset if LOD1 was not imported.
            var low=Resources.Load<GameObject>(Prefix+name+"_LOD1");
            if (!low || lod0.Length==0) return;
            var model=Obj.Instantiate(low,root,false);
            model.name=name+"_LOD1";
            var lod1=MaterialSlots(model,masonry,glass);
            if(lod1.Length==0){Obj.Destroy(model);return;}
            var group=root.gameObject.AddComponent<LODGroup>();
            group.SetLODs(new[]{new LOD(.04f,lod0),new LOD(0,lod1)});
            group.RecalculateBounds();
        }
    }
}
