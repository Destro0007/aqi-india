import os, sys, tempfile, unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import aqi, openaq  # noqa: E402

NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00:00Z")


def fake_get(path, params, key, tries=5):
    if path == "/locations":
        return {"results": [
            {"id": 1, "name": "Anand Vihar, Delhi - DPCC", "locality": None, "isMobile": False,
             "provider": {"name": "CPCB"}, "datetimeLast": {"utc": NOW},
             "coordinates": {"latitude": 28.6, "longitude": 77.3},
             "sensors": [{"id": 11, "parameter": {"id": 2, "name": "pm25", "units": "µg/m³"}},
                         {"id": 12, "parameter": {"id": 8, "name": "co", "units": "ppm"}}]},
            {"id": 2, "name": "Sector 62, Noida - IMD", "isMobile": False, "provider": {"name": "CPCB"},
             "datetimeLast": {"utc": NOW}, "coordinates": {"latitude": 28.6, "longitude": 77.4},
             "sensors": [{"id": 21, "parameter": {"id": 1, "name": "pm10", "units": "µg/m³"}}]},
        ]}
    vals = {2: [(11, 90.0)], 8: [(12, 1.0)], 1: [(21, 300.0)]}[int(path.split("/")[2])]
    return {"results": [{"sensorsId": s, "value": v, "datetime": {"utc": NOW}} for s, v in vals]}


class T(unittest.TestCase):
    def test_split_name(self):
        self.assertEqual(openaq.split_name("Anand Vihar, Delhi - DPCC"), ("Anand Vihar, Delhi", "Delhi", "DPCC"))
        self.assertEqual(openaq.place({"name": "Sector-51, Gurgaon - HSPCB"})[1:], ("Gurugram", "Haryana"))

    def test_fetch(self):
        openaq.get = fake_get
        with tempfile.TemporaryDirectory() as d:
            rows = openaq.fetch("k", os.path.join(d, "store.json"))
        m = aqi.build_model(rows)
        by = {s["city"]: s for s in m["stations"]}
        self.assertEqual(by["Delhi"]["aqi"], 200)   # PM2.5 90 µg/m³ -> 200
        self.assertEqual(by["Noida"]["state"], "Uttar Pradesh")
        self.assertEqual(by["Noida"]["aqi"], 250)   # PM10 300 -> 250
        self.assertFalse(m["raw_conc"])
        self.assertEqual(m["source"], "openaq")


if __name__ == "__main__":
    unittest.main()
