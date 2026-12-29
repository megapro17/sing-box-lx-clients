Official SagerNet GUI clients built from source on top of [`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx/releases/tag/@LX_TAG@) (`@LX_TAG@`).

### Included
- **Android (SFA):** `SFA-*-universal.apk`, `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86` (`applicationId: io.nekohasekai.sfa.lx`, app name `sing-box-lx`, `libbox.aar` compiled from source without `with_lx_command` so group lists stay full and config-ordered natively).
- **Linux (SFL):** `.deb`, `.rpm`, `.pkg.tar.zst` (`x64`, `arm64`) — `sing-box-daemon` built from `sing-box-lx` including `reality.client_version`, `xhttp`, `awg`, `trusttunnel`.
- **Windows (SFW):** `.exe` installers (`x64`, `arm64`) — same `sing-box-lx` daemon, plus `tun.auto_redirect: true` is silently ignored on non-Linux so a single config works across Android, Linux, and Windows.
