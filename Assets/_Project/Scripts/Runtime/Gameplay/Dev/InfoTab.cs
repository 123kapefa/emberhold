using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Dev
{
    /// <summary>Вкладка «Сведения»: кадры в секунду, скорость времени, сцена, версия сборки.</summary>
    public sealed class InfoTab : DevTab
    {
        private Label fps;
        private Label time;
        private Label scene;
        private float smoothed;

        public override string Title => "Сведения";

        public override int Order => 0;

        public override VisualElement Build()
        {
            var root = new VisualElement();
            root.Add(fps = Line());
            root.Add(time = Line());
            root.Add(scene = Line());
            root.Add(Line($"Версия: {Application.version}, Unity {Application.unityVersion}"));
            root.Add(Line(Debug.isDebugBuild ? "Сборка для разработки" : "Редактор"));
            return root;
        }

        public override void Tick()
        {
            var dt = Time.unscaledDeltaTime;
            if (dt > 0f)
                smoothed = smoothed <= 0f ? 1f / dt : Mathf.Lerp(smoothed, 1f / dt, 0.1f);
            fps.text = $"Кадров в секунду: {smoothed:0}  (предел: {(Application.targetFrameRate > 0 ? Application.targetFrameRate.ToString() : "нет")})";
            time.text = $"Скорость времени: ×{Time.timeScale:0.##}";
            scene.text = $"Сцена: {SceneManager.GetActiveScene().name}";
        }
    }
}
