using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Dev
{
    /// <summary>
    /// Вкладка режима разработчика (#186). Новая вкладка — один класс-наследник с конструктором без параметров:
    /// <see cref="DevMode"/> находит все такие классы сам, правок каркаса не нужно.
    /// </summary>
    public abstract class DevTab
    {
        /// <summary>Подпись на кнопке вкладки.</summary>
        public abstract string Title { get; }

        /// <summary>Порядок вкладок слева направо: меньше — левее.</summary>
        public virtual int Order => 100;

        /// <summary>Сцена, с которой вкладка работает: системы ищет сама (FindAnyObjectByType).</summary>
        protected DevMode Mode { get; private set; }

        /// <summary>Собрать содержимое вкладки один раз, при первом показе.</summary>
        public abstract VisualElement Build();

        /// <summary>Каждый кадр, пока вкладка открыта.</summary>
        public virtual void Tick()
        {
        }

        internal void Attach(DevMode mode) => Mode = mode;

        /// <summary>Строка «подпись — значение» в стиле панели.</summary>
        protected static Label Line(string text = null)
        {
            var label = new Label(text);
            label.AddToClassList("dev-line");
            return label;
        }

        protected static Button DevButton(string text, System.Action onClick)
        {
            var button = new Button(onClick) { text = text };
            button.AddToClassList("hud-button");
            button.AddToClassList("dev-button");
            return button;
        }

        protected static Label Section(string text)
        {
            var label = new Label(text);
            label.AddToClassList("dev-section");
            return label;
        }
    }
}
