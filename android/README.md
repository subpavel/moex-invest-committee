# MOEX Invest Committee for Android

Standalone Android application (Android 8+ / API 26). It bundles the same Python research engine and responsive UI as the web version with Chaquopy, not a remote WebView client. Both builds share every portfolio, macro, swing, read-only broker and idea-decision feature implemented in the root Python code. A separate web server, Termux, Python install or cloud service is **not required** on the phone.

## Use

1. Install the generated debug APK from a trusted GitHub build.
2. Open **MOEX Committee**. The app binds an embedded server to a random port on device loopback and opens the shared interface.
3. Demo mode works without any LLM. Use the existing synthetic data option for swing research and turn off network macro refresh for an offline demonstration.
4. To use PocketPal, press **Модель** in the native toolbar. Enter your PocketPal local API base URL (e.g. `http://192.168.1.42:8080/v1`), actual loaded model ID, and API key if required. If PocketPal runs on this phone, use its loopback URL. If it runs on another phone, enable PocketPal's LAN access and use a trusted Wi-Fi network. The Android app includes the research engine, **not** an AI model or model weights.
5. The form accepts MOEX/T-Invest credentials where supported by the shared backend. Use read-only T-Invest access; **Принять** records an idea locally, never submits an order.
6. Press native **Уведомления** to opt into Android system notifications, granting permission on Android 13+. They show only candidate counts when an active swing evaluation finishes. Android WebView does not reliably implement browser Notifications, so use the native toolbar rather than the browser notification button. There is no background market scanner, cloud push, or guaranteed completion once Android suspends/kills the app.
7. For source URLs consult them separately in a browser: the embedded WebView intentionally restricts navigation to its own bundled application.

The native settings screen stores the model URL and name in app-private preferences; the LLM key is kept only in the running process and must be entered again if the process is restarted. The app starts in demo mode until configured. The shared UI's broker tokens and ISS certificate remain ephemeral as described in the main README. Journal SQLite is stored in app-private files and is not included in Android backup. The app uses a private random per-session HttpOnly cookie in addition to loopback/origin checks; a WebView in another app cannot access the API without that cookie. Screen capture/recents previews are disabled to reduce accidental account disclosure. Only INTERNET and optional notification permissions are requested.

The native model configuration accepts literal RFC1918 IPv4 addresses, local IPv6 (ULA or loopback), and localhost. Local HTTP does not encrypt prompts or the API key across Wi-Fi; HTTPS is preferable when correctly configured. No claim is made about the Android OS, other apps, or the confidentiality of the model server itself.

## Build it

Requires JDK 17, Gradle 8.9, Android SDK platform/build tools 35, and Python 3.12 on the build machine. Python is packaged in the APK by Chaquopy 16.1.0; it supports AGP 8.7.3. ARM64 phones and x86_64 emulators are included.

```sh
cd android
gradle --no-daemon :app:assembleDebug
```

APK: `android/app/build/outputs/apk/debug/app-debug.apk` (when referenced from repository root).

The build uses a Gradle staging task to copy only explicitly listed shared Python modules and web files. Personal files, keys, `.env`, real market-data dumps and the local journal must never be embedded or committed. When adding a shared runtime module, add its filename to the staging allowlist in `app/build.gradle`.

This is a debug-signed APK, not a production-signed release. Installing a later APK signed with a different debug key may require uninstalling the old one (which also removes local app data). Use a persistent private signing key and appropriate release signing workflow for upgrade-compatible distribution. Never commit signing material.

The GitHub workflow template `android-ci.yml` can be placed under `.github/workflows/` at the repository root. It tests the shared embedded entry point, builds the APK and uploads `moex-invest-committee-debug.apk` as a workflow artifact.

## Checks

From `android/`:

```sh
PYTHONPATH=app/src/main/python:.. python -m unittest discover -s tests -p test_embedded.py -v
sh tests/run.sh
```

The Python smoke test calls the actual embedded loopback HTTP server, checks missing cookie and foreign Origin rejection, runs a synthetic committee analysis, verifies a privacy-preserving notification summary and commits an idea to temporary SQLite. The pure-Java origin test checks same-origin validation, blocked schemes and hostile URL inputs.

A successfully assembled APK still needs a device/emulator smoke test (launch, synthetic Swing, model settings and native notification permission). No actual brokerage credentials or live model requests are part of CI.
