using System;
using System.IO;
using Emberhold.World.Bushes;
using Emberhold.World.Trees;
using UnityEditor;
using UnityEngine;

namespace Emberhold.Editor.World
{
    /// <summary>
    /// Импорт пластилиновых моделей из Art/Models/Clay (их выгружает Tools/clay/game_export.py, см. Docs/tech/clay-models.md):
    /// <list type="bullet">
    /// <item><c>&lt;имя&gt;_normal.png</c> — карта нормалей;</item>
    /// <item>материал — отдельный ассет Art/Materials/World/Clay/&lt;имя&gt;.mat (URP Lit с <c>&lt;имя&gt;_albedo.png</c> и
    /// <c>&lt;имя&gt;_normal.png</c>, один на все копии модели); у новой модели он создаётся и подставляется вместо
    /// материала из FBX (remap в .meta модели);</item>
    /// <item>LODGroup, которую Unity собирает по суффиксам _LOD0.._LOD2, — свои пороги смены уровней;</item>
    /// <item>модель сама ставится в вид, если поле пустое: <c>Clay&lt;ассет&gt;</c> и <c>Clay&lt;ассет&gt;Stump</c> — дереву
    /// из Data/Trees, <c>Clay&lt;ассет&gt;</c> и <c>Clay&lt;ассет&gt;Picked</c> — кусту из Data/Bushes.</item>
    /// </list>
    /// </summary>
    public sealed class ClayModelPostprocessor : AssetPostprocessor
    {
        public const string ModelDir = "Assets/_Project/Art/Models/Clay/";
        public const string MaterialDir = "Assets/_Project/Art/Materials/World/Clay/";

        // Доля высоты экрана, ниже которой модель переходит на следующий LOD; последний порог — модель не рисуется.
        private static readonly float[] ThreeLevels = { 0.25f, 0.08f, 0.008f };
        private static readonly float[] TwoLevels = { 0.08f, 0.004f };

        private static bool IsClay(string path) => path.StartsWith(ModelDir, StringComparison.Ordinal);

        private void OnPreprocessTexture()
        {
            if (!IsClay(assetPath))
                return;
            var importer = (TextureImporter)assetImporter;
            // Без полного .meta Unity 6 берёт форму «куб» — модель выходит белой.
            importer.textureShape = TextureImporterShape.Texture2D;
            if (assetPath.EndsWith("_normal.png", StringComparison.Ordinal))
                importer.textureType = TextureImporterType.NormalMap;
        }

        private void OnPreprocessModel()
        {
            if (!IsClay(assetPath))
                return;
            var importer = (ModelImporter)assetImporter;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.None;
            importer.importCameras = false;
            importer.importLights = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        }

        private void OnPostprocessModel(GameObject root)
        {
            if (!IsClay(assetPath) || !root.TryGetComponent<LODGroup>(out var group))
                return;
            var lods = group.GetLODs();
            var heights = lods.Length >= 3 ? ThreeLevels : TwoLevels;
            for (var i = 0; i < lods.Length; i++)
                lods[i].screenRelativeTransitionHeight = heights[Mathf.Min(i, heights.Length - 1)];
            group.SetLODs(lods);
        }

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (var path in imported)
            {
                if (!IsClay(path) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                    continue;
                if (EnsureMaterial(path))
                    AssignToSpecies(path);
            }
        }

        /// <summary>
        /// Материал модели — отдельный ассет с текстурами. Текстуры нельзя надёжно подгрузить во время импорта самой модели
        /// (Unity отдаёт пустую ссылку или заглушку), поэтому материал создаётся после импорта и подставляется remap'ом.
        /// false — модель переимпортируется с новым материалом, дальше займётся следующий вызов.
        /// </summary>
        private static bool EnsureMaterial(string path)
        {
            var name = Path.GetFileNameWithoutExtension(path);
            if (AssetImporter.GetAtPath(path) is not ModelImporter importer)
                return true;
            var source = new AssetImporter.SourceAssetIdentifier(typeof(Material), name);
            if (importer.GetExternalObjectMap().ContainsKey(source))
                return true;
            var materialPath = MaterialDir + name + ".mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            if (material == null)
            {
                Directory.CreateDirectory(MaterialDir);
                material = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = name };
                material.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(ModelDir + name + "_albedo.png"));
                var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(ModelDir + name + "_normal.png");
                material.SetTexture("_BumpMap", normal);
                if (normal != null)
                    material.EnableKeyword("_NORMALMAP");
                material.SetFloat("_Smoothness", 0.3f);
                AssetDatabase.CreateAsset(material, materialPath);
            }
            importer.AddRemap(source, material);
            importer.SaveAndReimport();
            return false;
        }

        /// <summary>Ставит модель в пустое поле вида по имени файла (см. описание класса).</summary>
        private static void AssignToSpecies(string path)
        {
            var file = Path.GetFileNameWithoutExtension(path);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (model == null)
                return;
            foreach (var guid in AssetDatabase.FindAssets("t:" + nameof(TreeSpecies)))
            {
                var species = AssetDatabase.LoadAssetAtPath<TreeSpecies>(AssetDatabase.GUIDToAssetPath(guid));
                if (species == null)
                    continue;
                if (file == "Clay" + species.name)
                    Fill(species, "clayModel", model);
                else if (file == "Clay" + species.name + "Stump")
                    Fill(species, "clayStump", model);
            }
            foreach (var guid in AssetDatabase.FindAssets("t:" + nameof(BushSpecies)))
            {
                var species = AssetDatabase.LoadAssetAtPath<BushSpecies>(AssetDatabase.GUIDToAssetPath(guid));
                if (species == null)
                    continue;
                if (file == "Clay" + species.name)
                    Fill(species, "clayModel", model);
                else if (file == "Clay" + species.name + "Picked")
                    Fill(species, "clayBareModel", model);
            }
        }

        private static void Fill(ScriptableObject species, string field, GameObject model)
        {
            var so = new SerializedObject(species);
            var property = so.FindProperty(field);
            if (property == null || property.objectReferenceValue != null)
                return;
            property.objectReferenceValue = model;
            so.ApplyModifiedPropertiesWithoutUndo();
            AssetDatabase.SaveAssetIfDirty(species);
            Debug.Log($"[Clay] {species.name}.{field} ← {model.name}", species);
        }
    }
}
