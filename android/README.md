# StudyLock Android companion

This is the native Android accountability companion for a Windows StudyLock session. It is built by the **Android companion APK** GitHub Actions workflow and is distributed as a direct APK download from GitHub Releases.

## Install and pair

1. Download **StudyLock-Android.apk** from the [latest StudyLock release](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest).
2. Install it on an Android 8.0 (API 26) or newer phone.
3. Open StudyLock and grant Usage Access and notification permission.
4. For reliable background monitoring, set battery use to **Unrestricted** / **Don't optimise**, where your manufacturer provides that setting.
5. Start a Windows focus session with the QR phone companion enabled.
6. Scan the Windows QR code, open the pairing page, and tap **Open Android companion**.
7. In the APK, tap **Start phone monitoring** and follow the Android screen-pinning prompt if it appears.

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
