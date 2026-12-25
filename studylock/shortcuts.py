"""Plan browser and site edits without changing any widgets or network settings."""
from dataclasses import dataclass
import ntpath

from studylock.network import study_service_hosts

BROWSERS = {
    "Brave": ("brave.exe", "brave_proxy.exe"),
    "Chrome": ("chrome.exe", "chrome_proxy.exe"),
    "Microsoft Edge": ("msedge.exe", "msedge_proxy.exe"),
    "Firefox": ("firefox.exe",),
    "Opera": ("opera.exe",),
    "Vivaldi": ("vivaldi.exe",),
    "Website only": (),
}
SITES = {
    "YouTube": ("youtube.com", "youtu.be"),
    "Gemini": ("gemini.google.com",),
    "ChatGPT": ("chatgpt.com",),
    "Wikipedia": ("wikipedia.org",),
    "GitHub": ("github.com",),
    "Khan Academy": ("khanacademy.org",),
}


def domain(raw):
    value = raw.strip().lower().removeprefix("https://").removeprefix("http://")
    return value.split("/")[0].split(":")[0].removeprefix("www.")


def _app(line):
    return ntpath.basename(line.strip().strip('"')).lower().removesuffix(".exe")


def _rules(value):
    return [s.strip() for s in value.splitlines() if s.strip() and not s.strip().startswith("#")]


@dataclass
class Plan:
    updates: dict[str, str]
    changes: list[str]
    warnings: list[str]


def plan_rules(site, browser, values):
    sites, apps = SITES[site], BROWSERS[browser]
    plan = Plan({}, [], [])
    rejected = {_app(s) for s in _rules(values["blocked_apps"])}
    conflicts = [a for a in apps if _app(a) in rejected]
    if conflicts:
        raise ValueError("Remove from Blocked applications first: " + ", ".join(conflicts))
    for key, additions, normalize, title in (
        ("allowed_apps", apps, _app, "Allow apps"),
        ("allowed_sites", sites, domain, "Allow sites"),
    ):
        existing = {normalize(x) for x in _rules(values[key])}
        new = [x for x in additions if normalize(x) not in existing]
        if new:
            plan.updates[key] = "\n".join([*values[key].splitlines(), *new])
            plan.changes.append(title + ": " + ", ".join(new))
    targets = set(sites) | study_service_hosts(set(sites))
    keep, removed = [], []
    for line in values["custom_blocked_domains"].splitlines():
        if domain(line) in sites:
            removed.append(line.strip())
        else:
            keep.append(line)
    if removed:
        plan.updates["custom_blocked_domains"] = "\n".join(keep)
        plan.changes.append("Remove from Always block: " + ", ".join(removed))
    for line in _rules("\n".join(keep)):
        d = domain(line)
        if d and any(h == d or h.endswith("." + d) or d.endswith("." + h) for h in targets):
            plan.warnings.append("Still blocked: " + d)
    for keyword in _rules(values["blocked_keywords"]):
        if any(keyword.lower() in h for h in targets | {site.lower(), browser.lower()}):
            plan.warnings.append("Blocked keyword: " + keyword)
    if not apps and _rules(values["allowed_apps"]):
        plan.warnings.append("Your browser must already be in Allowed applications.")
    return plan
