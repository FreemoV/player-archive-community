# Обновления / Changelog

Здесь отдельно отмечено, что уже доступно на [сайте](https://player-archive.player-archive-api.workers.dev/), а что ещё проверяется. Планы: [Roadmap](ROADMAP.md).

This page separates changes already available in [the app](https://player-archive.player-archive-api.workers.dev/) from changes still being checked. See the [roadmap](ROADMAP.md) for priorities.

## Бета #158 / Beta #158 · 23.12.2026

- **Обратная связь:** заметная ссылка в верхней навигации и на экране входа ведёт к формам GitHub для ошибок и предложений. Для отправки обращения понадобится аккаунт GitHub. Данные профиля автоматически не передаются.
- Проверены русская и английская версии на ширине 390 и 1440 px. Сборщик и серверная часть не менялись.

- **Feedback:** a visible link in the top navigation and sign-in screen opens GitHub issue forms for bugs and suggestions. A GitHub account is required to submit an issue. Profile data is not automatically sent.
- Russian and English layouts were checked at 390 and 1440 px. The collector and backend are unchanged.

## Бета #157 / Beta #157 · 23.12.2026

- **Карта жанров:** одна игра больше не повторяется в качестве обложки нескольких плиток. Если подходящей альтернативной обложки нет, сохраняется нейтральный фон. То же правило применяется к группе «Другие».
- Игровое время, жанры и действительные лидеры остаются прежними. Windows-сборщик не изменён. Проверена отрисовка на 390 и 1440 px.

- **Genre map:** the same game no longer supplies the artwork for multiple tiles. If no suitable alternative cover exists, a neutral background is used. The rule also applies to the Other group.
- Playtime, tags, and actual genre leaders are unchanged. The Windows collector is unchanged. Rendering checks passed at 390 and 1440 px.

## Бета #156 / Beta #156 · 23.12.2026

- **Карта меток:** приоритет конкретных высокоранговых игровых меток Steam; слабые и неигровые метки не используются как жанры. Точный поджанр заменяет свой общий родитель при расчёте карты, исходные метки остаются в библиотеке и экспорте.
- **Источники:** подтверждённое имя Steam имеет приоритет над названием из зеркального кэша той же игры. Игровое время и исходные записи не меняются.
- **Мобильный интерфейс:** улучшены подписи плиток. Windows-сборщик и его [контрольная сумма](collector/WINDOWS-ZIP.sha256) остались прежними, как у №155.

- **Tag map:** prioritize specific, high-ranked Steam gameplay tags; weak or non-game tags are not treated as genres. A specific subgenre replaces its general parent in map calculations; original tags remain available in the library and export.
- **Sources:** a confirmed Steam title takes precedence over a mirrored cache title for the same game. Playtime and original observations remain unchanged.
- **Mobile UI:** improved tile labels. The Windows collector and its [checksum](collector/WINDOWS-ZIP.sha256) are unchanged from #155.

## Бета #155 / Beta #155 · 22.12.2026

**Опубликовано / Live.** [Проверяемый Windows-сборщик / Verifiable Windows collector](collector/README.md).

### Русский

- **Ритм игры.** График показывает подтверждённый прирост между снимками одного источника. Пропуски не считаются нулём, первый снимок не считается новым игровым временем, а минуты на графике не выдаются за игровые сессии.
- **Карта жанров.** Жанры опираются на подтверждённые сведения об играх, включая официальный жанр издателя и отдельно обозначенные популярные пользовательские метки Steam. Начальный дополнительный индекс ограничен. Если данных нет, жанр не угадывается по названию или обложке. Подтверждённые утилиты не влияют на игровую аналитику, а исходные записи остаются в архиве.
- **Hydra на Windows.** Временная копия создаётся только в подтверждённой приватной папке локального профиля. Если права или место нельзя проверить, сборщик пропускает Hydra и не меняет сохранённые данные.

### English

- **Game Rhythm.** The chart shows observed increases between snapshots from the same source. Gaps don't count as zero, the first snapshot doesn't count as new playtime, and the chart doesn't represent play sessions.
- **Genre map.** Classifications use verified game data, including publisher genres and separately identified popular Steam community tags. The initial supplemental index is limited. Missing genres aren't guessed from a title or cover. Confirmed utilities don't affect game analytics; their original records stay in the archive.
- **Hydra on Windows.** The temporary copy is kept only in a verified private local profile folder. If its location or permissions can't be verified, the collector skips Hydra and doesn't change saved data.

## Бета #154 / Beta #154

### Русский

- **Epic через GOG Galaxy.** Если сборщик Windows не находит подходящих манифестов Epic, можно выбрать свою библиотеку Galaxy и использовать её частичный кэш Epic. Учётные данные Epic для этого не нужны.
- **Понятный выбор.** Если подходит одна библиотека, сборщик показывает её: Enter подтверждает, 0 пропускает. Если библиотек несколько, выбери одну по номеру. Библиотеки разных аккаунтов не объединяются.
- **Время и источник.** На карточке источника видно, что получено через Galaxy. Неполное обновление кэша не стирает уже учтённое время. Если локальный манифест и кэш подтверждают, что это одна и та же игра, остаётся одна карточка.

### English

- **Epic via GOG Galaxy.** If the Windows collector finds no usable Epic manifests, you can select your Galaxy library and use its partial Epic cache. No Epic credentials are needed.
- **Explicit choice.** If only one library matches, the collector shows it: Enter confirms, and 0 skips. If several match, choose by number. Libraries from separate accounts are not merged.
- **Playtime and source.** The source card shows what came through Galaxy. An incomplete cache refresh doesn't erase previously recorded time. When the local manifest confirms the cached game's identity, the game appears once.
