<div align="center">

# StudyLock

**Cold Turkey-style study lock for Windows**

Allowlisted websites · allow / block apps · Family DNS · Safe Search  
Black screen · white timer · survives restart

</div>

---

### What’s new (harder focus)

| Feature | How |
|---------|-----|
| **Non-selected sites blocked** | Local **allowlist proxy** — browsers only reach domains you listed |
| **Adult ban (hard)** | Hosts blocklist + **CleanBrowsing Family DNS** + **Safe Search** hosts |
| **Apps like Cold Turkey** | Allowed list kept; **Always block** list + non-allowed apps terminated |
| **UI** | Dark, simple setup (duration chips, two app columns, protection toggles) |
| **Restart** | Session file + Startup resume until timer ends |

---

### Run on your laptop

```bash
git clone https://github.com/pratiksolanki8080-commits/StudyLock
cd StudyLock
pip install -r requirements.txt
```

**Right-click PowerShell → Run as administrator**, then:

```bash
python studylock.py
```

1. Pick duration (1h / 3h / 6h / 12h / 1 day or custom)  
2. List **allowed websites** (only these work through the proxy)  
3. **Allowed apps** vs **Always block** apps  
4. Keep toggles on: adult ban, Family DNS, Safe Search, allowlist proxy  
5. Optional emergency password → **Start study block**

Black fullscreen + large white countdown. Non-allowed apps get closed. Sites not on your list get **403 / fail to connect**.

---

### Layers of blocking

1. **Allowlist proxy** (127.0.0.1) — primary “only these sites” control  
2. **Hosts** — adult list + major distractors + Safe Search redirects  
3. **Family DNS** — CleanBrowsing Family on network adapters  
4. **Process watcher** — terminates blocked / non-allowed apps  
5. **Overlay + hotkey suppress** — focus UI

---

### Honest limits

Safe Mode, another admin user, or manually undoing proxy/DNS/hosts can still bypass.  
Some apps ignore system proxy (rare). Family DNS needs admin.

This is a **strong self-control tool**, not enterprise MDM.

---

### Stuck?

Safe Mode → delete `%LOCALAPPDATA%\StudyLock`  
Reset DNS: `netsh interface ip set dns name="Wi-Fi" dhcp`  
Turn off proxy: Settings → Network → Proxy → off  
Remove StudyLock block from `C:\Windows\System32\drivers\etc\hosts`

---

**Pratik Solanki** · Focus tools · Open to internships
