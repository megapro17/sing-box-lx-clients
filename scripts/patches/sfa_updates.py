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

    if "$RELEASES_URL?per_page=3" in text:
        text = text.replace("$RELEASES_URL?per_page=3", "$RELEASES_URL?per_page=100", 1)

    old_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAsset = release.assets.find { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
    )
    new_asset = (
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
    if new_asset not in text:
        if old_asset not in text:
            raise RuntimeError("Could not find APK asset selection in GitHubUpdateChecker.kt")
        text = text.replace(old_asset, new_asset, 1)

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


def patch_settings_screen(text: str, update_repo: str) -> str:
    old_url = "https://github.com/SagerNet/sing-box-for-android"
    new_url = f"https://github.com/{update_repo}"
    if new_url in text:
        return text
    if old_url not in text:
        raise RuntimeError("Could not find source code URL in SettingsScreen.kt")
    return text.replace(old_url, new_url, 1)
