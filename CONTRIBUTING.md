# Contributing to StudyLock

Start with a small, reproducible problem. Include your operating system and the session mode. If your report concerns a privacy issue, avoid posting personal data or pairing details.

## Run locally

Use Python 3.12. Install dependencies and launch a disposable preview.

```powershell
py -m pip install -r requirements.txt pytest PyYAML
py studylock.py --demo
py -m pytest -q
py -m unittest discover -s tests
py tools/smoke_dashboard.py
```

The smoke test needs a graphical display. It exercises navigation and session configuration without running the blocking engine. To refresh the screenshot set on an interactive desktop, run `py tools/capture_screenshots.py`. Inspect the resulting files before committing. Hide notifications and other windows before capture.

## Release checks

1. Align the version in the Python package, installer, Android app and release inputs. Increment Android versionCode.
2. Test demo startup, a short session, offline phone fallback, Spotify and automatic final-rest game closure on Windows. Test a real Android phone for screen-off pickup, reconnect and alerts.
3. Exercise recovery in a disposable Windows VM with both DHCP and static DNS. Compare the original proxy, DNS and unrelated hosts lines after normal exit, cancellation and an interrupted startup. Never attach private snapshots to a report.
4. Push a version tag or run the release workflow for the intended commit. Review the installer, standalone EXE, portable ZIP, APK and SHA256SUMS.txt.

Android release signing uses the four [Android secrets](android/README.md). Windows signing supports an exportable code-signing certificate via GitHub Actions secrets WINDOWS_PFX_BASE64 and WINDOWS_PFX_PASSWORD. Both Windows inputs must be supplied together. The executable is signed before packaging and the installer afterwards. A configured signing or timestamp error fails the build. Absent credentials produce unsigned Windows files and a debug-signed Android fallback. Never commit signing material.

Keep changes to the recovery path covered by isolated tests. No test should alter real adapters, the system proxy, startup registration or the real hosts file.
