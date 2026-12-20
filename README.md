<div align="center">

# StudyLock

**A Windows study timer and focus-lock app with an optional Wi-Fi phone companion**

Block distracting desktop apps and websites, keep a synchronized timer on your phone, and build a study session around focus, recall and recovery.

</div>

---

## Features

### Windows focus lock

- Full-screen study overlay with countdown or Flowtime.
- Session choices: 5-minute warmup, Flowtime, 50 / 90 / 120 / 180 minutes, or a custom duration.
- Block selected Windows processes and optionally use an allowed-app list.
- Website controls combine a local allowlist proxy, hosts-file rules, Safe Search redirects and optional CleanBrowsing Family DNS.
- Optional app/process watcher and keyboard-hotkey suppression.
- Session state and a Windows sign-in resume task help continue a session after a restart. If Windows shuts down while a phone breach has paused the timer, StudyLock accounts for the powered-off interval and waits for the phone to scan the QR code again before continuing.

### Phone Lock — Wi-Fi + QR, no USB required

1. Start a study session with **Enable Phone Lock QR** checked (it is enabled by default).
2. Keep the PC and phone on the same Wi-Fi/LAN.
3. Scan the QR code shown by StudyLock using the phone camera.
4. Open the link in the phone browser and keep the StudyLock page visible.

The phone page mirrors the session timer and sends a heartbeat to the PC. Leaving the page or losing the connection is detected. When **Freeze Windows study timer if phone leaves StudyLock or turns off Wi-Fi** is enabled, the Windows timer pauses until the phone reconnects and the breach is acknowledged.

**USB and ADB are not needed for this QR workflow.** The phone companion is a browser page; it does not install a mobile app or obtain operating-system authority to prevent app switching.

The optional **Hold countdown until phone scans QR** setting waits for pairing before the countdown proceeds. The QR panel also provides a deliberate **Continue without phone** option.

### Optional Android ADB hard-block

The optional ADB checkbox is separate from QR pairing. It can use USB debugging or Android Wireless Debugging to force-stop selected Android packages and temporarily change Do Not Disturb. It requires Android developer/debugging setup and an accessible `adb` executable. Leave it unchecked for the simple Wi-Fi + QR experience.

StudyLock attempts to restore the Android Do Not Disturb mode it read before changing it. ADB can still fail if debugging permission is revoked or the device disconnects.

### Study workflow

- Study audio presets: silence, pink noise, rain, wind and stereo binaural tones (headphones required for binaural presets).
- A 5-minute warmup with the option to continue or switch to Flowtime.
- An urge gate before ending early.
- A Parking Lot for distracting thoughts (Ctrl+J) on Windows; thoughts can also be sent from the phone page.
- Optional 2-minute Active Recall before the completion screen.
- A completion/reward screen and optional rest activities, including meditation and mini-games.

---

## Install

StudyLock is a Windows desktop app. Use Python 3.10 or newer.

1. Clone the repository.
2. Install its Python dependencies.
3. Start StudyLock. Run PowerShell as Administrator when you want hosts-file, DNS or other elevated Windows protections to apply.

```powershell
git clone https://github.com/pratiksolanki8080-commits/StudyLock.git
cd StudyLock
py -m pip install -r requirements.txt
py studylock.py
```

If the `py` launcher is unavailable, use `python` instead.

Administrator permissions are needed for some network-level protections. The app can still run without them, but hosts-file and Family DNS changes may fail or be unavailable. The program asks before continuing when its initial hosts-file update fails.

---

## How the blocking layers work

| Layer | What it does | Important limitation |
|---|---|---|
| Process watcher | Terminates configured blocked processes | Best effort; a user with sufficient Windows permissions can stop or bypass it |
| Windows focus overlay / hotkeys | Keeps the timer prominent and suppresses selected shortcuts | Not a secure Windows kiosk or kernel-level lock |
| Hosts file | Redirects configured domains locally | Can be edited or bypassed by an administrator, VPN or alternate network path |
| Family DNS | Applies CleanBrowsing Family DNS to detected network adapters | DNS-over-HTTPS, VPNs, alternate DNS or network changes may bypass it |
| Local proxy | Applies website allowlist, domain and keyword rules to apps using the Windows user proxy | Some apps ignore the system proxy; HTTPS traffic is encrypted, so URL paths and page content cannot be inspected |
| Phone heartbeat | Detects the companion leaving the browser page or disconnecting | It detects and pauses the PC timer; it does not lock the phone's operating system |

The layers are intended to add friction and support self-control, not to provide enterprise-grade device management or tamper-proof enforcement.

---

## Phone Lock: practical limits and tips

- The phone and PC must be reachable on the same local network. Guest Wi-Fi, router client isolation, firewall policy or a changed LAN address can prevent pairing.
- The companion runs in a mobile browser. Browser backgrounding, power-saving behaviour and network interruptions can affect heartbeat timing.
- Android **App Pinning** or iPhone **Guided Access** can make it harder to leave the browser page, but you must enable those operating-system features yourself. StudyLock only displays guidance; it does not enable them.
- The QR link is a local-network HTTP link protected by a random token. Do not share it with other people on the network. HTTP does not encrypt the traffic against someone able to monitor that LAN.
- Optional ADB is an additional deterrent, not a guarantee. The user can revoke debugging authorization, disconnect the device or stop the ADB connection.

---

## Cleanup and recovery

Use StudyLock's normal session completion or end-session flow whenever possible; it removes StudyLock's hosts-file block and restores proxy and DNS settings from the snapshots it saved before changing them.

**Do not delete `%LOCALAPPDATA%\\StudyLock` while network settings may still be modified.** That folder contains the proxy and DNS backup files used to restore your previous configuration. If StudyLock or Windows stops unexpectedly during a session, keep that folder intact until the previous network settings have been restored.

For the hosts file, StudyLock manages only the section between `# BEGIN STUDYLOCK` and `# END STUDYLOCK` in:

`C:\\Windows\\System32\\drivers\\etc\\hosts`

Do not remove unrelated hosts-file entries.

---

## Development checks

Compile all Python modules from the repository root:

```powershell
Get-ChildItem -Recurse -Filter *.py | Where-Object { $_.FullName -notmatch '[\\/]\.git[\\/]' } | ForEach-Object { py -m py_compile $_.FullName }
```

The GitHub Actions workflow also runs compilation and import smoke checks on pushes and pull requests.

---

**Pratik Solanki** · StudyLock
