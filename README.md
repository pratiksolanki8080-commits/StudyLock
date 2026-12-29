<div align="center">

<img src="assets/studylock-logo.webp" alt="StudyLock logo" width="156" />

# StudyLock

[![Latest Release](https://img.shields.io/github/v/release/pratiksolanki8080-commits/StudyLock?label=latest%20release)](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20%2B%20Android-355E4B)
[![License: MIT](https://img.shields.io/github/license/pratiksolanki8080-commits/StudyLock)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/pratiksolanki8080-commits/StudyLock/python-checks.yml?branch=main&label=CI)](https://github.com/pratiksolanki8080-commits/StudyLock/actions/workflows/python-checks.yml)

**Pick up your phone. Watch your Windows study timer pause.**

StudyLock is a free, open-source Windows focus blocker. Pair Android over Wi-Fi to pause a session when the companion detects pickup-like movement or an app switch.

Count down or use Flowtime, park thoughts with **Ctrl+J**, take protected Spotify breaks and review what you learned with Active Recall.

[Downloads](#download) · [Demo](#screenshots--demo) · [First session](#first-session) · [Privacy](PRIVACY.md) · [Emergency Restore](#recovery-and-safety)

</div>

## Download

**[Windows Installer](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLockSetup.exe) · [Windows EXE](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock.exe) · [Android APK](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Android.apk)**

**Windows v1.3.4** · DNS reliability hotfix: uses the Adult Filter, verifies IPv4 DNS restoration, and includes updated Emergency Restore for old stuck settings. Android is unchanged.

**Android v1.3.3** · Tap **Start without PC** on the home screen. Timers, saved lists, the optional uninstall guard, local notes and reminders work without pairing. Usage Access enables app-switch reminders. Live web pages require internet. Website rules apply inside Study Reader, not embedded browsers in allowed apps. Choose **Study list** and enable the Accessibility app guard to block unlisted apps. Alerts only gives reminders.

**Updating from a preview?** Finish your session first. Windows may show an unsigned publisher warning. If Android reports a signing conflict, record your settings before uninstalling. Uninstalling clears saved passwords and lists.

**Choose one Windows download.** The Android app is optional. [View the latest release](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest) or [download SHA-256 checksums](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/SHA256SUMS.txt).

| Download | How to get started |
|---|---|
| [StudyLockSetup.exe](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLockSetup.exe) · **Recommended** | Download the installer, approve the Windows prompt, then open StudyLock from Start. Includes recovery tools. |
| [StudyLock.exe](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock.exe) | Download, run and approve the Windows prompt. This single file omits the separate emergency scripts. |
| [StudyLock-Android.apk](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Android.apk) | Install on Android 8+, grant Usage Access and notifications, then [pair over Wi-Fi](#android-companion-apk). |
| [StudyLock-Portable-Windows.zip](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Portable-Windows.zip) | Extract the ZIP, keep the recovery folder beside the EXE, then run StudyLock.exe. |

The Windows installer and portable ZIP include Emergency Network Restore. Keep a copy available before turning on network filtering. Check the [release notes](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest) for signing details.

## Screenshots & Demo

![StudyLock dashboard walkthrough with sample data](assets/screenshots/demo.gif)

[Home](assets/screenshots/home-dashboard.png) · [Focus settings](assets/screenshots/focus-session.png) · [Phone setup](assets/screenshots/phone-companion.png) · [Protection](assets/screenshots/protection.png) · [Statistics](assets/screenshots/statistics.png)

These are actual desktop views captured with sample data on a virtual Linux display. Windows fonts may differ. The walkthrough shows the dashboard only.

**Try it with sample data.** Open **StudyLock Demo** in the Windows Start menu after installing. You can explore every tab and try saving a weekly card. The demo uses temporary storage and disables real sessions. If you use the standalone EXE, run `StudyLock.exe --demo`.

## Saved settings

- **Windows** · Open **Protection → Set exit password**. Use **Change or remove exit password** with your current password to edit it. Windows remembers your application and website lists when you start a session or close the dashboard normally.
- **Android** · Set the exit password once in Study list or Pin mode. Before your next session, tap **Change saved exit password** in the Study list dialog to change it. Study list reuses your last started app and site selections. Passwords stay separate on each device. Keep yours available, especially if the PC goes offline.
- **Browser shortcuts** · Open **Websites & apps → Quick add**. Pick YouTube, Gemini, ChatGPT, Wikipedia, GitHub or Khan Academy. Choose Brave, Chrome, Microsoft Edge, Firefox, Opera, Vivaldi or **Website only**, then **Review & add**. Review any removal from Always block. **Undo** reverses the last addition before further edits.
- **Browser limits** · A shortcut can share its process with other browser windows. Browser permissions cover all those windows, and sites are allowed across browsers. Adding a different browser keeps the old one allowed until you remove it from Allowed applications. Keep strict filtering on. A site preset adds its main domains and selected dependencies. Some embedded content or logins may need extra domains.
- **Offline phone protection** · The phone keeps the duration shown at start. Shutting down, pausing or ending the PC session cannot change it. The phone can finish before or after the PC. [Offline timer and optional uninstall guard](android/README.md#optional-uninstall-guard).

## First session

1. Save open work. StudyLock can close apps on your blocklist. Open **Websites & apps** and allow the tools you need.
2. For a first test, choose **Protection → Leave Windows network settings alone**. This skips hosts, Adult DNS and proxy changes. Phone pairing and app rules are separate.
3. Return with **Alt+1**. Enter a goal, choose **5 min** and press **Start Focus Session**. Review the confirmation before continuing.

For longer sessions, try 25 minutes or open-ended Flowtime. Use **Alt+1** through **Alt+8** to navigate the numbered dashboard. Exam Crunch requests phone pairing. If Wi-Fi fails, an offline option asks for confirmation after 15 seconds.

### Allow a Microsoft Store app such as ChatGPT

Before starting a session, open the app. Press **Ctrl+Shift+Esc** to open Task Manager. Right-click the app process and choose **Go to details** to find its executable name.

In StudyLock, open **Websites & apps → Allowed applications** and type the name on its own line, for example `ChatGPT.exe`. Keep your other entries. Remove any matching entry from **Blocked applications**. You can skip the file picker.

If the app opens but cannot connect, check **Allowed websites** separately. For ChatGPT, start with `chatgpt.com`, `openai.com`, `oaistatic.com` and `oaiusercontent.com`, one per line. StudyLock matches subdomains automatically. Sign-in and other features may need more entries from [OpenAI's network guide](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps).

### Study with Gemini or ChatGPT on Windows

Add `gemini.google.com` and/or `chatgpt.com` under **Websites & apps → Allowed websites**. Add your browser EXE under **Allowed applications**. Restart the browser after starting a fresh session to open new proxy connections. StudyLock includes supporting API, upload and image hosts, some shared with other services. Explicit blocked domains and keywords still take priority. The text-only Android Study Reader cannot run interactive chat sites.

With Windows apps allowed, the focus window minimizes once when the APK connects. Use **Alt+Tab** to switch apps or **Use study apps** to minimize again. Android pinning affects the phone only. To use other apps on Android choose **Study list**. Movement alerts are opt-in each session. Stopping the APK or losing Wi-Fi can pause the PC timer even if the pairing tab is open. StudyLock cannot distinguish uninstall from connection loss.

## StudyLock Wrapped

<img src="assets/screenshots/wrapped-sample.png" width="340" alt="Example weekly focus report with daily minutes, streak, tasks and alerts" />

Open **Statistics** to explore a 12-week activity grid and switch between this week and last week. Save the square card as a PNG if you want to share it. StudyLock never posts it automatically. Names, session titles, notes and websites stay off the image.

A week starts on Monday. Sessions count on the date they end. Early exits contribute recorded minutes, while only completed sessions count as finished blocks. A streak counts consecutive days with study time and gives you until tonight to study today. Phone alerts can include connection loss or app switches.

<details>
<summary>Installation, phone pairing and Android permissions</summary>

## Install on Windows — no CMD needed for normal use

Download **StudyLockSetup.exe**, run it and follow the setup wizard.

After installation, launch it from the desktop shortcut or Start menu. You do not need to open PowerShell or CMD every time. Windows may show a UAC prompt because system-level website protections need administrator access.

**Window behaviour:** The active focus screen is a normal maximised Windows window with its own **Minimize to tray** button in the top-right. The standard Windows minimise button and window **X** also hide it to the notification area during a session; they do not stop the timer. Right-click the StudyLock tray icon and choose **Show StudyLock focus screen** to restore it. This lets you switch to your configured allowed apps without a fullscreen StudyLock window covering them. The timer and process/network/phone rules continue while StudyLock is hidden. A scheduled protected rest brings the rest screen forward, then returns StudyLock to the tray if it was hidden before the rest. There is no floating timer/pill bar. Closing the setup dashboard with **X** still quits that dashboard.

## Android companion APK

1. Download [StudyLock-Android.apk](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest/download/StudyLock-Android.apk).
2. For optional pairing, connect your PC and phone to the same Wi-Fi network.
3. Install the APK on your Android phone. Android may ask you to allow installation from the browser or file manager you used.
4. Open StudyLock and grant **Usage Access**. Allow notifications so Android can show the ongoing monitoring notification.
5. For independent use tap **Start without PC**, choose the phone duration and skip to the Study list settings. To pair, start a Windows focus session with **Enable Wi-Fi QR phone companion**.
6. Scan the QR code with the phone camera and open the browser page.
7. Tap **Open Android companion**.
8. Tap **Choose apps or pin screen**. Use **Study list** for allowed apps or **Pin StudyLock instead** for one screen. Set a password for early exit. Only Pin mode requests screen pinning.

**Optional permissions.** Choosing Gemini also enables the Google app, including Search. The optional Shorts and Reels service needs Accessibility screen access to detect player controls in YouTube and Instagram. Detection runs locally and varies by app version. [Privacy guide](PRIVACY.md)

### Android accountability alerts

When enabled in the desktop app, the Android companion can:

- Detect when another app comes to the foreground using Android Usage Access.
- Detect substantial phone movement while the screen is off using the accelerometer.
- Report the distraction to the PC so the Windows timer can pause.
- Repeat the configured spoken accountability lines and escalating vibration until the user returns to StudyLock.
- Keep a visible foreground-service notification while monitoring.

The default voice reminders are neutral: **“Return to StudyLock.”** and **“Your focus session is still running. Return to StudyLock.”** You can customise both lines, the alert interval, voice and vibration in the desktop app. Sound loudness is still bounded by the phone's TTS/audio settings and vibration hardware; the app does not silently override the phone's system volume.

**Important Android limitation:** StudyLock requests pinning only in Pin mode. Study list uses optional Accessibility to return unlisted apps Home and limits websites inside Study Reader. Android may show its own confirmation and a normal pinned app can still be unpinned by the device owner. The app cannot silently prevent Usage Access from being revoked, force-stop, uninstall or entry to system Settings. Fully enforced Lock Task mode requires the phone to be deliberately provisioned as a device-owner/dedicated device; this ordinary consumer APK does not claim that authority. For more reliable background monitoring, open Android's battery-optimisation settings and set StudyLock to **Unrestricted** / **Don't optimise** where the manufacturer provides that option. Android and OEM power management can still impose limits.

## Phone pairing: browser mode

The QR browser companion remains available without installing the APK. It mirrors the Windows timer and reports when the page is hidden or the phone disconnects. It is useful for iPhone and Android users who do not install the companion.

A browser tab cannot take control of the phone operating system. On Android, app pinning can add friction; on iPhone, Guided Access can add friction. Those operating-system features must be enabled by the user.

</details>

<details>
<summary>Session features, daily planning, breaks and Active Recall</summary>

## Focus session features

- Countdown sessions, Flowtime and a short warmup.
- Gentle Flow, Deep Lock and Exam Crunch starting profiles.
- Windows process monitoring, app allowlists and blocked app names, with an EXE file picker in the UI.
- Website blocklists, strict allowlist mode, keyword filters and Safe Search host rules.
- Optional CleanBrowsing Adult DNS and local proxy filtering. The Adult tier does not block mixed-content sites such as Reddit solely because they contain adult content; StudyLock website rules still apply during a session.
- QR phone timer sync, pause-on-breach and optional legacy ADB bridge.
- Focus sound presets, if-then plan, personal stake and an urge gate.
- Parking Lot for distracting thoughts, Active Recall checkpoint, session history and recovery breaks.
- Configurable protected short breaks during a focus session (for example, 5 minutes after every 30 focus minutes).
- During protected rest, the focus timer pauses but Windows app/site rules and phone monitoring remain active. The rest panel covers the StudyLock focus window only; it has no games or free-use unlock path. Spotify desktop is the one temporary app exception.
- Optional protected final rest before the focus session unlocks. Flowtime uses a recommended rest length based on focused time.
- Session persistence and sign-in resume.

## Daily goals and accountability

When StudyLock opens, it asks for today's 1–5 priorities if no plan has been saved for that date. Each task can be checked off on the Home dashboard; completed tasks turn sage green and keep a completion timestamp. The dashboard shows today's focused minutes, session count, task completion, and the current week's focus total.

The **Daily plan** page lets you choose weekly study days and a 24-hour start/end window. While StudyLock remains open or minimised in the notification area, it checks those times and prompts for the daily plan or end-of-day review. If it was closed at the end of the day, an unfinished previous-day review is shown the next time the app opens. These reminders do not launch a focus lock automatically.

The daily check-in includes an optional accountability partner and the prompt **“If I don't complete a task, I will…”**. This is saved locally; StudyLock does not automatically contact or message the person. The existing **“When I feel the urge to quit”** if-then field remains separate and is still used by the focus session.

The end-of-day review asks what helped or got in the way and asks for tomorrow's first step. Tasks, study-session start/end timestamps, minutes, completion state and reflections are stored locally under `%LOCALAPPDATA%\\StudyLock\\daily_plan.json`.

## Protected short breaks and Spotify

Open **Home → Breaks & recovery** or select **Focus** in the left sidebar. Under **Breaks & recovery**, enable **Enable automatic protected short rests**, set **Focus minutes between short rests** (default 30) and **Short protected rest** (default 5). The optional final protected rest is configured immediately below (default 8 minutes). For a 60-minute countdown, the expected sequence is 30 minutes of focus, 5 minutes of protected rest, then the remaining 30 minutes of focus, followed by the final rest before unlocking. The focus screen also displays a live **NEXT PROTECTED REST IN** countdown while short rests are enabled.

The rest screen is a protected panel inside the normal maximised focus window. It pauses the focus countdown, but keeps the site's proxy/host rules, app allowlist/process watcher and phone monitoring active. Short rests are game-free. The optional final rest offers Snake and Aim Rush. Games close at the rest deadline. If the focus window was hidden in the tray, the rest temporarily brings it forward and hides it again when the short rest ends. The user can return to focus early; otherwise the rest ends automatically.

The **Parking Lot** is opened with the focus-window header button or **Ctrl+J**. The shortcut is global while the session is running, including while you are in an allowed app or StudyLock is hidden in the tray. The independent Parking Lot window remains open after **Save thought**, shows recently saved items, and displays an explicit save confirmation. Use **Done**, **Esc**, or the window close button to dismiss it.

**Spotify:** choose **Open Spotify** on the protected-rest screen. StudyLock asks Windows to open the native Spotify desktop app through its registered URI (without launching CMD or PowerShell). A second click tries the Microsoft Store route first. If neither method works and your app rules allow a supported browser, StudyLock tries the web player. During rest, Spotify's delivery domains are temporarily added to the local strict allowlist, then removed when focus resumes. The app allowlist temporarily permits `Spotify.exe` only if the user has not explicitly blocked it.

At rest end, StudyLock attempts to pause only a playing native Spotify media session and waits for the Windows result. Other media apps are not paused. Spotify Web Player is identified as browser media and cannot safely be paused without also affecting unrelated browser tabs; it may need manual pause. The separate **Pause currently playing media when a block starts** option still pauses any active Windows media at focus start, if enabled.

## Memory & review planner

When a completed session saves an active-recall note, StudyLock adds the topic to a local review queue. The default self-test intervals are 1, 3, 7 and 14 days. Mark **I recalled it** to progress to the next interval, or **Needs practice** to bring it back the next day. Try to retrieve the concept before opening the note. These are useful defaults, not a universal optimal schedule; adjust based on how difficult retrieval feels.

The product uses self-set goals, concrete if-then plans, progress feedback without shame-based streak loss, active recall and distributed practice. It is designed to support sustainable study habits and learning, not compulsive app use.

Evidence informing these choices:
- [The science of effective learning with spacing and retrieval practice — Nature Reviews Psychology (2022)](https://www.nature.com/articles/s44159-022-00089-1)
- [The Distributed Practice Effect on Classroom Learning — meta-analytic review (2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12189222/)
- [Implementation intentions: meta-analysis of 642 tests (2024)](https://doi.org/10.1080/10463283.2024.2334563)
- [Self-determination-theory interventions in education — systematic review and meta-analysis (2024)](https://doi.org/10.1016/j.lmot.2024.102015)
- [Digital behavior-change intervention designs for habit formation — systematic review (2024)](https://www.jmir.org/2024/1/e54375/)

</details>

## What the protection layers can and cannot do

StudyLock aims to create meaningful friction and enforce the rules it can control. It is not kernel-level software and should not be described as tamper-proof.

| Layer | Purpose | Limitation |
|---|---|---|
| Windows process watcher | Closes configured distracting processes | An administrator can stop or bypass user-mode monitoring |
| Windows focus overlay and hotkey suppression | Keeps the session visible and discourages early exit | Not a secure Windows kiosk |
| Hosts file | Redirects configured domains | Administrators, VPNs and alternate network paths can bypass it |
| Adult DNS | Applies DNS filtering to known adapters | DoH, VPNs and other DNS paths may bypass it |
| Local proxy | Filters supported proxy-aware traffic | Apps that ignore the system proxy may not be filtered; HTTPS paths are not decrypted |
| QR browser companion | Detects tab visibility and connection loss | Cannot lock the mobile operating system |
| Android native companion | Detects app changes and pickup-like movement and alerts the user | Requires permissions and a running foreground service; it does not make the phone kiosk-locked |

## Recovery and safety

**After a crash or shutdown** · Reopening an interrupted session offers **Yes** to end it and attempt network recovery without a phone, or **No** to resume. If you resume, keep both devices on the same Wi-Fi. The running Android companion automatically reconnects to the saved session, even when the PC receives a new local IP (with the updated APK and LAN discovery available). No second QR scan or Chrome is normally needed. For a legacy session or a network that blocks discovery, use **Phone QR → Refresh QR** on Windows and **Reconnect PC manually** in the running Android app. The phone timer does not reset. Use Emergency Restore if the window is inaccessible.

StudyLock flushes new recovery records to disk before applying the corresponding restrictions. It refuses to re-enable its local proxy if the original proxy backup is missing or invalid. The Windows installer test simulates a process crash with network blocking off. It does not verify recovery from physical power loss.

Use the normal end-session flow whenever possible. StudyLock saves proxy and DNS backups under:

`%LOCALAPPDATA%\StudyLock`

**Do not delete that folder while StudyLock may have changed network settings.** The backup files may be needed to restore the previous proxy and DNS configuration after a crash or forced shutdown.

The hosts-file entries are scoped between:

`# BEGIN STUDYLOCK`

and

`# END STUDYLOCK`

Unrelated hosts-file entries are not part of the StudyLock block.

If StudyLock crashes and networking or website access appears restricted, use the bundled **StudyLock Emergency Restore** utility. After installing StudyLock, find it in the Windows Start menu or under `Recovery` inside the StudyLock installation folder. The utility restores saved proxy and IPv4 DNS settings, removes only the marked StudyLock hosts block, and keeps backups when restoration or verification fails. It does not reset Winsock or replace DNS with a public resolver. A copy of the recovery scripts and instructions is also included in the portable Windows ZIP.

**Reddit returns NXDOMAIN outside a session?** Older builds used CleanBrowsing Family DNS (185.228.168.168 / 185.228.169.168), which blocks mixed-content sites. The newer Adult tier uses 185.228.168.10 / 185.228.169.11 instead. End the session and run Emergency Restore. If the original DNS backup is missing, the utility detects an exact static StudyLock resolver pair and asks whether to reset IPv4 DNS to automatic on that specific adapter. Type `RESET` only if you know your prior DNS was automatic; otherwise keep your settings and consult your original DNS configuration. IPv6 and unrelated static DNS are not reset. Reopen your browser and run `nslookup www.reddit.com` to verify. See [CleanBrowsing filter details](https://cleanbrowsing.org/filters/).

Use the **Recovery** button on the dashboard to find these instructions offline. If an old DNS or proxy backup remains after an interrupted session, resolve it before starting a new one.

## Help improve StudyLock

[Report a reproducible problem](https://github.com/pratiksolanki8080-commits/StudyLock/issues/new/choose) · [Contribute](CONTRIBUTING.md) · [Review privacy](PRIVACY.md)

If StudyLock helped you finish a study block, a GitHub star helps others discover it.

<details>
<summary>Developer setup and local tests</summary>

## Development

Python 3.10 or newer is required. Install application dependencies with:

```powershell
py -m pip install -r requirements.txt
py studylock.py
```

For development, the legacy configuration window remains available with:

```powershell
py studylock.py --legacy-ui
```

The normal end-user workflow is the packaged Windows installer above. CI checks Python compilation, imports and regression tests. Separate GitHub Actions workflows build the Windows desktop package and Android APK.

For a safe preview, run `py studylock.py --demo`. See the [contribution guide](CONTRIBUTING.md) for tests and release checks.

</details>

---

**StudyLock** · Built for focused work.
