# StudyLock Android companion

This is a native Android accountability companion for the Windows StudyLock session. It is a separate APK, built by the **Android companion APK** GitHub Actions workflow.

## Pairing

1. Install `app-debug.apk` on your Android phone.
2. Open StudyLock and grant Usage Access.
3. Allow notifications when Android asks.
4. Start a PC focus session with the QR phone companion enabled.
5. Scan the PC's QR code with the phone camera and open the companion page.
6. Tap **Open Android companion** in that page.
7. Tap **Start phone monitoring** in the APK.

The app uses the local session URL and its random token to communicate with the PC over the same Wi-Fi/LAN. The PC remains the authoritative timer.

## What it monitors

- Foreground app changes through Android Usage Access.
- Accelerometer movement while the phone screen is off.
- The browser/native-app heartbeat to the PC.
- A repeated voice reminder and escalating vibration while the distraction alarm is active.

The alarm repeats until the companion app returns to the foreground. The two default voice lines and the repeat interval are supplied by the desktop session settings.

## Android permission and OS behaviour

The app runs a user-started foreground service with a persistent notification. The special-use foreground service type is declared because the service provides user-visible focus-session monitoring and alerting.

The app can ask Android to pin its Activity. Screen pinning makes app switching less convenient, but the owner can exit it using the phone's configured system gesture. When the PC reports the focus session ended, the companion asks Android to release the pin.

It needs:
- **Usage Access** to identify the foreground application.
- **Notifications** to show monitoring status.
- **Vibration** for tactile reminders.
- **Internet** to send the session heartbeat to the paired PC.

Manufacturer battery optimisers may still stop background work. The user can stop the service from the app or Android settings.

## Important limitation

This app is not a kiosk, Device Owner app or Mobile Device Management controller. An ordinary install cannot stop the owner from opening Settings, disabling permissions, force-stopping the app, rebooting or uninstalling it. It detects/discourages phone use and can pause the PC timer; it does not guarantee a phone cannot be used.

Do not promise a full app lock unless a separate Android Enterprise/device-owner provisioning flow is implemented and tested on a wiped/test device.

## Build

The GitHub Actions workflow uses Java 17 and Gradle 8.9:

```bash
cd android
gradle --no-daemon :app:assembleDebug
```

The APK is produced at `app/build/outputs/apk/debug/app-debug.apk`.
