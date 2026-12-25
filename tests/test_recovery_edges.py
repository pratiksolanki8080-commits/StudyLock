import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from studylock import network, session


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.hosts = self.folder / "hosts"
        for module, options in [
            (session, dict(HOSTS_PATH=self.hosts, STATE_DIR=self.folder,
                           STATE_FILE=self.folder / "state", HOSTS_BACKUP=self.folder / "backup")),
            (network, dict(STATE_DIR=self.folder, PROXY_BACKUP=self.folder / "proxy",
                           DNS_BACKUP=self.folder / "dns")),
        ]:
            context = patch.multiple(module, **options)
            context.start()
            self.addCleanup(context.stop)

    @patch("studylock.session.subprocess.run")
    def test_preserves_original_hosts_bytes(self, run):
        original = b"# caf\xe9\r\n127.0.0.1 localhost  \r\n\r\n"
        self.hosts.write_bytes(original)
        self.assertTrue(session.apply_hosts_block(["example.org"])[0])
        self.assertTrue(session.remove_hosts_block())
        self.assertEqual(self.hosts.read_bytes(), original)
        self.assertEqual(session.HOSTS_BACKUP.read_bytes(), original)
        self.assertTrue(session.remove_hosts_block())
        self.assertEqual(run.call_count, 2)

    def test_unbalanced_and_duplicate_markers_are_untouched(self):
        for text in ["# BEGIN STUDYLOCK\nimportant", "# END STUDYLOCK\n",
                     "# BEGIN STUDYLOCK\n# BEGIN STUDYLOCK\n# END STUDYLOCK\n"]:
            self.hosts.write_text(text)
            self.assertFalse(session.remove_hosts_block())
            self.assertFalse(session.apply_hosts_block(["example.org"])[0])
            self.assertEqual(self.hosts.read_text(), text)

    @patch("studylock.network._run")
    def test_invalid_dns_refused_on_apply_and_restore(self, run):
        for invalid in ("8.8.8.8", ["not an address"], ["1.1.1.1", 2], ["999.0.0.0"]):
            data = dict(version=2, interfaces=["LAN"], adapters={"LAN": dict(mode="static", servers=invalid)})
            network.DNS_BACKUP.write_text(json.dumps(data))
            self.assertFalse(network.apply_family_dns()[0])
            network.restore_dns_to_normal()
            self.assertTrue(network.DNS_BACKUP.exists())
        run.assert_not_called()

    def test_invalid_proxy_values_preserve_snapshot(self):
        network.PROXY_BACKUP.write_text('{"ProxyEnable":0,"ProxyServer":null,"ProxyOverride":""}')
        reg = MagicMock()
        with patch.dict("sys.modules", winreg=reg):
            self.assertFalse(network.snapshot_proxy())
            network.restore_proxy_from_snapshot()
        reg.OpenKey.assert_not_called()
        self.assertTrue(network.PROXY_BACKUP.exists())

    def test_session_record_survives_failed_replace(self):
        session.save_session({"end_unix": 50})
        with patch.object(Path, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                session.save_session({"end_unix": 80})
        self.assertEqual(session.load_session(), {"end_unix": 50})

    @patch("studylock.network.restore_dns_to_normal")
    @patch("studylock.network.restore_proxy_from_snapshot", side_effect=OSError)
    def test_dns_still_attempted_on_proxy_failure(self, proxy, dns):
        with self.assertRaises(OSError):
            network.restore_all_network()
        dns.assert_called_once()

    def test_backup_appearing_during_write_is_never_replaced(self):
        from studylock.recovery_files import write_record
        network.PROXY_BACKUP.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            write_record(network.PROXY_BACKUP, b"later")
        self.assertEqual(network.PROXY_BACKUP.read_bytes(), b"original")
        self.assertFalse(list(self.folder.glob("*.tmp")))

    @patch("studylock.recovery_files.os.fsync", side_effect=OSError("disk unavailable"))
    def test_failed_flush_keeps_hosts_and_network_unchanged(self, sync):
        self.hosts.write_bytes(b"# personal\r\n")
        self.assertFalse(session.apply_hosts_block(["example.org"])[0])
        self.assertEqual(self.hosts.read_bytes(), b"# personal\r\n")
        reg = MagicMock()
        reg.QueryValueEx.side_effect = [(0, 0), ("", 0), ("", 0)]
        with patch.dict("sys.modules", winreg=reg):
            self.assertFalse(network.set_system_proxy(True, snapshot=True)[0])
            reg.SetValueEx.assert_not_called()
        with patch.object(network, "_interface_names", return_value=["LAN"]), \
             patch.object(network, "_capture_adapter_dns", return_value=dict(mode="dhcp", servers=[])), \
             patch.object(network, "_run") as run:
            self.assertFalse(network.apply_family_dns()[0])
            run.assert_not_called()
        self.assertEqual(sync.call_count, 3)
        self.assertEqual(list(self.folder.iterdir()), [self.hosts])

    def test_guard_never_reenables_proxy_after_loss_of_original_snapshot(self):
        reg = MagicMock()
        with patch.dict("sys.modules", winreg=reg):
            self.assertFalse(network.set_system_proxy(True, snapshot=False)[0])
            network.PROXY_BACKUP.write_text('{"ProxyEnable":0')
            self.assertFalse(network.set_system_proxy(True, snapshot=False)[0])
            reg.OpenKey.assert_not_called()
            network.PROXY_BACKUP.write_text('{"ProxyEnable":0,"ProxyServer":"","ProxyOverride":""}')
            self.assertTrue(network.set_system_proxy(True, snapshot=False)[0])
            self.assertTrue(network.PROXY_BACKUP.exists())
