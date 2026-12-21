#!/usr/bin/env python3
"""
Resilient semantic patcher for SimpMusic-extended (Android).

Applies all custom improvements on top of any upstream maxrave-dev/SimpMusic release:
  1. Extended app identity (com.maxrave.simpmusic.extended / "SimpMusic Extended") &
     removal of the unofficial-build check so self-signed builds run cleanly
     side-by-side with official SimpMusic.
  2. Complete removal of Sentry crash reporting & Telemetry usage statistics on Android.
  3. Removal of promo banners, lyrics promo lines, review/star/blog dialogs
     (via signature-preserving body neutralization so upstream UI refactors don't break builds).
  4. In-app Android APK auto-updater pointing at this repository's GitHub Releases.

Usage:
  python3 scripts/apply_patches.py /path/to/SimpMusic --repo NotiLo-A/SimpMusic-extended
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PATCH_FILES_DIR = Path(__file__).resolve().parent.parent / "patches" / "files"

DEFAULT_REPO = "NotiLo-A/SimpMusic-extended"
APP_ID = "com.maxrave.simpmusic.extended"
APP_NAME = "SimpMusic Extended"


class PatchError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Kotlin / text helpers
# ---------------------------------------------------------------------------


def find_matching_delim(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    """Find matching close delimiter in Kotlin/Gradle source, skipping strings & comments."""
    assert text[open_idx] == open_ch
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        # Line comment
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i + 2)
            i = n if nl == -1 else nl + 1
            continue
        # Block comment (Kotlin supports nested /* /* */ */)
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            cdepth = 1
            i += 2
            while i < n and cdepth > 0:
                if text[i : i + 2] == "/*":
                    cdepth += 1
                    i += 2
                elif text[i : i + 2] == "*/":
                    cdepth -= 1
                    i += 2
                else:
                    i += 1
            continue
        # Triple-quoted raw string
        if text[i : i + 3] == '"""':
            end = text.find('"""', i + 3)
            if end == -1:
                raise PatchError("Unterminated triple-quoted string")
            i = end + 3
            while i < n and text[i] == '"':
                i += 1
            continue
        # Normal string
        if ch == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        # Char literal
        if ch == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == "'":
                    i += 1
                    break
                i += 1
            continue

        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise PatchError(f"Unmatched {open_ch!r} at offset {open_idx}")


def replace_function_body(text: str, func_name: str, new_body: str, *, required: bool = True) -> tuple[str, bool]:
    """
    Replace the `{ ... }` body of a Kotlin function named `func_name`, preserving
    its exact annotations, visibility, parameter list, and return type.
    Also handles single-expression functions (`= ...`) when encountered.
    """
    pattern = re.compile(
        rf"(?m)^(?P<indent>[ \t]*)(?:(?:private|internal|public|protected|override|suspend|inline)\s+)*fun\s+{re.escape(func_name)}\s*\("
    )
    m = pattern.search(text)
    if not m:
        if required:
            raise PatchError(f"Could not find function `fun {func_name}(`")
        return text, False

    paren_open = text.index("(", m.start())
    paren_close = find_matching_delim(text, paren_open, "(", ")")

    # Scan forward past return type / where clause until '{' or '='
    i = paren_close + 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i + 2)
            i = n if nl == -1 else nl + 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if ch == "{":
            brace_close = find_matching_delim(text, i, "{", "}")
            updated = text[:i] + new_body + text[brace_close + 1 :]
            return updated, True
        if ch == "=":
            # Expression body: consume from '=' through the end of the expression.
            expr_start = i
            base_indent = len(m.group("indent"))
            j = i + 1
            # Skip whitespace/newlines right after '=' before the expression starts
            while j < n and text[j] in " \t\r\n":
                j += 1
            p_depth = 0
            b_depth = 0
            sq_depth = 0
            while j < n:
                c = text[j]
                if c == "/" and j + 1 < n and text[j + 1] == "/":
                    nl = text.find("\n", j + 2)
                    j = n if nl == -1 else nl
                    continue
                if c == "/" and j + 1 < n and text[j + 1] == "*":
                    end = text.find("*/", j + 2)
                    j = n if end == -1 else end + 2
                    continue
                if text[j : j + 3] == '"""':
                    end = text.find('"""', j + 3)
                    j = n if end == -1 else end + 3
                    continue
                if c == '"':
                    j += 1
                    while j < n:
                        if text[j] == "\\":
                            j += 2
                            continue
                        if text[j] == '"':
                            j += 1
                            break
                        j += 1
                    continue
                if c == "'":
                    j += 1
                    while j < n:
                        if text[j] == "\\":
                            j += 2
                            continue
                        if text[j] == "'":
                            j += 1
                            break
                        j += 1
                    continue
                if c == "(":
                    p_depth += 1
                elif c == ")":
                    p_depth -= 1
                elif c == "{":
                    b_depth += 1
                elif c == "}":
                    if b_depth == 0:
                        break
                    b_depth -= 1
                elif c == "[":
                    sq_depth += 1
                elif c == "]":
                    sq_depth -= 1
                elif c == "\n" and p_depth == 0 and b_depth == 0 and sq_depth == 0:
                    # Peek at the next non-blank line to see if the expression continues
                    k = j + 1
                    while k < n:
                        line_end = text.find("\n", k)
                        if line_end == -1:
                            line_end = n
                        line = text[k:line_end]
                        if line.strip() == "":
                            k = line_end + 1
                            continue
                        next_indent = len(line) - len(line.lstrip(" \t"))
                        stripped = line.lstrip(" \t")
                        if next_indent > base_indent and not stripped.startswith(("@", "fun ", "private ", "internal ", "public ", "data class ", "class ", "object ", "val ", "var ", "const ", "/*", "//")):
                            # Indented continuation line (e.g. chained call or trailing lambda)
                            break
                        if stripped.startswith((".", "?.", "?:", "&&", "||")):
                            break
                        # Otherwise expression ended at j
                        k = -1
                        break
                    if k == -1 or k >= n:
                        break
                j += 1
            updated = text[:expr_start] + new_body + text[j:]
            return updated, True
        i += 1

    raise PatchError(f"Could not locate body for `fun {func_name}`")


def replace_regex_once(text: str, pattern: str, replacement: str, label: str, flags: int = 0) -> str:
    new_text, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count == 0:
        raise PatchError(f"Expected pattern not found for: {label}")
    return new_text


def ensure_import(text: str, import_line: str, after_prefix: str) -> str:
    if import_line in text:
        return text
    idx = text.find(after_prefix)
    if idx == -1:
        # Fallback: insert after the last import line
        matches = list(re.finditer(r"(?m)^import [^\n]+$", text))
        if not matches:
            raise PatchError(f"No import statements found to insert {import_line}")
        insert_at = matches[-1].end()
        return text[:insert_at] + "\n" + import_line + text[insert_at:]
    line_end = text.find("\n", idx)
    if line_end == -1:
        line_end = len(text)
    return text[:line_end] + "\n" + import_line + text[line_end:]


def write_if_changed(path: Path, new_text: str, summary: list[str], note: str) -> None:
    old_text = path.read_text(encoding="utf-8")
    if new_text != old_text:
        path.write_text(new_text, encoding="utf-8")
        summary.append(f"  [PATCHED] {note}")
    else:
        summary.append(f"  [OK/SKIP] {note} (already applied)")


# ---------------------------------------------------------------------------
# Patch 1: Extended Android Identity & Unofficial Build Check Removal
# ---------------------------------------------------------------------------


def patch_version_name(root: Path, revision: int, summary: list[str]) -> None:
    if revision <= 0:
        return
    suffix = f"-{revision}"
    targets = [
        (
            root / "androidApp" / "build.gradle.kts",
            r"(versionName\s*=\s*libs\.versions\.version\.name\s*\.get\(\))",
            "androidApp/build.gradle.kts",
        ),
        (
            root / "composeApp" / "build.gradle.kts",
            r"(val\s+versionName\s*=\s*libs\.versions\.version\.name\s*\.get\(\))",
            "composeApp/build.gradle.kts",
        ),
    ]
    for path, pattern, label in targets:
        text = path.read_text(encoding="utf-8")
        suffix_expr = f' + "{suffix}"'
        if re.search(pattern + r'\s*\+\s*"' + re.escape(suffix) + r'"', text):
            summary.append(f"  [OK/SKIP] {label} (versionName suffix {suffix} already applied)")
            continue
        new_text = replace_regex_once(
            text,
            pattern,
            rf"\1{suffix_expr}",
            f"{label} versionName suffix",
        )
        write_if_changed(
            path,
            new_text,
            summary,
            f"{label} (versionName += {suffix}, versionCode unchanged)",
        )


def patch_identity_and_sentry_android_gradle(root: Path, summary: list[str]) -> None:
    path = root / "androidApp" / "build.gradle.kts"
    text = path.read_text(encoding="utf-8")

    # 1a. Extended applicationId
    if f'applicationId = "{APP_ID}"' not in text:
        text = replace_regex_once(
            text,
            r'applicationId\s*=\s*"com\.maxrave\.simpmusic"',
            f'applicationId = "{APP_ID}"',
            "androidApp applicationId",
        )

    # 1b. Always use crashlyticsEmpty (no Sentry SDK)
    crashlytics_block = re.compile(
        r"if\s*\(\s*isFullBuild\s*\)\s*\{\s*implementation\(projects\.crashlytics\)\s*\}\s*else\s*\{\s*implementation\(projects\.crashlyticsEmpty\)\s*\}",
        re.DOTALL,
    )
    if crashlytics_block.search(text):
        text = crashlytics_block.sub(
            "// Crash reporting to the author's Sentry is removed: the no-op module is always used.\n    implementation(projects.crashlyticsEmpty)",
            text,
            count=1,
        )
    elif "implementation(projects.crashlytics)" in text:
        text = text.replace("implementation(projects.crashlytics)", "implementation(projects.crashlyticsEmpty)")

    # 1c. Disable Sentry plugin upload inside `sentry { ... }`
    sentry_m = re.search(r"(?m)^sentry\s*\{", text)
    if sentry_m:
        s_open = text.index("{", sentry_m.start())
        s_close = find_matching_delim(text, s_open, "{", "}")
        sentry_body = text[s_open : s_close + 1]
        if "if (isFullBuild)" in sentry_body:
            sentry_body = sentry_body.replace("if (isFullBuild)", "if (false)", 1)
            text = text[:s_open] + sentry_body + text[s_close + 1 :]
    else:
        raise PatchError("sentry { ... } block not found in androidApp/build.gradle.kts")

    # 1d. Always run CleanSentryMetaTask
    clean_meta_m = re.search(r"if\s*\(\s*!isFullBuild\s*\)\s*\{\s*abstract class CleanSentryMetaTask", text)
    if clean_meta_m:
        text = text[: clean_meta_m.start()] + text[clean_meta_m.start() :].replace("if (!isFullBuild)", "if (true)", 1)

    write_if_changed(path, text, summary, "androidApp/build.gradle.kts (extended appId + no Sentry)")


def patch_android_resources_and_manifest(root: Path, summary: list[str]) -> None:
    # app_name.xml
    app_name_path = root / "androidApp" / "src" / "main" / "res" / "values" / "app_name.xml"
    text = app_name_path.read_text(encoding="utf-8")
    if f">{APP_NAME}<" not in text:
        text = replace_regex_once(
            text,
            r'(<string\s+name="app_name">)[^<]+(</string>)',
            rf"\1{APP_NAME}\2",
            "app_name.xml",
        )
    write_if_changed(app_name_path, text, summary, "androidApp/.../values/app_name.xml")

    # shortcuts.xml
    shortcuts_path = root / "androidApp" / "src" / "main" / "res" / "xml" / "shortcuts.xml"
    text = shortcuts_path.read_text(encoding="utf-8")
    text = text.replace('android:targetPackage="com.maxrave.simpmusic"', f'android:targetPackage="{APP_ID}"')
    write_if_changed(shortcuts_path, text, summary, "androidApp/.../xml/shortcuts.xml")

    # AndroidManifest.xml
    manifest_path = root / "androidApp" / "src" / "main" / "AndroidManifest.xml"
    text = manifest_path.read_text(encoding="utf-8")
    perm = '<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />'
    if perm not in text:
        text = replace_regex_once(
            text,
            r'(<uses-permission android:name="android\.permission\.INTERNET" />)',
            rf"\1\n    {perm}",
            "AndroidManifest REQUEST_INSTALL_PACKAGES",
        )
    text = text.replace(
        '<package android:name="com.maxrave.simpmusic" />',
        '<package android:name="${applicationId}" />',
    )
    write_if_changed(manifest_path, text, summary, "androidApp/src/main/AndroidManifest.xml")

    # MainActivity.kt — remove checkOfficialBuild call
    main_act_path = root / "androidApp" / "src" / "main" / "java" / "com" / "maxrave" / "simpmusic" / "MainActivity.kt"
    text = main_act_path.read_text(encoding="utf-8")
    new_text = re.sub(r"(?m)^[ \t]*if\s*\(!BuildConfig\.DEBUG\)\s*viewModel\.checkOfficialBuild\([^\n]+\)\n", "", text)
    write_if_changed(main_act_path, new_text, summary, "MainActivity.kt (disable checkOfficialBuild call)")


# ---------------------------------------------------------------------------
# Patch 2: Remove Sentry DSN & Telemetry / Official Build Check in Shared Code
# ---------------------------------------------------------------------------


def patch_compose_gradle(root: Path, summary: list[str]) -> None:
    path = root / "composeApp" / "build.gradle.kts"
    text = path.read_text(encoding="utf-8")

    # Add BuildKonfig.flavor for in-app updater
    flavor_line = '        buildConfigField(STRING, "flavor", if (isFullBuild) "full" else "foss")'
    if 'buildConfigField(STRING, "flavor"' not in text:
        text = replace_regex_once(
            text,
            r'([ \t]*buildConfigField\(INT,\s*"versionCode",\s*"\$versionCode"\))',
            r'\1\n        // Which release APK an in-app update downloads.\n' + flavor_line,
            "composeApp buildkonfig flavor field",
        )

    # Force sentryDsn and sentryDsnIos to empty strings even in full build
    text = re.sub(
        r'buildConfigField\(\s*STRING,\s*"sentryDsn",\s*properties\.getProperty\("SENTRY_DSN"\)\s*\?:\s*"",\s*\)',
        'buildConfigField(STRING, "sentryDsn", "")',
        text,
    )
    text = re.sub(
        r'buildConfigField\(\s*STRING,\s*"sentryDsnIos",\s*properties\.getProperty\("SENTRY_DSN_IOS"\)\s*\?:\s*"",\s*\)',
        'buildConfigField(STRING, "sentryDsnIos", "")',
        text,
    )
    text = re.sub(r'[ \t]*println\("Full build detected, enabling Sentry DSN"\)\n', "", text)

    write_if_changed(path, text, summary, "composeApp/build.gradle.kts (BuildKonfig.flavor + empty Sentry DSN)")


def patch_shared_viewmodel(root: Path, summary: list[str]) -> None:
    path = root / "composeApp" / "src" / "commonMain" / "kotlin" / "com" / "maxrave" / "simpmusic" / "viewModel" / "SharedViewModel.kt"
    text = path.read_text(encoding="utf-8")

    # Neutralize usage statistics startup & official build check
    text, _ = replace_function_body(text, "startUsageStatistics", "{\n        // Telemetry removed by SimpMusic-extended patch\n    }", required=False)
    text, _ = replace_function_body(text, "checkOfficialBuild", "{\n        // Official build check disabled by SimpMusic-extended patch\n    }", required=False)

    write_if_changed(path, text, summary, "SharedViewModel.kt (disable startUsageStatistics & checkOfficialBuild)")


# ---------------------------------------------------------------------------
# Patch 3: Neutralize Promos, Review, Star, Blog & Lyrics Promo Components
# ---------------------------------------------------------------------------


def patch_promos_and_dialogs(root: Path, summary: list[str]) -> None:
    ui_comp = root / "composeApp" / "src" / "commonMain" / "kotlin" / "com" / "maxrave" / "simpmusic" / "ui" / "component"

    dialog_stubs = [
        ("BlogPromoDialog.kt", "BlogPromoDialog"),
        ("FootgunsStarDialog.kt", "FootgunsStarDialog"),
        ("ReviewDialog.kt", "ReviewDialog"),
        ("PromoBanner.kt", "PromoBanner"),
        ("LyricsPromoLine.kt", "LyricsPromoLine"),
    ]
    for filename, fn_name in dialog_stubs:
        p = ui_comp / filename
        if not p.exists():
            summary.append(f"  [SKIP] {filename} not present in this upstream version")
            continue
        text = p.read_text(encoding="utf-8")
        text, changed = replace_function_body(
            text,
            fn_name,
            "{\n    // Disabled by SimpMusic-extended patch\n}",
            required=True,
        )
        if changed:
            write_if_changed(p, text, summary, f"ui/component/{filename} (neutralized {fn_name})")

    promo_sel = root / "composeApp" / "src" / "commonMain" / "kotlin" / "com" / "maxrave" / "simpmusic" / "utils" / "PromoSelection.kt"
    if promo_sel.exists():
        text = promo_sel.read_text(encoding="utf-8")
        text, _ = replace_function_body(text, "decodePromos", "{\n    return emptyList()\n}", required=False)
        text, _ = replace_function_body(text, "eligiblePromos", "{\n    return emptyList()\n}", required=False)
        text, _ = replace_function_body(text, "decodeLyricsPromos", "{\n    return emptyList()\n}", required=False)
        text, _ = replace_function_body(text, "lyricsPromo", "{\n    return null\n}", required=False)
        write_if_changed(promo_sel, text, summary, "utils/PromoSelection.kt (all promo selectors return empty/null)")


# ---------------------------------------------------------------------------
# Patch 4: In-App Android APK Auto-Updater (pointing to our GitHub repo)
# ---------------------------------------------------------------------------


def copy_updater_files(root: Path, repo: str, summary: list[str]) -> None:
    if not PATCH_FILES_DIR.exists():
        raise PatchError(f"Patch files directory missing: {PATCH_FILES_DIR}")

    for src in sorted(PATCH_FILES_DIR.rglob("*")):
        if src.is_dir():
            continue
        rel = src.relative_to(PATCH_FILES_DIR)
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        content = src.read_text(encoding="utf-8").replace("__PATCH_REPO__", repo)
        dst.write_text(content, encoding="utf-8")
        summary.append(f"  [ADDED]   {rel} (repo={repo})")


def patch_strings_xml(root: Path, summary: list[str]) -> None:
    targets = [
        (
            root / "composeApp" / "src" / "commonMain" / "composeResources" / "values" / "strings.xml",
            '    <string name="install_update">Install</string>\n    <string name="update_download_failed">Update download failed</string>',
        ),
        (
            root / "composeApp" / "src" / "commonMain" / "composeResources" / "values-ru" / "strings.xml",
            '    <string name="install_update">Установить</string>\n    <string name="update_download_failed">Не удалось скачать обновление</string>',
        ),
    ]
    for path, snippet in targets:
        text = path.read_text(encoding="utf-8")
        if 'name="install_update"' not in text:
            text = replace_regex_once(
                text,
                r'([ \t]*<string name="download">[^<]+</string>)',
                rf"\1\n{snippet}",
                f"{path.parent.name}/strings.xml download anchor",
            )
        write_if_changed(path, text, summary, f"composeResources/{path.parent.name}/strings.xml")


def patch_ytmusic_update_endpoint(root: Path, repo: str, summary: list[str]) -> None:
    path = (
        root
        / "core"
        / "service"
        / "kotlinYtmusicScraper"
        / "src"
        / "commonMain"
        / "kotlin"
        / "com"
        / "maxrave"
        / "kotlinytmusicscraper"
        / "Ytmusic.kt"
    )
    if not path.exists():
        raise PatchError(f"Expected submodule file missing (did you init submodules?): {path}")
    text = path.read_text(encoding="utf-8")
    target_url = f"https://api.github.com/repos/{repo}/releases/latest"
    if target_url not in text:
        text = replace_regex_once(
            text,
            r"https://api\.github\.com/repos/maxrave-dev/SimpMusic/releases/latest",
            target_url,
            "Ytmusic.kt checkForGithubReleaseUpdate URL",
        )
    write_if_changed(path, text, summary, f"core/.../Ytmusic.kt (update check -> {repo})")


def patch_app_kt_updater(root: Path, summary: list[str]) -> None:
    path = root / "composeApp" / "src" / "commonMain" / "kotlin" / "com" / "maxrave" / "simpmusic" / "App.kt"
    text = path.read_text(encoding="utf-8")

    if "downloadUpdate(" in text and "installDownloadedUpdate(" in text:
        summary.append("  [OK/SKIP] App.kt (in-app updater already applied)")
        return

    # 1. Imports
    text = ensure_import(text, "import androidx.compose.material3.LinearProgressIndicator", "import androidx.compose.material3.AlertDialog")
    text = ensure_import(text, "import androidx.compose.runtime.rememberCoroutineScope", "import androidx.compose.runtime.remember")
    text = ensure_import(text, "import com.maxrave.simpmusic.expect.downloadUpdate", "import com.maxrave.simpmusic.expect.openUrl")
    text = ensure_import(text, "import com.maxrave.simpmusic.expect.installDownloadedUpdate", "import com.maxrave.simpmusic.expect.downloadUpdate")
    text = ensure_import(text, "import kotlinx.coroutines.CancellationException", "import kotlinx.coroutines.flow.first")
    text = ensure_import(text, "import kotlinx.coroutines.Job", "import kotlinx.coroutines.CancellationException")
    text = ensure_import(text, "import kotlinx.coroutines.launch", "import kotlinx.coroutines.Job")
    text = ensure_import(text, "import simpmusic.composeapp.generated.resources.install_update", "import simpmusic.composeapp.generated.resources.download")
    text = ensure_import(text, "import simpmusic.composeapp.generated.resources.update_download_failed", "import simpmusic.composeapp.generated.resources.install_update")

    # 2. State variables right after `var shouldShowUpdateDialog by rememberSaveable { ... }`
    state_anchor = re.compile(
        r"(var shouldShowUpdateDialog by rememberSaveable\s*\{\s*mutableStateOf\(false\)\s*\})",
        re.DOTALL,
    )
    state_vars = (
        r"\1"
        "\n    // In-app update: null progress while the size is unknown; downloadedUpdate is the file ready to install.\n"
        "    val updateScope = rememberCoroutineScope()\n"
        "    var updateJob by remember { mutableStateOf<Job?>(null) }\n"
        "    var updateDownloading by remember { mutableStateOf(false) }\n"
        "    var updateProgress by remember { mutableStateOf<Float?>(null) }\n"
        "    var downloadedUpdate by remember { mutableStateOf<String?>(null) }\n"
        "    var updateFailed by remember { mutableStateOf(false) }"
    )
    text = replace_regex_once(text, state_anchor.pattern, state_vars, "App.kt shouldShowUpdateDialog state", flags=re.DOTALL)

    # 3. Reset download state when a new update dialog is triggered
    trigger_anchor = re.compile(
        r"(if\s*\(\s*viewModel\.showedUpdateDialog\s*&&\s*VersionManager\.isBehind\(response\.tagName\)\s*\)\s*\{\s*)(shouldShowUpdateDialog\s*=\s*true)",
        re.DOTALL,
    )
    trigger_replacement = (
        r"\1"
        "downloadedUpdate = null\n"
        "            updateFailed = false\n"
        "            updateProgress = null\n"
        r"            \2"
    )
    text = replace_regex_once(text, trigger_anchor.pattern, trigger_replacement, "App.kt update trigger reset", flags=re.DOTALL)

    # 4. Patch inside `if (shouldShowUpdateDialog) { ... }`
    dlg_m = re.search(r"if\s*\(\s*shouldShowUpdateDialog\s*\)\s*\{", text)
    if not dlg_m:
        raise PatchError("Could not find `if (shouldShowUpdateDialog) {` in App.kt")
    dlg_open = text.index("{", dlg_m.start())
    dlg_close = find_matching_delim(text, dlg_open, "{", "}")
    dlg_block = text[dlg_open : dlg_close + 1]

    # 4a. Insert dismissUpdateDialog right before AlertDialog(
    dismiss_helper = """val dismissUpdateDialog = {
                        updateJob?.cancel()
                        updateJob = null
                        updateDownloading = false
                        updateProgress = null
                        downloadedUpdate = null
                        updateFailed = false
                        shouldShowUpdateDialog = false
                        viewModel.showedUpdateDialog = false
                    }
                    AlertDialog("""
    dlg_block = replace_regex_once(dlg_block, r"AlertDialog\(", dismiss_helper, "App.kt AlertDialog anchor")

    # 4b. Replace onDismissRequest = { ... }
    on_dismiss_m = re.search(r"onDismissRequest\s*=\s*\{", dlg_block)
    if not on_dismiss_m:
        raise PatchError("onDismissRequest not found inside update AlertDialog")
    od_open = dlg_block.index("{", on_dismiss_m.start())
    od_close = find_matching_delim(dlg_block, od_open, "{", "}")
    dlg_block = dlg_block[: on_dismiss_m.start()] + "onDismissRequest = dismissUpdateDialog" + dlg_block[od_close + 1 :]

    # 4c. Replace confirmButton = { ... }
    cb_m = re.search(r"confirmButton\s*=\s*\{", dlg_block)
    if not cb_m:
        raise PatchError("confirmButton not found inside update AlertDialog")
    cb_open = dlg_block.index("{", cb_m.start())
    cb_close = find_matching_delim(dlg_block, cb_open, "{", "}")
    new_confirm = """confirmButton = {
                            TextButton(
                                enabled = !updateDownloading,
                                onClick = {
                                    val ready = downloadedUpdate
                                    if (ready != null) {
                                        installDownloadedUpdate(ready)
                                        return@TextButton
                                    }
                                    updateFailed = false
                                    updateDownloading = true
                                    updateProgress = null
                                    updateJob =
                                        updateScope.launch {
                                            try {
                                                val path = downloadUpdate(response.tagName) { updateProgress = it }
                                                if (path == null) {
                                                    // This platform sends the user to the release page instead.
                                                    shouldShowUpdateDialog = false
                                                    viewModel.showedUpdateDialog = false
                                                } else {
                                                    downloadedUpdate = path
                                                    installDownloadedUpdate(path)
                                                }
                                            } catch (e: CancellationException) {
                                                throw e
                                            } catch (e: Exception) {
                                                Logger.e("Update", "Download failed: ${e.message}")
                                                updateFailed = true
                                            } finally {
                                                updateDownloading = false
                                                updateJob = null
                                            }
                                        }
                                },
                            ) {
                                Text(
                                    stringResource(
                                        if (downloadedUpdate != null) Res.string.install_update else Res.string.download,
                                    ),
                                    style = typo().bodySmall,
                                )
                            }
                        }"""
    dlg_block = dlg_block[: cb_m.start()] + new_confirm + dlg_block[cb_close + 1 :]

    # 4d. Replace dismissButton = { ... }
    db_m = re.search(r"dismissButton\s*=\s*\{", dlg_block)
    if not db_m:
        raise PatchError("dismissButton not found inside update AlertDialog")
    db_open = dlg_block.index("{", db_m.start())
    db_close = find_matching_delim(dlg_block, db_open, "{", "}")
    new_dismiss = """dismissButton = {
                            TextButton(
                                onClick = dismissUpdateDialog,
                            ) {
                                Text(
                                    stringResource(Res.string.cancel),
                                    style = typo().bodySmall,
                                )
                            }
                        }"""
    dlg_block = dlg_block[: db_m.start()] + new_dismiss + dlg_block[db_close + 1 :]

    # 4e. Add progress indicator and error text before `Text(text = updateMessage`
    progress_ui = """if (updateDownloading) {
                                    val progress = updateProgress
                                    if (progress != null) {
                                        LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())
                                    } else {
                                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                                    }
                                }
                                if (updateFailed) {
                                    Text(
                                        text = stringResource(Res.string.update_download_failed),
                                        style = typo().labelMedium,
                                        color = MaterialTheme.colorScheme.error,
                                    )
                                }
                                Text(
                                    text = updateMessage,"""
    dlg_block = replace_regex_once(
        dlg_block,
        r"Text\(\s*text\s*=\s*updateMessage,",
        progress_ui,
        "App.kt updateMessage Text anchor",
        flags=re.DOTALL,
    )

    text = text[:dlg_open] + dlg_block + text[dlg_close + 1 :]
    write_if_changed(path, text, summary, "composeApp/.../App.kt (in-app update download progress & install UI)")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply SimpMusic-extended patches to an upstream SimpMusic checkout.")
    parser.add_argument("target", type=Path, help="Path to the checked-out upstream SimpMusic repository")
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"GitHub owner/repo hosting patched releases for the in-app updater (default: {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--revision",
        type=int,
        default=0,
        help="Optional patch revision number (>0 appends -N to version-name without changing version-code)",
    )
    args = parser.parse_args()

    if args.revision < 0:
        print("ERROR: --revision must be >= 0.", file=sys.stderr)
        return 1

    root = args.target.resolve()
    if not (root / "androidApp" / "build.gradle.kts").exists():
        print(f"ERROR: {root} does not look like a SimpMusic repository.", file=sys.stderr)
        return 1

    summary: list[str] = []
    print(f"Applying SimpMusic-extended patches to {root} (updater repo: {args.repo}, revision: {args.revision})...")

    patch_version_name(root, args.revision, summary)
    patch_identity_and_sentry_android_gradle(root, summary)
    patch_android_resources_and_manifest(root, summary)
    patch_compose_gradle(root, summary)
    patch_shared_viewmodel(root, summary)
    patch_promos_and_dialogs(root, summary)
    copy_updater_files(root, args.repo, summary)
    patch_strings_xml(root, summary)
    patch_ytmusic_update_endpoint(root, args.repo, summary)
    patch_app_kt_updater(root, summary)

    print("Patch summary:")
    for line in summary:
        print(line)
    print("All patches applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
