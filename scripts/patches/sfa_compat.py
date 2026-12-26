"""Sing-box-lx API compatibility patches for SFA."""

import re


def patch_command_client(text: str) -> str:
    is_ffi = "newCommandClient" in text
    if "fun writeDNSQuery(" not in text:
        # sing-ffi bindings (SFA 1.15 dev+, functions like newCommandClient) expose
        # DnsQuery as a non-null value type; old gomobile bindings used DnsQuery?.
        query_type = (
            "io.nekohasekai.libbox.DnsQuery"
            if is_ffi
            else "io.nekohasekai.libbox.DnsQuery?"
        )
        pattern = r"(private\s+(?:inner\s+)?class\s+ClientHandler\([^)]*\)\s*:\s*CommandClientHandler\s*\{)"
        replacement = (
            r"\1\n"
            rf"        override fun writeDNSQuery(query: {query_type}) {{}}\n"
        )
        text, count = re.subn(pattern, replacement, text, count=1)
        if count != 1:
            raise RuntimeError("Could not inject writeDNSQuery stub into CommandClient.kt")
    if is_ffi and "dnsIncludeAnswers" not in text:
        # sing-box-lx adds two extra CommandClientOptions fields.
        match = re.search(r"^(\s*)statusInterval = .*$", text, flags=re.MULTILINE)
        if match is None:
            raise RuntimeError("Could not find statusInterval in CommandClientOptions")
        indent = match.group(1)
        addition = (
            f"\n{indent}dnsIncludeAnswers = false,"
            f"\n{indent}includeRefused = false,"
        )
        text = text[: match.end()] + addition + text[match.end() :]
    return text


def patch_setup_options(text: str) -> str:
    if "oomMemoryLimitHeap" in text:
        return text
    match = re.search(r"^(\s*)oomMemoryLimit = .*$", text, flags=re.MULTILINE)
    if match is None:
        return text
    indent = match.group(1)
    addition = f"\n{indent}oomMemoryLimitHeap = false,"
    return text[: match.end()] + addition + text[match.end() :]


def patch_groups_viewmodel(text: str) -> str:
    if "client.getGroup(goGroup.tag)" in text:
        return text
    pattern = (
        r"(val currentByTag = currentGroups\.associateBy \{ it\.tag \}\n)"
        r"(\s*val mergedGroups = newGroups\.map \{ goGroup ->\n)"
        r"(\s*val converted = Group\(goGroup\))"
    )
    replacement = (
        r"\1"
        r"            val standaloneClient = runCatching { CommandTarget.standaloneClient() }.getOrNull()\n"
        r"\2"
        r"                val fullGroup = standaloneClient?.let { client ->\n"
        r"                    runCatching { client.getGroup(goGroup.tag) }.getOrNull()\n"
        r"                } ?: goGroup\n"
        r"                val converted = Group(fullGroup)"
    )
    text, count = re.subn(pattern, replacement, text, count=1)
    if count != 1:
        raise RuntimeError("Could not patch updateGroups in GroupsViewModel.kt")
    return text
