import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from studylock.overlay import StudyOverlay
import studylock.network as network
from studylock.phone_lock import PhoneLockServer
from studylock.session import adjust_phone_pause_for_resume


class PhoneLockStateTests(unittest.TestCase):
    def make_server(self) -> PhoneLockServer:
        with patch("studylock.phone_lock.get_lan_ip", return_value="127.0.0.1"):
            return PhoneLockServer(
                block_name="Test session",
                mode="flowtime",
                start_unix=100.0,
                end_unix=43_300.0,
            )

    def test_flowtime_start_time_can_be_synced(self) -> None:
        server = self.make_server()
        server.update_session(start_unix=145.5, mode="flowtime", paused=True)

        state = server.snapshot_payload()
        self.assertEqual(state["start_unix"], 145.5)
        self.assertEqual(state["mode"], "flowtime")
        self.assertTrue(state["paused"])

    def test_phone_breach_stays_latched_until_pc_acknowledges_it(self) -> None:
        server = self.make_server()
        server._handle_heartbeat(visible=True)
        server._handle_breach("Phone left StudyLock")
        server._handle_heartbeat(visible=True)

        status = server.check_status()
        self.assertTrue(status["connected"])
        self.assertTrue(status["breached"])

        server.update_session(clear_breach=True)
        status = server.check_status()
        self.assertFalse(status["breached"])


    def test_flowtime_pause_adjustment_is_persisted_and_synced_to_phone(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay.phone_lock = MagicMock()
        overlay.phone_lock.check_status.return_value = {
            "paired": True,
            "connected": False,
            "breached": True,
            "breach_count": 1,
            "breach_reason": "Phone disconnected",
        }
        overlay.require_phone_lock = False
        overlay.pause_on_phone_breach = True
        overlay._skipped_phone_req = False
        overlay._last_phone_breach_count = 0
        overlay.mode = "flowtime"
        overlay.start_unix = 100.0
        overlay.end_unix = 43_300.0
        overlay.urge_count = 0
        overlay._tick_n = 10
        overlay._was_timer_frozen = False
        overlay._was_phone_paired = False
        overlay.on_timer_sync = MagicMock()
        overlay.phone_alert_lbl = MagicMock()
        overlay.phone_btn = None
        overlay._phone_qr_status_lbl = None
        overlay._pill_phone_lbl = None

        with patch("studylock.overlay.play_once"):
            frozen = overlay._sync_phone_state(1.25)

        self.assertTrue(frozen)
        self.assertEqual(overlay.start_unix, 101.25)
        overlay.on_timer_sync.assert_called_once_with(101.25, 43_300.0, "flowtime", True, True)
        overlay.phone_lock.update_session.assert_called_once_with(
            start_unix=101.25,
            end_unix=43_300.0,
            mode="flowtime",
            paused=True,
            clear_breach=False,
        )

    def test_native_android_settings_are_available_to_the_companion(self) -> None:
        config = {
            "enabled": True,
            "pickup_alarm": True,
            "app_switch_alarm": True,
            "voice_alarm": True,
            "vibration_alarm": True,
            "repeat_seconds": 5,
            "phrase_one": "he is cheating.",
            "phrase_two": "he is cheating with his future.",
        }
        with patch("studylock.phone_lock.get_lan_ip", return_value="127.0.0.1"):
            server = PhoneLockServer(
                block_name="Test session",
                mode="countdown",
                start_unix=100.0,
                end_unix=200.0,
                android_companion=config,
            )
        self.assertEqual(server.snapshot_payload()["android_companion"], config)


    def test_hidden_browser_heartbeat_does_not_override_active_native_companion(self) -> None:
        server = self.make_server()
        server._handle_native_heartbeat(visible=True)
        server._handle_heartbeat(visible=False)

        status = server.check_status()
        self.assertTrue(status["connected"])
        self.assertFalse(status["breached"])

    def test_native_companion_breach_latches_until_pc_acknowledges(self) -> None:
        server = self.make_server()
        server._handle_native_heartbeat(visible=True)
        server._handle_native_heartbeat(visible=False)
        server._handle_native_heartbeat(visible=True)

        status = server.check_status()
        self.assertTrue(status["connected"])
        self.assertTrue(status["breached"])
        self.assertEqual(status["breach_count"], 1)

        server.update_session(clear_breach=True)
        self.assertFalse(server.check_status()["breached"])


class NetworkRestoreTests(unittest.TestCase):
    def test_missing_proxy_snapshot_does_not_change_user_proxy(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_backup = Path(temp_dir) / "does-not-exist.json"
            with patch.object(network, "PROXY_BACKUP", missing_backup):
                with patch.object(network, "set_system_proxy") as set_proxy:
                    network.restore_proxy_from_snapshot()
                set_proxy.assert_not_called()

    def test_proxy_snapshot_failure_does_not_write_false_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            backup = Path(temp_dir) / "proxy_backup.json"
            fake_winreg = types.SimpleNamespace(
                HKEY_CURRENT_USER=1,
                KEY_READ=1,
                OpenKey=MagicMock(side_effect=PermissionError("registry access denied")),
            )
            with patch.object(network, "PROXY_BACKUP", backup):
                with patch.object(network, "STATE_DIR", Path(temp_dir)):
                    with patch.dict(sys.modules, {"winreg": fake_winreg}):
                        self.assertFalse(network.snapshot_proxy())
            self.assertFalse(backup.exists())

    def test_proxy_change_is_refused_when_snapshot_cannot_be_read(self) -> None:
        fake_winreg = types.SimpleNamespace(OpenKey=MagicMock())
        with patch.dict(sys.modules, {"winreg": fake_winreg}):
            with patch.object(network, "snapshot_proxy", return_value=False):
                ok, _ = network.set_system_proxy(True, snapshot=True)
        self.assertFalse(ok)
        fake_winreg.OpenKey.assert_not_called()

    def test_failed_dns_inspection_is_unknown_not_dhcp(self) -> None:
        with patch.object(network, "_run", return_value=(1, "Access is denied")):
            state = network._capture_adapter_dns("Wi-Fi")
        self.assertEqual(state, {"mode": "unknown", "servers": []})

    def test_family_dns_skips_adapters_with_unknown_original_dns(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            backup = Path(temp_dir) / "dns_backup.json"
            with patch.object(network, "STATE_DIR", Path(temp_dir)):
                with patch.object(network, "DNS_BACKUP", backup):
                    with patch.object(network, "_interface_names", return_value=["Wi-Fi"]):
                        with patch.object(
                            network,
                            "_capture_adapter_dns",
                            return_value={"mode": "unknown", "servers": []},
                        ):
                            with patch.object(network, "_run") as run:
                                ok, _ = network.apply_family_dns()
            self.assertFalse(ok)
            self.assertFalse(backup.exists())
            run.assert_not_called()

    def test_family_dns_keeps_existing_cleanbrowsing_dns_in_snapshot(self) -> None:
        with patch.object(
            network,
            "_run",
            return_value=(0, "Statically configured DNS servers: 185.228.168.168"),
        ):
            state = network._capture_adapter_dns("Wi-Fi")
        self.assertEqual(state, {"mode": "static", "servers": ["185.228.168.168"]})

    def test_missing_dns_snapshot_does_not_reset_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_backup = Path(temp_dir) / "does-not-exist.json"
            with patch.object(network, "DNS_BACKUP", missing_backup):
                with patch.object(network, "_interface_names") as interfaces:
                    with patch.object(network, "_run") as run:
                        network.restore_dns_to_normal()
                interfaces.assert_not_called()
                run.assert_not_called()

    def test_static_secondary_dns_restore_uses_netsh_dns_command(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            backup = Path(temp_dir) / "dns_backup.json"
            backup.write_text(
                json.dumps(
                    {
                        "mode": "per_adapter_restore",
                        "interfaces": ["Wi-Fi"],
                        "adapters": {
                            "Wi-Fi": {
                                "mode": "static",
                                "servers": ["8.8.8.8", "8.8.4.4"],
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(network, "DNS_BACKUP", backup):
                with patch.object(network, "_run", return_value=(0, "")) as run, \
                     patch.object(network, "_capture_adapter_dns", return_value={"mode": "static", "servers": ["8.8.8.8", "8.8.4.4"]}):
                    network.restore_dns_to_normal()

            run.assert_any_call(
                [
                    "netsh",
                    "interface",
                    "ipv4",
                    "add",
                    "dnsservers",
                    "name=Wi-Fi",
                    "address=8.8.4.4",
                    "index=2",
                    "validate=no",
                ]
            )
            self.assertFalse(backup.exists())

    def test_ambiguous_legacy_dhcp_backup_is_not_applied_or_deleted(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            backup = Path(temp_dir) / "dns_backup.json"
            backup.write_text(
                json.dumps(
                    {
                        "mode": "per_adapter_restore",
                        "interfaces": ["Wi-Fi"],
                        "adapters": {"Wi-Fi": {"mode": "dhcp", "servers": []}},
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(network, "DNS_BACKUP", backup):
                with patch.object(network, "_run") as run:
                    network.restore_dns_to_normal()
            self.assertTrue(backup.exists())
            run.assert_not_called()

    def test_failed_dns_restore_keeps_original_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            backup = Path(temp_dir) / "dns_backup.json"
            backup.write_text(
                json.dumps(
                    {
                        "version": 2,
                        "mode": "per_adapter_restore",
                        "interfaces": ["Wi-Fi"],
                        "adapters": {"Wi-Fi": {"mode": "dhcp", "servers": []}},
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(network, "DNS_BACKUP", backup):
                with patch.object(network, "_run", return_value=(1, "Access is denied")) as run:
                    network.restore_dns_to_normal()

            self.assertTrue(backup.exists())
            run.assert_any_call(["ipconfig", "/flushdns"])



class SessionResumeTests(unittest.TestCase):
    def test_countdown_offline_pause_is_added_before_session_expiry(self) -> None:
        session = {
            "mode": "countdown",
            "start_unix": 100.0,
            "end_unix": 200.0,
            "phone_timer_paused": True,
            "phone_timer_saved_at": 150.0,
        }

        changed = adjust_phone_pause_for_resume(session, now=500.0)

        self.assertTrue(changed)
        self.assertEqual(session["end_unix"], 550.0)
        self.assertFalse(session["phone_timer_paused"])
        self.assertIsNone(session["phone_timer_saved_at"])
        self.assertTrue(session["phone_lock_wait_on_resume"])

    def test_flowtime_offline_pause_preserves_elapsed_study_time(self) -> None:
        session = {
            "mode": "flowtime",
            "start_unix": 100.0,
            "end_unix": 43_300.0,
            "phone_timer_paused": True,
            "phone_timer_saved_at": 150.0,
        }

        changed = adjust_phone_pause_for_resume(session, now=500.0)

        self.assertTrue(changed)
        self.assertEqual(session["start_unix"], 450.0)
        self.assertTrue(session["phone_lock_wait_on_resume"])

    def test_pause_without_valid_timestamp_still_requires_repairing_phone(self) -> None:
        session = {
            "mode": "countdown",
            "start_unix": 100.0,
            "end_unix": 200.0,
            "phone_timer_paused": True,
            "phone_timer_saved_at": "invalid",
        }

        changed = adjust_phone_pause_for_resume(session, now=500.0)

        self.assertTrue(changed)
        self.assertEqual(session["end_unix"], 200.0)
        self.assertTrue(session["phone_lock_wait_on_resume"])


if __name__ == "__main__":
    unittest.main()
