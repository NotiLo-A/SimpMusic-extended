# SimpMusic-extended

Автоматический патчер и сборщик пропатченной Android-версии [SimpMusic](https://github.com/maxrave-dev/SimpMusic) (**SimpMusic Extended**).

## Что входит в патч

1. **Отдельный идентификатор приложения (`com.maxrave.simpmusic.extended`) и название `SimpMusic Extended`**
   - Можно устанавливать параллельно с оригинальным SimpMusic.
   - Отключена проверка официальной подписи (`checkOfficialBuild`).
2. **Полное удаление Sentry и телеметрии (Android)**
   - Всегда используется no-op модуль `crashlyticsEmpty`, отключены `Sentry` DSN и загрузка mapping-файлов, отключён `startUsageStatistics()`.
3. **Удаление рекламы, промо и навязчивых диалогов**
   - Отключены `PromoBanner`, `LyricsPromoLine`, `BlogPromoDialog`, `FootgunsStarDialog`, `ReviewDialog` и выборщики промо в `PromoSelection`.
4. **Встроенный автообновлятор Android APK (`AppUpdater`)**
   - Проверка обновлений и скачивание APK с прогресс-баром прямо внутри приложения.
   - Настроен на релизы этого репозитория (`NotiLo-A/SimpMusic-extended`), чтобы обновления автоматически ставились поверх уже установленного `SimpMusic Extended`.

## Как работают автоматические сборки

GitHub Actions workflow [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml):
- Каждые **4 часа** проверяет последний релиз в `maxrave-dev/SimpMusic`.
- Если вышла новая версия, которой ещё нет в Releases этого репозитория — скачивает нужный тег оригинала (вместе с подмодулем `core`), применяет [`scripts/apply_patches.py`](scripts/apply_patches.py), собирает **Full Android Release (без Sentry)** для всех ABI (`arm64-v8a`, `armeabi-v7a`, `x86_64`, `universal`), подписывает постоянным ключом и публикует **только Android APK** в Releases.
- Можно запустить вручную через **Actions -> Build Patched SimpMusic Android Release -> Run workflow** (с опцией `upstream_tag` и `force_rebuild`).

## Необходимые GitHub Actions Secrets

| Secret | Описание |
| --- | --- |
| `BASE_64_SIGNING_KEY` | Keystore (`.jks`) в base64 |
| `ALIAS` | Alias ключа в keystore |
| `KEY_STORE_PASSWORD` | Пароль keystore |
| `KEY_PASSWORD` | Пароль ключа |
| `LASTFM_API_KEY` *(опционально)* | Ключ Last.fm |
| `LASTFM_SECRET` *(опционально)* | Секрет Last.fm |
| `DISCORD_CLIENT_ID` *(опционально)* | Discord Client ID |

## Локальная проверка патчера

```bash
python3 scripts/apply_patches.py /path/to/SimpMusic --repo NotiLo-A/SimpMusic-extended
```
