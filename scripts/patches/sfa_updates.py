"""Point SFA update checker at the fork and fix lx version ordering."""

ANDROID_VERSION_COMPARATOR = '''    // libbox.CompareSemver (badversion.Parse) drops everything after the first
    // "-lx.N" prerelease component, so 1.15.0-lx.1-rc.12 and -rc.13 look equal.
    // Compare lx tags ourselves, including rc ordering and -rN revisions.
    private fun compareVersions(left: String, right: String): Int {
        val (leftCore, leftPre) = splitVersion(left)
        val (rightCore, rightPre) = splitVersion(right)
        for (index in 0 until maxOf(leftCore.size, rightCore.size)) {
            val l = leftCore.getOrElse(index) { 0 }
            val r = rightCore.getOrElse(index) { 0 }
            if (l != r) return l.compareTo(r)
        }
        if (leftPre.isEmpty() && rightPre.isEmpty()) return 0
        if (leftPre.isEmpty()) return 1
        if (rightPre.isEmpty()) return -1
        val common = minOf(leftPre.size, rightPre.size)
        for (index in 0 until common) {
            val l = leftPre[index]
            val r = rightPre[index]
            val lNum = l.toLongOrNull()
            val rNum = r.toLongOrNull()
            val result = when {
                lNum != null && rNum != null -> lNum.compareTo(rNum)
                lNum != null -> -1
                rNum != null -> 1
                else -> l.compareTo(r)
            }
            if (result != 0) return result
        }
        if (leftPre.size == rightPre.size) return 0
        val longerPre = if (leftPre.size > rightPre.size) leftPre else rightPre
        val next = longerPre[common]
        val isRevision = next.length > 1 && next[0] == 'r' && next.drop(1).all { it.isDigit() }
        if (isRevision) {
            return if (leftPre.size > rightPre.size) 1 else -1
        }
        return if (leftPre.size > rightPre.size) -1 else 1
    }

    private fun splitVersion(version: String): Pair<List<Int>, List<String>> {
        val trimmed = version.trim().removePrefix("v")
        val separator = trimmed.indexOf('-')
        val coreText = if (separator >= 0) trimmed.substring(0, separator) else trimmed
        val prereleaseText = if (separator >= 0) trimmed.substring(separator + 1) else ""
        val core = coreText.split('.').map { part ->
            part.takeWhile { it.isDigit() }.toIntOrNull() ?: 0
        }
        val prerelease = if (prereleaseText.isEmpty()) {
            emptyList()
        } else {
            prereleaseText.split('.', '-').filter { it.isNotEmpty() }
        }
        return core to prerelease
    }

'''


def patch_update_checker(text: str, update_repo: str) -> str:
    old_url = "https://api.github.com/repos/SagerNet/sing-box/releases"
    new_url = f"https://api.github.com/repos/{update_repo}/releases"
    if new_url not in text:
        if old_url not in text:
            raise RuntimeError("Could not find RELEASES_URL in GitHubUpdateChecker.kt")
        text = text.replace(old_url, new_url, 1)

    # STABLE track used "$RELEASES_URL/latest", which on GitHub means the newest
    # non-prerelease release (1.14.x); the fork's 1.15 releases are prereleases, so
    # stable-track clients were stuck on 1.14 and beta-track clients never saw a
    # newer 1.15. Read the full list on both tracks and pick max via compareVersions.
    if '"$RELEASES_URL/latest"' in text:
        text = text.replace('"$RELEASES_URL/latest"', '"$RELEASES_URL?per_page=100"', 1)
    if "$RELEASES_URL?per_page=3" in text:
        text = text.replace("$RELEASES_URL?per_page=3", "$RELEASES_URL?per_page=100", 1)

    old_decode = (
        "        val releases = when (track) {\n"
        "            UpdateTrack.STABLE -> listOf(json.decodeFromString<GitHubRelease>(content))\n"
        "            UpdateTrack.BETA -> json.decodeFromString<List<GitHubRelease>>(content)\n"
        "        }\n"
    )
    new_decode = (
        "        // Both tracks read the full release list and pick the highest lx version.\n"
        "        val releases = json.decodeFromString<List<GitHubRelease>>(content)\n"
    )
    if new_decode not in text:
        if old_decode not in text:
            raise RuntimeError("Could not find releases decode in GitHubUpdateChecker.kt")
        text = text.replace(old_decode, new_decode, 1)

    # Skip releases that do not ship Android APKs/metadata (e.g. desktop-only
    # builds) so selecting the highest version never yields UpdateInfo=null.
    old_filter = (
        "        val release = releases.filter { !it.draft }.reduceOrNull { best, candidate ->\n"
    )
    new_filter = (
        "        val release = releases.filter { candidate ->\n"
        "            !candidate.draft &&\n"
        "                candidate.assets.any { it.name == METADATA_FILENAME } &&\n"
        "                candidate.assets.any { it.name.endsWith(\".apk\") }\n"
        "        }.reduceOrNull { best, candidate ->\n"
    )
    if new_filter not in text:
        if old_filter not in text:
            raise RuntimeError("Could not find release filter in GitHubUpdateChecker.kt")
        text = text.replace(old_filter, new_filter, 1)

    old_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAsset = release.assets.find { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
    )
    universal_first_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAssets = release.assets.filter { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
        "        val supportedAbis = Build.SUPPORTED_ABIS\n"
        "        val apkAsset = apkAssets.find { it.name.endsWith(\"-universal.apk\") }\n"
        "            ?: apkAssets.firstOrNull { asset ->\n"
        "                supportedAbis.any { abi -> asset.name.contains(\"-$abi.apk\") }\n"
        "            }\n"
        "            ?: apkAssets.firstOrNull()\n"
    )
    abi_any_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAssets = release.assets.filter { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
        "        val supportedAbis = Build.SUPPORTED_ABIS\n"
        "        // Prefer the ABI-specific APK (40 MB vs 128 MB universal): faster download\n"
        "        // and fewer OEM package-installer edge cases. Universal is the fallback.\n"
        "        val apkAsset = apkAssets.firstOrNull { asset ->\n"
        "            supportedAbis.any { abi -> asset.name.endsWith(\"-$abi.apk\") }\n"
        "        } ?: apkAssets.firstOrNull { it.name.endsWith(\"-universal.apk\") }\n"
        "            ?: apkAssets.firstOrNull()\n"
    )
    new_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAssets = release.assets.filter { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
        "        val supportedAbis = Build.SUPPORTED_ABIS\n"
        "        // Prefer the ABI-specific APK in device ABI priority order (64-bit first,\n"
        "        // since GitHub asset order is not guaranteed) so a 64-bit device never\n"
        "        // installs 32-bit armeabi-v7a; Android warns about 32-bit apps. Universal\n"
        "        // is the fallback.\n"
        "        val apkAsset = supportedAbis.asSequence()\n"
        "            .mapNotNull { abi -> apkAssets.firstOrNull { it.name.endsWith(\"-$abi.apk\") } }\n"
        "            .firstOrNull()\n"
        "            ?: apkAssets.firstOrNull { it.name.endsWith(\"-universal.apk\") }\n"
        "            ?: apkAssets.firstOrNull()\n"
    )
    if new_asset not in text:
        if old_asset in text:
            text = text.replace(old_asset, new_asset, 1)
        elif universal_first_asset in text:
            text = text.replace(universal_first_asset, new_asset, 1)
        elif abi_any_asset in text:
            text = text.replace(abi_any_asset, new_asset, 1)
        else:
            raise RuntimeError("Could not find APK asset selection in GitHubUpdateChecker.kt")

    if "private fun compareVersions(" not in text:
        anchor = "    fun checkUpdate(track: UpdateTrack, githubToken: String): UpdateInfo? {"
        if anchor not in text:
            raise RuntimeError("Could not find checkUpdate in GitHubUpdateChecker.kt")
        text = text.replace(anchor, ANDROID_VERSION_COMPARATOR + anchor, 1)
        replacements = [
            (
                "if (compareSemver(candidate.version, best.version)) candidate else best",
                "if (compareVersions(candidate.version, best.version) > 0) candidate else best",
            ),
            (
                "if (Libbox.compareSemver(candidate.version, best.version)) candidate else best",
                "if (compareVersions(candidate.version, best.version) > 0) candidate else best",
            ),
            (
                "if (!compareSemver(release.version, BuildConfig.VERSION_NAME)) {",
                "if (compareVersions(release.version, BuildConfig.VERSION_NAME) <= 0) {",
            ),
            (
                "if (!Libbox.compareSemver(release.version, BuildConfig.VERSION_NAME)) {",
                "if (compareVersions(release.version, BuildConfig.VERSION_NAME) <= 0) {",
            ),
        ]
        matched = 0
        for old, new in replacements:
            if old in text:
                text = text.replace(old, new, 1)
                matched += 1
        if matched < 2:
            raise RuntimeError("Could not find version comparison in GitHubUpdateChecker.kt")
        text = text.replace("import io.nekohasekai.libbox.compareSemver\n", "", 1)
        libbox_import = "import io.nekohasekai.libbox.Libbox\n"
        if libbox_import in text and "Libbox." not in text.replace(libbox_import, "", 1):
            text = text.replace(libbox_import, "", 1)
    return text


def patch_update_state(text: str) -> str:
    """Drop a cached APK when a different update is offered.

    Vendor.downloadAndInstall reuses UpdateState.cachedApkFile whenever it exists,
    so a previously downloaded (or failed/cancelled) update.apk would be installed
    again after a newer release appeared, silently reverting/sticking the app.
    """
    old_set = (
        "    fun setUpdate(info: UpdateInfo?) {\n"
        "        updateInfo.value = info\n"
        "        hasUpdate.value = info != null\n"
        "        saveToCache(info)\n"
        "    }\n"
    )
    new_set = (
        "    fun setUpdate(info: UpdateInfo?) {\n"
        "        val previous = updateInfo.value\n"
        "        if (info == null || previous == null ||\n"
        "            previous.versionCode != info.versionCode ||\n"
        "            previous.versionName != info.versionName ||\n"
        "            previous.downloadUrl != info.downloadUrl\n"
        "        ) {\n"
        "            cachedApkFile.value = null\n"
        "            Settings.cachedApkPath = \"\"\n"
        "        }\n"
        "        updateInfo.value = info\n"
        "        hasUpdate.value = info != null\n"
        "        saveToCache(info)\n"
        "    }\n"
    )
    if new_set not in text:
        if old_set not in text:
            raise RuntimeError("Could not find setUpdate in UpdateState.kt")
        text = text.replace(old_set, new_set, 1)

    old_clear_cache = (
        "    private fun clearCache() {\n"
        "        Settings.cachedUpdateInfo = \"\"\n"
        "        Settings.cachedApkPath = \"\"\n"
        "        Settings.lastShownUpdateVersion = 0\n"
        "    }\n"
    )
    new_clear_cache = (
        "    private fun clearCache() {\n"
        "        cachedApkFile.value = null\n"
        "        Settings.cachedUpdateInfo = \"\"\n"
        "        Settings.cachedApkPath = \"\"\n"
        "        Settings.lastShownUpdateVersion = 0\n"
        "    }\n"
    )
    if new_clear_cache not in text:
        if old_clear_cache not in text:
            raise RuntimeError("Could not find clearCache in UpdateState.kt")
        text = text.replace(old_clear_cache, new_clear_cache, 1)
    return text


def patch_update_dialog(text: str) -> str:
    """Fix unreadable inline code spans in the update dialog on dark theme.

    compose-markdown defaults syntaxHighlightColor to Color.LightGray while the
    dialog passes a light onSurfaceVariant text color, so inline `code` spans in
    release notes render as light text on a light background. Use theme colors
    for code background/text and link color.
    """
    old = (
        "                    MarkdownText(\n"
        "                        markdown = processedNotes,\n"
        "                        style = MaterialTheme.typography.bodySmall.copy(\n"
        "                            color = MaterialTheme.colorScheme.onSurfaceVariant,\n"
        "                        ),\n"
        "                    )\n"
    )
    new = (
        "                    MarkdownText(\n"
        "                        markdown = processedNotes,\n"
        "                        style = MaterialTheme.typography.bodySmall.copy(\n"
        "                            color = MaterialTheme.colorScheme.onSurfaceVariant,\n"
        "                        ),\n"
        "                        linkColor = MaterialTheme.colorScheme.primary,\n"
        "                        syntaxHighlightColor = MaterialTheme.colorScheme.surfaceVariant,\n"
        "                        syntaxHighlightTextColor = MaterialTheme.colorScheme.onSurfaceVariant,\n"
        "                    )\n"
    )
    if new in text:
        return text
    if old not in text:
        raise RuntimeError("Could not find MarkdownText block in UpdateDialog.kt")
    return text.replace(old, new, 1)


def patch_settings_screen(text: str, update_repo: str) -> str:
    old_url = "https://github.com/SagerNet/sing-box-for-android"
    new_url = f"https://github.com/{update_repo}"
    if new_url in text:
        return text
    if old_url not in text:
        raise RuntimeError("Could not find source code URL in SettingsScreen.kt")
    return text.replace(old_url, new_url, 1)
