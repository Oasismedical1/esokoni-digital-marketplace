from apps.core.factories import ESOKONITestCase, make_places

API = "/api/v1"


class LocationApiTests(ESOKONITestCase):
    def test_district_town_locality_chain(self):
        d, t, loc = make_places()
        r = self.client.get(f"{API}/locations/districts/")
        self.assertIn(d.id, [x["id"] for x in r.data])
        r = self.client.get(f"{API}/locations/districts/{d.id}/towns/")
        self.assertEqual([x["id"] for x in r.data], [t.id])
        r = self.client.get(f"{API}/locations/towns/{t.id}/localities/")
        self.assertEqual([x["id"] for x in r.data], [loc.id])
