# StudyLock privacy guide

StudyLock works without an account. The desktop application has no built-in cloud sync or automatic posting of weekly cards.

## On your PC

StudyLock stores session settings, schedules, goals, reflections, early-exit reasons, parked thoughts, recall notes and statistics under `%LOCALAPPDATA%\StudyLock`. Its daily log keeps up to 2,000 recent sessions. Treat these files as personal data. They are ordinary local files and can be read by people or software with access to your Windows account. The optional emergency password is for self-control. It does not encrypt these files. The dashboard saves a salted PBKDF2 verifier and your app and website lists locally. Changing or removing the password in the dashboard requires your current password.

When the relevant rules are enabled, the desktop app checks process names and foreground window titles. It can close blocked processes. Save work before starting a session. Website features can modify the Windows hosts file, run a local proxy and change IPv4 DNS. Adult DNS sends DNS lookups to CleanBrowsing. Your browser, network provider and external services such as Spotify have their own privacy practices.

## On your phone and Wi-Fi

Local Parking Lot notes are saved in app preferences on this phone. Save an empty note to clear them. Phone pairing is optional. Start without PC skips the pairing server and sends no heartbeats or app reports to Windows. The PC can open a local HTTP server and add a Windows firewall rule for pairing. Use a trusted private network. The QR code includes a session token, saved in the active Windows session record and the paired phone preferences until the session ends. When a connection fails, the phone may send a session-authenticated discovery request on its local Wi-Fi to recover a changed PC address; the token itself is not broadcast. The connection is not encrypted. Keep the code, pairing URL and screenshots of them private.

The Android companion uses Usage Access to detect app changes and motion sensors for pickup-like movement. Monitoring can report alerts and heartbeat status to the PC. The companion can receive timer state, session information, reminders and parked thoughts. Voice alerts may be audible to people nearby. Stop monitoring and revoke Usage Access in Android settings when you no longer need it.

Study list stores selected package names, reading addresses, mode and a session attempt count in app preferences. The optional Accessibility service checks window package names to return unapproved launchable apps Home during monitoring. The app guard does not request screen content access. The separate optional Shorts and Reels service requests screen access to identify player controls by resource ID in YouTube and Instagram. It checks locally during enabled Study list sessions and goes back when it detects a player. It does not collect messages, screenshots or video. You can disable it in Accessibility settings. Usage Access alerts can include the foreground package name on the paired PC. The reader sends HTTPS requests to approved hosts. Avoid saving addresses containing private tokens. Parking Lot notes travel over the same local HTTP connection to the PC.

Study list also remembers blocked page addresses and the exact-page preference. Its exit password is checked on the phone with a salted PBKDF2 verifier. The app clears the active session copy on exit and retains a separate verifier for future sessions on this phone. Changing it requires the current password. Neither the password nor the verifier is sent to Windows. The optional internet pause uses a local Android VPN interface for unlisted launcher apps and optionally selected nonessential apps during the session. No remote VPN server is used. The app neither reads packets from that interface nor forwards them.

## What leaves your device

Saving a card in Statistics creates a PNG at the location you choose. The image shows dates, daily minutes, streak, completed blocks, task counts and phone alert counts. It omits names, task text, websites and notes. A cloud-synced destination may upload the file automatically. You control whether to share it.

## Removing data

End your session and confirm normal connectivity first. If recovery is incomplete, keep the data folder and run Emergency Restore. Once recovery has succeeded and StudyLock has closed, you can remove local history, recall notes and preferences. Separately delete any exported cards. Clear the Android app's storage or uninstall it to remove its local state.

When reporting a bug, leave out backup files, QR codes, passwords, network addresses and personal notes.

The optional Study Reader adult-site filter sends approved hostnames (including redirect hosts) to Cloudflare Families over HTTPS before loading pages. Cloudflare sees your IP address and the queried domains. This check excludes paths, search terms and pairing tokens. Turn it off in the next Study list setup. The separate Android Private DNS shortcut copies the provider name only when tapped. Saving that setting routes system DNS queries to Cloudflare even after StudyLock closes. Restore your previous Android setting to undo it.

## Optional Android uninstall guard

Only for a session you select, StudyLock can ask Android to register a device administrator with an empty policy list. This adds a deactivation step before uninstalling. No device administrator data is sent to Windows. The switch defaults to off. Android Settings → Device admin apps → StudyLock uninstall guard lets you deactivate it at any time, including if the app stops unexpectedly.
