<div align="center">

<img src="assets/studylock-logo.webp" alt="StudyLock" width="152" />

# StudyLock

**A local-first focus workspace for Windows, with an Android accountability companion.**

Plan a study block, reduce digital distractions, and keep your phone from quietly taking over the session.

[Windows installer](#install-on-windows) · [Android companion](#install-the-android-companion) · [Features](#what-you-can-do) · [Recovery](#network-recovery)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Desktop-Windows-0078D4?logo=windows&logoColor=white)
![Android](https://img.shields.io/badge/Companion-Android-3DDC84?logo=android&logoColor=white)

</div>

---

StudyLock combines a Windows focus timer, distraction controls, structured study tools, and an optional Android companion. The desktop app manages the session. The phone companion reports app switching and pickup-like movement, then sends accountability alerts and can pause the Windows timer.

It is designed to make focused work easier to start and distractions harder to follow—not to make a computer or phone impossible for its owner to bypass.

## Contents

- [What you can do](#what-you-can-do)
- [Install on Windows](#install-on-windows)
- [Install the Android companion](#install-the-android-companion)
- [Start your first session](#start-your-first-session)
- [How phone monitoring works](#how-phone-monitoring-works)
- [Privacy, security, and limitations](#privacy-security-and-limitations)
- [Network recovery](#network-recovery)
- [Build from source](#build-from-source)
- [Project structure](#project-structure)

## What you can do

| Area | What it includes |
|---|---|
| **Focus sessions** | Countdown timers, Flowtime, warm-up, focus profiles, session goals, and pause-aware timing |
| **Windows app control** | Process monitoring, blocked-app rules, an allowlist, and an executable picker |
| **Website controls** | Domain blocklists, strict allowlist mode, keyword rules, Safe Search host rules, and optional DNS/proxy filtering |
| **Phone accountability** | QR pairing, Android app-switch detection, pickup-like movement alerts, voice reminders, and vibration |
| **Breaks and recovery** | Scheduled protected rests, a final rest, Spotify desktop support, and session recovery |
| **Study workflow** | Daily priorities, weekly planning prompts, an if-then plan, Parking Lot, Active Recall, and a spaced review queue |
| **Progress** | Focus-time summaries, completed sessions, task progress, and session history |
| **Personalisation** | Focus sounds, reminder text, alert intervals, profiles, and saved preferences |

The desktop dashboard is organised into **Home**, **Focus**, **Websites & apps**, **Phone companion**, **Statistics**, **Daily plan**, **Review plan**, and **Protection** areas.

## Install on Windows

The Windows workflow builds two ways to run StudyLock:

- **StudyLockSetup.exe** — standard installer with Start-menu and desktop shortcuts.
- **StudyLock.exe** — portable executable.

### Download the installer

1. Open the [Windows desktop package workflow](https://github.com/pratiksolanki8080-commits/StudyLock/actions/workflows/windows-package.yml).
2. Select **Run workflow** and choose the `main` branch.
3. Open the completed workflow run.
4. Download and extract the **StudyLock-Windows** artifact.
5. Run `StudyLockSetup.exe` and follow the installer.
6. Launch StudyLock from the Start menu or desktop shortcut.

The artifact also contains the portable executable and the emergency recovery files. GitHub Actions artifacts are retained for **30 days**, so download the build while it is available.

### First launch

Windows may display a User Account Control prompt. StudyLock needs elevated permissions for system-level website protection and some app-control operations. The installer is not currently code-signed, so Windows SmartScreen may also show an unknown-publisher warning.

Once installed, launch StudyLock normally from its shortcut. **You do not need to open CMD or PowerShell every time.**

During an active session, the focus window can be minimised to the notification area. The timer and configured protections continue running. Use the StudyLock tray icon to show the focus window again. Scheduled protected rests can bring the rest panel forward temporarily.

## Install the Android companion

The Android app is a separate native application in the `android/` directory. It is distributed as a debug APK for direct installation; it is not a Play Store release.

### Download and install

1. Open the [Android companion APK workflow](https://github.com/pratiksolanki8080-commits/StudyLock/actions/workflows/android-companion.yml).
2. Select **Run workflow** on the `main` branch.
3. Open the completed run and download the **StudyLock-Android-APK** artifact.
4. Extract `app-debug.apk` and install it on your Android phone.
5. When Android asks, allow installation from the browser or file manager you used.
6. Open StudyLock and grant **Usage Access** and **Notifications**.
7. For more reliable background operation, set StudyLock to **Unrestricted** or **Don't optimise** in Android battery settings, where that option is available.

The artifact is retained for **30 days**.

### Pair it with Windows

1. Connect the PC and phone to the same Wi-Fi network.
2. Start a Windows session with **Enable Wi-Fi QR phone companion** turned on.
3. Scan the QR code displayed by StudyLock.
4. Open the pairing page and tap **Open Android companion**.
5. In the Android app, tap **Start phone monitoring** and follow the Android screen-pinning prompt if it appears.

StudyLock displays an ongoing Android notification while its monitoring service is active. The phone must remain reachable over the local network for live PC synchronisation.

## Start your first session

1. Open **Home** and enter a specific goal, such as *Complete 10 practice questions*.
2. Choose a profile:
   - **Gentle Flow** — a lighter starting setup.
   - **Deep Lock** — a more restrictive focus setup.
   - **Exam Crunch** — a structured, exam-oriented setup.
3. Choose a preset duration, Flowtime, or a custom countdown.
4. Configure allowed apps, blocked websites, and phone monitoring as needed.
5. Select **Start Focus Session**.

Start with a five-minute test session before enabling long blocks or multiple system-protection layers. Confirm that your allowed apps work as expected and that you can end a test session cleanly.

### During a session

- Use the **Minimize to tray** control when you need to work in an allowed app.
- Use **Ctrl+J** to open the Parking Lot while a session is running.
- Add an if-then response for common distractions before starting.
- Use the Active Recall checkpoint to record what you should retrieve from memory.
- Review completed sessions and upcoming recall topics from the dashboard.

### Protected rests and Spotify

StudyLock can schedule a short protected rest after a chosen amount of focus time, plus an optional final rest before the session unlocks. During a protected rest, the focus countdown pauses while the configured website, app, and phone protections remain active.

The rest screen is not a general-purpose unlock or game screen. Spotify desktop can be opened as a temporary rest exception. At the end of the rest, StudyLock attempts to pause a playing native Spotify media session; browser-based Spotify may need to be paused manually.

### Daily planning and spaced review

The Daily plan supports 1–5 priorities, weekly study days, a study-time window, an optional accountability partner, and an end-of-day reflection. These are prompts and reminders; they do **not** automatically start a focus lock.

Active Recall notes can enter a local review queue. The default retrieval intervals are **1, 3, 7, and 14 days**. Mark a topic as recalled to advance it, or as needing practice to bring it back sooner.

## How phone monitoring works

StudyLock offers two phone modes:

| Mode | What it can detect | What it cannot do |
|---|---|---|
| **QR browser companion** | Browser-page visibility changes and loss of connection | It cannot see which other phone app is open or control the mobile OS |
| **Native Android companion** | Foreground app changes through Usage Access and pickup-like movement through the accelerometer | It cannot silently control Android, prevent uninstalling, or enforce kiosk mode on an ordinary phone |

When the Android companion detects a configured distraction, it can report the event to Windows, pause the desktop timer, and play the configured voice reminder with vibration. Pickup detection is motion-based; it may miss gentle handling or react to other movement.

The browser companion remains useful when the native APK is not installed. On iPhone, use the browser mode with an iOS feature such as Guided Access if you want additional friction.

## Privacy, security, and limitations

StudyLock is a local-first desktop/phone tool. No StudyLock account is required. The Windows app and Android companion pair over the local network; preferences, daily plans, statistics, session records, and network-recovery snapshots are stored on the PC.

**StudyLock is not tamper-proof.** Its protections create friction and manage settings available to ordinary desktop software. They do not replace operating-system security controls or supervised-device management.

| Protection | Intended use | Important limitation |
|---|---|---|
| Windows process watcher | Detect and close configured distracting apps | A user with administrator access can stop or bypass user-mode monitoring |
| Focus window and hotkeys | Keep the session visible and discourage casual exits | This is not a secure Windows kiosk |
| Hosts-file rules | Block configured domains through Windows name resolution | Administrators, VPNs, alternate DNS, and other network paths may bypass them |
| Optional Family DNS | Filter DNS requests on supported network adapters | DNS-over-HTTPS, VPNs, and other DNS routes may bypass filtering |
| Local proxy | Filter supported proxy-aware traffic | Apps that ignore the system proxy may not be filtered; HTTPS traffic is not decrypted |
| QR browser companion | Detect a hidden or disconnected browser session | A browser page cannot monitor the whole phone |
| Native Android companion | Detect selected app changes and pickup-like movement | Requires permissions and a running service; Android can stop, unpin, or uninstall an ordinary app |

### Android permissions and user control

- **Usage Access** is used to detect foreground app changes.
- **Notifications** support the visible ongoing monitoring notification.
- **Battery settings** may need adjustment to reduce background restrictions.
- **Screen pinning** is requested through Android's own system prompt. The device owner can exit ordinary screen pinning.

A true enforced Android kiosk requires deliberate device-owner provisioning. StudyLock does not secretly enable that capability and cannot prevent the device owner from opening Settings, revoking permissions, force-stopping, or uninstalling the app. Voice loudness and vibration strength also depend on Android settings and the phone's hardware.

### Before relying on a long session

Test the app on the Windows PC and Android phone you intend to use. Check app switching, QR reconnection, screen-off monitoring, battery behaviour, and network restoration. Automated CI checks validate compilation, imports, regression tests, and build workflows; they cannot guarantee identical behaviour across every Windows configuration or Android manufacturer.

## Network recovery

StudyLock may change the Windows hosts file, proxy, or DNS settings when the corresponding protection is enabled. It saves recovery information under:

`%LOCALAPPDATA%\StudyLock`

**Do not delete this folder while StudyLock may have active or unrestored network protections.** The saved snapshots may be needed to restore your previous settings.

If StudyLock crashes and websites or network access appear restricted:

1. Use the normal end-session flow if StudyLock is still responsive.
2. Otherwise, open **StudyLock Emergency Restore** from the Windows Start menu or the installer's `Recovery` folder.
3. Run `Run-StudyLock-Emergency-Restore.bat` as administrator.
4. Read the result shown by the recovery window before testing your connection again.

The recovery utility restores only valid saved StudyLock proxy/DNS snapshots and removes only the marked StudyLock block from the hosts file. It preserves backups when restoration fails. It does not reset Winsock, change Wi-Fi settings, or replace your DNS with a public resolver.

The StudyLock hosts-file section is marked by:

```text
# BEGIN STUDYLOCK
...
# END STUDYLOCK
```

Entries outside that section are not part of the StudyLock block.

## Build from source

### Windows desktop

Requirements: Windows, Python 3.10 or newer, and the dependencies in `requirements.txt`.

```powershell
py -m pip install -r requirements.txt
py studylock.py
```

To open the legacy setup interface:

```powershell
py studylock.py --legacy-ui
```

Run the regression tests with:

```powershell
py -m unittest discover -s tests -v
```

The Windows packaging workflow installs the build dependencies from `requirements-build.txt`, creates a windowed PyInstaller executable, compiles the Inno Setup installer, and uploads the installer, portable executable, and recovery utility.

### Android companion

Requirements: JDK 17 and Gradle 8.9.

From the repository root:

```powershell
cd android
gradle --no-daemon :app:assembleDebug
```

The debug APK is generated at:

`android/app/build/outputs/apk/debug/app-debug.apk`

### Continuous integration

GitHub Actions provides separate workflows for Python checks, the Windows desktop package, and the Android companion APK.

The Python workflow compiles the Python files, imports the main application modules, and runs the regression test suite. The Windows workflow validates the recovery PowerShell script and builds the installer. The Android workflow assembles the debug APK.

## Project structure

```text
StudyLock/
├── android/                 # Native Android companion
├── assets/                  # Logo and application assets
├── installer/               # Inno Setup installer definition
├── studylock/               # Desktop application modules
├── tests/                   # Python regression tests
├── tools/                   # Icon generation and recovery utilities
├── .github/workflows/       # CI and packaging workflows
├── studylock.py             # Desktop application entry point
├── requirements.txt         # Runtime dependencies
└── requirements-build.txt   # Packaging dependencies
```

## Contributing and support

Bug reports and focused improvement proposals are welcome. When opening an issue, include:

- Windows version and Android device/model, if relevant.
- Whether you installed the packaged build or ran from source.
- The steps that reproduce the problem.
- Relevant logs or screenshots, with personal information removed.

For network-related problems, do not delete the StudyLock data folder or its recovery snapshots before troubleshooting.

---

<div align="center">

**StudyLock**  
*Protect the time you set aside for your future.*

</div>
