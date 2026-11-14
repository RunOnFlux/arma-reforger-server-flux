import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import flux_schedule  # noqa: E402
import flux_settings  # noqa: E402


def base():
    return {
        "bindPort": 2001,
        "rcon": {"address": "0.0.0.0", "port": 19999, "password": "secret12", "permission": "admin"},
        "game": {"name": "x", "passwordAdmin": "p", "mods": [{"modId": "A" * 16}], "visible": True,
                 "gameProperties": {"battlEye": True, "networkViewDistance": 1000}},
    }


class Settings(unittest.TestCase):
    def setUp(self):
        self.logs = []

    def log(self, m):
        self.logs.append(m)

    def test_merges_known_keys(self):
        cfg, applied = flux_settings.apply(base(), {
            "game": {"visible": False, "gameProperties": {"battlEye": False, "VONDisableUI": True}},
            "operating": {"aiLimit": 80, "joinQueue": {"maxSize": 10}},
        }, self.log)
        self.assertIs(cfg["game"]["visible"], False)
        self.assertIs(cfg["game"]["gameProperties"]["battlEye"], False)
        self.assertEqual(cfg["game"]["gameProperties"]["networkViewDistance"], 1000)
        self.assertEqual(cfg["operating"], {"aiLimit": 80, "joinQueue": {"maxSize": 10}})
        self.assertEqual(len(applied), 5)

    def test_never_touches_ports_passwords_mods_scenario(self):
        cfg, applied = flux_settings.apply(base(), {
            "bindPort": 1, "publicPort": 2, "a2s": {"port": 3},
            "rcon": {"port": 4, "password": "x", "address": "1.1.1.1"},
            "game": {"passwordAdmin": "hacked", "password": "x", "mods": [], "scenarioId": "z", "maxPlayers": 1},
        }, self.log)
        self.assertEqual(applied, [])
        self.assertEqual(cfg, base())
        self.assertEqual(len(self.logs), 11)

    def test_drops_bad_types_and_ranges_one_by_one(self):
        cfg, applied = flux_settings.apply(base(), {
            "game": {"visible": "false", "gameProperties": {"battlEye": 0, "networkViewDistance": 99999999, "fastValidation": False}},
            "operating": {"aiLimit": True, "playerSaveTime": 60},
        }, self.log)
        self.assertEqual(sorted(applied), ["game.gameProperties.fastValidation", "operating.playerSaveTime"])
        self.assertIs(cfg["game"]["visible"], True)

    def test_rcon_permission_and_clients_but_not_the_lists_the_game_ignores(self):
        cfg, applied = flux_settings.apply(base(), {"rcon": {"permission": "monitor", "maxClients": 4, "whitelist": ["10.0.0.1"], "blacklist": ["2.2.2.2"]}}, self.log)
        self.assertEqual(cfg["rcon"]["permission"], "monitor")
        self.assertEqual(cfg["rcon"]["maxClients"], 4)
        self.assertNotIn("whitelist", cfg["rcon"])
        self.assertNotIn("blacklist", cfg["rcon"])
        self.assertEqual(cfg["rcon"]["password"], "secret12")

    def test_rcon_keys_are_skipped_when_rcon_is_off(self):
        cfg = base()
        del cfg["rcon"]
        cfg, applied = flux_settings.apply(cfg, {"rcon": {"maxClients": 2}}, self.log)
        self.assertNotIn("rcon", cfg)
        self.assertEqual(applied, [])

    def test_bool_is_not_an_int(self):
        _, applied = flux_settings.apply(base(), {"operating": {"aiLimit": True}}, self.log)
        self.assertEqual(applied, [])

    def test_load_missing_broken_and_not_an_object(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(flux_settings.load(os.path.join(d, "nope.json"), self.log))
            self.assertEqual(self.logs, [])
            p = os.path.join(d, "a.json")
            open(p, "w").write("{broken")
            self.assertIsNone(flux_settings.load(p, self.log))
            open(p, "w").write("[]")
            self.assertIsNone(flux_settings.load(p, self.log))
            open(p, "wb").write(b"")
            self.assertIsNone(flux_settings.load(p, self.log))
            self.assertEqual(len(self.logs), 3)

    def test_apply_file_end_to_end_and_bom(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.json")
            open(p, "wb").write(b"\xef\xbb\xbf" + json.dumps({"game": {"visible": False}}).encode())
            cfg = flux_settings.apply_file(base(), p, self.log)
            self.assertIs(cfg["game"]["visible"], False)
            self.assertTrue(any("applied game.visible" in m for m in self.logs))


class Schedule(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(flux_schedule.parse("05:00"), 300)
        self.assertEqual(flux_schedule.parse("5:07"), 307)
        self.assertEqual(flux_schedule.parse("23:59"), 1439)
        for bad in ("", None, "24:00", "5", "05:60", "abc", "5:7"):
            self.assertIsNone(flux_schedule.parse(bad))

    def test_seconds_until(self):
        os.environ["TZ"] = "UTC"
        time.tzset()
        noon = 1_700_000_000 - (1_700_000_000 % 86400) + 12 * 3600
        self.assertEqual(flux_schedule.seconds_until(13 * 60, noon), 3600)
        self.assertEqual(flux_schedule.seconds_until(11 * 60, noon), 23 * 3600)
        self.assertEqual(flux_schedule.seconds_until(12 * 60, noon), 86400)


if __name__ == "__main__":
    unittest.main()
