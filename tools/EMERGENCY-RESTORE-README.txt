STUDYLOCK EMERGENCY RESTORE
===========================

Use this if StudyLock crashes and Windows networking or website access appears
restricted.

1. Keep both files in the same folder.
2. Double-click Run-StudyLock-Emergency-Restore.bat.
3. Approve the Windows administrator prompt.
4. Read the result. A log is written to:
   %LOCALAPPDATA%\StudyLock\emergency-restore.log

Safety behaviour:
- Restores the proxy only from a valid StudyLock snapshot. Without a snapshot,
  it disables only the exact StudyLock proxy endpoint (127.0.0.1:17890).
- Restores and verifies IPv4 DNS from a valid version-2 StudyLock snapshot
  (or an older snapshot with explicit static DNS). IPv6 is untouched.
- Without a backup it detects exact static CleanBrowsing pairs used by StudyLock.
  It asks before resetting IPv4 DNS on each matching adapter. Type RESET only
  if your previous DNS was automatic. Otherwise press Enter to keep it.
  It never automatically changes unrelated DNS settings.
- Removes only a balanced # BEGIN STUDYLOCK / # END STUDYLOCK hosts-file block.
  It preserves unrelated hosts entries and saves a timestamped copy first.
- Removes StudyLock auto-resume launchers and cancels the stale session only
  after all restoration steps finish without errors.
- Keeps a backup if the associated restoration fails.

This utility does not reset Winsock, change Wi-Fi settings, or replace DNS with
a public resolver. It is a recovery aid, not a substitute for testing the app
on the target Windows PC.
