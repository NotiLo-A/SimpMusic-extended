# SimpMusic Extended

Patched Android builds of [SimpMusic](https://github.com/maxrave-dev/SimpMusic) without telemetry, crash reporting, or promo dialogs. Builds are published automatically via GitHub Actions and include an in-app updater.

[![Build](https://img.shields.io/github/actions/workflow/status/NotiLo-A/SimpMusic-extended/build-release.yml?branch=main&label=Build)](https://github.com/NotiLo-A/SimpMusic-extended/actions/workflows/build-release.yml)
[![Release](https://img.shields.io/github/v/release/NotiLo-A/SimpMusic-extended?label=Release)](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest)

## Installation

Download the APK for your architecture (`arm64-v8a` for most devices, or `universal`) from the [latest release](https://github.com/NotiLo-A/SimpMusic-extended/releases/latest) and install it. Subsequent updates can be installed from inside the app.

## Changes from upstream

- Separate package ID (`com.maxrave.simpmusic.extended`) so it installs side by side with official SimpMusic.
- Sentry crash reporting and usage telemetry removed.
- Promo banners, lyrics promos, and review/star dialogs removed.
- In-app updater pointing to this repository's GitHub Releases.

## Building locally

Apply the patches to a checkout of upstream SimpMusic (requires Python 3.9+ and Git):

```bash
git clone --recurse-submodules https://github.com/maxrave-dev/SimpMusic.git upstream-simpmusic
python3 scripts/apply_patches.py upstream-simpmusic --repo NotiLo-A/SimpMusic-extended
```

## Self-hosting

Fork this repository and add GitHub Actions secrets for APK signing (`BASE_64_SIGNING_KEY`, `ALIAS`, `KEY_STORE_PASSWORD`, `KEY_PASSWORD`) and optional integrations (`LASTFM_API_KEY`, `LASTFM_SECRET`, `DISCORD_CLIENT_ID`). The workflow in [.github/workflows/build-release.yml](.github/workflows/build-release.yml) checks upstream every 4 hours and points the in-app updater at your fork automatically.

## Credits

Built on top of [maxrave-dev/SimpMusic](https://github.com/maxrave-dev/SimpMusic).
