# SimpMusic Extended

> Automated semantic patcher and Android release pipeline for [SimpMusic](https://github.com/maxrave-dev/SimpMusic) — telemetry-free, promo-free, side-by-side installable, with built-in in-app APK updates.

[![Build Status](https://img.shields.io/github/actions/workflow/status/NotiLo-A/SimpMusic-extended/build-release.yml?branch=main&label=Build)](https://github.com/NotiLo-A/SimpMusic-extended/actions/workflows/build-release.yml)
[![Latest Release](https://img.shields.io/github/v/release/NotiLo-A/SimpMusic-extended?label=Latest%20Release)](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest)
[![Platform: Android](https://img.shields.io/badge/Platform-Android-3DDC84?logo=android&logoColor=white)](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest)

```mermaid
flowchart LR
    accTitle: SimpMusic Extended Automated Release Pipeline
    accDescr: Every 4 hours or on patch updates, GitHub Actions checks upstream maxrave-dev/SimpMusic for new releases, applies semantic patches via scripts/apply_patches.py, builds and signs Full Android APKs without Sentry, publishes them to GitHub Releases, and delivers them to devices through the in-app updater.
    A["Upstream SimpMusic<br/>(maxrave-dev/SimpMusic)"] -->|Checked every 4h| B["GitHub Actions<br/>build-release.yml"]
    B -->|Applies patches| C["apply_patches.py<br/>+ AppUpdater"]
    C -->|Builds & signs APKs| D["GitHub Releases<br/>(Android APKs + SHA-256)"]
    D -->|In-app check & download| E["SimpMusic Extended<br/>(Android Device)"]
```

## What's Patched

All modifications are applied semantically via [`scripts/apply_patches.py`](scripts/apply_patches.py) so upstream refactors rarely break builds:

- **Side-by-side app identity:** Uses package ID `com.maxrave.simpmusic.extended` and app name `SimpMusic Extended`, allowing installation alongside official SimpMusic. Disables `checkOfficialBuild` so self-signed builds run cleanly.
- **No Sentry or telemetry:** Forces the no-op `crashlyticsEmpty` module, clears `sentryDsn` / `sentryDsnIos`, disables Sentry Gradle mapping uploads, runs `CleanSentryMetaTask`, and neutralizes `startUsageStatistics()`.
- **No promos or nag dialogs:** Neutralizes `PromoBanner`, `LyricsPromoLine`, `BlogPromoDialog`, `FootgunsStarDialog`, `ReviewDialog`, and all selectors in `PromoSelection`.
- **In-app Android APK auto-updater:** Adds `AppUpdater` with a download progress bar inside the update dialog, pointed at this repository's GitHub Releases (`NotiLo-A/SimpMusic-extended`). Automatically selects the matching ABI APK (falling back to `universal`) and installs updates over the existing app.

## Installation (Android)

1. Open the [**Latest Release**](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest).
2. Download the APK matching your device architecture:
   - `SimpMusic-extended-full-arm64-v8a-release.apk` — most modern Android phones (recommended)
   - `SimpMusic-extended-full-armeabi-v7a-release.apk` — older 32-bit ARM devices
   - `SimpMusic-extended-full-x86_64-release.apk` — x86_64 emulators / tablets
   - `SimpMusic-extended-full-universal-release.apk` — works on any ABI (larger file size)
3. Install the APK on your device. Future updates can be downloaded and installed directly from inside the app.

> [!NOTE]
> On Android 8.0+, the first in-app update will prompt you to grant the one-time **Install unknown apps** permission for **SimpMusic Extended** so the system installer can launch automatically.

## Automated Release Pipeline

The workflow in [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml) runs on three triggers:

| Trigger | Behavior |
| :--- | :--- |
| **Schedule** (`0 */4 * * *`) | Checks `maxrave-dev/SimpMusic` every 4 hours and builds any new upstream release not yet published here. |
| **Push to `main`** | Automatically rebuilds and updates the latest release whenever `scripts/**`, `patches/**`, or `.github/workflows/build-release.yml` changes. |
| **Manual dispatch** | Run via **Actions → Build Patched SimpMusic Android Release → Run workflow** with optional `upstream_tag` and `force_rebuild` inputs. |

Each build checks out the target upstream tag (including the recursive `core` submodule), runs `apply_patches.py`, builds the **Full** Android release (without Sentry) for all ABIs with JDK 21, signs the APKs with a persistent keystore, computes SHA-256 checksums, publishes only the Android APKs to GitHub Releases, and prunes any stale release assets.

## Forking & Self-Hosting

To maintain your own signed builds and point the in-app updater at your fork, fork this repository and configure the following **Repository Secrets** under **Settings → Secrets and variables → Actions**:

| Secret | Required | Description |
| :--- | :---: | :--- |
| `BASE_64_SIGNING_KEY` | Yes | Base64-encoded Android signing keystore (`.jks`) |
| `ALIAS` | Yes | Key alias inside the keystore |
| `KEY_STORE_PASSWORD` | Yes | Keystore password |
| `KEY_PASSWORD` | Yes | Private key password |
| `LASTFM_API_KEY` | No | Last.fm API key (written to `local.properties`) |
| `LASTFM_SECRET` | No | Last.fm API secret |
| `DISCORD_CLIENT_ID` | No | Discord Rich Presence client ID |

The workflow automatically passes `--repo "${{ github.repository }}"` to the patcher, so your fork's APKs will check your fork's Releases for updates with no code edits required.

<details>
<summary><strong>Generate a keystore and encode it for <code>BASE_64_SIGNING_KEY</code></strong></summary>

```bash
keytool -genkeypair -v \
  -keystore simpmusic.jks \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -alias simpmusic

base64 -w 0 simpmusic.jks
```

</details>

## Local Patcher Usage

### Prerequisites

- **Python 3.9+** (standard library only; no `pip` dependencies)
- **Git** (with submodule support)
- **JDK 21** and Android SDK *(only required if you also compile the APK locally)*

### Apply Patches Locally

```bash
# 1. Clone upstream SimpMusic with its `core` submodule
git clone --recurse-submodules https://github.com/maxrave-dev/SimpMusic.git upstream-simpmusic

# 2. Apply SimpMusic Extended patches
python3 scripts/apply_patches.py upstream-simpmusic --repo NotiLo-A/SimpMusic-extended
```

### CLI Options

| Argument / Flag | Description | Default |
| :--- | :--- | :--- |
| `target` | Path to the checked-out upstream `SimpMusic` repository | *(required)* |
| `--repo <owner/repo>` | GitHub repository used by the in-app updater to check and download releases | `NotiLo-A/SimpMusic-extended` |

## Repository Layout

```text
├── .github/workflows/
│   └── build-release.yml       # Scheduled, push-triggered, and manual Android release workflow
├── patches/files/
│   └── composeApp/src/.../     # Multiplatform AppUpdater sources (Android implementation + stubs)
└── scripts/
    └── apply_patches.py        # Idempotent semantic patcher for upstream SimpMusic
```

## Troubleshooting

- **`Expected submodule file missing (did you init submodules?)`**: The upstream `core` submodule is not initialized. Run `git submodule update --init --recursive` inside the upstream `SimpMusic` directory before running `apply_patches.py`.
- **`Update download failed` in-app**: Verify that the target release on GitHub contains a matching `SimpMusic-extended-full-<abi>-release.apk` or `SimpMusic-extended-full-universal-release.apk` asset.
- **Signature conflict when installing**: Uninstall any previous build signed with a different keystore. Official SimpMusic (`com.maxrave.simpmusic`) does not conflict and can remain installed side-by-side.

## Upstream & Credits

This repository only hosts the patcher, updater sources, and CI workflow. All credit for the application itself belongs to [maxrave-dev/SimpMusic](https://github.com/maxrave-dev/SimpMusic) and its contributors.
