using System.Text;
using Emberhold.Editor.World;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace Emberhold.Tests.EditMode.Trees
{
    /// <summary>Пластилиновые модели импортируются с материалом из Art/Materials/World/Clay, в котором есть текстуры.</summary>
    public sealed class ClayModelImportTests
    {
        private static readonly string[] Models =
            { "ClayPine", "ClayCedar", "ClayBirch", "ClayPineStump", "ClayCedarStump", "ClayBirchStump", "ClayBush", "ClayBushPicked" };

        [Test]
        public void ClayModels_UseTexturedMaterialAssets()
        {
            var report = new StringBuilder();
            var ok = true;
            foreach (var name in Models)
            {
                var albedo = AssetDatabase.LoadAssetAtPath<Texture>(ClayModelPostprocessor.ModelDir + name + "_albedo.png");
                var normal = AssetDatabase.LoadAssetAtPath<Texture>(ClayModelPostprocessor.ModelDir + name + "_normal.png");
                var asset = AssetDatabase.LoadAssetAtPath<Material>(ClayModelPostprocessor.MaterialDir + name + ".mat");
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(ClayModelPostprocessor.ModelDir + name + ".fbx");
                var used = model != null ? model.GetComponentInChildren<Renderer>()?.sharedMaterial : null;
                var importer = AssetImporter.GetAtPath(ClayModelPostprocessor.ModelDir + name + ".fbx") as ModelImporter;
                report.AppendLine($"{name}: albedo={Describe(albedo)} normal={Describe(normal)} " +
                                  $"mat={(asset != null ? "есть" : "нет")} matBase={Describe(asset != null ? asset.GetTexture("_BaseMap") : null)} " +
                                  $"used={(used != null ? used.name + " @ " + AssetDatabase.GetAssetPath(used) : "нет")} " +
                                  $"remaps={(importer != null ? importer.GetExternalObjectMap().Count : -1)}");
                ok &= albedo != null && normal != null && used != null && used == asset && used.GetTexture("_BaseMap") == albedo
                      && used.GetTexture("_BumpMap") == normal;
            }
            Assert.That(ok, Is.True, report.ToString());
        }

        private static string Describe(Texture texture) =>
            texture == null ? "null" : $"{texture.GetType().Name} {texture.width}×{texture.height} {texture.dimension}";
    }
}
