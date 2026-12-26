# StudyLock {{VERSION}}

Start on Windows and pair your Android phone if you want pickup reminders.

## What's New

- **Windows DNS reliability hotfix:** StudyLock now uses CleanBrowsing Adult DNS rather than Family DNS, so mixed-content websites such as Reddit are not blocked solely by the DNS tier.
- When a session ends, StudyLock restores and verifies the original IPv4 DNS mode and addresses. Partial DNS application is rolled back, and unsuccessful recovery retains the snapshot.
- Updated Emergency Restore verifies IPv4 restoration without changing IPv6. With no original backup, it offers a targeted reset of known StudyLock DNS pairs only after confirmation.
- The Android APK is unchanged from the public v1.3.3 release, including its signing identity. Existing Android settings can stay in place.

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

The recovery utility restores valid saved StudyLock proxy/IPv4 DNS snapshots and removes only the marked StudyLock hosts-file block. It preserves backups when restoration fails. If no DNS backup exists and it detects an exact static StudyLock DNS pair, type RESET only if your original DNS was automatic. It never changes IPv6 or silently replaces unrelated DNS settings. Reopen your browser and run nslookup www.reddit.com to check recovery.

## Important Limitations

StudyLock is a user-mode focus tool, not a tamper-proof kiosk. Windows administrators can stop or bypass user-mode controls. Android screen pinning is user-exitable, and an ordinary APK cannot prevent its owner from revoking permissions, force-stopping, or uninstalling it. Phone pickup detection is motion-based and may occasionally miss or misinterpret movement. Test on your own devices before relying on a long session.
