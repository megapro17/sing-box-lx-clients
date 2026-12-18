# sing-box-lx Clients Builder (SFA / SFL / SFW)

GitHub Actions workflow для ручной сборки официальных GUI-клиентов SagerNet поверх ядра [`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx):

- **Android (SFA):** `SFA-<ver>-universal.apk`, `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86`
  - `applicationId`: `io.nekohasekai.sfa.lx` (ставится рядом с официальным SFA)
  - `app_name`: `sing-box-lx`
  - Заглушка `writeDNSQuery` + фикс `GroupsViewModel` через `getGroup(tag)` (сохраняется исходный порядок серверов и показываются все узлы без лимита 10)
  - Новогодний снегопад: Compose-оверлей `Snowfall.kt` поверх UI (кристаллы трёх форм, ветер/интенсивность случайны при каждом запуске)
  - Автообновление выбирает `-universal.apk` или APK под ABI устройства; ссылка «Source code» ведёт в этот репозиторий, ссылка на документацию оставлена `sing-box.sagernet.org`
- **Linux (SFL):** `SFL-<ver>-amd64.deb`, `SFL-<ver>-x86_64.rpm`, `SFL-<ver>-x64.pkg.tar.zst`
- **Windows (SFW):** `SFW-<ver>-x64.exe`
- **SFL/SFW:** canvas-оверлей `SnowfallOverlay.tsx` поверх интерфейса (те же три формы снежинок, тёмная/светлая тема, случайный ветер/интенсивность при запуске)
- **boxdd SFL/SFW:** теги `with_xhttp`, `with_awg`, `with_trusttunnel`, `with_lx_chain`, `with_lx_impair` (без `with_lx_command`, чтобы списки групп оставались полными и в порядке конфига); Linux-only поля конфига (`tun.auto_redirect`, `tun.multi_queue`, `tun.netns`, `route.default_mark`, `routing_mark`, `bind_address_no_port`, `tls_spoof`, kTLS, `network_namespaces`) на неподдерживаемых платформах игнорируются вместо ошибки старта

## Запуск

1. Запушь этот репозиторий на GitHub.
2. Перейди во вкладку **Actions → Build sing-box-lx Clients (SFA / SFL / SFW) → Run workflow**.
3. По умолчанию:
   - `lx_tag` пустой → автоматически подхватит самый свежий релиз/пререлиз `Leadaxe/sing-box-lx` (например `v1.15.0-lx.1-rc.2`);
   - соберутся Android, Linux и Windows и опубликуются в **GitHub Releases**.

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

Если хочешь использовать тот же ключ, которым мы уже подписали тестовый APK:
```bash
base64 -w0 /home/megapro17/.gemini/antigravity/scratch/sfa-lx/app/release.keystore
```
(пароль: `sfalxpass`, alias: `sfa-lx`).
