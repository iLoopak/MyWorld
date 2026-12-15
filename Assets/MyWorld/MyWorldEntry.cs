using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace MyWorld {
    public sealed class MyWorldEntry : MonoBehaviour {
        Material masonry, glass;
        readonly List<MyWorldTownPaving.Frontage> frontages=new List<MyWorldTownPaving.Frontage>();
        MyWorldSurface surface;
        MyWorldMotion motion;
        GUIStyle controls;
        float hudSince;
        static bool Has(string arg) => Array.IndexOf(Environment.GetCommandLineArgs(),arg)>=0;
        void Start() {
            surface=MyWorldSurface.Build(transform, deferTownPaving:true);
            BuildStreet();
            surface.CompleteTownPaving(Has("-legacyTownPaving") ? Array.Empty<MyWorldTownPaving.Frontage>() : frontages);
            if (!Has("-graybox") && !Has("-legacyTownPaving") && !Has("-noTownFurniture"))
                MyWorldTownFurniture.Build(surface,masonry,glass);
            if (!Has("-graybox")) MyWorldNature.Dress(surface);
            Physics.SyncTransforms();
            if(Has("-worldProof")) {
                StartCoroutine(Proof());
                return;
            }
            motion=new GameObject("Movement and camera").AddComponent<MyWorldMotion>();
            motion.Begin(surface.VehicleSpawn,null);
            hudSince=Time.unscaledTime;
        }
        void OnGUI() {
            if(!motion)return;
            controls??=new GUIStyle(GUI.skin.label) {
                fontSize=15, normal={textColor=new Color(.94f,.95f,.91f)}
            };
            bool intro=Time.unscaledTime-hudSince<12;
            string label=motion.InVehicle?$"{motion.SpeedKmh:0} km/h   ·   "+motion.Hint:motion.Hint;
            if(intro) label+=(string.IsNullOrEmpty(label)?"":"    |    ")+"WASD pohyb   ·   E auto   ·   R návrat";
            if(string.IsNullOrWhiteSpace(label))return;
            float w=Mathf.Min(Screen.width-24,controls.CalcSize(new GUIContent(label)).x+26);
            GUI.color=new Color(.09f,.12f,.10f,.83f);
            GUI.DrawTexture(new Rect(12,Screen.height-49,w,32),Texture2D.whiteTexture);
            GUI.color=Color.white;
            GUI.Label(new Rect(23,Screen.height-46,w-15,26),label,controls);
        }
        void BuildStreet() {
            if(Has("-graybox"))return;
            var shader=Shader.Find("Universal Render Pipeline/Lit");
            if(!shader)throw new InvalidOperationException("URP lit unavailable");
            var atlas=Resources.Load<Texture2D>("MyWorld/Buildings/MW_Architecture");
            masonry=new Material(shader) {name="MyWorld town atlas"};
            if(atlas)masonry.SetTexture("_BaseMap",atlas);
            masonry.SetFloat("_Smoothness",.27f);
            glass=new Material(shader) {name="MyWorld town glazing",color=new Color(.27f,.34f,.38f)};
            if(atlas) { glass.SetTexture("_BaseMap",atlas); glass.color=Color.white; }
            glass.SetFloat("_Smoothness",.60f);
            glass.SetFloat("_Metallic",.12f);
            Place("Hostinec", -13f, -24f,-90);
            Place("Pekarna", -11.9f, -8f,-90);
            Place("Drogerie", -13f, 27f,-90);
            Place("Dum", 12.1f, 13f,91);
            Place("Dum", 12.7f, -2f,86);
            Place("Dum", 14.5f, 31.5f,94);
            Place("Radnice", -42.35f, 12f,-90);
            Place("RohovyDum", 12.8f, -19.5f,90);
            Place("Studna", -25f, 17f,-22);
        }
        void Place(string name, float x,float z,float yaw) {
            var prefab=Resources.Load<GameObject>("MyWorld/Buildings/"+name);
            if(!prefab) {
                Debug.LogWarning("MyWorld: model missing: "+name);
                return;
            }
            var go=Instantiate(prefab,new Vector3(x,surface.GroundY(x,z),z),Quaternion.Euler(0,yaw,0),transform);
            go.name=name;
            foreach(var r in go.GetComponentsInChildren<Renderer>(true)) {
                if(r is not MeshRenderer) continue;
                var m=r.sharedMaterials;
                for(int i=0;i<m.Length;i++){
                    string label=m[i]?m[i].name:string.Empty;
                    if(label.IndexOf("Glass",StringComparison.OrdinalIgnoreCase)>=0)m[i]=glass;
                    else if(masonry.GetTexture("_BaseMap"))m[i]=masonry;
                }
                r.sharedMaterials=m;
            }
            // Doors remain closed; recessed thresholds keep their measured treads.
            if(MyWorldTownPaving.Profile(name,out var profile))
                frontages.Add(MyWorldTownPaving.Register(name,profile,go.transform,surface.transform));
            else
            {
                Vector2 size=name=="Studna"?new Vector2(1.7f,1.7f):new Vector2(11,9);
                float height=name=="Studna"?1.5f:5.3f;
                var col=go.AddComponent<BoxCollider>();col.center=new Vector3(0,height*.5f,0);col.size=new Vector3(size.x,height,size.y);
            }
        }
        IEnumerator Proof() {
            yield return null;
            int missing=0,samples=0;
            float maxSlope=0,maxRollTurn=0;
            Pose old=surface.Road(0);
            for(float d=0;d<=surface.Length;d+=.4f) {
                var p=surface.Road(d);
                var edge=p.rotation*Vector3.right;
                for(int k=-1;k<=1;k++){
                    var gp=p.position+edge*(k*2.15f);
                    if(!Physics.Raycast(gp+Vector3.up*1.6f,Vector3.down,out var hit,3.55f,Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore) ||
                        Mathf.Abs(hit.point.y-gp.y)>.68f)missing++;
                    samples++;
                }
                Vector3 travel=p.position-old.position;
                float horizontal=new Vector2(travel.x,travel.z).magnitude;
                if(horizontal>.001f){
                    maxSlope=Mathf.Max(maxSlope,Mathf.Abs(travel.y)/horizontal);
                    maxRollTurn=Mathf.Max(maxRollTurn,Quaternion.Angle(p.rotation,old.rotation)/horizontal);
                }
                old=p;
            }
            Debug.Log($"MYWORLD ROAD {surface.Length:F1} m; {samples} probes; misses {missing}; max grade {maxSlope:P1}; rotation {maxRollTurn:F2} degrees/metre.");
            int trailMisses=0,trailSamples=0;
            float trailSlope=0;
            Pose oldTrail=surface.Trail(0);
            for(float d=0;d<=surface.TrailLength;d+=.45f) {
                var tp=surface.Trail(d);
                var edge=tp.rotation*Vector3.right;
                for(int k=-1;k<=1;k++){
                    var gp=tp.position+edge*(k*.42f);
                    if(!Physics.Raycast(gp+Vector3.up*1.35f,Vector3.down,out var hit,2.7f,Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore) ||
                        Mathf.Abs(hit.point.y-gp.y)>.48f)trailMisses++;
                    trailSamples++;
                }
                var delta=tp.position-oldTrail.position;
                float flat=new Vector2(delta.x,delta.z).magnitude;
                if(flat>.001f)trailSlope=Mathf.Max(trailSlope,Mathf.Abs(delta.y)/flat);
                oldTrail=tp;
            }
            Debug.Log($"MYWORLD TRAIL {surface.TrailLength:F1} m; {trailSamples} probes; misses {trailMisses}; max grade {trailSlope:P1}.");
            bool townCollider=TownPhysics();
            bool motionPassed=MotionProof();
            var cam=new GameObject("Proof camera").AddComponent<Camera>();
            cam.fieldOfView=61;cam.nearClipPlane=.13f;cam.farClipPlane=3200;
            try {
                Shoot(cam,"01-town",new Vector3(1.5f,3.15f,-22f),new Vector3(-3.2f,2.9f,13.2f));
                Shoot(cam,"08-town-paving",new Vector3(4.12f,2.19f,-17f),new Vector3(-8.1f,1.43f,-8.6f));
                Shoot(cam,"09-door-approaches",new Vector3(2.4f,2.20f,-5.7f),new Vector3(8.05f,1.15f,1.1f));
                Shoot(cam,"10-square-paving",new Vector3(-7.3f,2.12f,6.3f),new Vector3(-26.9f,1.85f,15.2f));
                var road=surface.Road(surface.Length*.51f);
                Shoot(cam,"02-forest-road",road.position+road.rotation*new Vector3(-6,4.7f,-8),road.position+road.rotation*new Vector3(0,1.3f,24));
                var lookout=surface.Lookout.position;
                Shoot(cam,"03-lookout",lookout+new Vector3(0,3.2f,0),surface.Square.position+Vector3.up*3);
                Shoot(cam,"04-island-horizon",lookout+new Vector3(0,7.3f,0),lookout+new Vector3(-550,-35,140));
                Shoot(cam,"05-island-aerial",new Vector3(-370,285,-355),new Vector3(70,-40,320));
            }catch(Exception e){Debug.LogError(e);Application.Quit(3);yield break;}
            bool good=missing==0&&samples>=900&&maxSlope<.17f&&trailMisses==0&&trailSamples>400&&motionPassed&&townCollider;
            Debug.Log(good?"MYWORLD PROOF PASS":"MYWORLD PROOF FAIL");
            Application.Quit(good?0:4);
        }
        bool MotionProof() {
            if(Has("-geometryOnly"))return true;
            var node=new GameObject("Motion proof");
            var drive=node.AddComponent<MyWorldMotion>();
            drive.ManualControl=true;
            drive.Begin(surface.VehicleSpawn,null);
            Vector3 eye=drive.View.transform.position;
            if(!drive.ToggleVehicle()) {Debug.Log("MYWORLD MOTION could not board");return false;}
            const float dt=1f/60f;
            drive.Advance(dt,Vector2.zero);
            float eyeMove=Vector3.Distance(eye,drive.View.transform.position);
            float progress=0,maxDeviation=0,maxVerticalStep=0;
            float maxSpeed=0;
            bool drivingCapture=false;
            float goal=surface.Length-22;
            for(int i=0;i<6200&&progress<goal;i++) {
                Vector3 p=drive.Vehicle.position;
                var nearest=surface.Road(progress).position;
                float best=(new Vector2(nearest.x-p.x,nearest.z-p.z)).sqrMagnitude;
                float chosen=progress;
                for(float s=Mathf.Max(0,progress-2);s<=Mathf.Min(goal+1,progress+10);s+=.4f){
                    var at=surface.Road(s).position;
                    float ds=new Vector2(at.x-p.x,at.z-p.z).sqrMagnitude;
                    if(ds<best){best=ds;chosen=s;}
                }
                progress=Mathf.Max(progress,chosen);
                maxDeviation=Mathf.Max(maxDeviation,Mathf.Sqrt(best));
                var target=surface.Road(Mathf.Min(surface.Length,progress+8));
                drive.DriveToward(target.position+target.rotation*new Vector3(1.3f,0,0),37,dt);
                maxSpeed=Mathf.Max(maxSpeed,drive.SpeedKmh);
                maxVerticalStep=Mathf.Max(maxVerticalStep,Mathf.Abs(drive.Vehicle.position.y-p.y));
                if(!drivingCapture&&progress>232){
                    var view=drive.View;
                    Shoot(view,"06-driving",view.transform.position,view.transform.position+view.transform.forward*24);
                    drivingCapture=true;
                }
            }
            var eyeAtStop=drive.View.transform.position;
            for(int i=0;i<180;i++)drive.Advance(dt,Vector2.zero,false,true);
            bool exit=drive.ToggleVehicle();
            drive.Advance(dt,Vector2.zero);
            float stopToExit=Vector3.Distance(eyeAtStop,drive.View.transform.position);
            bool finished=progress>=goal&&exit&&maxSpeed>26&&maxDeviation<3.6f&&maxVerticalStep<.35f&&eyeMove<.4f;
            Debug.Log($"MYWORLD MOTION {progress:F1}/{goal:F1} m, peak {maxSpeed:F1} km/h, road offset {maxDeviation:F2} m, max vertical step {maxVerticalStep:F3} m, board eye shift {eyeMove:F3} m, stop to exit {stopToExit:F2} m, dismount {exit}: {finished}");
            finished = WalkProof(drive) && finished;
            finished = TownWalk(drive) && finished;
            if(drive.View)drive.View.gameObject.SetActive(false);
            if(drive.Player)drive.Player.gameObject.SetActive(false);
            if(drive.Vehicle)drive.Vehicle.gameObject.SetActive(false);
            node.SetActive(false);
            return finished;
        }

        bool WalkProof(MyWorldMotion motion) {
            float total=surface.TrailLength;
            var start=surface.Trail(total-.35f);
            if(!motion.TeleportWalkerForProof(start.position,-(start.rotation*Vector3.forward))) {
                Debug.Log("MYWORLD WALK could not stage walker.");return false;
            }
            float along=total-.35f,maximumOffset=0,maximumStep=0;
            bool walkingCapture=false;
            for(int i=0;i<10500&&along>1.3f;i++){
                var foot=motion.Player.position;
                var closest=surface.Trail(along).position;
                float sqr=new Vector2(closest.x-foot.x,closest.z-foot.z).sqrMagnitude;
                float chosen=along;
                for(float s=Mathf.Max(0,along-2.6f);s<=along+.14f;s+=.14f){
                    var at=surface.Trail(s).position;
                    float dist=new Vector2(at.x-foot.x,at.z-foot.z).sqrMagnitude;
                    if(dist<sqr){sqr=dist;chosen=s;}
                }
                along=Mathf.Min(along,chosen);
                maximumOffset=Mathf.Max(maximumOffset,Mathf.Sqrt(sqr));
                motion.WalkToward(surface.Trail(Mathf.Max(0,along-1.30f)).position,1f/60f);
                maximumStep=Mathf.Max(maximumStep,Mathf.Abs(foot.y-motion.Player.position.y));
                if(!walkingCapture&&along<total*.74f){
                    var cam=motion.View;
                    Shoot(cam,"07-walking",cam.transform.position,cam.transform.position+cam.transform.forward*24);
                    walkingCapture=true;
                }
            }
            bool pass=along<=1.3f&&maximumOffset<1.10f&&maximumStep<.18f;
            Debug.Log($"MYWORLD WALK {total-along:F1}/{total:F1} m; path offset {maximumOffset:F2} m; max Z-step {maximumStep:F3} m: {pass}");
            return pass;
        }
// Optional helpers inside MyWorldEntry. Call TownPhysics() in the proof coroutine and
// TownWalk(drive) in MotionProof after WalkProof, while still in manual walking control.
// If you include -legacyTownPaving, leave the plot/building positions and camera exact.
bool TownPhysics()
{
    if(Has("-legacyTownPaving")) return true;
    int checkedSpots=0, failed=0;
    foreach(var item in frontages)
    {
        var nose=item.Landing;
        var street=item.Mouth(item.Profile.DoorX);
        int n=Mathf.Max(2,Mathf.CeilToInt(Vector3.Distance(street,nose)/.14f));
        for(int i=1;i<=n;i++)for(int k=-1;k<=1;k++)
        {
            var p=surface.transform.TransformPoint(Vector3.Lerp(street,nose,(float)i/n)+item.Across*(k*.33f));
            checkedSpots++;
            if(!Physics.Raycast(p+Vector3.up*1.1f,Vector3.down,out var h,1.3f,
                Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore) ||
                Mathf.Abs(h.point.y-p.y)>.006f)failed++;
        }
    }
    Debug.Log($"MYWORLD TOWN COLLIDER {checkedSpots} probes; errors {failed}.");
    return failed==0;
}
bool TownWalk(MyWorldMotion drive)
{
    if(Has("-legacyTownPaving")) return true;
    int checkedDoors=0,failed=0;
    foreach(var item in frontages)
    {
        var facing=-item.Out;
        var origin=item.Mouth(item.Profile.DoorX)+item.Out*.6f;
        var nose=item.Landing;
        if(!drive.TeleportWalkerForProof(surface.transform.TransformPoint(origin),facing))
        {failed++;continue;}
        // Walk from the ordinary sidewalk up onto the exterior apron/first treads.
        // Old buildings don't have a proper alcove, so don't try to cross the real wall.
        var stop=item.Local(item.Profile.DoorX,item.Profile.Nose.Y,
            Mathf.Max(item.Profile.Nose.Front+.09f,item.Profile.ClosedFace-.36f));
        stop=surface.transform.TransformPoint(stop);
        int n=Mathf.CeilToInt((Vector3.Distance(origin,nose)/1.8f+3)*60);
        for(int i=0;i<n;i++)
        {
            var d=drive.Player.position-stop;
            d.y=0;
            if(d.sqrMagnitude<=.12f*.12f)break;
            drive.WalkToward(stop,1f/60);
        }
        var error=drive.Player.position-stop;error.y=0;
        checkedDoors++;
        if(error.sqrMagnitude>.12f*.12f)failed++;
    }
    Debug.Log($"MYWORLD TOWN WALK {checkedDoors} doors; errors {failed}.");
    return failed==0;
}

        void Shoot(Camera cam,string name,Vector3 eye,Vector3 target) {
            string dir=Path.Combine(Directory.GetCurrentDirectory(),"Captures");
            Directory.CreateDirectory(dir);
            var rt=RenderTexture.GetTemporary(1440,810,24,RenderTextureFormat.ARGB32);
            var old=RenderTexture.active;
            try {
                cam.transform.SetPositionAndRotation(eye,Quaternion.LookRotation(target-eye));
                cam.targetTexture=rt;cam.Render();
                RenderTexture.active=rt;
                var snap=new Texture2D(1440,810,TextureFormat.RGB24,false);
                snap.ReadPixels(new Rect(0,0,1440,810),0,0);snap.Apply();
                File.WriteAllBytes(Path.Combine(dir,name+".png"),snap.EncodeToPNG());
                Destroy(snap);
            }finally{
                cam.targetTexture=null;RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);
            }
        }
    }
}
