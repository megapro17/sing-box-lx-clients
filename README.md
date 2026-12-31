# sing-box-lx Clients Builder (SFA / SFL / SFW)

GitHub Actions workflow для автоматической (по расписанию каждые 2 часа) и ручной сборки официальных GUI-клиентов SagerNet поверх ядра [`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx):

- **Android (SFA):** `SFA-<ver>-universal.apk`, `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86`
  - `applicationId`: `io.nekohasekai.sfa.lx` (ставится рядом с официальным SFA)
  - `app_name`: `sing-box-lx`
  - Заглушка `writeDNSQuery`; патч `GroupsViewModel` через `getGroup(tag)` остался опциональным (`--skip-groups-patch` в CI), потому что libbox собирается без `with_lx_command` и списки групп уже полные и в порядке конфига
  - Новогодний снегопад: Compose-оверлей `Snowfall.kt` поверх UI (кристаллы трёх форм, ветер/интенсивность случайны при каждом запуске)
  - Автообновление: обе ветки (Stable/Beta) читают весь список релизов форка и выбирают максимальную lx-версию по своему компаратору (учитывает `-lx.N`, `-rc.N`, `-rN`), поэтому 1.15 rc предлагается и поверх 1.14 stable; скачивается APK под ABI устройства (`-arm64-v8a.apk` и т.п., ~40 МБ), `-universal.apk` — только фолбэк. Кэш скачанного APK сбрасывается, если предложен другой релиз. ABI выбирается в порядке `Build.SUPPORTED_ABIS` (сначала 64-битный), поэтому на 64-битном устройстве не установится 32-битный APK. Диалог обновления показывает только changelog (без таблицы загрузок upstream и без `<details>`), а inline-код и ссылки оформлены цветами текущей темы (читаемы на тёмной теме). Ссылка «Source code» ведёт в этот репозиторий, ссылка на документацию оставлена `sing-box.sagernet.org`
  - В SFA **нельзя поставить APK с меньшим `versionCode`** поверх большего (Android `INSTALL_FAILED_VERSION_DOWNGRADE`): апдейтер сам downgrade не предлагает; для ручного отката 1.15→1.14 — удалить приложение или `adb install -r -d`. `versionCode` кодируется из lx-тега (монотонен для всех релизов, включая `-rN`).
- **Linux (SFL):** `SFL-<ver>-amd64.deb`, `SFL-<ver>-arm64.deb`, `.rpm`, `.pkg.tar.zst` (`x64`, `arm64`)
- **Windows (SFW):** `SFW-<ver>-x64.exe`, `SFW-<ver>-arm64.exe`
- **SFL:** исправлена галочка «Запускать при входе» на Wayland: в `~/.config/autostart/sing-box.desktop` пишется `--ozone-platform=wayland` (без него приложение перезапускалось под XWayland с потерянным stdout/stderr), а трей создаётся только после появления `org.kde.StatusNotifierWatcher`
- **SFL/SFW:** canvas-оверлей `SnowfallOverlay.tsx` поверх интерфейса (те же три формы снежинок, тёмная/светлая тема, случайный ветер/интенсивность при запуске)
- **boxdd SFL/SFW:** теги `with_xhttp`, `with_awg`, `with_trusttunnel`, `with_lx_chain`, `with_lx_impair` (без `with_lx_command`, чтобы списки групп оставались полными и в порядке конфига); Linux-only поля конфига (`tun.auto_redirect`, `tun.multi_queue`, `tun.netns`, `route.default_mark`, `routing_mark`, `bind_address_no_port`, `tls_spoof`, kTLS, `network_namespaces`) на неподдерживаемых платформах игнорируются вместо ошибки старта

## Релизы 1.14 и 1.15

В репозитории две линии релизов:

- **1.14 (стабильная):** теги `v1.14.*-lx.*` — обычные релизы, последний помечен GitHub как **Latest** (`releases/latest` возвращает именно его).
- **1.15 (пререлиз):** теги `v1.15.0-lx.1-rc.*` — помечены **Pre-release**, пока upstream-линия 1.15 в beta/rc.

Обе линии собираются автоматически (`schedule: 0 */2 * * *`): если самый свежий upstream-релиз (обычно 1.15 rc) уже собран, scheduled-запуск переключается на последний стабильный 1.14, и наоборот. Если у существующего релиза не хватает ассетов (например, publish оборвался после частичной загрузки), следующий scheduled-запуск обнаружит это и пересоберёт релиз как `-rN`. Для каждой upstream-версии остаётся один актуальный релиз.

## Запуск

1. Автоматически: workflow запускается каждые 2 часа, находит свежий upstream-релиз и собирает его, если он ещё не собран.
2. Вручную: **Actions → Build sing-box-lx Clients (SFA / SFL / SFW) → Run workflow**.
3. При ручном запуске по умолчанию:
   - `lx_tag` пустой → автоматически подхватит самый свежий релиз/пререлиз `Leadaxe/sing-box-lx` (например `v1.15.0-lx.1-rc.2`);
   - соберутся Android, Linux и Windows и опубликуются в **GitHub Releases**;
   - `sfa_branch` пустой → для 1.14 берётся SFA `main`, для 1.15 — SFA `dev`-коммит, соответствующий базовой версии релиза lx (`base **v1.15.0-beta.N**` в описании релиза; см. ниже);
   - `publish_release=true` → релиз публикуется скриптом `scripts/publish_release.sh` с ретраями GitHub API (5xx/502/Unicorn) и проверкой, что все ассеты загружены;
   - релиз создаётся только если **все включённые** build-джобы (`build_android`, `build_linux`, `build_windows`) завершились успешно (или пропущены по входным параметрам); падение любой цели отменяет публикацию;
   - changelog релиза генерируется скриптом `scripts/generate_release_notes.py` из описания соответствующего релиза `Leadaxe/sing-box-lx` и upstream-релиза `SagerNet/sing-box` для базовой версии.
4. Локальные тесты патчеров: `python3 -m unittest discover -s scripts/tests -v` (тот же прогон идёт в job `test` на каждый push/PR и перед сборками).
5. Push в `master` и pull request запускают только быстрый job `test` (unit-тесты, `compileall`, `bash -n`, валидация YAML workflow); полная сборка — по расписанию или вручную.

Короткая шпаргалка по командам — [`CHEATSHEET.md`](CHEATSHEET.md).

## SFA ref и ошибки совместимости

У 1.15 `libbox.aar` собирается из `sing-box-lx` с sing-ffi-биндингами, и API между upstream-бетами меняется (например, в `1.15.0-beta.7` `TailscaleHostname` переименован в `DeviceHostname`, а `openURL` заменён на `links`). Поэтому жёстко закреплённый старый SFA-коммит ломает Android-сборку при выходе нового lx-rc:

```
e: PlatformInterfaceWrapper.kt: 'tailscaleHostname' overrides nothing.
e: ProxyService.kt: Class 'ProxyService' is not abstract and does not implement abstract member: fun deviceHostname(): String
e: VPNAuthChallengeContent.kt: Unresolved reference 'openURL'
```

Workflow больше не пинит SFA на фиксированный SHA: job `resolve` читает из описания lx-релиза базовую версию (`base **v1.15.0-beta.7**`), находит в `SagerNet/sing-box-for-android` ветку `dev` коммит `Bump version <база>` и собирает его. Если подходящий коммит ещё не появился, используется `dev` HEAD с warning в summary.

Если Android упал в `:app:compileOtherReleaseKotlin` с `overrides nothing` / `does not implement abstract member` / `Unresolved reference`:

1. Посмотри базовую версию в релизе lx (первая строка описания релиза) и найди соответствующий SFA-коммит:
   ```bash
   gh api 'repos/SagerNet/sing-box-for-android/commits?sha=dev&per_page=100' \
     --jq '.[] | select((.commit.message|split("\n")[0]) == "Bump version 1.15.0-beta.7") | .sha'
   ```
2. Запусти **Actions → Run workflow**, укажи `lx_tag` (например `v1.15.0-lx.1-rc.16`) и `sfa_branch=<найденный SHA>` (или обнови auto-резолвер, если SFA поменял формат сообщений).
3. Если SFA `dev` уже ушёл вперёд на следующую бету, а lx ещё на старой — auto-резолвер сам выберет коммит под базу lx; ручной `sfa_branch` нужен только для обхода или отладки.

## Публикация релиза и частично загруженные ассеты

Раньше `softprops/action-gh-release` мог упасть на 502/Unicorn уже после загрузки части файлов, и релиз оставался без APK, а job — красным. Теперь `scripts/publish_release.sh` создаёт/обновляет релиз и загружает ассеты через `gh release upload --clobber` с 5 попытками и проверяет наличие всех файлов после загрузки.

Job `release` запускается только когда все включённые цели сборки успешны: если `build_android`, `build_linux` или `build_windows` упал/отменён, релиз не публикуется (новые частичные релизы не появляются). Отключённые входным параметром цели имеют статус `skipped` и не блокируют публикацию. Changelog берётся из официального релиза `Leadaxe/sing-box-lx` (только секция изменений, без таблицы загрузок upstream и `<details>`), а не из статического шаблона; ссылка на базовый релиз `SagerNet/sing-box` остаётся в Build details. Если же релиз всё-таки оказался неполным (например, старая загрузка оборвалась), scheduled-запуск проверяет набор ассетов (`SFA-version-metadata.json`, APK, пакеты, exe, `SHA256SUMS.txt`) и пересобирает релиз как следующий `-rN`.

Если нужно перезалить существующий релиз целиком:

- Запусти workflow_dispatch с `lx_tag=<тег lx>`, `overwrite_release=true` и `publish_release=true` — все job'ы пересоберутся, а `--clobber` перезальёт существующие файлы и `SHA256SUMS.txt`.
- Не отключай отдельные платформы, если нужен полный релиз: `SHA256SUMS.txt` считается по собранным ассетам.

## Обновления SFA: частые причины «не ставится обновлением»

- **Stable track и prerelease-релизы.** Раньше Stable запрашивал GitHub `/releases/latest`, который игнорирует prerelease — там всегда был 1.14.x, и апдейтер не видел 1.15 rc (ни 1.14→1.15, ни 1.15→1.14). Теперь оба track читают `?per_page=100` и берут максимум по lx-компаратору; релизы без `SFA-version-metadata.json`/APK пропускаются.
- **`INSTALL_FAILED_VERSION_DOWNGRADE`.** Android не устанавливает пакет с меньшим `versionCode` поверх большего, даже если `versionName` новее (например, старый билд 1.15 `versionCode=765` поверх нового 1.14 `versionCode=391769602`). Начиная с `-r2` `versionCode` монотонен для всех lx-тегов; откат вручную — только через удаление или `adb install -r -d`.
- **Подпись.** Все релизы форка подписаны одним ключом (`CN=sing-box-lx,O=megapro17`, SHA-256 `ddd3635d9ba46305…`); официальный SFA (`io.nekohasekai.sfa`, ключ `CN=猫羽 世界`) — другой пакет (`io.nekohasekai.sfa.lx` ставится рядом, поверх официального не обновляется).
- **Кэш APK.** Раньше `Vendor.downloadAndInstall` переиспользовал `cache/updates/update.apk`, даже если уже был предложен другой релиз; теперь `UpdateState.setUpdate`/`clearCache` его сбрасывают.

## Секреты для постоянной подписи (опционально)

Без секретов сборка **тоже пройдёт** (сгенерируются временные самоподписанные ключи), но для установки обновлений Android APK поверх предыдущих версий без удаления лучше задать секреты в **Settings → Secrets and variables → Actions**:

| Secret | Описание |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | `base64 -w0 release.keystore` |
| `ANDROID_KEYSTORE_PASS` | Пароль хранилища |
| `ANDROID_ALIAS_NAME` | Alias ключа (например `sfa-lx`) |
| `ANDROID_ALIAS_PASS` | Пароль ключа |
| `WINDOWS_CERTIFICATES_P12` | *(опционально)* base64 `.p12`/`.pfx` CodeSigning-сертификата для SFW |
| `WINDOWS_P12_PASSWORD` | *(опционально)* пароль от `.p12` |

## Автопочинка упавших сборок

На домашнем роутере работает GitHub webhook (`workflow_run` → `https://megapro17.duckdns.org/github/webhook`, проверка HMAC) и systemd-юниты `sing-box-autofix-webhook` / `sing-box-autofix-worker`: при падении запуска worker поднимает `pi` в `pi-rebox` и автономно чинит пайплайн, коммитит и запускает проверочную сборку. Команды диагностики — в [`CHEATSHEET.md`](CHEATSHEET.md).

