// ЗАГЛУШКА: временная графика, собранная кодом. Под замену настоящими моделями — список в Docs/tech/placeholders.md.
using System;
using System.Collections.Generic;
using UnityEngine;
using static Emberhold.Gameplay.Enemies.Bestiary.CreaturePalette;

namespace Emberhold.Gameplay.Enemies.Bestiary
{
    /// <summary>Враги тумана. Сейчас в игре только ползун, остальные — по #103, с новыми моделями.</summary>
    public enum CreatureKind
    {
        Crawler,
    }

    /// <summary>
    /// Модели базовых врагов, перенос прототипа бестиария (1 единица = 1 блок до масштаба, морда в +Z).
    /// Рост в игре задаёт <see cref="SizeFactor"/>: модель уровня «обычный» вытягивается до роста из таблицы.
    /// </summary>
    public static class CreatureModels
    {
        private static readonly float[] Sides = { -1f, 1f };
        private static readonly Dictionary<CreatureKind, float> SizeCache = new();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => SizeCache.Clear();

        /// <summary>Рост модели в блоках.</summary>
        public static float TargetHeight(CreatureKind kind) => 1f;

        /// <summary>Множитель модели до роста из таблицы (без уровня).</summary>
        public static float SizeFactor(CreatureKind kind)
        {
            if (!SizeCache.TryGetValue(kind, out var factor))
            {
                var builder = new CreatureBuilder(0, Seed(kind));
                Shape(kind, builder);
                SizeCache[kind] = factor = TargetHeight(kind) / builder.ModelBounds().max.y;
            }
            return factor;
        }

        /// <summary>Модель с обликом уровня (0 — обычный, 1 — матёрый, 2 — древний).</summary>
        public static CreatureBuilder Build(CreatureKind kind, int level)
        {
            var builder = new CreatureBuilder(level, Seed(kind));
            Shape(kind, builder);
            builder.Finish(3, 0.07f);
            return builder;
        }

        private static int Seed(CreatureKind kind) => 50;

        private static void Shape(CreatureKind kind, CreatureBuilder b)
        {
            Crawler(b);
        }

        // ---------- 1. Ползун ----------
        private static void Crawler(CreatureBuilder b)
        {
            var l = b.Level;
            const uint shell = 0x323b48, plate = 0x262d38, spike = 0x6c7682;
            // Сегментированное брюшко: спинные пластины, гребень, дыхальца.
            var segments = new[] { V(-0.06f, 0.24f, 0.16f), V(-0.18f, 0.22f, 0.15f), V(-0.3f, 0.18f, 0.13f), V(-0.41f, 0.13f, 0.1f) };
            for (var i = 0; i < segments.Length; i++)
            {
                var (z, rx, ry) = (segments[i].x, segments[i].y, segments[i].z);
                b.E(V(0f, 0.3f + i * 0.005f, z), V(rx, ry, 0.09f), i % 2 == 1 ? shell : FogBody);
                b.E(V(0f, 0.3f + ry * 0.85f, z - 0.01f), V(rx * 0.85f, 0.04f, 0.08f), plate, V(0.25f, 0f, 0f), 0);
                b.K(V(0f, 0.3f + ry * 0.95f, z - 0.02f), V(0f, 1f, -0.5f), 0.022f, 0.07f - i * 0.01f, spike, 4);
                foreach (var s in Sides)
                    b.E(V(s * rx * 0.93f, 0.3f, z), 0.014f, Crack, default, 0, layer: CreatureLayer.Glow);
            }
            // Хвост-жало.
            b.Chain(new[] { V(0f, 0.3f, -0.48f), V(0f, 0.36f, -0.58f), V(0f, 0.46f, -0.6f), V(0f, 0.52f, -0.55f) }, 0.045f, 0.015f, shell);
            b.K(V(0f, 0.52f, -0.55f), V(0f, 0.2f, 1f), 0.018f, 0.07f, Bone, 4);
            // Грудь с пластиной.
            b.E(V(0f, 0.32f, 0.1f), V(0.17f, 0.13f, 0.14f), FogBody);
            b.E(V(0f, 0.42f, 0.1f), V(0.14f, 0.04f, 0.12f), plate, V(0.1f, 0f, 0f), 0);
            foreach (var s in Sides)
                b.K(V(s * 0.06f, 0.44f, 0.1f), V(s * 0.3f, 1f, -0.3f), 0.016f, 0.05f, spike, 4);
            // Голова: надбровье, дёсны, зубы; снизу холодное брюхо.
            b.E(V(0f, 0.3f, 0.25f), V(0.12f, 0.1f, 0.1f), 0x262d38);
            b.E(V(0f, 0.37f, 0.3f), V(0.12f, 0.03f, 0.05f), FogDark, V(0.3f, 0f, 0f), 0);
            b.E(V(0f, 0.24f, 0.32f), V(0.065f, 0.028f, 0.03f), 0x5a2a36);
            b.Teeth(V(0f, 0.26f, 0.345f), 0.08f, 5, 0.035f, V(0f, -1f, 0.2f), Bone, 0.008f);
            b.Teeth(V(0f, 0.22f, 0.34f), 0.06f, 4, 0.025f, V(0f, 1f, 0.2f), 0xb8ae96, 0.007f);
            b.E(V(0f, 0.225f, 0.02f), V(0.1f, 0.05f, 0.2f), FogBelly, layer: CreatureLayer.Heat);
            Seam(b, 0.008f, V(0.03f, 0.4f, 0.02f), V(0.08f, 0.39f, -0.05f), V(0.06f, 0.43f, -0.14f), V(0.1f, 0.42f, -0.24f));
            Seam(b, 0.007f, V(-0.04f, 0.38f, 0.12f), V(-0.1f, 0.36f, 0.05f));
            foreach (var s in Sides)
            {
                b.K(V(s * 0.07f, 0.38f, 0.28f), V(s * 0.5f, 1f, -0.6f), 0.016f, 0.09f, Bone, 4);                              // рожки
                b.Chain(new[] { V(s * 0.05f, 0.27f, 0.33f), V(s * 0.1f, 0.22f, 0.42f), V(s * 0.05f, 0.14f, 0.46f) }, 0.025f, 0.012f, Bone); // жвалы
                b.K(V(s * 0.095f, 0.22f, 0.42f), V(-s, -0.2f, 0f), 0.008f, 0.035f, 0xe0d8c4, 3);                                // зазубрины
                b.K(V(s * 0.075f, 0.18f, 0.45f), V(-s, -0.2f, 0.2f), 0.007f, 0.03f, 0xe0d8c4, 3);
                b.Chain(new[] { V(s * 0.08f, 0.26f, 0.32f), V(s * 0.14f, 0.2f, 0.37f), V(s * 0.13f, 0.13f, 0.4f) }, 0.012f, 0.006f, FogBelly); // щупики
                b.Chain(new[] { V(s * 0.05f, 0.36f, 0.3f), V(s * 0.12f, 0.5f, 0.36f), V(s * 0.2f, 0.6f, 0.33f) }, 0.01f, 0.005f, FogBelly, noJoints: true); // усики
                b.E(V(s * 0.2f, 0.6f, 0.33f), 0.012f, Crack, default, 0, layer: CreatureLayer.Glow);
                // Лапы модели: риг ползуна заменяет их своими (бедро и голень на IK), остаются полосы и пучки у тела.
                for (var i = 0; i < 3; i++)
                {
                    float z = 0.14f - i * 0.14f, sp = (i - 1) * 0.12f;
                    var col = i == 1 ? FogDark : FogBody;
                    var p = new[]
                    {
                        V(s * 0.12f, 0.3f, z), V(s * 0.3f, 0.44f, z + sp * 0.4f), V(s * 0.42f, 0.47f, z + sp * 0.7f),
                        V(s * 0.55f, 0.26f, z + sp * 1.1f), V(s * 0.6f, 0.05f, z + sp * 1.3f),
                    };
                    Limb(b, p, 0.035f, 0.014f, new[] { col, shell, col, plate }, 0x3e4856);
                    b.K(p[2], V(s * 0.3f, 1f, 0f), 0.012f, 0.06f, spike, 4);
                    b.E(V(s * 0.21f, 0.38f, z + sp * 0.2f), V(0.03f, 0.025f, 0.03f), FogBelly, default, 0);
                    b.K(p[4], V(s * 0.4f, -0.6f, 0.6f), 0.01f, 0.045f, Claw, 4);
                    b.K(p[4], V(s * 0.4f, -0.6f, -0.6f), 0.01f, 0.045f, Claw, 4);
                    Tuft(b, V(s * 0.15f, 0.32f, z), V(s, 0.4f, 0f), 3, 0.012f, 0.05f, 0x1a2029, 10 + i * 3 + (s > 0 ? 1 : 0));
                }
            }
            var eyes = new[] { V(0.05f, 0.35f, 0.33f), V(-0.05f, 0.35f, 0.33f), V(0.09f, 0.32f, 0.31f), V(-0.09f, 0.32f, 0.31f), V(0f, 0.38f, 0.32f), V(0.03f, 0.4f, 0.3f), V(-0.03f, 0.4f, 0.3f) };
            for (var i = 0; i < new[] { 2, 4, 7 }[l]; i++)
                b.Eye(eyes[i], 0.02f);
            b.Frost((V(0f, 0.45f, -0.05f), V(0f, 1f, -0.3f)), (V(0.1f, 0.43f, -0.2f), V(0.4f, 1f, -0.2f)), (V(-0.1f, 0.43f, -0.2f), V(-0.4f, 1f, -0.2f)),
                (V(0f, 0.45f, 0.1f), V(0f, 1f, 0.2f)), (V(0f, 0.42f, -0.32f), V(0f, 1f, -0.5f)));
        }

        // ---------- общие помощники ----------

        private static Vector3 V(float x, float y, float z) => new(x, y, z);

        /// <summary>Светящаяся трещина-ломаная.</summary>
        private static void Seam(CreatureBuilder b, float width, params Vector3[] points)
        {
            for (var i = 0; i < points.Length - 1; i++)
                b.S(points[i], points[i + 1], width, width * 0.7f, CreaturePalette.Crack, 4, CreatureLayer.Glow);
        }

        /// <summary>Пучок шерсти из маленьких конусов.</summary>
        private static void Tuft(CreatureBuilder b, Vector3 center, Vector3 direction, int count, float radius, float height, uint color, int seed)
        {
            var random = new System.Random(seed);
            float Next() => (float)random.NextDouble() - 0.5f;
            for (var i = 0; i < count; i++)
            {
                var dir = direction + V(Next() * 0.9f, Next() * 0.9f, Next() * 0.9f);
                var at = center + V(Next() * radius * 3f, Next() * radius * 2f, Next() * radius * 3f);
                b.K(at, dir, radius, height * (0.7f + (Next() + 0.5f) * 0.6f), color, 3);
            }
        }

        /// <summary>Сустав-цепочка: сегменты чередуют цвета, суставы своего цвета.</summary>
        private static void Limb(CreatureBuilder b, IReadOnlyList<Vector3> points, float r0, float r1, IReadOnlyList<uint> colors, uint jointColor)
        {
            for (var i = 0; i < points.Count - 1; i++)
            {
                var ra = r0 + (r1 - r0) * i / (points.Count - 1);
                var rb = r0 + (r1 - r0) * (i + 1) / (points.Count - 1);
                b.S(points[i], points[i + 1], ra, rb, colors[i % colors.Count]);
                if (i > 0)
                    b.E(points[i], ra * 1.3f, jointColor, default, 0, 0.25f);
            }
        }
    }
}
