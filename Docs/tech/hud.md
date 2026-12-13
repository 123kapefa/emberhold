# Игровой интерфейс (HUD)

Сделано в #185 вместо отладочного `OnGUI`. Код — `Assets/_Project/Scripts/Runtime/Gameplay/Hud/`, разметка — `UI/GameHud.uxml`, стили — `UI/Hud.uss` (подключены в теме `EmberholdTheme.tss`). Объект `Hud` в сцене Prototype.

- **Системы не рисуют сами**, а отдают данные; `GameHud` каждый кадр (LateUpdate) их показывает:
  - строки справа сверху — `DayNightCycle.HudLine`, `CampfireFuelControls.HudLine`/`HudColor`, `CrawlerSpawner.HudLine`, `RunController.ScoreLine`; кнопки отладки «Туман» и «Выпустить ползуна» — `CrawlerSpawner.ToggleFog`/`TrySpawn`;
  - панель инструментов слева и подсказка у курсора — `BlockEditController.HintLines()`, `CursorMessage`;
  - надписи над миром — `WorkerStatusView.WorldLabels()` (рабочие), `WorkerCrew.WorldLabels()` (поддоны, приказы), `WorkZoneView.WorldLabels()` (зоны); полоски топлива — `CampfireFuelControls.BarSources` и цвета оттуда же;
  - панель выбранной зоны — `ZonePanel`, открыта, пока `WorkZoneView.PanelShown`;
  - отсчёт и экран проигрыша — из `RunController`.
- **Щелчки:** всё, что только показывает, — `picking-mode="Ignore"`; кнопки и панели ловят щелчок. Мир не трогается, если курсор над интерфейсом: `HudPointer.IsOverUi` (стройка, удар по ползуну).
- **Пауза** прячет HUD целиком.
- Новая надпись над миром — метод `WorldLabels()` у системы и строка в `GameHud.DrawWorld`; новая строка состояния — свойство `HudLine` и `Label` в `GameHud.uxml`.
- Уровень — «рабочее»: читается, без финального оформления.
