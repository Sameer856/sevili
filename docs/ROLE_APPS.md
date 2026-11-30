# Three connected Sevili apps

The prototype has three separate entry points, installable web-app identities and native mobile projects. Each role requires an account; see [account setup](ACCOUNTS.md). They share one household server and database. The elderly person does not use the caregiver dashboard.

- **Elderly companion — `/elderly/`:** a focused mobile interface with a large speak control, confirmation of routine reports, a persistent Help control, care updates, consented acoustic listening, and caregiver acknowledgement feedback.
- **Caregiver workspace — `/caregiver/`:** a desktop dashboard that adapts to mobile, with care timelines, acoustic counts, alert review and acknowledgement, care notes, grounded record questions, household settings and a care-circle view.
- **Family / secondary contact — `/family/`:** a separate mobile experience with daily care updates, family notes, check-in requests and secondary acknowledgement after escalation.

Family is the third role because it completes the immediate care loop without claiming clinical integrations. A doctor-facing application would require additional clinical workflows, consent and access controls.

## Shared workflows

An elderly voice or typed update enters a confirmation conversation. The exact report is read back before a routine record is saved. A confirmed report appears in the caregiver timeline and family updates. Negative statements remain exact reports; they are not transformed into claims that medication was taken.

Assistance requests create an alert immediately. A receipt records when the caregiver application processes it. The elderly app then shows that it reached the caregiver app. Acknowledgement is a separate human action that creates a shared care-response record. Receipt and acknowledgement do not imply that assistance has physically arrived.

Unacknowledged alerts escalate after the configured interval. The family app can receive and acknowledge escalated requests. It cannot acknowledge a still-pending primary-care request through the normal role endpoint. Each signed-in account has a server-enforced role; the household owner assigns access through invitations.

Family and caregivers can request a check-in. It appears in the elderly app, where the person can select a simple response or answer by voice. The linked response appears across the care circle. Reported distress during a check-in raises an assistance alert.

## Install on a phone

Visit the appropriate role URL, then use **Install this app**, the Android browser’s install menu, or Safari’s **Share → Add to Home Screen**. Each role has its own manifest ID, scope, icon and launch URL. The caregiver experience supports installation as well as normal desktop use.

The web clients are Progressive Web Apps. Native iOS targets and Android flavors are also included; see [mobile build instructions](../mobile/README.md) for artifacts, signing and physical-device checks. Browser installation support differs by device.

On the Mac running Docker, the URLs are:

```text
http://localhost:3000/elderly/
http://localhost:3000/caregiver/
http://localhost:3000/family/
```

On another physical phone, `localhost` refers to that phone. Use an HTTPS address that reaches the same Sevili server for microphone access and installation. Password accounts are required. Public hosting, trusted phone TLS setup and native background microphone services are not configured by the default local stack. Avoid real patient information on a publicly accessible instance.

## Offline behavior

The service worker caches application code, icons, role manifests and shell pages. API responses, care data and raw audio are excluded from that cache. Each production build revises the worker cache identity when the application shell changes.

The elderly app offers a separate opt-in for storing pending **text updates** in IndexedDB. Up to 25 reports can remain on the device for 24 hours. They synchronize while the app is open after reconnection. Routine reports still require confirmation, and backend idempotency keys prevent an ordinary retry from creating duplicate records. Pending confirmations expire after ten minutes; users may need to report an update again if they leave before confirming it.

Voice recognition requires the server. Raw audio is never stored for offline replay. Offline assistance is clearly labelled undelivered and does not contact an emergency service.

## Notifications

Caregiver and family apps can request optional browser/system notification permission through their own controls. Notifications are generated for new relevant alerts while the application is running. No SMS, email, external contact message, or closed-app push provider is connected. Permission was not requested automatically during agent testing.

## Practice and verification

Add `?practice=1` to an app URL to label reports created there as Demo. Real uploaded/microphone audio still uses the actual models. Practice mode also includes a simulated care-server disconnection control in elderly Preferences so the local text queue can be demonstrated without taking the real server offline.

Use dedicated test accounts with `SEVILI_SMOKE_PASSWORD` to run `python3 scripts/role_smoke.py` against a test stack (see the CI workflow) to verify the three app shells, manifests, icons and shared care loop. The GitHub Docker job includes this check. See [VALIDATION.md](VALIDATION.md) for the checks actually completed and outstanding device validation.
