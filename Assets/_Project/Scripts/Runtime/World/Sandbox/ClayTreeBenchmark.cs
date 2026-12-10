using System.Collections;
using System.Collections.Generic;
using System.Text;
using Emberhold.World.Trees;
using UnityEngine;
using UnityEngine.Rendering;

namespace Emberhold.World.Sandbox
{
    /// <summary>
    /// Замер нагрузки пластилиновых деревьев: сажает лес из <see cref="counts"/> сосен сеткой со случайным сдвигом,
    /// сначала нынешней гранёной моделью (<see cref="TreeMeshBuilder"/>), потом игровой пластилиновой (FBX с LOD0–LOD2),
    /// и в каждом прогоне меряет медиану, 95-й процентиль и самый долгий кадр, пока камера медленно облетает лес.
    /// На время замера снимается предел кадров игры (FrameRateCap, 60), иначе быстрые прогоны упираются в потолок.
    /// Ввод не нужен: прогоны идут сами, итог — таблица на экране и в консоли. Сцену собирает меню
    /// Emberhold → Sandbox → Clay Tree Benchmark.
    /// </summary>
    public sealed class ClayTreeBenchmark : MonoBehaviour
    {
        private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");

        [SerializeField] private TreeSpecies species;
        [Tooltip("Материал нынешних гранёных деревьев (Tree.mat).")]
        [SerializeField] private Material facetedMaterial;
        [Tooltip("Игровая пластилиновая модель (ClayPine.fbx с LOD0–LOD2).")]
        [SerializeField] private GameObject clayModel;
        [Tooltip("Материал пластилиновой модели (albedo + карта нормалей).")]
        [SerializeField] private Material clayMaterial;
        [Tooltip("Сколько деревьев в каждом прогоне.")]
        [SerializeField] private int[] counts = { 500, 2000, 5000 };
        [Tooltip("Расстояние между деревьями, блоков.")]
        [SerializeField] private float spacing = 3f;
        [SerializeField] private float warmupSeconds = 3f;
        [SerializeField] private float measureSeconds = 6f;
        [SerializeField] private UnityEngine.Camera benchCamera;

        private readonly List<GameObject> spawned = new();
        private readonly List<string> results = new();
        private string status = "";
        private float smoothedMs;
        private Mesh facetedMesh;
        private int savedTargetFrameRate;
        private int savedVSync;

        private void Start()
        {
            if (species == null || facetedMaterial == null || clayModel == null || clayMaterial == null)
            {
                Debug.LogError("[ClayTreeBenchmark] Не назначены вид, материалы или модель.", this);
                enabled = false;
                return;
            }
            benchCamera ??= UnityEngine.Camera.main;
            savedTargetFrameRate = Application.targetFrameRate; savedVSync = QualitySettings.vSyncCount;
            Application.targetFrameRate = -1; QualitySettings.vSyncCount = 0;   // без потолка: меряем, сколько машина реально успевает
            facetedMesh = TreeMeshBuilder.Build(species, 0);
            StartCoroutine(Run());
        }

        private void Update()
        {
            smoothedMs = Mathf.Lerp(smoothedMs, Time.unscaledDeltaTime * 1000f, 0.05f);
        }

        private IEnumerator Run()
        {
            foreach (var count in counts)
            {
                foreach (var clay in new[] { false, true })
                {
                    Clear();
                    Spawn(count, clay);
                    var label = $"{(clay ? "пластилин (LOD)" : "сейчас (гранёная)")}, {count} деревьев";
                    status = label + " — прогрев";
                    yield return Orbit(warmupSeconds, count, null);
                    status = label + " — замер";
                    var frames = new List<float>();
                    yield return Orbit(measureSeconds, count, frames);
                    frames.Sort();
                    var median = frames.Count > 0 ? frames[frames.Count / 2] : 0f;
                    var p95 = frames.Count > 0 ? frames[Mathf.Min(frames.Count - 1, (int)(frames.Count * 0.95f))] : 0f;
                    var worst = frames.Count > 0 ? frames[^1] : 0f;
                    results.Add($"{label}: медиана {median:0.0} мс ({1000f / Mathf.Max(0.01f, median):0} FPS), 95% кадров ≤ {p95:0.0} мс, худший {worst:0} мс");
                    Debug.Log("[ClayTreeBenchmark] " + results[^1]);
                }
            }
            status = "готово";
            var sb = new StringBuilder("[ClayTreeBenchmark] Итог:\n");
            foreach (var r in results) sb.AppendLine(r);
            Debug.Log(sb.ToString());
            Clear();
            Application.targetFrameRate = savedTargetFrameRate; QualitySettings.vSyncCount = savedVSync;
        }

        /// <summary>Камера по кругу над лесом под углом, как в игре; frames — куда складывать время кадров (мс).</summary>
        private IEnumerator Orbit(float seconds, int count, List<float> frames)
        {
            var half = Mathf.Sqrt(count) * spacing * 0.5f;
            var t = 0f;
            while (t < seconds)
            {
                t += Time.unscaledDeltaTime;
                frames?.Add(Time.unscaledDeltaTime * 1000f);
                if (benchCamera != null)
                {
                    var a = Time.time * 0.15f;
                    var r = half * 0.6f + 20f;
                    var pos = new Vector3(Mathf.Cos(a) * r, 28f, Mathf.Sin(a) * r);
                    benchCamera.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(new Vector3(0f, 0f, 0f) - pos + Vector3.up * 6f));
                }
                yield return null;
            }
        }

        private void Spawn(int count, bool clay, Vector3? at = null)
        {
            var side = Mathf.CeilToInt(Mathf.Sqrt(count));
            var random = new System.Random(7);
            var properties = new MaterialPropertyBlock();
            properties.SetColor(BaseColorId, species.CrownColor);
            for (var i = 0; i < count; i++)
            {
                var x = (i % side - side * 0.5f) * spacing + (float)(random.NextDouble() - 0.5) * spacing * 0.6f;
                var z = (i / side - side * 0.5f) * spacing + (float)(random.NextDouble() - 0.5) * spacing * 0.6f;
                if (at.HasValue) { x = at.Value.x; z = at.Value.z; }
                var rotation = Quaternion.Euler(0f, (float)random.NextDouble() * 360f, 0f);
                var scale = 0.9f + (float)random.NextDouble() * 0.15f;
                GameObject tree;
                if (clay)
                {
                    tree = Instantiate(clayModel, new Vector3(x, 0f, z), rotation, transform);
                    foreach (var r in tree.GetComponentsInChildren<Renderer>())
                    {
                        r.sharedMaterial = clayMaterial;
                        r.shadowCastingMode = ShadowCastingMode.On;
                    }
                    tree.transform.localScale = Vector3.one * scale * ClayScale(tree);
                }
                else
                {
                    tree = new GameObject("Tree");
                    tree.transform.SetParent(transform, false);
                    tree.transform.SetPositionAndRotation(new Vector3(x, 0f, z), rotation);
                    tree.transform.localScale = Vector3.one * scale;
                    tree.AddComponent<MeshFilter>().sharedMesh = facetedMesh;
                    var renderer = tree.AddComponent<MeshRenderer>();
                    renderer.sharedMaterial = facetedMaterial;
                    renderer.shadowCastingMode = ShadowCastingMode.On;
                    renderer.SetPropertyBlock(properties);
                }
                spawned.Add(tree);
            }
        }

        /// <summary>Масштаб пластилиновой модели, чтобы она была ростом с вид (в блоках).</summary>
        private float ClayScale(GameObject tree)
        {
            var renderers = tree.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return 1f;
            var bounds = renderers[0].bounds;
            foreach (var r in renderers) bounds.Encapsulate(r.bounds);
            return bounds.size.y > 0.01f ? species.Height / bounds.size.y : 1f;
        }

        private void Clear()
        {
            foreach (var go in spawned) Destroy(go);
            spawned.Clear();
        }

        private void OnGUI()
        {
            var sb = new StringBuilder();
            sb.AppendLine($"Кадр сейчас: {smoothedMs:0.0} мс ({1000f / Mathf.Max(0.01f, smoothedMs):0} FPS)");
            sb.AppendLine(status);
            foreach (var r in results) sb.AppendLine(r);
            GUI.Box(new Rect(10f, 10f, 760f, 30f + 20f * (3 + results.Count)), GUIContent.none);
            GUI.Label(new Rect(20f, 16f, 740f, 20f * (4 + results.Count)), sb.ToString());
        }

        private void OnDestroy()
        {
            Application.targetFrameRate = savedTargetFrameRate; QualitySettings.vSyncCount = savedVSync;
            if (facetedMesh != null) Destroy(facetedMesh);
        }
    }
}
