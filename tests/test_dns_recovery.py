"""Simulated Windows adapter tests; never change the test machine's DNS."""
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from studylock import network


class WindowsDNS:
    def __init__(self):
        self.states = {
            "Wi-Fi": {"mode": "dhcp", "servers": []},
            "Offline Ethernet": {"mode": "static", "servers": ["10.0.0.53", "10.0.0.54"]},
        }
        self.fail_secondary = False
        self.ignore_dhcp = False
        self.flush_count = 0
        self.commands = []

    def capture(self, name):
        state = self.states[name]
        return {"mode": state["mode"], "servers": list(state["servers"])}

    def run(self, args):
        self.commands.append(args)
        if args == ["ipconfig", "/flushdns"]:
            self.flush_count += 1
            return 0, ""
        assert args[:3] == ["netsh", "interface", "ipv4"]
        name = next(arg[5:] for arg in args if arg.startswith("name="))
        if "source=dhcp" in args:
            if not self.ignore_dhcp:
                self.states[name] = {"mode": "dhcp", "servers": []}
        else:
            ip = next(arg[8:] for arg in args if arg.startswith("address="))
            assert "validate=no" in args
            if args[3] == "set":
                self.states[name] = {"mode": "static", "servers": [ip]}
            elif self.fail_secondary and ip == network.ADULT_DNS[1]:
                return 1, "secondary failed"
            else:
                self.states[name]["servers"].append(ip)
        return 0, ""


@pytest.fixture
def win(tmp_path, monkeypatch):
    win = WindowsDNS()
    monkeypatch.setattr(network, "STATE_DIR", tmp_path)
    monkeypatch.setattr(network, "DNS_BACKUP", tmp_path / "dns_backup.json")
    monkeypatch.setattr(network, "_interface_names", lambda: list(win.states))
    monkeypatch.setattr(network, "_capture_adapter_dns", win.capture)
    monkeypatch.setattr(network, "_run", win.run)
    return win


def test_adult_filter_roundtrip_and_recovery_is_idempotent(win):
    before = {name: win.capture(name) for name in win.states}
    assert network.apply_family_dns()[0]
    assert network.ADULT_DNS == ("185.228.168.10", "185.228.169.11")
    assert all(v["servers"] == list(network.ADULT_DNS) for v in win.states.values())
    original = network.DNS_BACKUP.read_bytes()
    assert network.apply_family_dns()[0]  # Resume reuses the original snapshot.
    assert network.DNS_BACKUP.read_bytes() == original
    assert network.restore_dns_to_normal()
    assert win.states == before
    assert not network.DNS_BACKUP.exists()
    commands = list(win.commands)
    assert network.restore_dns_to_normal()
    assert win.commands == commands


def test_failed_secondary_rolls_back_every_adapter(win):
    before = {name: win.capture(name) for name in win.states}
    win.fail_secondary = True
    assert not network.apply_family_dns()[0]
    assert win.states == before
    assert not network.DNS_BACKUP.exists()
    assert win.flush_count


def test_silent_dhcp_failure_retains_snapshot_and_restores_other_adapters(win):
    assert network.apply_family_dns()[0]
    original = network.DNS_BACKUP.read_bytes()
    win.ignore_dhcp = True
    assert not network.restore_dns_to_normal()
    assert win.states["Offline Ethernet"]["servers"] == ["10.0.0.53", "10.0.0.54"]
    assert network.DNS_BACKUP.read_bytes() == original
    win.ignore_dhcp = False
    assert network.restore_dns_to_normal()
    assert win.states["Wi-Fi"]["mode"] == "dhcp"


def test_intentionally_static_legacy_family_pair_preserved(win):
    win.states["Wi-Fi"] = {"mode": "static", "servers": list(network.LEGACY_FAMILY_DNS)}
    assert network.apply_family_dns()[0]
    assert network.restore_dns_to_normal()
    assert win.states["Wi-Fi"]["servers"] == list(network.LEGACY_FAMILY_DNS)


def test_crash_recovery_of_v2_legacy_filter_snapshot(win):
    # Older StudyLock journal, static Family DNS currently installed.
    network.DNS_BACKUP.write_text(json.dumps({
        "version": 2, "interfaces": ["Wi-Fi"], "adapters": {
            "Wi-Fi": {"mode": "dhcp", "servers": []}},
        "family_dns": list(network.LEGACY_FAMILY_DNS),
    }))
    win.states["Wi-Fi"] = {"mode": "static", "servers": list(network.LEGACY_FAMILY_DNS)}
    assert network.restore_dns_to_normal()
    assert win.states["Wi-Fi"]["mode"] == "dhcp"


def test_parse_static_dns_ignores_other_fields():
    sample = """Configuration for interface "Office 1.2.3.4"
    Statically Configured DNS Servers: 185.228.168.168
                                       185.228.169.168
    Register with which suffix: Primary only
"""
    with patch.object(network, "_run", return_value=(0, sample)):
        assert network._capture_adapter_dns("Office 1.2.3.4") == {
            "mode": "static", "servers": list(network.LEGACY_FAMILY_DNS)}
    with patch.object(network, "_run", return_value=(0, "DHCP is enabled")):
        assert network._capture_adapter_dns("Wi-Fi")["mode"] == "unknown"
