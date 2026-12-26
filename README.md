# sing-box-lx Clients Builder (SFA / SFL / SFW)

GitHub Actions workflow для ручной сборки официальных GUI-клиентов SagerNet поверх ядра [`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx):

- **Android (SFA):** `SFA-<ver>-universal.apk`, `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86`
  - `applicationId`: `io.nekohasekai.sfa.lx` (ставится рядом с официальным SFA)
  - `app_name`: `sing-box-lx`
  - Заглушка `writeDNSQuery` + фикс `GroupsViewModel` через `getGroup(tag)` (сохраняется исходный порядок серверов и показываются все узлы без лимита 10)
  - Новогодний снегопад: Compose-оверлей `Snowfall.kt` поверх UI (кристаллы трёх форм, ветер/интенсивность случайны при каждом запуске)
  - Автообновление: обе ветки (Stable/Beta) читают весь список релизов форка и выбирают максимальную lx-версию по своему компаратору (учитывает `-lx.N`, `-rc.N`, `-rN`), поэтому 1.15 rc предлагается и поверх 1.14 stable; скачивается APK под ABI устройства (`-arm64-v8a.apk` и т.п., ~40 МБ), `-universal.apk` — только фолбэк. Кэш скачанного APK сбрасывается, если предложен другой релиз. Ссылка «Source code» ведёт в этот репозиторий, ссылка на документацию оставлена `sing-box.sagernet.org`
  - В SFA **нельзя поставить APK с меньшим `versionCode`** поверх большего (Android `INSTALL_FAILED_VERSION_DOWNGRADE`): апдейтер сам downgrade не предлагает; для ручного отката 1.15→1.14 — удалить приложение или `adb install -r -d`. `versionCode` кодируется из lx-тега (монотонен для всех релизов, включая `-rN`).
- **Linux (SFL):** `SFL-<ver>-amd64.deb`, `SFL-<ver>-arm64.deb`, `.rpm`, `.pkg.tar.zst` (`x64`, `arm64`)
- **Windows (SFW):** `SFW-<ver>-x64.exe`, `SFW-<ver>-arm64.exe`
- **SFL:** исправлена галочка «Запускать при входе» на Wayland: в `~/.config/autostart/sing-box.desktop` пишется `--ozone-platform=wayland` (без него приложение перезапускалось под XWayland с потерянным stdout/stderr), а трей создаётся только после появления `org.kde.StatusNotifierWatcher`
- **SFL/SFW:** canvas-оверлей `SnowfallOverlay.tsx` поверх интерфейса (те же три формы снежинок, тёмная/светлая тема, случайный ветер/интенсивность при запуске)
- **boxdd SFL/SFW:** теги `with_xhttp`, `with_awg`, `with_trusttunnel`, `with_lx_chain`, `with_lx_impair` (без `with_lx_command`, чтобы списки групп оставались полными и в порядке конфига); Linux-only поля конфига (`tun.auto_redirect`, `tun.multi_queue`, `tun.netns`, `route.default_mark`, `routing_mark`, `bind_address_no_port`, `tls_spoof`, kTLS, `network_namespaces`) на неподдерживаемых платформах игнорируются вместо ошибки старта

## Запуск

1. Запушь этот репозиторий на GitHub.
2. Перейди во вкладку **Actions → Build sing-box-lx Clients (SFA / SFL / SFW) → Run workflow**.
3. По умолчанию:
   - `lx_tag` пустой → автоматически подхватит самый свежий релиз/пререлиз `Leadaxe/sing-box-lx` (например `v1.15.0-lx.1-rc.2`);
   - соберутся Android, Linux и Windows и опубликуются в **GitHub Releases**.
4. Локальные тесты патчеров: `python3 -m unittest discover -s scripts/tests -v` (тот же прогон идёт в CI перед сборкой SFA).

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

