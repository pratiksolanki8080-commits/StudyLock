<div align="center">

# StudyLock

**Study session lock for Windows**

Pick a duration · allow only the apps and sites you need · black screen + white timer  
Everything else stays out of the way until time is up.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%2F11-blue.svg)]()

</div>

---

### What you get

1. **Simple setup** — choose 1h / 3h / 6h / 1 day or custom minutes  
2. **Allowed apps** — list the programs you need (e.g. Notion, VS Code, calculator)  
3. **Allowed websites** — only those domains work in Chrome / Edge / Brave / Firefox  
4. **Ban adult content** — one toggle adds a large adult-domain blocklist  
5. **Black minimalist lock** — full-screen black background, large **white** countdown  
6. **Survives restart** — end time is saved; after reboot the lock returns for the remaining time  
7. **Optional emergency password** — set at start, or timer-only unlock

---

### How to run (your laptop)

**Requirements:** Windows 10/11, Python 3.10+

```bash
git clone https://github.com/pratiksolanki8080-commits/StudyLock
cd StudyLock
pip install -r requirements.txt
python studylock.py
```

1. Pick duration  
2. Add allowed app names (process names like `Code.exe`, `Notion.exe`)  
3. Add allowed websites (e.g. `wikipedia.org`, `github.com`)  
4. Optionally turn **Ban adult content** ON  
5. Optionally set emergency password  
6. Click **Start study session**

Website blocking uses the Windows **hosts** file and needs **Run as administrator** once when you start a session that blocks sites.

---

### Honest limits

No normal desktop app can promise *zero* bypass on Windows:

- Safe Mode / recovery can remove the session or hosts rules  
- Another admin account can undo changes  
- Kernel-level or MDM lock-down is a different product class

StudyLock is built to stop **casual** escape (other apps, random sites, “just restart and it’s gone”).  
It is a **strong self-focus tool**, not parental-control firmware.

---

### How blocking works

| Layer | Method |
|-------|--------|
| UI | Full-screen black overlay + white timer, topmost |
| Shortcuts | Best-effort block of Alt+Tab, Win keys, etc. |
| Apps | Watches processes; non-allowed apps are minimized when possible |
| Websites | Allowed domains stay reachable; others redirected via hosts (admin) |
| Adult | Extra blocklist merged when toggle is on |
| Reboot | `%LOCALAPPDATA%\\StudyLock\\session.json` + Startup resume |

---

### Built by

**Pratik Solanki** · Focus tools · Agent infrastructure · Open to internships

Related: [HardLock](https://github.com/pratiksolanki8080-commits/HardLock)

---

<div align="center">

**Choose the work. Lock the rest. Finish the block.**

</div>
