# Validation record

Checked locally on November 29, 2026, on an Apple Silicon Mac with Python 3.11.18 and Node 24.7.0. Docker specifies Python 3.11 and Node 22 for reproducible Linux builds.

## Backend and care workflows

**35 tests passed.** Coverage includes multilingual intent rules, Tamil/Hindi confirmation marks, confirmation-before-save, correction and cancellation, preserving negative medication reports, session isolation, expiring pending confirmations, immediate assistance, cough check-in linkage and cooldown, demo isolation, persistence, escalation/acknowledgement, retention, consent enforcement, upload size and invalid-audio responses, settings validation, monitoring state, and WebSocket refresh.

The test runner reports one upstream Starlette/AnyIO deprecation warning. No test failures occurred. Controlled model doubles are used by API tests; these checks establish application behavior, not recognition accuracy.

The HTTP smoke script passed against the running frontend/API stack without an `.env` file or credentials. It exercised the main screen, medication confirmation, cough check-in, assistance, and alert acknowledgement using explicitly marked demo records.

## Real audio inference

- YAMNet weights downloaded from TensorFlow Hub and the model initialized successfully.
- Multilingual Whisper `base` weights downloaded and initialized on CPU with int8 inference.
- A generated four-second WAV silence file passed through the real HTTP classification endpoint and returned YAMNet class scores.
- A synthetic spoken English recording generated with the Mac’s installed voice was sent to the real transcription endpoint. Expected sentence: “I took my morning medicine.” Actual transcript: “I took my morning medicine.”
- The API was restarted using the cached models with Whisper configured for local-files-only loading; both model states reached `ready`.

These are integration checks. Acoustic sensitivity, false-alert rates, Tamil/Hindi speech accuracy, mixed-language recognition, regional accents, and live device microphone performance have **not** been measured. No numerical accuracy or clinical reliability claim is supported by these checks.

## Frontend

TypeScript and the Vite production build passed. Browser checks covered the overview, medication confirmation, timeline persistence, assistance alert creation, and acknowledgement. Layouts were inspected at desktop 1440×1000 and phone 390×844 sizes; Tamil companion copy rendered on the phone layout. The browser viewport was restored afterward.

`npm audit` reported zero advisories after Vite was patched to 6.4.6. This is a dependency advisory check, not a complete security audit.

See [the verified dashboard preview](role-apps-preview.jpg).

## Docker and GitHub

Docker Compose YAML was parsed, and checks confirmed the frontend port mapping, backend health dependency, persistent volume, Dockerfiles, lockfiles, and no-env defaults.

On **November 30, 2026**, Docker Desktop was installed from Docker's official Apple Silicon installer. Docker Engine 29.9.3 and Compose v5.7.1 were verified.

The complete Linux ARM64 stack passed `docker compose up --build --detach --wait --wait-timeout 180` with no `.env` file or secret keys. Both containers became healthy, and `/api/health` reported both acoustic and speech models `ready`, with no model errors. No application source changes were required to resolve startup.

`python3 scripts/smoke.py --models` passed through the Docker-served application: main screen, medication confirmation, cough check-in, assistance, acknowledgement, actual model readiness, and real YAMNet classification. Whisper also transcribed a synthetic voice recording through the Docker API as “I took my morning medicine.”

A repeat build/start used the build cache in 3.6 seconds and retained all seven generated demo events. The app was opened in the browser at **http://localhost:3000** and left running for user testing. See [the running Docker app](role-apps-preview.jpg).

The initial build's package downloads were slow on this connection. After verification, unused Docker build cache was cleared to recover about 3.9 GB reported by Docker; the application images, running containers and database were retained. Normal restarts use `docker compose up -d` without rebuilding. A later explicit `--build` may need to repopulate the cleared build cache.

The checked-in GitHub Actions workflow is configured for a full Compose build/start and model smoke check. GitHub Actions itself has not run because this repository has not been pushed.

A local Git repository is initialized on `main`. No remote repository, public deployment, hackathon submission, demo video upload, or PDF deck submission has been created.

## Separate role apps — November 30 update

The combined dashboard was replaced with an elderly companion at `/elderly/`, a caregiver dashboard at `/caregiver/`, and a family/secondary-contact app at `/family/`. Each has its own install manifest, scope, icons, and app shell. See [the role app guide](ROLE_APPS.md) and [current app chooser](role-apps-preview.jpg).

**44 backend tests passed**, including role workflows, alert receipts and escalation restrictions, linked check-ins, duplicate-request protection, pending confirmation restoration, presence, and grounded history queries. TypeScript and the production build passed. `scripts/role_smoke.py` passed against Docker, checking all role pages, manifests, icons, cached assets, and shared care workflows. The original `scripts/smoke.py --models` also passed; real YAMNet inference and synthetic English Whisper transcription passed on the updated backend.

Browser checks verified an elderly medication report with exact readback and confirmation appearing in the caregiver timeline, a family check-in and elderly response, and an assistance request delivered to the caregiver app with acknowledgement returned to the elderly app. Test records were explicitly marked Demo. An opt-in IndexedDB text queue was tested using the practice-only simulated API disconnection: one water update queued, replayed after reconnection, and required confirmation before appearing in the shared timeline. This was not a physical network-loss or airplane-mode test. Test-only offline consent was restored to off.

The updated source was deployed over the previously verified Docker runtime images and both services remained healthy. A fresh dependency download/full cold build was not repeated for this role update. The original self-contained Dockerfiles and Compose startup remain included.

These are installable web apps (PWAs), not native Android/iOS packages. Physical phone installation, live microphones, Tamil/Hindi recognition accuracy, closed-app notifications, and true offline reload have not been verified. A browser audio-file upload check stalled in the file chooser and remains unverified; API audio inference passed. Role interfaces do not implement account authentication. Notifications require the app to be running, and there is no external SMS/email delivery.

## Account and native-app update — November 30

**50 backend tests passed**, including six authentication integration tests using the real authorization middleware. They cover first-owner setup, local setup-code validation, hashed credentials/tokens, role cookies, login/logout, one-use role-bound invitations, expiry, owner revocation, password-change session invalidation, CSRF checks, throttling, role impersonation, conversation ownership and authenticated WebSockets. The earlier 44 care-engine tests continue to pass with authorization explicitly mocked in their test fixture. TypeScript and the production frontend build passed.

The authenticated runtime is deployed in Docker. An isolated `sevili-verify` Docker stack with its own disposable database passed both authenticated HTTP smoke scripts, including all three roles and the shared care loop. Models were explicitly disabled in this secondary stack to avoid duplicating inference memory. The primary stack retains the real models and existing care data, and requires first-owner setup; no default owner password was created.

All three native iOS targets compiled successfully for ARM64 device SDK with signing disabled. Android project flavors, official Gradle wrapper/checksum and CI artifact builds are included. Native hosts require a trusted HTTPS server; they do not embed inference or claim background recording. A connected iPhone was detected, but compilation alone is not a physical microphone test. Signing/provisioning and hosted CI results are recorded separately below as available.

## Final native artifacts and browser checks

The public-cloud GitHub Actions run [46406517071](https://github.com/Sameer856/sevili/actions/runs/46406517071) passed backend tests, the production frontend build, a fresh Compose build/start with no env file, real model readiness/YAMNet inference and authenticated shared-care workflows. A subsequent local regression test checks that overlong conversation identifiers cannot alias another account’s pending record; **51 backend tests now pass**.

The native workflow [46407036511](https://github.com/Sameer856/sevili/actions/runs/46407036511) passed all three iOS release builds and Android `assembleDebug lint`, including the native practice-mode switch. All three Android APKs were downloaded into the ignored `artifacts/` folder. All three iOS device builds also signed locally with the existing development team. Device installation was attempted but refused by iOS because the connected phone already has three apps under free development signing. Existing apps were not removed. The owner chose to remove an app themselves before retrying. Physical microphone/recognition tests remain pending that device step.

Browser testing against the disposable database verified account sign-in, owner account controls and sign-out back to the protected login screen. It caught an nginx Host-header port mismatch; that was corrected to preserve `$http_host`, and the HTTP smoke client now sends a real Origin header to cover this path. Production elderly/family pages were reloaded and correctly require caregiver setup first. The main database remains intact, with no default owner credentials. See [account setup preview](account-setup-preview.jpg).

A temporary trusted-HTTPS phone preview uses a separate, synthetic-only test database. The authenticated three-role smoke check passed through that HTTPS URL; real YAMNet inference passed on the test server after models were enabled. This is a development preview, not a production patient-data deployment.

Final regression verification: GitHub run [46407297305](https://github.com/Sameer856/sevili/actions/runs/46407297305) passed all three jobs: **51 backend tests**, frontend production build, and the complete fresh Docker Compose build/start with authenticated care-loop and real-model smoke checks. Authenticated HTTPS Whisper inference on the isolated phone preview also transcribed the synthetic sentence correctly as “I took my morning medicine.”

The repository is now public at [Sameer856/sevili](https://github.com/Sameer856/sevili), following the owner's explicit approval. Credentials, databases, recordings, historical care screenshots, device profiles and signed iOS packages were excluded. Android APKs and locally signed development IPAs are available under the ignored local `artifacts/` folder. First-owner password setup and physical microphone testing still require the owner; no physical-device success is claimed.

## Physical iPhone installation and sign-in

After the owner freed a development-app slot, Sevili Companion installed successfully on the connected physical iPhone. The initial launch was blocked until the owner trusted the existing Apple Development profile. Local checks confirmed matching app/profile entitlements, valid signing, inclusion of the connected device and profile validity through December 7, 2026. The subsequent device launch succeeded.

Using iPhone Mirroring, the native app was observed loading the HTTPS practice server, signing in as the dedicated synthetic elderly account, displaying Connected and Practice mode, and showing the persistent Help/Home/My updates/Preferences navigation. iPhone HTTP requests for the companion page, scripts, manifest and authentication status returned 200. Mirroring keyboard input required slower individual key events; no real credentials were used.

The microphone test is being performed directly by the owner on the phone. Apple documents that camera and microphone access are unavailable while using iPhone Mirroring: https://support.apple.com/en-in/120421. A completed physical microphone/recognition result is not yet claimed here.

The owner subsequently reported that the direct microphone test had not yet been tried. A later attempt to resume typed-report/Help UI checks was blocked because the phone was in use. Those additional physical-phone interactions therefore remain unverified; this session establishes installation, trusted launch, HTTPS app loading, authenticated sign-in and the connected practice-mode screen only. The previously documented API/browser care-loop checks still apply independently. No physical-phone screenshot containing personal overlays was published.

## Physical phone retest and native speech fixes

The physical iPhone was reconnected. Its original temporary HTTPS hostname no longer resolved; a replacement HTTP/2 tunnel also returned Cloudflare error 1033. The isolated server remained healthy throughout. A new QUIC quick tunnel passed repeated HTTPS health checks and was saved using the native app's Server form, with Practice mode enabled. Temporary addresses are development previews with no permanent-availability claim.

On the iPhone, a typed “iPhone test I drank water” report produced exact confirmation before save. After tapping Yes, save it, the phone's My updates screen showed a confirmed Demo hydration record. The authenticated shared API confirmed exactly one matching record. The persistent Help control created a Demo assistance alert from the physical phone. A caregiver API receipt and acknowledgement produced the green acknowledgement state back on the phone. All test-session alerts were acknowledged; no real alerts or care records were removed.

Testing found that the embedded browser exposed no usable local Web Speech voice. The iOS host now uses an AVSpeechSynthesizer message bridge restricted to the selected HTTPS origin and main frame, with bounded text and supported language checks. Mute, recording preparation, teardown and backgrounding cancel native speech. Browser/PWA clients retain the local-voice-only Web Speech path. The bridge's capability log confirmed availability, request receipt and **native speech started** on the physical iPhone. This establishes engine startup, not a human listening assessment or recognition-accuracy measurement.

A stale native service-worker/page cache initially kept loading the old web speech path. The native host now refreshes only code/service-worker caches before navigation, preserving cookies, local settings and IndexedDB text outbox data. Native hosts skip PWA service-worker registration. The updated Companion was installed and reopened with its saved server, practice setting and signed-in account intact. No missing-browser-voice notice appeared on the final native speech test.

**51 backend tests and five speech-routing regression tests pass.** Final GitHub runs [46429404891](https://github.com/Sameer856/sevili/actions/runs/46429404891) and [46429405142](https://github.com/Sameer856/sevili/actions/runs/46429405142) passed the frontend/backend/fresh Docker checks, all three iOS release builds and Android build/lint. Signed local iOS packages were refreshed. Physical screenshots and development signing profiles remain only in the ignored local artifacts folder.

Microphone recording and a human listening check are still awaiting a direct test by the owner. Apple disallows microphone use during iPhone Mirroring. No successful physical recording or real-speaker accent/recognition evaluation is claimed.
