# StudyLock Android companion

StudyLock runs on Android independently or paired to Windows. It is built by the **Android companion APK** GitHub Actions workflow and is distributed as a direct APK download from GitHub Releases.

## Start on Android alone

Tap **Start without PC**. Choose your duration, optional uninstall guard and reminders. Enable the StudyLock app guard in Accessibility for **Study list**, then choose apps and enter allowed sites under Study Reader. Tap **Next** and set your exit password on first use. Existing essential apps remain available. Alerts only does not block apps. Usage Access adds app-switch alerts and is required for PC pairing.

The timer, local Parking Lot, filters and app guard do not need a desktop connection. Live reading and online family checks require internet. Reader blocks unverified pages. Website rules cannot cover other apps’ built-in browsers. Device Admin is optional and removable through Android Settings.

## Install and pair

1. Download **StudyLock-Android.apk** from the [latest StudyLock release](https://github.com/pratiksolanki8080-commits/StudyLock/releases/latest).
2. Install it on an Android 8.0 (API 26) or newer phone.
3. Open StudyLock and grant Usage Access and notification permission.
4. For reliable background monitoring, set battery use to **Unrestricted** / **Don't optimise**, where your manufacturer provides that setting.
5. Tap **Start without PC** and choose a duration to go straight to Study list. For pairing instead, start a Windows focus session with the QR phone companion enabled.
6. Scan the Windows QR code, open the pairing page, and tap **Open Android companion**.
7. Tap **Choose apps or pin screen** and open **Allowed apps**. Search and check the apps you need. Confirm with **Done**.

8. Fill in allowed sites and exceptions if needed. Tap **Next**. On first use, set and repeat a unique exit password (6–128 characters). Later sessions reuse it. Choose **Change saved exit password** before starting and verify the old password to change it.

### Optional uninstall guard

In **Choose apps or pin screen**, turn on **Uninstall guard · this session** before starting Study list or Pin mode. Approve the Android Device Admin prompt if you want the extra step. Declining it leaves the session running with the guard off. Alerts only does not use admin. Unsupported phones may disable the switch.

Android normally requires deactivating a device administrator before uninstalling it. StudyLock requests no admin policies (no wipe, password change or screen lock). Check the active session panel for the actual status. Tap **Uninstall guard on · turn off** at any time. StudyLock requests deactivation after a normal end, offline expiry or password exit. Android may take a moment.

**Recovery:** If the process was stopped or the timer cannot finish, search Android Settings for **Device admin apps**, choose **StudyLock uninstall guard** and deactivate. This also works before uninstalling or updating a debug build. Do not rely on this feature to prevent force-stop or removal by the device owner.

### Offline protection

Start **Study list** with the Accessibility app guard enabled. A browser tab and Alerts only cannot block apps. Study list remembers allowed apps, allowed websites and blocked paths across sessions. Clearing app storage or uninstalling removes these settings.

- **Start without PC** needs no QR or local network. Choose 5–240 minutes. Flowtime and offline fallback also use this local duration.
- For a paired countdown, check the time shown in the picker. The phone takes the remaining duration at pairing and starts its own timer when you confirm. The timer uses Android elapsed time, including sleep.
- PC shutdown, early exit, disconnection, pauses, extensions and reconnection cannot move that deadline. A Windows end signal detaches the phone. The two timers can finish at different times. If Windows still requires monitoring, pair again or use the Windows recovery options.
- Study list and Pin mode end locally on expiry or password exit. Android still controls unpinning, force-stop, uninstall and Accessibility. Phone reboot invalidates elapsed time and clears the session on the next check.

**Quick check:** Pair a five-minute countdown, allow Calculator and wait for PC connected. Shut the laptop down. After ten seconds verify that Calculator opens, an unlisted app returns Home and the timer still counts down. Confirm offline expiry, then repeat with an early password exit.

### Strict Study list

Use **Unlock with password** to end early, even if the PC connection drops. A study partner can set the password for you with your consent. A PC end signal leaves the independent phone timer running. The active copy is cleared at session end. A separate salted verifier stays on this phone for future sessions. Keep the password available for early exit. The phone owner can still disable Accessibility, disconnect the VPN or stop the app in Android Settings. The Windows timer may pause.

| What you want | Allowed websites | Blocked pages | Exact pages only |
|---|---|---|---|
| No reading | Empty | Empty | Off |
| All of Internet Archive except one item | archive.org | archive.org/details/example | Off |
| Only one lesson | archive.org/details/lesson | Empty | On |

Replace example names with the actual addresses. A blocked path also excludes child paths and ignores fragments and extra query parameters. A block containing a query requires its query fields. The reader checks redirects, uses exact hosts and treats alternate URLs as separate addresses. Exact mode requires matching query fields and can reject redirects. If a page has other aliases or download hosts, allow only the lesson URLs you need.

### Essentials and Gemini

Recognized Phone, Messages, Gmail, Calculator, Calendar and Clock apps are checked and locked in Study list. Detection uses default handlers, known package names and system app categories. Check the list for manufacturer-specific versions. Choosing Gemini includes its Google host, so Google Search also becomes available. For a narrower session leave Gemini and Google unchecked.

**Pause internet for unlisted apps** creates a local VPN for unlisted launcher apps at session start. Selected apps keep internet unless you also turn on **Also pause selected study apps**. That extra pause stops Gemini and sync in other selected apps. Essentials, system controls and StudyLock are exempt. No packets are forwarded. Leave both off if you use another VPN. Other profiles and later installs are outside its scope.

### Block Reels and Shorts

Allow YouTube or Instagram if needed. Switch on **Block Reels & Shorts** and grant the separate **StudyLock · Shorts and Reels** Accessibility service. It uses screen access to find visible player controls by ID and goes back on detection. Only use it if comfortable with this permission. The original app guard still works without it. Direct Shorts and Reels paths are also filtered in Reader. App updates, embedded video or alternate players may evade detection. Leave both apps unselected for stricter blocking.

### Choose a mode

- **Study list** keeps your selected apps usable. Enable the optional StudyLock app guard in Android Accessibility, return, search for trusted apps and check their names. Home, Settings, the active keyboard and essential phone controls remain available. Unlisted launchable apps are sent Home when detected. Android may delay or miss events, especially in split screen, and some devices restrict sideloaded accessibility services.
- **Pin StudyLock** asks Android to keep StudyLock on screen. Set an exit password once and confirm the Android prompt. If the panel says Screen not pinned, enable App pinning in Android Settings and tap Retry. Switching to essentials requires leaving pinning. Android controls unpinning and uninstall.
- **Alerts only** keeps the PC reminders without pinning or redirecting apps.

For a calculator or note-taking session, turn off **Alert on screen-off movement** so picking up the phone to study does not trigger a movement alert. Review the saved choices each time. The Windows alarm configuration still applies.

### Study Reader and shortcuts

In Study list, enter up to 20 HTTPS bookmarks, one per line. Try **en.wikipedia.org/wiki/Physics**. Each entry allows its exact host, including other pages there. Add other subdomains separately. Open a **Read** shortcut in StudyLock to see text and approved links. The reader checks each redirect, skips embedded resources and accepts HTML up to 3 MB. Videos, sign-ins, PDFs and JavaScript apps need another workflow. General browsers detected by Android are excluded from the picker. This filter covers the reader only. An approved app may have its own browser, downloads or unrestricted networking.

Use **Park a thought on PC** to send a short note over the paired Wi-Fi connection. Use **Unlock with password** to end Study list early. Your PC timer may pause.

### Device checks before release

1. Try a calculator and an unlisted browser. Verify only the latter redirects and increments the attempt counter.
2. Check the reader with approved and unlisted links, cross-host redirects and a screen rotation.
3. Test dialer, keyboard, Home, Settings and the exit button. Revoke the guard and check the disconnected status.
4. Check a wrong password, correct password and continued protection on early Windows completion. Verify a later alerts-only session does not enforce the saved list.
5. Check Internet Archive path exclusions with tracking parameters. Test exact pages and verify different hosts stay blocked.
6. Test VPN consent denial and revocation, IPv4 and IPv6 blocking in a selected browser-capable app, continued PC sync and reader access. Confirm normal app networking returns on session end.

7. Check locked essential rows, launch Gemini with the extra pause off and try Google Search. Confirm a regular YouTube lesson and Instagram messages stay accessible. Test both video feeds, then disable the feature and try again.
8. Decline the Android pin prompt, retry and confirm. Verify password exit and normal PC completion release the pin.

Paired mode needs the same Wi-Fi/LAN for live status. The phone controls its own deadline.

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

## Optional adult-site filtering

- **Adult site filter → Block in Study Reader** on the home screen (Android 8+). Only approved hosts are checked. Each navigation checks the host and new redirect hosts with Cloudflare Families, including sites you explicitly allowed. If verification fails, the reader keeps the page closed. There is no background scanning or downloaded domain database.
- **Set up for the whole phone** (Android 9+). Note your previous setting, tap **Copy & open settings**, search for **Private DNS**, select provider hostname, paste `family.cloudflare-dns.com` and save. This remains active beyond a session. Restore the old setting if connectivity fails or to disable it.
- To test, try [Cloudflare's harmless test domain](https://nudity.testcategory.com/) and an ordinary approved article separately. For a reader-only test, leave Android DNS unchanged and add both addresses to the Study list. With filtering on, expect the filter message only for the test domain.

[Cloudflare Families](https://developers.cloudflare.com/1.1.1.1/setup/android/) filters known adult and malware domains. It can miss new sites, misclassify domains or allow mixed-content platforms. Apps using their own DNS or VPN may bypass system DNS. Use exact pages and **Also pause selected study apps** for tighter study sessions. Neither filter inspects page content.

### Reconnecting after a PC restart

Before starting monitoring, the companion checks the pasted or scanned link with the PC. An expired link cannot start monitoring or request device admin.

- After a laptop shutdown, resume the existing Windows session (choose **No — Resume studying** on the recovery prompt). The phone keeps its local timer and retries the saved connection in the background. No Chrome or new QR scan is required.
- If the PC IP changes, the updated APK searches the same Wi-Fi network using a session-authenticated UDP request on port 17891. Discovery does not broadcast the QR token. Both devices need to be on a LAN that permits peer connections; internet access itself is not required.
- If automatic discovery is unavailable or the session was created by an older Windows build, open **Phone QR → Refresh QR** on Windows and **Reconnect PC manually** in the active Android session. Enter the displayed link directly in StudyLock. Reconnecting does not restart or shorten its local timer, change its study list, or clear the password.
- An explicitly ended Windows session detaches the phone. A new Windows session has a new secret. Phone-only sessions do not search for PCs.

The phone remains independently timed; if it finishes before Windows, the PC may still require monitoring or the normal offline/recovery option.
