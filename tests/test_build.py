import json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import aqi, build  # noqa: E402


class T(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(aqi.band(50)["name"], "Good")
        self.assertEqual(aqi.band(201)["name"], "Poor")
        self.assertEqual(aqi.band(480)["name"], "Severe")

    def test_station_aqi_is_highest_subindex_and_needs_pm(self):
        rows = [
            {"state": "Delhi", "city": "Delhi", "station": "A", "pollutant_id": "PM2.5", "avg_value": "180", "last_update": "11-12-2026 10:00:00"},
            {"state": "Delhi", "city": "Delhi", "station": "A", "pollutant_id": "NO2", "avg_value": "220"},
            {"state": "Delhi", "city": "Delhi", "station": "A", "pollutant_id": "CO", "avg_value": "40"},
            {"state": "Delhi", "city": "Delhi", "station": "B", "pollutant_id": "NO2", "avg_value": "90"},
        ]
        m = aqi.build_model(rows)
        self.assertEqual(len(m["stations"]), 1)  # B has no PM reading
        self.assertEqual(m["stations"][0]["aqi"], 220)
        self.assertEqual(m["stations"][0]["dominant"], "NO2")
        self.assertFalse(m["raw_conc"])

    def test_concentrations_are_converted(self):
        rows = [{"state": "X", "city": "Y", "station": "Z", "pollutant_id": p, "avg_value": v}
                for p, v in (("PM2.5", "60"), ("CO", "1.5"))]
        m = aqi.build_model(rows)
        self.assertTrue(m["raw_conc"])
        self.assertEqual(m["stations"][0]["aqi"], 100)

    def test_pm25_inverse(self):
        self.assertAlmostEqual(aqi.index_to_pm25(100), 60)

    def test_full_build(self):
        with tempfile.TemporaryDirectory() as d:
            site, hist, man = (os.path.join(d, x) for x in ("site", "h.json", "m.json"))
            build.main(os.path.join(HERE, "fixture.json"), site, hist, man)
            home = open(os.path.join(site, "index.html"), encoding="utf-8").read()
            self.assertIn("wa.me", home)
            delhi = open(os.path.join(site, "delhi", "index.html"), encoding="utf-8").read()
            self.assertIn("Delhi AQI today", delhi)
            self.assertIn("cigarette", delhi)
            self.assertTrue(os.path.exists(os.path.join(site, "sitemap.xml")))
            self.assertTrue(os.path.exists(os.path.join(site, "og", "3.png")))
            files = sum(len(f) for _, _, f in os.walk(site))
            self.assertLess(files, 20000)
            self.assertGreater(len(json.load(open(man))), 100)


if __name__ == "__main__":
    unittest.main()
