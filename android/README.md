# StudyLock Android companion

This is the native Android accountability companion for a Windows StudyLock session. It is built by the **Android companion APK** GitHub Actions workflow and is distributed as a direct APK download from GitHub Releases.

## Install and pair

1. Download **StudyLock-Android.apk** from the [latest StudyLock release](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest).
2. Install it on an Android 8.0 (API 26) or newer phone.
3. Open StudyLock and grant Usage Access and notification permission.
4. For reliable background monitoring, set battery use to **Unrestricted** / **Don't optimise**, where your manufacturer provides that setting.
5. Start a Windows focus session with the QR phone companion enabled.
6. Scan the Windows QR code, open the pairing page, and tap **Open Android companion**.
7. Tap **Choose apps & start** and review the session before tapping **Start**.

### Choose a mode (1.3 preview)

- **Study list** keeps your selected apps usable. Enable the optional StudyLock app guard in Android Accessibility, return, search for trusted apps and check their names. Home, Settings, the active keyboard and essential phone controls remain available. Unlisted launchable apps are sent Home when detected. Android may delay or miss events, especially in split screen, and some devices restrict sideloaded accessibility services.
- **Pin StudyLock** asks Android to keep StudyLock on screen. Use this when the phone should stay put.
- **Alerts only** keeps the PC reminders without pinning or redirecting apps.

For a calculator or note-taking session, turn off **Report movement while screen is off** so picking up the phone to study does not trigger a movement alert. Review the saved choices each time. The Windows alarm configuration still applies.

### Study Reader and shortcuts

In Study list, enter up to 20 HTTPS bookmarks, one per line. Try **en.wikipedia.org/wiki/Physics**. Each entry allows its exact host, including other pages there. Add other subdomains separately. Open a **Read** shortcut in StudyLock to see text and approved links. The reader checks each redirect, skips embedded resources and accepts HTML up to 3 MB. Videos, sign-ins, PDFs and JavaScript apps need another workflow. General browsers detected by Android are excluded from the picker. This filter covers the reader only. An approved app may have its own browser, downloads or unrestricted networking.

Use **Park a thought on PC** to send a short note over the paired Wi-Fi connection. **End phone monitoring** stops the phone guard even if your PC disconnects. Your PC timer may pause.

### Device checks before release

1. Try a calculator and an unlisted browser. Verify only the latter redirects and increments the attempt counter.
2. Check the reader with approved and unlisted links, cross-host redirects and a screen rotation.
3. Test dialer, keyboard, Home, Settings and the exit button. Revoke the guard and check the disconnected status.
4. End from Windows, then repeat while offline using the phone exit. Verify a later alerts-only session does not enforce the saved list.

The PC and phone should be connected to the same Wi-Fi/LAN. The PC remains the authoritative timer.

## What it monitors

- Foreground app changes through Android Usage Access.
- Accelerometer movement while the phone screen is off.
- The browser/native-app heartbeat to the PC.
- Repeated voice reminders and escalating vibration while a distraction alert is active.

A configured phone distraction can pause the Windows timer. Pickup detection is motion-based and may miss gentle handling or react to other movement.

## Permissions and Android behaviour

The app runs a user-started foreground service with a persistent notification. The special-use foreground service type is declared because the service provides user-visible focus-session monitoring and alerting.

It needs:
- **Usage Access** to identify the foreground application.
- **Notifications** to show monitoring status.
- **Vibration** for tactile reminders.
- **Internet** to send the session heartbeat to the paired PC.

The app can ask Android to pin its Activity. Screen pinning makes app switching less convenient, but the device owner can exit it using the phone's configured system gesture. The owner can also open Settings, revoke permissions, force-stop, or uninstall the companion. Manufacturer battery optimisers may stop background work.

This app is not a kiosk, Device Owner app, or Mobile Device Management controller. Do not describe ordinary screen pinning as an unbreakable phone lock.

## APK signing

Pull requests and ordinary branch builds use debug signing. Version tags and manual builds use release signing when all four GitHub Actions secrets are configured:

- `ANDROID_KEYSTORE_BASE64` — base64-encoded Java keystore file.
- `ANDROID_KEYSTORE_PASSWORD` — keystore password.
- `ANDROID_KEY_ALIAS` — key alias.
- `ANDROID_KEY_PASSWORD` — private-key password.

Store the keystore securely and back it up. Reuse the same signing key for future releases so users can install updates without uninstalling the previous APK.

If no signing secrets are set, the workflow intentionally falls back to the Gradle debug APK. That APK is installable, but a later debug build signed with a different runner-generated key may not update an earlier build in place. If only some signing secrets are set, the workflow fails instead of silently falling back.

## Build from source

Requirements: JDK 17 and Gradle 8.9.

```bash
cd android
gradle --no-daemon :app:assembleDebug
```

For a signed release build, set the four environment variables documented above and run:

```bash
gradle --no-daemon :app:assembleRelease
```

The debug APK is generated at `app/build/outputs/apk/debug/app-debug.apk`; the signed release APK is generated at `app/build/outputs/apk/release/app-release.apk`.
