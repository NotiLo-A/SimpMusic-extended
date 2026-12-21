# SimpMusic Extended

Patched Android builds and automated release pipeline for [SimpMusic](https://github.com/maxrave-dev/SimpMusic). Builds remove Sentry crash reporting, usage telemetry, and promo dialogs, install side by side with the official app, and include an in-app GitHub Releases updater.

[![Build](https://img.shields.io/github/actions/workflow/status/NotiLo-A/SimpMusic-extended/build-release.yml?branch=main&label=Build)](https://github.com/NotiLo-A/SimpMusic-extended/actions/workflows/build-release.yml)
[![Latest Release](https://img.shields.io/github/v/release/NotiLo-A/SimpMusic-extended?label=Release)](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest)

## Installation

1. Open the [latest release](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest).
2. Download the APK for your device architecture:
   - `SimpMusic-extended-full-arm64-v8a-release.apk`: most modern Android phones
   - `SimpMusic-extended-full-armeabi-v7a-release.apk`: older 32-bit ARM devices
   - `SimpMusic-extended-full-x86_64-release.apk`: x86_64 tablets and emulators
   - `SimpMusic-extended-full-universal-release.apk`: any ABI (larger download)
3. Install the APK. Subsequent updates can be downloaded and installed from inside the app.

On Android 8.0 and later, the first in-app update prompts for the one-time "Install unknown apps" permission for SimpMusic Extended.

## What is patched

Changes are applied semantically by [scripts/apply_patches.py](scripts/apply_patches.py) on top of upstream SimpMusic releases:

- Package ID is changed to `com.maxrave.simpmusic.extended` (`SimpMusic Extended`) and `checkOfficialBuild` is disabled so self-signed builds run alongside the official app.
- Sentry crash reporting, Gradle mapping uploads, and `startUsageStatistics()` telemetry are disabled and stripped via the `crashlyticsEmpty` module.
- Promo banners, lyrics promo lines, blog/star/review dialogs, and `PromoSelection` prompts are neutralized.
- Multiplatform `AppUpdater` sources from [patches/files](patches/files/composeApp/src) add an in-app APK updater pointed at this repository's GitHub Releases, selecting the matching ABI APK (or falling back to `universal`).

## Automated releases

The workflow in [.github/workflows/build-release.yml](.github/workflows/build-release.yml) checks out the upstream release tag (including its `core` submodule), runs `apply_patches.py`, builds the Full Android release for all ABIs with JDK 21, signs the APKs, generates SHA-256 checksums, publishes the APKs to GitHub Releases, and removes stale assets.

| Trigger | Behavior |
| :--- | :--- |
| Schedule (`0 */4 * * *`) | Checks `maxrave-dev/SimpMusic` every 4 hours and builds any upstream release not yet published here. |
| Push to `main` | Builds on every commit pushed to `main`. If the latest upstream tag (e.g. `v2.9.0`) is already published, publishes the next patch revision (`v2.9.0-1`, `v2.9.0-2`, ...) with `version-name` suffixed and `version-code` unchanged so in-app updates work without blocking future upstream versions. |
| Manual dispatch | Runs via Actions -> Build Patched SimpMusic Android Release -> Run workflow, with optional `upstream_tag` and `force_rebuild` inputs. |

## Self-hosting

To publish builds signed with your own keystore and point the in-app updater at your fork, fork this repository and add these secrets under Settings -> Secrets and variables -> Actions:

| Secret | Required | Description |
| :--- | :--- | :--- |
| `BASE_64_SIGNING_KEY` | Yes | Base64-encoded Android keystore (`.jks`) |
| `ALIAS` | Yes | Key alias inside the keystore |
| `KEY_STORE_PASSWORD` | Yes | Keystore password |
| `KEY_PASSWORD` | Yes | Private key password |
| `LASTFM_API_KEY` | No | Last.fm API key written to `local.properties` |
| `LASTFM_SECRET` | No | Last.fm API secret |
| `DISCORD_CLIENT_ID` | No | Discord Rich Presence client ID |

The workflow passes `--repo "${{ github.repository }}"` to `apply_patches.py`, so forked builds check your fork's Releases automatically.

<details>
<summary>Generate a keystore and encode it for BASE_64_SIGNING_KEY</summary>

```bash
keytool -genkeypair -v \
  -keystore simpmusic.jks \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -alias simpmusic

base64 -w 0 simpmusic.jks
```

</details>

## Running the patcher locally

### Prerequisites

- Python 3.9+ (standard library only)
- Git with submodule support
- JDK 21 and Android SDK (only needed if compiling the APK locally)

### Usage

```bash
git clone --recurse-submodules https://github.com/maxrave-dev/SimpMusic.git upstream-simpmusic
python3 scripts/apply_patches.py upstream-simpmusic --repo NotiLo-A/SimpMusic-extended
```

| Argument / Flag | Description | Default |
| :--- | :--- | :--- |
| `target` | Path to the checked-out upstream `SimpMusic` repository | Required |
| `--repo <owner/repo>` | GitHub repository used by the in-app updater | `NotiLo-A/SimpMusic-extended` |
| `--revision <N>` | Optional patch revision (`>0` appends `-N` to `version-name`, keeping `version-code` unchanged) | `0` |

## Troubleshooting

- `Expected submodule file missing`: The upstream `core` submodule is not initialized. Run `git submodule update --init --recursive` inside the upstream checkout before running `apply_patches.py`.
- `Update download failed` in-app: Check that the target GitHub Release contains a matching `SimpMusic-extended-full-<abi>-release.apk` or `SimpMusic-extended-full-universal-release.apk` asset.
- Signature conflict during install: Uninstall any earlier build signed with a different keystore. Official SimpMusic (`com.maxrave.simpmusic`) uses a separate package ID and does not conflict.

## Credits

This repository contains only the patcher, updater sources, and release workflow. The application itself is developed by [maxrave-dev/SimpMusic](https://github.com/maxrave-dev/SimpMusic) and its contributors.
