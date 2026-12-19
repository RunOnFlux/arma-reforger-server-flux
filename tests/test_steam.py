import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import flux_steam  # noqa: E402


class Depotcache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.link = os.path.join(self.tmp.name, "home", "Steam", "depotcache")
        self.target = os.path.join(self.tmp.name, "srv", "flux-steam", "depotcache")

    def test_fresh_home_gets_a_link(self):
        flux_steam.link_depotcache(self.link, self.target)
        self.assertEqual(os.readlink(self.link), self.target)
        self.assertTrue(os.path.isdir(self.target))

    def test_existing_cache_is_kept(self):
        os.makedirs(self.link)
        with open(os.path.join(self.link, "1_2.manifest"), "w") as f:
            f.write("m")
        flux_steam.link_depotcache(self.link, self.target)
        self.assertTrue(os.path.islink(self.link))
        self.assertTrue(os.path.isfile(os.path.join(self.target, "1_2.manifest")))

    def test_new_container_sees_the_kept_manifests(self):
        flux_steam.link_depotcache(self.link, self.target)
        with open(os.path.join(self.link, "1_2.manifest"), "w") as f:
            f.write("m")
        os.unlink(self.link)  # the container was re-created: its layer is new, the volume is not
        flux_steam.link_depotcache(self.link, self.target)
        self.assertTrue(os.path.isfile(os.path.join(self.link, "1_2.manifest")))

    def test_idempotent_and_keeps_content(self):
        flux_steam.link_depotcache(self.link, self.target)
        with open(os.path.join(self.target, "a.manifest"), "w") as f:
            f.write("m")
        flux_steam.link_depotcache(self.link, self.target)
        self.assertEqual(os.listdir(self.target), ["a.manifest"])

    def test_link_elsewhere_is_repointed(self):
        os.makedirs(os.path.dirname(self.link))
        os.symlink(self.tmp.name, self.link)
        flux_steam.link_depotcache(self.link, self.target)
        self.assertEqual(os.readlink(self.link), self.target)


if __name__ == "__main__":
    unittest.main()
