// MyWorld | Guided road contact, independent of FixedUpdate and render frame rate.
// Unity 6.3, legacy Input Manager (or Both); no package or external art dependencies.
using System;
using System.Collections.Generic;
using UnityEngine;
using Object = UnityEngine.Object;

namespace MyWorld
{
    [DisallowMultipleComponent]
    public sealed class MyWorldMotion : MonoBehaviour
    {
        public Transform Vehicle { get; private set; }
        public Transform Player { get; private set; }
        public Camera View { get; private set; }
        public bool InVehicle { get; private set; }
        public bool ManualControl { get; set; }
        public float SpeedKmh => Mathf.Abs(car.speed) * 3.6f;
        public bool NearVehicle => Player && Vehicle &&
            (Player.position - Vehicle.position).sqrMagnitude <= 3.96f * 3.96f;
        public string Hint => errorTime > 0 ? error :
            InVehicle ? (SpeedKmh < 3.6f ? "E  Vystoupit" : string.Empty) :
            NearVehicle ? "E  Nastoupit" : string.Empty;

        const int Mask = Physics.DefaultRaycastLayers;
        const QueryTriggerInteraction Solid = QueryTriggerInteraction.Ignore;
        readonly RaycastHit[] occlusion = new RaycastHit[16];
        readonly Collider[] blockers = new Collider[16];
        readonly List<Object> owned = new List<Object>();
        Chassis car;
        Vector3 walk, foot, initialCar, initialPlayer, focus;
        float heading, stride, walkMix, yaw, pitch, freeOrbit, drivingMix, boom, roadSlope;
        float errorTime, enginePitch, opening;
        string error;
        bool started, remote, captured;
        Hatchback hatch;
        Walker walker;
        AudioSource engine, tyre;
        Vector3 lastMouse;
        bool dragging;

        // A marker puts our generated car at 'spawn'. If an actual vehicle visual
        // is supplied, its transform defines car pose and 'spawn' is the walk spawn.
        public void Begin(Transform spawn, Transform vehicle = null)
        {
            if (started) throw new InvalidOperationException("Motion.Begin may only be called once.");
            started = true;
            remote = Array.Exists(Environment.GetCommandLineArgs(), x => x == "-remoteMouse");
            Transform at = vehicle ? vehicle : spawn;
            initialCar = at ? at.position : Vector3.zero;
            heading = at ? at.eulerAngles.y : 0f;
            initialPlayer = vehicle && spawn && (spawn.position - initialCar).sqrMagnitude > 1.8f
                ? spawn.position : initialCar + Quaternion.Euler(0, heading, 0) * new Vector3(2.94f, 0f, -0.75f);

            Vehicle = vehicle && vehicle.GetComponentInChildren<Renderer>() ? vehicle : Node("Horská • hatchback");
            Player = Node("Chodec");
            var atelier = new Workshop(owned);
            if (Vehicle != vehicle) hatch = new Hatchback(atelier, Vehicle);
            walker = new Walker(atelier, Player);
            atelier.Seal();
            View = Camera.main;
            if (!View)
            {
                View = Node("Main Camera").gameObject.AddComponent<Camera>();
                View.gameObject.tag = "MainCamera";
                View.farClipPlane = 2500f;
            }
            View.nearClipPlane = .055f;
            View.farClipPlane = Mathf.Max(View.farClipPlane, 1800f);
            if (!Object.FindFirstObjectByType<AudioListener>()) View.gameObject.AddComponent<AudioListener>();
            engine = Source("Motor", false);
            tyre = Source("Odvalování", true);
            Physics.SyncTransforms();
            ResetToSpawn();
        }

        Transform Node(string name)
        {
            Transform t = new GameObject(name).transform;
            t.SetParent(transform, false);
            return t;
        }

        public void ResetToSpawn()
        {
            InVehicle = false;
            walk = Vector3.zero;
            car = new Chassis { position = initialCar, yaw = heading, normal = Vector3.up };
            if (TryAxles(initialCar, heading, out Support road)) car.Align(road);
            else Debug.LogWarning("MyWorld: missing road support at VehicleSpawn.", this);
            DrawVehicle(0f, false);
            if (!TryFoot(initialPlayer, out foot) && !ExitPosition(out foot))
            {
                foot = initialPlayer;
                Debug.LogWarning("MyWorld: no safe walk spawn beside car.", this);
            }
            Player.gameObject.SetActive(true);
            Player.SetPositionAndRotation(foot, Quaternion.Euler(0f, heading, 0f));
            opening = NearVehicle ? 1f : 0f;
            pitch = 9.5f;
            yaw = heading;
            stride = walkMix = freeOrbit = errorTime = drivingMix = roadSlope = 0f;
            walker.Move(0f, 0f);
            focus = foot + Vector3.up * 1.36f;
            boom = 3.55f;
            UpdateCamera(0f, true);
            engine.volume = tyre.volume = 0f;
        }

        public bool ToggleVehicle()
        {
            if (!started) return false;
            errorTime = 0f;
            if (!InVehicle)
            {
                if (!NearVehicle) return false;
                Vector3 p = foot + Vector3.up;
                Vector3 d = car.position + Vector3.up - p;
                if (Physics.Raycast(p, d, out RaycastHit h, d.magnitude, Mask, Solid) && !Own(h.transform))
                    return Fail("Přijdi blíž ke dveřím");
            }
            else
            {
                if (SpeedKmh >= 3.6f) return Fail("Nejdřív zastav");
                if (!ExitPosition(out foot)) return Fail("Tady není místo. Popojeď.");
                Player.SetPositionAndRotation(foot, Quaternion.Euler(0f, yaw, 0f));
                car.speed = car.steer = 0f;
                DrawVehicle(0f, false);
            }
            freeOrbit = 0f;
            walk = Vector3.zero;
            InVehicle = !InVehicle;
            Player.gameObject.SetActive(!InVehicle);
            return true;
        }

        bool Fail(string text) { errorTime = 1.8f; error = text; return false; }

        bool ExitPosition(out Vector3 result)
        {
            Vector3 axis = Chassis.Forward(car.yaw), right = Vector3.Cross(Vector3.up, axis);
            for (int i = 0; i < 6; i++)
            {
                float side = i % 2 == 0 ? -1f : 1f;
                Vector3 p = car.position + (i < 4 ? right * (1.55f * side) + axis * (i < 2 ? .42f : -1f)
                                                  : axis * (2.65f * side));
                if (!TryFoot(p, out result)) continue;
                if (!Physics.Linecast(car.position + Vector3.up, result + Vector3.up, out RaycastHit h, Mask, Solid)
                    || Own(h.transform)) return true;
            }
            result = car.position;
            return false;
        }

        static float K(float rate, float dt) => 1f - Mathf.Exp(-rate * dt);

        static float Key(KeyCode plus, KeyCode minus) =>
            (Input.GetKey(plus) ? 1f : 0f) - (Input.GetKey(minus) ? 1f : 0f);

        void Update()
        {
            if (!started || ManualControl) return;
            if (Input.GetKeyDown(KeyCode.R)) { ResetToSpawn(); return; }
            if (Input.GetKeyDown(KeyCode.E)) ToggleVehicle();
            if (Input.GetKeyDown(KeyCode.Escape)) ReleaseMouse();
            if (!remote && Input.GetMouseButtonDown(0) && !Application.isBatchMode)
            {
                Cursor.lockState = CursorLockMode.Locked;
                Cursor.visible = false;
                captured = true;
            }
            float dt = Mathf.Min(.1f, Time.deltaTime);
            var look = new Vector2(Key(KeyCode.RightArrow, KeyCode.LeftArrow) * 130f,
                                  Key(KeyCode.DownArrow, KeyCode.UpArrow) * 74f) * dt;
            if (captured && Cursor.lockState == CursorLockMode.Locked)
                look += new Vector2(Input.GetAxisRaw("Mouse X"), -Input.GetAxisRaw("Mouse Y")) * 1.5f;
            else if (Input.GetMouseButton(1) && dragging)
            {
                Vector3 delta = Input.mousePosition - lastMouse;
                look += new Vector2(delta.x, -delta.y) * .17f;
            }
            dragging = Input.GetMouseButton(1);
            lastMouse = Input.mousePosition;
            if (look.sqrMagnitude > .00001f)
            {
                freeOrbit = 1.35f;
                yaw += look.x;
                pitch = Mathf.Clamp(pitch + look.y, -21f, 60f);
            }
            Advance(dt, new Vector2(Key(KeyCode.D, KeyCode.A), Key(KeyCode.W, KeyCode.S)),
                Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift), Input.GetKey(KeyCode.Space));
        }

        // QA can drive the same update path by setting ManualControl and stepping at 1/60 s.
        // Look-ahead target should be 5–10 metres forward, not at the car origin.
        public void DriveToward(Vector3 target, float targetKmh, float dt)
        {
            if (InVehicle) Advance(dt, car.Pursuit(target, targetKmh));
        }

        // Proofs can choose a supported footpath start but must then walk the real route.
        public bool TeleportWalkerForProof(Vector3 start, Vector3 forward)
        {
            if (!started || !ManualControl || InVehicle || !TryFoot(start, out Vector3 ground)) return false;
            forward.y = 0f;
            if (forward.sqrMagnitude < .00001f) return false;
            foot = ground;
            walk = Vector3.zero;
            opening = walkMix = stride = freeOrbit = errorTime = roadSlope = 0f;
            yaw = Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
            pitch = 9.5f;
            Player.SetPositionAndRotation(foot, Quaternion.Euler(0f, yaw, 0f));
            walker.Move(0f, 0f);
            UpdateCamera(0f, true);
            return true;
        }

        public void WalkToward(Vector3 target, float dt)
        {
            if (!started || !ManualControl || InVehicle) return;
            Vector3 d = target - foot;
            d.y = 0f;
            if (d.sqrMagnitude > .00001f)
                yaw = Mathf.LerpAngle(yaw, Mathf.Atan2(d.x, d.z)*Mathf.Rad2Deg, K(8f, dt));
            Vector3 local = Quaternion.Euler(0f, -yaw, 0f) * d.normalized;
            Advance(dt, new Vector2(local.x, local.z));
        }

        public void Advance(float dt, Vector2 axes, bool sprint = false, bool handbrake = false)
        {
            if (!started || dt <= 0f) return;
            dt = Mathf.Min(.1f, dt);
            freeOrbit = Mathf.Max(freeOrbit - dt, 0f);
            errorTime = Mathf.Max(errorTime - dt, 0f);
            if (InVehicle || walk.sqrMagnitude > .0001f || axes.sqrMagnitude > 0f || freeOrbit > 0 || opening < 1f)
                opening = Mathf.Max(0f, opening - 2f * dt);
            int steps = Mathf.CeilToInt(dt * 60f);
            float h = dt / steps;
            if (InVehicle)
            {
                for (int i = 0; i < steps; i++) Drive(h, axes, handbrake);
                DrawVehicle(dt, handbrake || axes.y * car.speed < -.3f);
            }
            else
            {
                for (int i = 0; i < steps; i++) Walk(h, axes, sprint);
                walker.Move(stride, walkMix);
            }
            UpdateAudio(dt);
            if (ManualControl) UpdateCamera(dt, false);
        }

        void LateUpdate()
        {
            if (started && !ManualControl) UpdateCamera(Mathf.Min(Time.deltaTime, .1f), false);
        }

        void Walk(float dt, Vector2 axes, bool sprint)
        {
            Vector3 requested = Quaternion.Euler(0f, yaw, 0f) * new Vector3(axes.x, 0f, axes.y);
            walk = Vector3.MoveTowards(walk, Vector3.ClampMagnitude(requested, 1f) * (sprint ? 5.35f : 2.45f),
                (requested.sqrMagnitude > 0f ? 18f : 28f) * dt);
            Vector3 step = walk * dt, next = foot;
            if (step.sqrMagnitude > 0f)
            {
                if (!TryFoot(foot + step, out next) &&
                    (Mathf.Abs(step.x) < .00001f || !TryFoot(foot + Vector3.right * step.x, out next)) &&
                    (Mathf.Abs(step.z) < .00001f || !TryFoot(foot + Vector3.forward * step.z, out next))) next = foot;
                Player.rotation = Quaternion.Slerp(Player.rotation, Quaternion.LookRotation(walk), K(16f, dt));
            }
            float dist = Vector3.Distance(next, foot);
            stride += dist * (sprint ? 2.93f : 3.95f);
            walkMix = Mathf.Lerp(walkMix, Mathf.Clamp01(dist / (dt * 2.45f)), K(18f, dt));
            foot = next;
            Vector3 smooth = foot;
            smooth.y = Mathf.Lerp(Player.position.y, foot.y, K(33f, dt));
            Player.position = smooth;
        }

        bool TryFoot(Vector3 p, out Vector3 supported)
        {
            supported = p;
            Vector3 local = Vehicle.InverseTransformPoint(p);
            if (Mathf.Abs(local.x) < 1.18f && Mathf.Abs(local.z) < 2.27f) return false;
            if (!Height(p, out supported.y) || Mathf.Abs(p.y - supported.y) > .235f) return false;
            int n = Physics.OverlapCapsuleNonAlloc(supported + Vector3.up * .52f,
                supported + Vector3.up * 1.52f, .268f, blockers, Mask, Solid);
            return !Blocked(n);
        }

        void Drive(float dt, Vector2 axes, bool stop)
        {
            Chassis next = car;
            next.Integrate(dt, axes, stop);
            if (Mathf.Abs(next.speed) < .001f) { car = next; return; }
            if (TryAxles(next.position, next.yaw, out Support s) && next.CanReach(s, dt))
            {
                next.Align(s);
                Quaternion rotation = next.Rotation;
                int n = Physics.OverlapBoxNonAlloc(next.position + next.normal * .85f,
                    new Vector3(.86f, .50f, 1.945f), blockers, rotation, Mask, Solid);
                if (!Blocked(n)) { car = next; return; }
            }
            car.speed = car.steer = 0f;
        }

        bool Own(Transform t) => t.IsChildOf(Vehicle) || t.IsChildOf(Player);
        bool Blocked(int n)
        {
            for (int i = 0; i < n; i++)
                if (!Own(blockers[i].transform)) return true;
            return n >= blockers.Length;
        }

        static bool Height(Vector3 p, out float value)
        {
            if (Physics.Raycast(p + Vector3.up * .86f, Vector3.down, out RaycastHit hit, 1.91f, Mask, Solid)
                && hit.normal.y > .65f)
            {
                value = hit.point.y;
                return true;
            }
            value = p.y;
            return false;
        }

        static bool TryAxles(Vector3 p, float angle, out Support result)
        {
            Vector3 f = Chassis.Forward(angle);
            Vector3 r = Vector3.Cross(Vector3.up, f) * Chassis.TrackHalf;
            f *= Chassis.HalfBase;
            result = default;
            return Height(p + f - r, out result.fl) && Height(p + f + r, out result.fr)
                && Height(p - f - r, out result.rl) && Height(p - f + r, out result.rr);
        }

        void DrawVehicle(float dt, bool braking)
        {
            Vehicle.SetPositionAndRotation(car.position, car.Rotation);
            hatch?.Move(car, dt, braking);
        }

        void UpdateCamera(float dt, bool cut)
        {
            float m = cut ? 0f : Mathf.Lerp(drivingMix, InVehicle ? 1f : 0f, K(6.6f, dt));
            drivingMix = m;
            float v = Mathf.Clamp01(Mathf.Abs(car.speed) / 23f);
            if (InVehicle && freeOrbit <= 0f)
            {
                yaw = Mathf.LerpAngle(yaw, car.yaw, K(5.3f + 3f * v, dt));
                pitch = Mathf.Lerp(pitch, 9.4f, K(3.2f, dt));
            }
            float slope = -Mathf.Asin(Mathf.Clamp(Vehicle.forward.y, -.28f, .28f)) * Mathf.Rad2Deg;
            roadSlope = Mathf.Lerp(roadSlope, slope * m * .76f, K(8f, dt));
            Quaternion gaze = Quaternion.Euler(pitch + roadSlope, yaw, 0f);
            Vector3 target = Vector3.Lerp(Player.position + Vector3.up * 1.36f,
                car.position + Vehicle.up * (1.80f + .18f * v), m);
            // Once on foot, stop tracking the parked vehicle even very far from the player.
            if (m < .0001f) target = Player.position + Vector3.up * 1.36f;
            float intro = opening * opening * (3f - 2f * opening);
            // Compose the first view for both protagonists. User input dissolves
            // this offset once, without returning the camera to the parked car.
            target += (car.position - Player.position) * (.46f * intro);
            focus = cut ? target : Vector3.Lerp(focus, target, K(23f, dt));
            Vector3 back = gaze * Vector3.back;
            float requested = Mathf.Lerp(3.55f + 1.35f * intro, 5.79f + .96f * v, m);
            float safe = requested;
            // Procedural car has no PhysX collider: protect its silhouette when
            // walking around it, but never block the transition into the seat.
            if (!InVehicle && m < .028f && intro < .05f)
            {
                Ray relative = new Ray(Vehicle.InverseTransformPoint(focus), Vehicle.InverseTransformDirection(back));
                Bounds shell = new Bounds(Vector3.up * .86f, new Vector3(1.86f, 1.59f, 4.12f));
                if (shell.IntersectRay(relative, out float carLimit))
                    safe = Mathf.Clamp(carLimit - .1f, .22f, requested);
            }
            int n = Physics.SphereCastNonAlloc(focus, .205f, back, occlusion,
                requested + .10f, Mask, Solid);
            for (int i = 0; i < n; i++)
                if (!Own(occlusion[i].transform)) safe = Mathf.Min(safe, Mathf.Max(.12f, occlusion[i].distance - .09f));
            // Pull in *before* a corner reaches the near plane, slide out more slowly.
            float goal = safe < requested ? Mathf.Max(.12f, safe - .38f) : safe;
            boom = cut ? goal : Mathf.Min(safe, Mathf.Lerp(boom, goal, K(goal < boom ? 21f : 5f, dt)));
            View.transform.SetPositionAndRotation(focus + back * boom, gaze);
            View.fieldOfView = Mathf.Lerp(56.5f, 57.5f + 5.4f * v, m);
        }

        AudioSource Source(string label, bool air)
        {
            const int hz = 22050;
            var samples = new float[hz * 2];
            var rng = new System.Random(624);
            float low = 0f, slow = 0f;
            for (int i = 0; i < samples.Length; i++)
            {
                float t = i * 2f * Mathf.PI / hz;
                low += .24f * ((float)rng.NextDouble() * 2f - 1f - low);
                slow += .044f * (low - slow);
                float rumble = .41f * Mathf.Sin(47f * t) + .24f * Mathf.Sin(94f * t) +
                               .08f * Mathf.Sin(141f * t + .7f) + .05f * Mathf.Sin(164.5f * t);
                float fade = Mathf.Clamp01(Math.Min(i, samples.Length - i - 1) / 100f);
                samples[i] = air ? (low - slow) * fade : rumble * (.91f + .05f * Mathf.Sin(t * 4f)) + .3f * slow * fade;
            }
            var clip = AudioClip.Create(label, samples.Length, 1, hz, false);
            owned.Add(clip);
            clip.SetData(samples, 0);
            AudioSource source = gameObject.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.loop = true;
            source.volume = 0f;
            source.clip = clip;
            source.Play();
            return source;
        }

        void UpdateAudio(float dt)
        {
            float s = Mathf.Abs(car.speed);
            float rev = s < 8f ? s : s < 16f ? (s - 8f) * .65f + 3.9f : (s - 16f) * .44f + 4.7f;
            enginePitch = Mathf.Lerp(enginePitch, .79f + rev * .125f, K(10f, dt));
            engine.pitch = Mathf.Max(.7f, enginePitch);
            engine.volume = Mathf.Lerp(engine.volume, InVehicle ? .035f + .058f * Mathf.Clamp01(s / 12f) : 0f, K(9f, dt));
            tyre.volume = Mathf.Lerp(tyre.volume, InVehicle ? .12f * Mathf.Clamp01(s / 22f) : 0f, K(6f, dt));
        }

        void ReleaseMouse()
        {
            if (!captured) return;
            captured = false;
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
        }

        void OnApplicationFocus(bool active) { if (!active) ReleaseMouse(); }
        void OnDisable() { ReleaseMouse(); if (engine) engine.Pause(); if (tyre) tyre.Pause(); }
        void OnEnable() { if (engine) engine.UnPause(); if (tyre) tyre.UnPause(); }
        void OnDestroy()
        {
            foreach (var item in owned) if (item) Destroy(item);
        }
    }

    // Four patches average out the tiny normal changes between adjoining road triangles.
    // The true contact plane drives collision, wheels, and the low-pass camera grade.
    internal struct Support
    {
        public float fl, fr, rl, rr;
        public float Y => (fl + fr + rl + rr) * .25f;
        public float Grade => ((fl + fr) - (rl + rr)) / (4f * Chassis.HalfBase);
        public float Bank => ((fr + rr) - (fl + rl)) / (4f * Chassis.TrackHalf);
    }

    internal struct Chassis
    {
        internal const float HalfBase = 1.25f, TrackHalf = .733f;
        internal Vector3 position, normal;
        internal float yaw, steer, speed, travel;
        internal Quaternion Rotation => Quaternion.LookRotation(Vector3.ProjectOnPlane(Forward(yaw), normal), normal);
        internal static Vector3 Forward(float degrees)
        {
            float r = degrees * Mathf.Deg2Rad;
            return new Vector3(Mathf.Sin(r), 0f, Mathf.Cos(r));
        }
        internal void Align(Support surface)
        {
            position.y = surface.Y;
            Vector3 f = Forward(yaw);
            normal = (Vector3.up - f * surface.Grade - Vector3.Cross(Vector3.up, f) * surface.Bank).normalized;
        }
        internal bool CanReach(Support surface, float dt) =>
            Mathf.Abs(surface.Y - position.y) <= .156f + .42f * Mathf.Abs(speed) * dt
            && Mathf.Abs(surface.Grade) < .46f && Mathf.Abs(surface.Bank) < .4f;

        float WheelLimit => Mathf.Clamp(31f / (1f + speed * speed * .014f), 3.35f, 31f);

        internal Vector2 Pursuit(Vector3 target, float kmh)
        {
            Vector3 d = target - position;
            d.y = 0f;
            float lateral = Vector3.Dot(d, Vector3.Cross(Vector3.up, Forward(yaw)));
            float wheel = Mathf.Atan(4f * HalfBase * lateral / Mathf.Max(d.sqrMagnitude, 1f)) * Mathf.Rad2Deg;
            float pedal = Mathf.Clamp((kmh / 3.6f - speed) * .92f, -1f, 1f);
            return new Vector2(Mathf.Clamp(wheel / WheelLimit, -1f, 1f), pedal);
        }

        internal void Integrate(float dt, Vector2 axes, bool stop)
        {
            float pedal = Mathf.Clamp(axes.y, -1f, 1f);
            if (stop || Mathf.Abs(pedal) < .01f || speed * pedal < 0f)
            {
                float brake = stop ? 15.5f : Mathf.Abs(pedal) < .01f ? 1.16f + .0021f * speed * speed
                                                                     : 9.5f * Mathf.Abs(pedal);
                speed = Mathf.MoveTowards(speed, 0f, brake * dt);
            }
            else
            {
                float power = pedal < 0f ? 4.1f : 6.2f / (1f + .0028f * speed * speed);
                speed = Mathf.Clamp(speed + pedal * power * dt, -8f, 32f);
            }
            float desired = Mathf.Clamp(axes.x, -1f, 1f) * WheelLimit;
            steer = Mathf.Lerp(steer, desired, 1f - Mathf.Exp(-(desired == 0f ? 13f : 9f) * dt));
            float length = speed * dt;
            float turn = length * Mathf.Tan(steer * Mathf.Deg2Rad) * Mathf.Rad2Deg / (2f * HalfBase);
            position += Forward(yaw + turn * .5f) * length;
            yaw = Mathf.Repeat(yaw + turn + 180f, 360f) - 180f;
            travel += length;
        }
    }

    // Tiny generated colour atlas, two finishes, shared across every articulated part.
    // No primitives or colliders are created by the visual rig.
    internal sealed class Workshop
    {
        readonly List<Object> owned;
        readonly Texture2D atlas;
        readonly Dictionary<int, Vector2> pigments = new Dictionary<int, Vector2>();
        readonly Material matte, gloss;

        public Workshop(List<Object> resources)
        {
            owned = resources;
            atlas = new Texture2D(32, 32, TextureFormat.RGBA32, false) {
                name = "Laky a látky", filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp
            };
            owned.Add(atlas);
            matte = Finish(.24f);
            gloss = Finish(.68f);
        }

        Material Finish(float polish)
        {
            Shader lit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
            Material m = new Material(lit) { name = polish > .5f ? "Lak" : "Textil" };
            m.SetTexture(m.HasProperty("_BaseMap") ? "_BaseMap" : "_MainTex", atlas);
            m.SetFloat(m.HasProperty("_Smoothness") ? "_Smoothness" : "_Glossiness", polish);
            owned.Add(m);
            return m;
        }

        Vector2 Swatch(int rgb)
        {
            if (pigments.TryGetValue(rgb, out Vector2 st)) return st;
            int x = pigments.Count % 32, y = pigments.Count / 32;
            atlas.SetPixel(x, y, new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255));
            pigments.Add(rgb, st = new Vector2((x + .5f) / 32f, (y + .5f) / 32f));
            return st;
        }

        internal Transform Put(Part p, string label, Transform parent, Vector3 offset = default)
        {
            var obj = new GameObject(label);
            obj.transform.SetParent(parent, false);
            obj.transform.localPosition = offset;
            var mesh = new Mesh { name = label };
            owned.Add(mesh);
            mesh.SetVertices(p.vertices);
            var uv = new List<Vector2>(p.paint.Count);
            foreach (var color in p.paint) uv.Add(Swatch(color));
            mesh.SetUVs(0, uv);
            bool two = p.shiny.Count != 0 && p.dry.Count != 0;
            mesh.subMeshCount = two ? 2 : 1;
            mesh.SetTriangles(p.dry.Count > 0 ? p.dry : p.shiny, 0);
            if (two) mesh.SetTriangles(p.shiny, 1);
            mesh.RecalculateNormals();
            p.SoftenEdges(mesh);
            mesh.RecalculateBounds();
            obj.AddComponent<MeshFilter>().sharedMesh = mesh;
            obj.AddComponent<MeshRenderer>().sharedMaterials = two ? new[] { matte, gloss } :
                new[] { p.shiny.Count == 0 ? matte : gloss };
            return obj.transform;
        }
        internal void Seal() => atlas.Apply(false, true);
    }

    // Art dimensions in metres. Lofts are clockwise around +Y, tubes may use any axis.
    internal sealed class Part
    {
        internal readonly List<Vector3> vertices = new List<Vector3>();
        readonly List<(int a, int b)> joins = new List<(int a, int b)>();
        internal void SoftenEdges(Mesh mesh)
        {
            if (joins.Count == 0) return;
            Vector3[] normals = mesh.normals;
            foreach (var pair in joins)
            {
                Vector3 a = normals[pair.a], b = normals[pair.b];
                if (Vector3.Dot(a, b) > .71f) normals[pair.a] = normals[pair.b] = (a+b).normalized;
            }
            mesh.normals = normals;
        }

        internal readonly List<int> paint = new List<int>(), dry = new List<int>(), shiny = new List<int>();
        internal const int Gloss = 1 << 24;

        internal void Face(int color, Vector3 a, Vector3 b, Vector3 c, Vector3 d)
        {
            var t = (color & Gloss) != 0 ? shiny : dry;
            int n = vertices.Count;
            vertices.Add(a); vertices.Add(b); vertices.Add(c); vertices.Add(d);
            for (int i = 0; i < 4; i++) paint.Add(color & 0xFFFFFF);
            t.Add(n); t.Add(n+1); t.Add(n+2); t.Add(n); t.Add(n+2); t.Add(n+3);
        }

        void Cap(int color, Vector3[] ring, bool top)
        {
            var t = (color & Gloss) != 0 ? shiny : dry;
            int n = vertices.Count;
            for (int i = 0; i < ring.Length; i++)
            {
                vertices.Add(ring[top ? ring.Length-1-i : i]); paint.Add(color & 0xFFFFFF);
                if (i > 1) { t.Add(n); t.Add(n+i-1); t.Add(n+i); }
            }
        }

        internal void Loft(int color, params Vector3[][] rings)
        {
            for (int r = 1; r < rings.Length; r++)
            {
                Vector3[] a = rings[r-1], b = rings[r];
                int first = vertices.Count;
                for (int i = 0; i < a.Length; i++)
                {
                    int j = (i+1) % a.Length;
                    Face(color, a[i], b[i], b[j], a[j]);
                    if (a.Length >= 12)
                    {
                        joins.Add((first+4*i+3, first+4*j));
                        joins.Add((first+4*i+2, first+4*j+1));
                    }
                }
            }
            Cap(color, rings[0], false);
            Cap(color, rings[rings.Length-1], true);
        }

        internal static Vector3[] Rect(float y, float halfWidth, float rear, float front, float bevel, float x = 0f)
        {
            float l = x - halfWidth, r = x + halfWidth, a = bevel;
            return new[]{ new Vector3(r,y,rear+a),new Vector3(r,y,front-a),
                new Vector3(r-a,y,front),new Vector3(l+a,y,front),
                new Vector3(l,y,front-a),new Vector3(l,y,rear+a),
                new Vector3(l+a,y,rear),new Vector3(r-a,y,rear) };
        }

        internal void Box(int color, float x,float y,float z,float w,float h,float d)
        {
            Vector3 a = new Vector3(x-w/2f, y-h/2f, z-d/2f);
            Vector3 b = new Vector3(x+w/2f, y-h/2f, z-d/2f);
            Vector3 c = b + Vector3.forward * d, e = a + Vector3.forward * d, u = Vector3.up * h;
            Face(color, a,a+u,b+u,b); Face(color,b,b+u,c+u,c); Face(color,c,c+u,e+u,e);
            Face(color,e,e+u,a+u,a); Face(color,a,b,c,e); Face(color,e+u,c+u,b+u,a+u);
        }

        internal static Vector3[] Ring(float y, float width, float depth, float x = 0f, float z = 0f)
        {
            Vector3[] v = new Vector3[20];
            for (int i=0; i<v.Length; ++i)
            {
                float a = 2f * Mathf.PI * i / v.Length;
                v[i] = new Vector3(x+Mathf.Cos(a)*width, y, z+Mathf.Sin(a)*depth);
            }
            return v;
        }

        internal void Tube(int color, Vector3 a, Vector3 b, float rad, float tip = -1f, int sides = 8)
        {
            Vector3 f = (b-a).normalized;
            Vector3 r = Vector3.Cross(f, Mathf.Abs(f.y) > .9f ? Vector3.forward : Vector3.up).normalized;
            Vector3 s = Vector3.Cross(r, f);
            Vector3[] lo = new Vector3[sides], hi = new Vector3[sides];
            for (int i=0; i<sides; i++)
            {
                float t = i * 2f * Mathf.PI / sides;
                Vector3 axis = r * Mathf.Cos(t) + s * Mathf.Sin(t);
                lo[i] = a + axis * rad;
                hi[i] = b + axis * (tip < 0 ? rad : tip);
            }
            Loft(color, lo, hi);
        }
    }

    internal sealed class Hatchback
    {
        const int Ivory = 0xEFF0E7 | Part.Gloss, Seal = 0x222B32, Tyre = 0x1B2024;
        const int Chrome = 0xB8C5C6 | Part.Gloss, Alloy = 0x8B9CA2 | Part.Gloss;
        const int Glass = 0x29414F | Part.Gloss, GlassEdge = 0x496979 | Part.Gloss;
        readonly Transform[] rims = new Transform[4];
        readonly Transform body, brakeLights;
        float roll, pitch, previousSpeed;

        internal Hatchback(Workshop workshop, Transform root)
        {
            body = workshop.Put(Shell(), "Karoserie", root);
            Part lights = new Part();
            for (int i=0; i<4; i++)
            {
                int side = i % 2 == 0 ? -1 : 1;
                rims[i] = workshop.Put(Wheel(side), "Kolo", root, new Vector3(
                    Chassis.TrackHalf * side, .306f, Chassis.HalfBase * (i < 2 ? 1f : -1f)));
            }
            lights.Box(0xFF3B25, 0f,1.399f,-1.615f,.44f,.033f,.027f);
            foreach (int side in new[]{-1,1})
                lights.Box(0xFF422F, .611f*side,.821f,-1.935f,.296f,.064f,.021f);
            brakeLights = workshop.Put(lights, "Brzdová světla", body);
        }

        internal void Move(Chassis state, float dt, bool braking)
        {
            float alpha = dt > 0f ? 1f - Mathf.Exp(-10f * dt) : 1f;
            float acc = dt > 0f ? Mathf.Clamp((state.speed - previousSpeed) / dt, -13f, 9f) : 0f;
            previousSpeed = state.speed;
            roll = Mathf.Lerp(roll, Mathf.Clamp(state.speed*state.speed*state.steer*.0012f, -2.35f, 2.35f), alpha);
            pitch = Mathf.Lerp(pitch, -acc * .105f, alpha);
            body.localRotation = Quaternion.Euler(pitch, 0f, roll);
            for (int i=0; i<4; i++)
                rims[i].localRotation = Quaternion.AngleAxis(i < 2 ? state.steer : 0f, Vector3.up)
                    * Quaternion.AngleAxis(state.travel * Mathf.Rad2Deg / .306f, Vector3.right);
            brakeLights.gameObject.SetActive(braking);
        }

        internal static Part Shell()
        {
            var p = new Part();
            // Notch behind the hood, raised shoulder line, raked A and C pillars.
            p.Loft(Seal, R(.21f,.796f,-1.908f,1.944f), R(.32f,.866f,-1.983f,2.035f));
            p.Loft(Ivory, R(.292f,.854f,-1.97f,2.027f), R(.413f,.883f,-2.015f,2.069f),
                R(.565f,.879f,-1.987f,2.045f),R(.601f,.845f,-1.949f,2.019f));
            p.Loft(Seal, R(.515f,.878f,-1.996f,2.053f), R(.568f,.883f,-1.995f,2.055f));
            p.Loft(Ivory, R(.573f,.846f,-1.943f,2.018f), R(.804f,.847f,-1.90f,1.98f),
                R(.894f,.82f,-1.86f,1.904f), R(.951f,.794f,-1.824f,1.034f));
            p.Loft(Ivory, R(.946f,.797f,-1.834f,1.09f), R(1.448f,.675f,-1.535f,.431f),
                R(1.494f,.638f,-1.47f,.378f), R(1.521f,.57f,-1.33f,.284f));
            // Rear hatch: recessed glass, heating elements, stop strip, wiper, two-piece tail clusters.
            p.Face(Seal,new Vector3(-.727f,.939f,-1.851f),new Vector3(-.606f,1.445f,-1.553f),
                new Vector3(.606f,1.445f,-1.553f),new Vector3(.727f,.939f,-1.851f));
            p.Face(Glass,new Vector3(-.694f,.973f,-1.84f),new Vector3(-.583f,1.397f,-1.588f),
                new Vector3(.583f,1.397f,-1.588f),new Vector3(.694f,.973f,-1.84f));
            for (int i = 0; i < 7; i++)
            {
                float t = i / 7f;
                p.Box(0x42545C,.0f,1.008f+.398f*t,-1.824f+.235f*t,1.308f-.196f*t,.003f,.006f);
            }
            p.Box(0x89251E,0,1.399f,-1.602f,.46f,.036f,.026f);
            p.Box(Seal,0,.955f,-1.858f,1.44f,.031f,.033f);
            p.Box(Ivory,0,1.458f,-1.57f,1.286f,.046f,.144f);
            p.Tube(Seal,new Vector3(0,.958f,-1.887f),new Vector3(.316f,1.016f,-1.848f),.016f);
            p.Tube(Tyre,new Vector3(.048f,1.009f,-1.852f),new Vector3(.608f,1.026f,-1.837f),.011f);
            p.Tube(Seal,new Vector3(0,1.514f,-1.165f),new Vector3(0,1.766f,-1.365f),.012f,.003f);
            p.Box(Seal,0,.727f,-1.943f,.704f,.213f,.054f);
            p.Box(Chrome,0,.836f,-1.973f,.66f,.014f,.014f);
            Plate(p);
            p.Box(Seal,0,.882f,-1.896f,.17f,.039f,.032f);
            p.Box(Chrome,0,.893f,-1.915f,.127f,.009f,.009f);
            p.Tube(Chrome,new Vector3(-.606f,.228f,-1.88f),new Vector3(-.606f,.228f,-1.999f),.05f);
            p.Tube(Tyre,new Vector3(-.606f,.228f,-2f),new Vector3(-.606f,.228f,-2.004f),.041f);
            // Windscreen and black trim.
            p.Face(Glass,new Vector3(.727f,.946f,1.117f),new Vector3(.591f,1.425f,.488f),
                new Vector3(-.591f,1.425f,.488f),new Vector3(-.727f,.946f,1.117f));
            p.Box(Seal,0,.95f,1.101f,1.46f,.032f,.092f);
            p.Box(Seal,0,.710f,2.029f,.808f,.219f,.055f);
            for(int i=0;i<4;i++) p.Box(0x56656A,0,.65f+i*.041f,2.06f,.762f,.012f,.018f);
            p.Box(Seal,0,.391f,2.056f,1.126f,.11f,.039f);
            p.Box(0xE0E2DE,0,.471f,2.088f,.55f,.117f,.023f);
            p.Box(0x20539B,.25f,.471f,2.101f,.042f,.111f,.009f);
            // A central creased nose, paired low fog lamps and front wipers.
            p.Box(Chrome,0f,.724f,2.072f,.096f,.074f,.017f);
            p.Box(Seal,0f,.728f,2.086f,.068f,.042f,.016f);
            p.Tube(Seal,new Vector3(-.69f,.986f,1.079f),new Vector3(-.17f,.986f,1.079f),.011f);
            p.Tube(Seal,new Vector3(-.12f,.986f,1.079f),new Vector3(.496f,.986f,1.079f),.011f);
            foreach (int s in new[] {-1,1})
            {
                float x = .623f * s;
                p.Box(Seal,x,.772f,-1.890f,.361f,.235f,.059f);
                p.Box(0xAA2028|Part.Gloss,x,.762f,-1.909f,.33f,.184f,.033f);
                p.Box(0x972629|Part.Gloss,.811f*s,.778f,-1.804f,.046f,.151f,.124f);
                p.Box(Chrome,x,.789f,-1.928f,.306f,.007f,.007f);
                p.Box(0xD43B31|Part.Gloss,x,.822f,-1.920f,.315f,.057f,.015f);
                p.Box(0xF5A438|Part.Gloss,.703f*s,.735f,-1.927f,.141f,.04f,.012f);
                p.Box(0xDFE6DD|Part.Gloss,.544f*s,.735f,-1.927f,.151f,.04f,.012f);
                p.Box(0x8F2222,.67f*s,.382f,-2.008f,.123f,.033f,.018f);
                p.Box(Seal,.696f*s,.401f,2.061f,.2f,.092f,.035f);
                p.Box(0xD5DBCD|Part.Gloss,.696f*s,.401f,2.081f,.137f,.062f,.014f);
                p.Box(Chrome,.625f*s,.714f,2.051f,.318f,.009f,.009f);
                p.Box(Seal,x,.765f,1.995f,.389f,.168f,.072f);
                p.Box(0xE2E9DF|Part.Gloss,x,.765f,2.031f,.345f,.126f,.028f);
                p.Box(0xFFA139|Part.Gloss,.779f*s,.756f,2.043f,.044f,.122f,.023f);
                Window(p,s,-1.59f,-1.362f,-.89f,-.926f);
                Window(p,s,-.872f,-.838f,-.21f,-.23f);
                Window(p,s,-.147f,-.127f,.392f,.99f);
                p.Box(Seal,.803f*s,.951f,-.296f,.016f,.026f,2.659f);
                p.Box(Seal,.879f*s,.298f,0f,.024f,.063f,1.822f);
                p.Box(Seal,.867f*s,.617f,0f,.016f,.031f,1.923f);
                p.Tube(Seal,new Vector3(.809f*s,.954f,-.192f),new Vector3(.858f*s,.799f,-.197f),.006f);
                p.Tube(Seal,new Vector3(.858f*s,.799f,-.197f),new Vector3(.869f*s,.567f,-.205f),.006f);
                p.Tube(Seal,new Vector3(.869f*s,.567f,-.205f),new Vector3(.886f*s,.32f,-.206f),.006f);
                p.Tube(Seal,new Vector3(.803f*s,.954f,.924f),new Vector3(.855f*s,.801f,.898f),.005f);
                p.Tube(Seal,new Vector3(.855f*s,.801f,.898f),new Vector3(.863f*s,.601f,.886f),.005f);
                p.Tube(Seal,new Vector3(.803f*s,.954f,-1.097f),new Vector3(.855f*s,.801f,-1.121f),.005f);
                p.Tube(Seal,new Vector3(.855f*s,.801f,-1.121f),new Vector3(.865f*s,.598f,-.922f),.005f);
                for (int i=0;i<2;i++)
                {
                    float z = i * 1.013f - 1.045f;
                    p.Box(Seal,.843f*s,.843f,z,.026f,.035f,.163f);
                    p.Box(Chrome,.862f*s,.849f,z,.009f,.021f,.118f);
                }
                p.Tube(Seal,new Vector3(.76f*s,1.035f,.802f),new Vector3(.966f*s,1.067f,.779f),.036f);
                p.Box(Seal,.991f*s,1.099f,.764f,.216f,.126f,.13f);
                p.Box(Ivory,.991f*s,1.133f,.789f,.221f,.078f,.121f);
                p.Box(GlassEdge,.991f*s,1.101f,.695f,.179f,.085f,.012f);
                for (int axle=-1; axle<=1; axle+=2)
                {
                    float z = axle * Chassis.HalfBase;
                    p.Tube(Tyre,new Vector3(.85f*s,.333f,z),new Vector3(.888f*s,.333f,z),.324f,.32f,28);
                    for(int j=0;j<14;j++)
                    {
                        float a = Mathf.PI*j/14, b = Mathf.PI*(j+1)/14;
                        p.Tube(Seal,Arch(.889f*s,z,a),Arch(.889f*s,z,b),.016f,.016f,5);
                    }
                }
            }
            return p;
        }

        static Vector3[] R(float y, float w, float back, float front) => Part.Rect(y,w,back,front,.117f);
        static Vector3 Arch(float x,float z,float a) => new Vector3(x,.3f+.35f*Mathf.Sin(a),z+.35f*Mathf.Cos(a));

        static void Window(Part p, int s, float low0, float high0, float high1, float low1)
        {
            for(int i=0;i<2;i++)
            {
                float v = .023f*i;
                var a = new Vector3(s*(.801f-.003f*i),.959f+v,low0+v*1.35f);
                var b = new Vector3(s*(.685f+.008f*i),1.416f-v,high0+v*.75f);
                var c = new Vector3(b.x,b.y,high1-v*.75f);
                var d = new Vector3(a.x,a.y,low1-v*1.35f);
                int color = i == 0 ? Seal : Glass;
                if (s > 0) p.Face(color,a,b,c,d); else p.Face(color,d,c,b,a);
            }
        }

        static void Plate(Part p)
        {
            const string text = "4MW 1792";
            // Thin embossed fictional plate, no dynamic font or additional canvas.
            const int ink=0x1B2631;
            var glyphs = new Dictionary<char, string> {
                {'4',"101101111001001"},{'M',"101111111101101"},{'W',"101101101111010"},
                {'1',"010110010010111"},{'7',"111001010010010"},{'9',"111101111001111"},{'2',"111001111100111"}
            };
            p.Box(0xEEF0DD,0,.722f,-1.975f,.553f,.127f,.015f);
            p.Box(0x20539B,-.25f,.722f,-1.985f,.042f,.116f,.008f);
            for(int i=0;i<text.Length;i++)
                if (glyphs.TryGetValue(text[i],out string map))
                    for(int j=0;j<15;j++)
                        if (map[j]=='1')
                        {
                            float x = -.18f+i*.058f+(j%3-1)*.013f;
                            p.Box(ink,x,.757f-j/3*.017f,-1.986f,.0127f,.0176f,.006f);
                            p.Box(ink,-x,.506f-j/3*.017f,2.102f,.0127f,.0176f,.006f);
                        }
        }

        internal static Part Wheel(int side)
        {
            var p = new Part();
            Vector3 x = Vector3.right * side;
            // Faces protrude slightly past the arch occluder; tyre patch is at world y=0.
            p.Tube(Tyre,-x*.092f,x*.166f,.306f,.306f,28);
            p.Tube(0x31383C,x*.16f,x*.177f,.273f,.263f,28);
            p.Tube(Tyre,x*.173f,x*.18f,.255f,.207f,28);
            p.Tube(Chrome,x*.18f,x*.187f,.198f,.196f,28);
            p.Tube(Seal,x*.187f,x*.192f,.17f,.17f,24);
            for(int i=0;i<7;i++)
            {
                float a = i * 2f * Mathf.PI / 7f;
                Vector3 radius = new Vector3(0f, Mathf.Sin(a), Mathf.Cos(a));
                p.Tube(Alloy,x*.196f+radius*.05f,x*.187f+radius*.184f,.025f,.02f,6);
                p.Tube(Seal,x*.2f+radius*.044f,x*.21f+radius*.044f,.009f);
            }
            p.Tube(Chrome,x*.177f,x*.205f,.071f,.062f,12);
            p.Tube(Seal,x*.205f,x*.208f,.029f,.026f,10);
            return p;
        }
    }

    // A compact walking rig: shoulder motion opposes the stride, each knee
    // releases in the recovery half of the step, the small rucksack follows the trunk.
    internal sealed class Walker
    {
        const int Jacket = 0xC95A2A, Rib = 0x8B3E29, Lining = 0xE38446, Cloth = 0x263B50;
        const int Hair = 0x3D2925, Skin = 0xC58D68, Sole = 0x31343A, Canvas = 0x426064;
        readonly Transform torso;
        readonly Transform[] upper = new Transform[2], lower = new Transform[2], arm = new Transform[2];
        internal Walker(Workshop workshop, Transform root)
        {
            torso = workshop.Put(Trunk(), "Větrovka", root, new Vector3(0,.924f,0));
            for(int i=0;i<2;i++)
            {
                int s = 2*i - 1;
                upper[i] = workshop.Put(Thigh(), "Stehno", root, new Vector3(.099f*s, .924f, 0));
                lower[i] = workshop.Put(Shin(), "Bota", upper[i], new Vector3(0,-.441f,0));
                arm[i] = workshop.Put(Sleeve(s), "Rukáv", torso, new Vector3(.212f*s,.514f,0));
            }
        }

        internal static Part Trunk()
        {
            var p = new Part();
            p.Loft(Cloth, Part.Ring(-.104f,.176f,.118f), Part.Ring(.12f,.18f,.128f));
            p.Loft(Rib, Part.Ring(.004f,.199f,.149f), Part.Ring(.083f,.195f,.137f));
            p.Loft(Jacket, Part.Ring(.045f,.194f,.143f), Part.Ring(.099f,.211f,.156f),
                Part.Ring(.184f,.191f,.145f),Part.Ring(.405f,.222f,.161f),
                Part.Ring(.539f,.247f,.13f), Part.Ring(.583f,.109f,.094f));
            p.Box(Rib,0,.286f,.149f,.019f,.49f,.018f);
            p.Box(Lining,0,.303f,.158f,.005f,.451f,.008f);
            p.Loft(Hair,Part.Ring(.513f,.09f,.082f),Part.Ring(.683f,.08f,.077f));
            p.Loft(Skin, Part.Ring(.545f,.077f,.062f), Part.Ring(.705f,.082f,.069f));
            p.Loft(Lining,Part.Ring(.445f,.104f,.079f,0,-.116f),Part.Ring(.535f,.156f,.138f,0,-.079f),
                Part.Ring(.602f,.13f,.106f,0,-.026f));
            p.Loft(Rib,Part.Ring(.573f,.119f,.111f,0,-.026f),Part.Ring(.592f,.121f,.112f,0,-.03f));
            // Narrow daypack, webbing, top zip, keeper tabs.
            for(int s=-1;s<=1;s+=2)
            {
                p.Tube(Cloth,new Vector3(.139f*s,.497f,-.163f),new Vector3(.155f*s,.562f,.048f),.03f);
                p.Tube(Cloth,new Vector3(.155f*s,.56f,.038f),new Vector3(.167f*s,.369f,.12f),.029f);
                p.Tube(Cloth,new Vector3(.167f*s,.37f,.12f),new Vector3(.175f*s,.199f,-.08f),.021f);
                p.Tube(Rib,new Vector3(.106f*s,.206f,.13f),new Vector3(.168f*s,.127f,.103f),.01f);
            }
            p.Loft(Canvas, Part.Rect(.103f,.116f,-.24f,-.129f,.023f),
                Part.Rect(.153f,.142f,-.268f,-.124f,.033f),
                Part.Rect(.461f,.132f,-.243f,-.117f,.031f),
                Part.Rect(.498f,.087f,-.198f,-.126f,.025f));
            p.Loft(0x2B474B,Part.Rect(.137f,.115f,-.279f,-.226f,.017f),Part.Rect(.261f,.115f,-.282f,-.238f,.017f));
            p.Box(0x202B32,0f,.265f,-.278f,.197f,.014f,.014f);
            p.Box(0xB48752,.067f,.24f,-.29f,.015f,.046f,.008f);
            p.Box(0xD39F62,0f,.365f,-.261f,.068f,.048f,.016f);
            p.Box(0x805739,0f,.365f,-.271f,.052f,.015f,.006f);
            // Jaw, nose, ears and swept hair.
            p.Loft(Skin,Part.Ring(.612f,.057f,.069f,0,.054f),Part.Ring(.646f,.092f,.094f,0,.044f),
                Part.Ring(.735f,.113f,.124f,0,.029f),Part.Ring(.826f,.105f,.11f,0,.026f),
                Part.Ring(.887f,.065f,.077f,0,.018f));
            p.Tube(Skin,new Vector3(0,.773f,.137f),new Vector3(0,.708f,.163f),.011f,.019f);
            p.Box(0x925F46,0,.671f,.141f,.056f,.008f,.009f);
            foreach(int s in new[]{-1,1})
            {
                p.Tube(Skin,new Vector3(.106f*s,.69f,.016f),new Vector3(.113f*s,.751f,.015f),.016f,.023f);
                p.Box(Hair,.044f*s,.75f,.145f,.016f,.012f,.008f);
                p.Box(Hair,.044f*s,.773f,.142f,.045f,.009f,.011f);
                p.Box(Hair,.103f*s,.763f,.04f,.014f,.07f,.033f);
            }
            p.Loft(Hair, Part.Ring(.648f,.082f,.037f,0,-.058f),Part.Ring(.699f,.109f,.081f,0,-.039f),
                Part.Ring(.809f,.121f,.133f,0,.016f),Part.Ring(.861f,.111f,.123f,0,.026f),
                Part.Ring(.906f,.057f,.075f,-.015f,.036f));
            p.Loft(0x50342A,Part.Ring(.813f,.105f,.062f,0,.089f),Part.Ring(.868f,.096f,.062f,-.012f,.084f),
                Part.Ring(.915f,.045f,.036f,-.028f,.068f));
            return p;
        }

        internal static Part Thigh()
        {
            var p = new Part();
            p.Loft(Cloth,Part.Ring(-.474f,.069f,.079f),Part.Ring(-.309f,.081f,.086f),
                Part.Ring(-.106f,.097f,.116f),Part.Ring(.024f,.09f,.108f));
            return p;
        }
        internal static Part Shin()
        {
            var p = new Part();
            p.Loft(0x304860,Part.Ring(-.376f,.066f,.067f),Part.Ring(-.312f,.072f,.071f),
                Part.Ring(-.169f,.075f,.079f,0,-.014f),Part.Ring(.015f,.069f,.078f));
            p.Loft(Sole,Part.Rect(-.483f,.067f,-.085f,.171f,.032f),Part.Rect(-.447f,.076f,-.093f,.184f,.033f));
            p.Loft(0x684636,Part.Rect(-.449f,.073f,-.089f,.181f,.031f),
                Part.Rect(-.401f,.071f,-.083f,.164f,.042f),Part.Rect(-.336f,.062f,-.075f,.061f,.033f));
            p.Box(0xC0A882,0,-.392f,.125f,.096f,.013f,.02f);
            return p;
        }
        internal static Part Sleeve(int s)
        {
            var p = new Part();
            p.Loft(Jacket,Part.Ring(-.32f,.068f,.069f,.064f*s),Part.Ring(-.26f,.071f,.081f,.056f*s,-.022f),
                Part.Ring(-.031f,.087f,.091f,.016f*s),Part.Ring(.04f,.06f,.079f));
            p.Loft(Jacket,Part.Ring(-.552f,.051f,.059f,.064f*s,.08f),Part.Ring(-.491f,.066f,.068f,.063f*s,.069f),
                Part.Ring(-.341f,.073f,.067f,.064f*s,.002f),Part.Ring(-.283f,.072f,.076f,.063f*s,-.01f));
            p.Tube(Rib,new Vector3(.064f*s,-.535f,.078f),new Vector3(.064f*s,-.577f,.093f),.059f,.048f);
            p.Loft(Skin,Part.Ring(-.688f,.026f,.036f,.06f*s,.105f),Part.Ring(-.627f,.043f,.052f,.062f*s,.103f),
                Part.Ring(-.562f,.035f,.04f,.064f*s,.089f));
            return p;
        }

        internal void Move(float stride, float intensity)
        {
            float swing = Mathf.Sin(stride) * intensity;
            torso.localRotation = Quaternion.Euler(3f * intensity, swing * -5f, swing * 1.8f);
            torso.localPosition = Vector3.up * (.924f + .029f * swing * swing);
            for (int i=0;i<2;i++)
            {
                int s = 2*i - 1;
                float recover = Mathf.Max(0f, Mathf.Cos(stride)*s) * intensity;
                upper[i].localRotation = Quaternion.Euler(-swing*s*26f-7f*recover,0f,0f);
                lower[i].localRotation = Quaternion.Euler(38f*recover,0f,0f);
                arm[i].localRotation = Quaternion.Euler(swing*s*24f-3f*intensity,0f,0f);
            }
        }
    }
}
