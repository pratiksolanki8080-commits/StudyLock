<div align="center">

<img src="assets/studylock-logo.webp" alt="StudyLock logo" width="156" />

# StudyLock

[![Latest Release](https://img.shields.io/github/v/release/pratiksolanki8080-commits/StudyLock?label=latest%20release)](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20%2B%20Android-355E4B)
[![License: MIT](https://img.shields.io/github/license/pratiksolanki8080-commits/StudyLock)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/pratiksolanki8080-commits/StudyLock/python-checks.yml?branch=main&label=CI)](https://github.com/pratiksolanki8080-commits/StudyLock/actions/workflows/python-checks.yml)

**A free, open-source Windows focus blocker with a native Android accountability companion.**  
Phone pickup-like movement and app switching can alert you and pause the PC timer over Wi-Fi.  
Choose Countdown or Flowtime, use protected breaks with Spotify desktop as the only temporary app exception, park distractions with **Ctrl+J**, and revisit topics with Active Recall.

</div>

---

## Download

**[Go to the latest StudyLock release](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest)** — downloads are attached directly to the release. You do not need to download GitHub Actions artifacts.

| Download | Direct link | Best for |
|---|---|---|
| **Windows Installer** | [StudyLockSetup.exe](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLockSetup.exe) | Most Windows users. Installs StudyLock and adds Start-menu and optional desktop shortcuts. |
| **Windows Portable** | [StudyLock-Portable-Windows.zip](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Portable-Windows.zip) | Users who prefer not to install. Includes StudyLock.exe and the Emergency Restore files. |
| **Android Companion** | [StudyLock-Android.apk](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Android.apk) | Android 8.0+ phone monitoring paired with a Windows focus session. |

### Install in three steps

**1. Windows Installer (recommended)**

1. Download StudyLockSetup.exe.
2. Run the installer and approve the Windows administrator prompt.
3. Open StudyLock from the Start menu or desktop shortcut.

**2. Windows Portable**

1. Download and extract StudyLock-Portable-Windows.zip.
2. Keep StudyLock.exe and the recovery folder together.
3. Run StudyLock.exe. No installer is required.

**3. Android Companion**

1. Download StudyLock-Android.apk and install it on your Android phone.
2. Grant Usage Access and notification permission; set battery use to Unrestricted / Don't optimise if your device needs it.
3. Start a Windows session with the QR companion enabled, scan the QR code, then start phone monitoring in the Android app.

The Android APK is signed with the project's persistent release key when the Android signing secrets are configured. Otherwise, the release workflow uses a debug-signed APK fallback. Because debug signing keys can differ between GitHub-hosted builds, Android may require uninstalling an older fallback APK before installing a later one.

> **First release:** these direct links become active after the first version tag is published and the release workflow completes. The release page is the permanent place to get new binaries.

## Screenshots & Demo

Screenshots are being prepared. The images below are intentionally not embedded until they exist in the repository, so GitHub will not show broken image icons.

<!-- Uncomment each image after the corresponding reviewed screenshot has been committed:
![StudyLock Home dashboard](assets/screenshots/home-dashboard.png)
![StudyLock Focus setup](assets/screenshots/focus-session.png)
![StudyLock Android phone companion](assets/screenshots/phone-companion.png)
![StudyLock demo](assets/screenshots/demo.gif)
-->

To capture the desktop screenshots locally on Windows, run:

\`\`\`powershell
py tools\capture_screenshots.py
\`\`\`

The helper captures the Home dashboard, Focus page, Phone companion page, and Protection page in an isolated demo environment. It does not start a focus session or change network settings.

## What makes StudyLock different?

StudyLock brings desktop blocking and phone accountability into one timed study workflow.

- **One timer, two devices:** Android companion events can pause the Windows timer when the phone leaves the companion or shows distracting app activity.
- **Countdown or Flowtime:** use a fixed-length block or track focused time without a preset end.
- **Protected breaks:** the timer pauses during scheduled rests while configured protection remains active; Spotify desktop is the only temporary app exception.
- **Capture distractions, don't follow them:** press **Ctrl+J** to save a thought to the Parking Lot and return to your task.
- **Retrieve, then review:** Active Recall notes can enter a spaced review queue with 1-, 3-, 7-, and 14-day default intervals.
- **Recover carefully:** the Emergency Network Restore utility uses validated StudyLock backups and preserves them when restoration fails.

## Features

| Area | What is included |
|---|---|
| **Focus sessions** | Countdown, Flowtime, short warm-up, Gentle Flow / Deep Lock / Exam Crunch profiles, session goals, pause-aware timing |
| **Windows apps** | Process monitoring, blocked-app rules, allowed-app list, and an executable picker |
| **Websites** | Domain blocklists, strict allowlist mode, keyword rules, Safe Search host rules |
| **Network protection** | Optional hosts-file rules, Family DNS, and local proxy filtering |
| **Phone companion** | QR pairing, Android foreground-app detection, pickup-like motion alerts, voice reminders, vibration, timer synchronisation |
| **Breaks & recovery** | Scheduled protected rests, final rest, Spotify desktop exception, interrupted-session recovery |
| **Study workflow** | Daily priorities, if-then plan, Parking Lot, Active Recall checkpoints, review queue |
| **Progress** | Weekly focus time, completed sessions, daily task progress, session history |
| **Audio** | Focus sound presets and session audio controls |

## Start your first focus session

1. Open **Home** and write a concrete goal, such as *Complete 10 practice questions*.
2. Choose a profile: **Gentle Flow**, **Deep Lock**, or **Exam Crunch**.
3. Select a countdown preset, choose **Flowtime**, or enter a custom duration.
4. Configure allowed apps and websites. Enable the phone companion if you want cross-device monitoring.
5. Select **Start Focus Session**.

Start with a five-minute test session before enabling multiple protection layers or a long block. Check that your allowed apps work as expected and that a normal session can end cleanly.

During a session, minimise the focus window to the notification area when you need to use an allowed app. The timer and configured protections continue running. Use the StudyLock tray icon to restore the focus window.

### Phone pairing

The PC and phone should be connected to the same Wi-Fi network.

1. Start a Windows session with **Enable Wi-Fi QR phone companion** selected.
2. Scan the QR code and open the pairing page on your phone.
3. Tap **Open Android companion**.
4. In the Android app, tap **Start phone monitoring** and follow Android's screen-pinning prompt if it appears.

The QR browser companion is also available without the native APK. Browser mode can detect page visibility and connection loss, but it cannot identify which other mobile app is open.

### Protected breaks and Spotify

StudyLock can schedule a protected short rest after a chosen amount of focus time and an optional final rest before unlock. During a rest, the focus countdown pauses while configured app, website, and phone rules remain active.

Spotify desktop can be opened as a temporary rest exception. At rest end, StudyLock attempts to pause a playing native Spotify media session. Spotify Web Player may need to be paused manually because browser media cannot be targeted without potentially affecting unrelated tabs.

### Parking Lot, Active Recall, and daily planning

- Press **Ctrl+J** to capture a distracting thought in the Parking Lot. Save it without switching to the distracting app.
- Use the Active Recall checkpoint to write what you can retrieve from memory.
- Completed recall notes can enter the review queue. Mark a topic as recalled to advance it, or as needing practice to bring it back sooner.
- The Daily plan supports 1–5 priorities, weekly study-day reminders, an optional accountability partner, and an end-of-day reflection. These are prompts; they do not automatically start a focus lock.

## What the protection layers can and cannot do

StudyLock aims to create meaningful friction and enforce the rules it can control. It is a user-mode focus tool, not a secure kiosk or tamper-proof system.

| Layer | Purpose | Limitation |
|---|---|---|
| Windows process watcher | Closes configured distracting processes | An administrator can stop or bypass user-mode monitoring |
| Windows focus window and hotkey suppression | Keeps the session visible and discourages casual early exits | Not a secure Windows kiosk |
| Hosts file | Redirects configured domains | Administrators, VPNs, alternate DNS and other network paths can bypass it |
| Family DNS | Applies DNS filtering to known adapters | DNS-over-HTTPS, VPNs and other DNS paths may bypass it |
| Local proxy | Filters supported proxy-aware traffic | Apps that ignore the system proxy may not be filtered; HTTPS traffic is not decrypted |
| QR browser companion | Detects tab visibility and connection loss | Cannot lock or monitor the mobile operating system |
| Android native companion | Detects foreground app changes and pickup-like movement, then alerts the user | Requires permissions and a running foreground service; it does not make the phone kiosk-locked |

### Android permissions and phone-control limits

The Android companion needs Usage Access to identify foreground apps, notifications for its ongoing service status, vibration permission for tactile reminders, and network access to reach the PC. Android screen pinning adds friction but is user-exitable. An ordinary APK cannot silently prevent its owner from opening Settings, revoking permissions, force-stopping, or uninstalling it. True enforced Lock Task mode requires deliberate device-owner provisioning.

Pickup detection uses motion sensors. It can miss gentle handling or react to movement that is not a phone pickup. Voice loudness and vibration strength depend on Android settings and the phone hardware.

## Recovery and safety

Use the normal end-session flow whenever possible. StudyLock saves proxy and DNS backups under:

\`%LOCALAPPDATA%\\StudyLock\`

**Do not delete this folder while StudyLock may have changed network settings.** The backup files may be needed to restore your previous proxy and DNS configuration after a crash or forced shutdown.

If StudyLock crashes and networking or website access appears restricted:

1. Use the normal end-session flow if StudyLock is still responsive.
2. Otherwise, open **StudyLock Emergency Restore** from the Windows Start menu, or open the **recovery** folder inside the portable ZIP.
3. Run \`Run-StudyLock-Emergency-Restore.bat\` as administrator.
4. Read the result shown by the recovery window before testing your connection again.

The utility restores only valid saved StudyLock proxy/DNS snapshots, removes only the marked StudyLock hosts block, and keeps backups when restoration fails. It does not reset Winsock, change Wi-Fi settings, or replace your DNS with a public resolver.

The hosts-file entries are scoped between:

\`\`\`text
# BEGIN STUDYLOCK
...
# END STUDYLOCK
\`\`\`

Unrelated hosts-file entries are not part of the StudyLock block.

## Privacy and local data

No StudyLock account is required. Windows preferences, statistics, daily plans, session records, and network-recovery snapshots are stored locally under the current user's local application data directory. The phone companion communicates with the PC over the local network using the session pairing details and heartbeat.

Review your local data and network configuration before sharing logs or diagnostic files. Do not publish session tokens, QR URLs, or recovery backups.

## Known limitations before you use a long session

- The Windows controls run in user space. They can be bypassed by an administrator or by changing the underlying system configuration.
- VPNs, encrypted DNS, apps that ignore the Windows proxy, and alternate network interfaces may bypass some website controls.
- Android manufacturers apply different background-service and battery policies. Real-device testing is needed for reliable pickup monitoring and reconnection.
- The portable build and installer require Windows. The Android companion requires Android 8.0 (API 26) or newer.
- The installer is not currently code-signed; Windows SmartScreen may display an unknown-publisher warning.
- The Android fallback APK is debug-signed unless the release keystore secrets are configured.

Test app switching, QR reconnection, phone screen-off behaviour, battery settings, and network restoration on your own devices before relying on StudyLock for a long session.

<details>
<summary><strong>Build, test, and contribute</strong></summary>

### Windows desktop

Requirements: Windows, Python 3.10 or newer, and dependencies from requirements.txt.

\`\`\`powershell
py -m pip install -r requirements.txt
py studylock.py
\`\`\`

The legacy setup interface remains available with:

\`\`\`powershell
py studylock.py --legacy-ui
\`\`\`

Run the tests with:

\`\`\`powershell
py -m pytest -q
py -m unittest discover -s tests -v
\`\`\`

### Android companion

Requirements: JDK 17 and Gradle 8.9.

\`\`\`powershell
cd android
gradle --no-daemon :app:assembleDebug
\`\`\`

The debug APK is created at \`android/app/build/outputs/apk/debug/app-debug.apk\`.

### Optional Android release signing

To produce a signed release APK, configure all four repository Actions secrets:

- \`ANDROID_KEYSTORE_BASE64\` — base64-encoded Java keystore.
- \`ANDROID_KEYSTORE_PASSWORD\` — keystore password.
- \`ANDROID_KEY_ALIAS\` — signing key alias.
- \`ANDROID_KEY_PASSWORD\` — signing key password.

Use the same private keystore for every release. If none of these secrets are set, the workflow uses the debug APK fallback. A partially configured set fails the build so a release is not silently signed with the wrong key.

### GitHub Actions and releases

The workflows are:

- \`python-checks.yml\` — Python compilation, import smoke checks, pytest, unittest regressions, and workflow YAML parsing.
- \`windows-package.yml\` — Windows installer, portable executable ZIP, and emergency recovery bundle.
- \`android-companion.yml\` — Android APK, signed when secrets are configured and debug-signed otherwise.
- \`release.yml\` — runs the checks and both platform builds before attaching the installer, portable ZIP, APK, and SHA256SUMS.txt to a GitHub Release. It runs on \`v*\` tags or manually from the Actions tab.

### Screenshot capture

On a Windows desktop with dependencies installed, run:

\`\`\`powershell
py tools\capture_screenshots.py
\`\`\`

The helper uses a temporary LOCALAPPDATA directory, skips tray startup and daily prompts, and blocks session start. It captures Home, Focus setup, Phone companion, and Protection views. Review the resulting images before committing them.

### Project layout

\`\`\`text
StudyLock/
├── .github/workflows/       # CI, Windows, Android, and release automation
├── android/                 # Native Android companion
├── assets/                  # Logo and screenshots
├── installer/               # Inno Setup installer definition
├── studylock/               # Windows desktop application modules
├── tests/                   # Python regression suite
├── tools/                   # Recovery, icon, and screenshot utilities
├── RELEASE_NOTES_TEMPLATE.md
├── studylock.py             # Desktop application entry point
├── requirements.txt
└── requirements-build.txt
\`\`\`

Bug reports are welcome. Include Windows/Android versions, installation type, reproducible steps, and logs or screenshots with private information removed.

</details>

---

<div align="center">

**StudyLock**  
*Protect the time you set aside for your future.*

</div>
