STUDYLOCK EMERGENCY RESTORE
===========================

Use this if StudyLock crashes and Windows networking or website access appears
restricted.

How to run
----------
1. Close any StudyLock windows if they still respond.
2. Double-click Run-StudyLock-Emergency-Restore.bat.
3. Approve the administrator (UAC) prompt when Windows asks.
4. Read the on-screen status. A log is also written to:
   %LOCALAPPDATA%\StudyLock\emergency-restore.log

What it restores
----------------
- Proxy settings only when a StudyLock proxy backup file is present and valid
- DNS settings only from a StudyLock DNS snapshot (adapters StudyLock recorded)
- Removes a StudyLock-marked block from the Windows hosts file when markers match
- Removes StudyLock auto-resume/watchdog tasks, friction markers, and cancels the stale session only
  after the steps above succeed

What it does not do
-------------------
- It never invents network settings
- It does not wipe your whole hosts file
- It does not change adapters StudyLock never recorded
- If a backup looks incomplete or invalid, that backup is left alone and a warning is shown

If recovery is incomplete
-------------------------
Keep the files under %LOCALAPPDATA%\StudyLock and re-run after fixing the reported issue.
You can also run the portable recovery tools from the release zip if this copy is damaged.
