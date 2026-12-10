using Emberhold.World.Sandbox;
using Emberhold.World.Trees;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Emberhold.Editor.World
{
    /// <summary>
    /// Собирает сцену замера пластилиновых деревьев (<see cref="ClayTreeBenchmark"/>): материал ClayPine из запечённых
    /// текстур (albedo + карта нормалей), пол, свет, камеру и сам замер; сцена сохраняется в Scenes/Sandbox.
    /// </summary>
    public static class ClayTreeBenchmarkMenu
    {
        private const string ModelDir = "Assets/_Project/Art/Models/Clay";
        private const string MaterialPath = "Assets/_Project/Art/Materials/World/Clay/ClayPine.mat";
        private const string ScenePath = "Assets/_Project/Scenes/Sandbox/ClayTreeBenchmark.unity";

        [MenuItem("Emberhold/Sandbox/Clay Tree Benchmark")]
        private static void Build()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                return;

            var normalPath = ModelDir + "/ClayPine_normal.png";
            if (AssetImporter.GetAtPath(normalPath) is TextureImporter importer && importer.textureType != TextureImporterType.NormalMap)
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.SaveAndReimport();
            }

            var material = AssetDatabase.LoadAssetAtPath<Material>(MaterialPath);
            if (material == null)
            {
                material = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                AssetDatabase.CreateAsset(material, MaterialPath);
            }
            material.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(ModelDir + "/ClayPine_albedo.png"));
            material.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath));
            material.EnableKeyword("_NORMALMAP");
            material.SetFloat("_Smoothness", 0.3f);
            EditorUtility.SetDirty(material);

            var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            ground.transform.localScale = new Vector3(20f, 1f, 20f);

            var bench = new GameObject("Clay Tree Benchmark").AddComponent<ClayTreeBenchmark>();
            var so = new SerializedObject(bench);
            so.FindProperty("species").objectReferenceValue = AssetDatabase.LoadAssetAtPath<TreeSpecies>("Assets/_Project/Data/Trees/Pine.asset");
            so.FindProperty("facetedMaterial").objectReferenceValue = AssetDatabase.LoadAssetAtPath<Material>("Assets/_Project/Art/Materials/World/Tree.mat");
            so.FindProperty("clayModel").objectReferenceValue = AssetDatabase.LoadAssetAtPath<GameObject>(ModelDir + "/ClayPine.fbx");
            so.FindProperty("clayMaterial").objectReferenceValue = material;
            so.FindProperty("benchCamera").objectReferenceValue = Object.FindAnyObjectByType<UnityEngine.Camera>();
            so.ApplyModifiedPropertiesWithoutUndo();

            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            Debug.Log("[ClayTreeBenchmark] Сцена собрана: " + ScenePath + ". Нажмите Play — замер идёт сам (около минуты), итог на экране и в консоли.");
        }
    }
}
