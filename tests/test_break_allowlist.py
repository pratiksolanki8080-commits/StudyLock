import unittest

from studylock.network import AllowlistProxy


class ProtectedRestAllowlistTests(unittest.TestCase):
    def make_proxy(self, base_allowed=None, *, allowlist_mode=True):
        proxy = object.__new__(AllowlistProxy)
        proxy.allowlist_mode = allowlist_mode
        proxy._base_allowed = set(base_allowed or {"wikipedia.org"})
        proxy._rest_music_domains = {"spotify.com", "scdn.co", "spotifycdn.com"}
        proxy.allowed = set(proxy._base_allowed)
        return proxy

    def test_spotify_domains_are_added_only_for_protected_rest(self) -> None:
        proxy = self.make_proxy()
        proxy.set_rest_music_access(True)
        self.assertTrue(proxy._rest_music_domains.issubset(proxy.allowed))

        proxy.set_rest_music_access(False)
        self.assertEqual(proxy.allowed, {"wikipedia.org"})

    def test_user_allowlisted_spotify_domain_is_not_removed_after_rest(self) -> None:
        proxy = self.make_proxy({"wikipedia.org", "spotify.com"})
        proxy.set_rest_music_access(True)
        proxy.set_rest_music_access(False)
        self.assertIn("spotify.com", proxy.allowed)
        self.assertNotIn("scdn.co", proxy.allowed)

    def test_non_allowlist_proxy_is_not_mutated_for_rest(self) -> None:
        proxy = self.make_proxy(allowlist_mode=False)
        original = set(proxy.allowed)
        proxy.set_rest_music_access(True)
        self.assertEqual(proxy.allowed, original)


if __name__ == "__main__":
    unittest.main()
