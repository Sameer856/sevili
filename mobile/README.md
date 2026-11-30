# Sevili native mobile apps

These are small native WebKit/WebView hosts for the existing Sevili web clients. They provide separate installed apps and OS microphone permission handling. They need the same running Sevili backend and a trusted HTTPS URL; they do not embed the Python models or turn the prototype into a background monitoring service. The PWA option remains available.

## iPhone / iPad

Open `ios/Sevili.xcodeproj` in Xcode. Shared schemes:

- `SeviliElderly` — `care.sevili.elderly`, Sevili Companion
- `SeviliCaregiver` — `care.sevili.caregiver`, Sevili Caregiver
- `SeviliFamily` — `care.sevili.family`, Sevili Family

Choose your existing Apple development team in Signing & Capabilities, select your connected iPhone and run each desired scheme. Xcode may require you to sign in, register the device or enable Developer Mode on the phone. Those account/device actions require the owner. App Store/TestFlight distribution needs your own signing and distribution setup.

A dependency-free unsigned device build can be checked without an Apple account:

```sh
xcodebuild -project mobile/ios/Sevili.xcodeproj -scheme SeviliElderly \
  -configuration Debug -sdk iphoneos -derivedDataPath mobile/ios/DerivedData \
  CODE_SIGNING_ALLOWED=NO build
```

Run from the repository root; substitute `SeviliCaregiver` or `SeviliFamily`. An unsigned `.app` is a build artifact, not an installable signed IPA. The checked-in Xcode project can be regenerated with `python3 scripts/generate_ios.py`.

Practice mode can be selected on the server screen; it labels reports Demo and excludes them from real statistics.

On first launch enter the HTTPS origin of your care server (without a path), then sign into the account assigned to that app. The app never bypasses certificate errors. Microphone access uses the OS prompt and remains subject to consent in the care app. Navigation is restricted to that server; camera access is denied.

## Android

Open `android/` in Android Studio, install Android SDK 35 and use JDK 17 or newer supported by Gradle 8.11.1. Review/accept Android SDK license terms yourself if prompted.

```sh
cd mobile/android
./gradlew assembleDebug lint
```

Three independently installable debug APKs are produced below `app/build/outputs/apk/{elderly,caregiver,family}/debug/`. Debug APKs are for testing, not Play Store releases. Release signing keys and store submissions are intentionally not generated or checked in.

The GitHub **Build native mobile apps** workflow builds all three Android APKs and three unsigned iOS apps, then attaches artifacts to the workflow run. The Android Gradle plugin is pinned to 8.9.2, compatible with Gradle 8.11.1; the wrapper validates the distribution checksum. Android dependencies are downloaded from Google's and Maven Central's repositories.

Android accepts only a trusted HTTPS origin, disables file/content access and mixed content, blocks navigation away from the chosen server, and grants only audio capture after an explicit app prompt and Android permission. Backup of app data is disabled. No camera permission is declared. File-upload controls and system notification behavior inside native hosts are not yet device-verified; use live recording or the browser/PWA for upload workflows.

## Physical-device checklist

After installing and configuring the server, test each role using dedicated practice data:

1. Join via an owner-created invitation. Confirm that a family login cannot change caregiver settings.
2. Enable audio consent, then accept the phone microphone prompt deliberately. Speak an English, Tamil or Hindi medicine update and inspect the transcript/readback before confirming.
3. Confirm the saved report appears in the caregiver app and survives a server restart.
4. Request a family check-in and answer in the elderly app.
5. Create a practice help request, verify actual app delivery, then acknowledge it. Check the response in the elderly app.
6. Test microphone denial, interruption, screen lock, server loss and reconnect. Passive monitoring must not be presented as continuous background protection.

Physical tests are not complete merely because a device is connected or an unsigned build passes. Recognition accuracy across real speakers/accents needs measured examples; no clinical accuracy is claimed.

References: [Apple WKUIDelegate microphone permissions](https://developer.apple.com/documentation/webkit/wkuidelegate), [Android PermissionRequest](https://developer.android.com/reference/android/webkit/PermissionRequest), [AGP 8.9 compatibility](https://developer.android.com/build/releases/agp-8-9-0-release-notes).

## Verified artifacts

GitHub workflow run [46407036511](https://github.com/Sameer856/sevili/actions/runs/46407036511) passed all native builds and Android lint. Local Android APKs are under `artifacts/android-latest/`; signed development IPAs are under `artifacts/ios/`. These generated files are ignored by Git. iOS signing profiles contain device/team details and must remain local. The connected iPhone initially rejected installation because its three free-development-app slots were occupied. No existing apps were deleted.

Physical iPhone follow-up: after an app slot was freed and the owner trusted the Apple Development profile, Companion installed and launched successfully. The native HTTPS app signed into the dedicated elderly practice account and displayed Connected. Direct microphone testing remains untried; Apple disables microphone access during iPhone Mirroring. Additional phone UI tests were interrupted by phone use. See the validation notes for the exact verification boundary.

The iOS host now routes spoken replies through the native speech engine. Its bridge validates the configured HTTPS origin and main frame; text is not sent to an external TTS provider. Starting recording, muting, backgrounding or dismantling the web view stops spoken output. Browser/PWA clients continue to require a local browser voice. Native code caches are refreshed before loading updated web clients; sign-in cookies, local settings and the IndexedDB outbox are retained.

The physical iPhone retest passed typed confirmation/save, shared persistence and practice Help acknowledgement, and native speech-engine startup was observed. Direct microphone capture and a human listening check are still pending. Temporary phone-preview URLs can expire and must be renewed; a stable deployment needs its own trusted HTTPS endpoint.

## Hosted hackathon server

The stable HTTPS server is `https://sevili.vercel.app`. Enter this origin on the native app’s server screen, then sign in to the matching role account. Hosted demo credentials are saved locally in the ignored `artifacts/hosted-demo-access.json`; they are not published in this repository. The stable server uses a fresh demonstration household, separate from your local Docker data.
