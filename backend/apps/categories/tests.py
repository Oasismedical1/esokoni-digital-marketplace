from apps.core.factories import ESOKONITestCase, make_category

API = "/api/v1"


class CategoryApiTests(ESOKONITestCase):
    def test_tree_hides_inactive(self):
        root = make_category("Vehicles")
        make_category("Cars", parent=root)
        make_category("Old stuff", is_active=False)
        r = self.client.get(f"{API}/categories/")
        self.assertEqual(r.status_code, 200)
        names = [c["name"] for c in r.data]
        self.assertIn("Vehicles", names)
        self.assertNotIn("Old stuff", names)
        vehicles = next(c for c in r.data if c["name"] == "Vehicles")
        self.assertEqual([c["name"] for c in vehicles["children"]], ["Cars"])

    def test_detail_breadcrumb(self):
        root = make_category("Vehicles")
        cars = make_category("Cars", parent=root)
        r = self.client.get(f"{API}/categories/{cars.slug}/")
        self.assertEqual([b["name"] for b in r.data["breadcrumb"]], ["Vehicles", "Cars"])
