# StudyLock {{VERSION}}

Start on Windows and pair your Android phone if you want pickup reminders.

## What's New

- Set an exit password once per device. Change it with the current password in Windows Protection or Android Study list. Your app and website choices are remembered.
- **Add YouTube in Brave** configures the Windows browser and video domains together. Other Brave windows share the same app permission.
- Improved handling of streamed chat responses and Gemini service connections. Signed-in Gemini and Brave playback still need real-world verification.
- After an interrupted session, choose recovery without a phone or resume and scan a fresh QR. A disconnected phone can continue on its local clock.
- Optional Android **Uninstall guard** adds a Device Admin deactivation step. You can switch it off in StudyLock or Android Settings at any time.

The installer passed a simulated process interruption test with network blocking off. A physical power cut and device-specific Android behaviour remain unverified.

## Signing status

{{WINDOWS_SIGNING}}

{{ANDROID_SIGNING}}

## Which File Should I Download?

| File | Choose this when |
|---|---|
| **[StudyLockSetup.exe](https://github.com/pratiksolanki8080-commits/StudyLock/releases/download/{{VERSION}}/StudyLockSetup.exe)** | Recommended for most Windows users. Installs StudyLock and adds Start-menu and desktop shortcuts. |
| **[StudyLock.exe](https://github.com/pratiksolanki8080-commits/StudyLock/releases/download/{{VERSION}}/StudyLock.exe)** | Run directly without installing. Download the portable ZIP instead if you need the separate recovery scripts. |
| **[StudyLock-Portable-Windows.zip](https://github.com/pratiksolanki8080-commits/StudyLock/releases/download/{{VERSION}}/StudyLock-Portable-Windows.zip)** | You prefer not to install. Extract the ZIP, run StudyLock.exe, and keep the recovery folder beside it. |
| **[StudyLock-Android.apk](https://github.com/pratiksolanki8080-commits/StudyLock/releases/download/{{VERSION}}/StudyLock-Android.apk)** | Install the native companion on Android and pair it with a Windows focus session over the same Wi-Fi network. |

SHA256SUMS.txt contains SHA-256 checksums for the four downloads. Verify the file hashes before installing if you need to check download integrity.

## Quick Install

### Windows

1. Download StudyLockSetup.exe from this release.
2. Run the installer and approve the Windows administrator prompt when asked.
3. Launch StudyLock from the Start menu or desktop shortcut.

### Windows Portable

1. Download and extract StudyLock-Portable-Windows.zip.
2. Keep StudyLock.exe and the recovery folder together.
3. Run StudyLock.exe.

### Android

1. Download StudyLock-Android.apk and install it on your Android phone.
2. Grant Usage Access and notification permission; allow background operation in battery settings if your phone requires it.
3. Start a Windows session with the QR phone companion enabled, scan the code, then start monitoring in the Android app.

The Android APK is signed with the configured release keystore when the repository's Android signing secrets are available. Otherwise, the build uses a debug-signed APK; depending on the signing key used by a later build, Android may require uninstalling the earlier debug build before upgrading.

## Emergency Restore

StudyLock saves supported network snapshots under %LOCALAPPDATA%\StudyLock. **Do not delete this folder while a session may have changed Windows network settings.**

If the app crashes and network access appears restricted, use **StudyLock Emergency Restore** from the Start menu, or open the recovery folder in the portable ZIP. Run Run-StudyLock-Emergency-Restore.bat as administrator and read the result before testing the connection again.

The recovery utility restores only valid saved StudyLock proxy/DNS snapshots and removes only the marked StudyLock hosts-file block. It preserves backups when restoration fails. It does not reset Winsock or replace your DNS settings with a public resolver.

## Important Limitations

StudyLock is a user-mode focus tool, not a tamper-proof kiosk. Windows administrators can stop or bypass user-mode controls. Android screen pinning is user-exitable, and an ordinary APK cannot prevent its owner from revoking permissions, force-stopping, or uninstalling it. Phone pickup detection is motion-based and may occasionally miss or misinterpret movement. Test on your own devices before relying on a long session.
