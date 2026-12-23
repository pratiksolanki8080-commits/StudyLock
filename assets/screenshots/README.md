# StudyLock screenshots

Run this command on a Windows desktop with the project dependencies installed:

\`\`\`powershell
py tools\capture_screenshots.py
\`\`\`

The safe demo-mode helper writes these files into this directory:

- \`home-dashboard.png\`
- \`focus-session.png\` (the Focus setup page)
- \`phone-companion.png\`
- \`protection.png\`

The helper uses a temporary local data directory, skips daily prompts and tray startup, and disables session start. It does not apply hosts, DNS, or proxy rules.
