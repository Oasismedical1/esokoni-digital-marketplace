from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.messaging.models import Message
from apps.notifications.models import Notification

from ..models import Order, OrderSettings, SellerReview

API = "/api/v1"


class OrderTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user(email="seller@example.com", first_name="Sara")
        self.buyer = make_user(email="buyer@example.com", first_name="Ben")
        self.cat = make_category("Phones")
        self.ad = make_listing(self.seller, self.cat, status="published", with_photo=True,
                               title="Samsung A55", price=1200000, price_type="fixed", quantity=3)
        self.ref = self.ad.public_reference

    def _enable(self, **extra):
        self.login(self.seller)
        data = {"accepts_orders": True, "pickup": True, "delivery": True, "delivery_fee": "5000",
                "delivery_areas": "Soroti City", "max_per_order": 5}
        data.update(extra)
        r = self.client.put(f"{API}/orders/settings/{self.ref}/", data, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.logout()
        return r

    def _order(self, **extra):
        self.login(self.buyer)
        data = {"listing": self.ref, "quantity": 2, "fulfilment": "pickup", "phone": "0772 123 456", "note": "Black one"}
        data.update(extra)
        return self.client.post(f"{API}/orders/", data, format="json")

    def test_goods_take_orders_by_default_property_never(self):
        r = self.client.get(f"{API}/listings/{self.ref}/")
        self.assertEqual(r.data["ordering"]["max_quantity"], 3)
        self.assertEqual((r.data["ordering"]["pickup"], r.data["ordering"]["delivery"]), (True, False))
        root = make_category("Land & Property")
        sub = make_category("Agricultural", parent=root)
        land = make_listing(self.seller, sub, status="published", title="5 acres in Serere", price=25000000,
                            price_type="negotiable", quantity=1)
        self.assertIsNone(self.client.get(f"{API}/listings/{land.public_reference}/").data["ordering"])
        self.login(self.seller)
        r = self.client.patch(f"{API}/orders/settings/{land.public_reference}/", {"accepts_orders": True}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(self.client.get(f"{API}/orders/settings/{land.public_reference}/").data["orderable"])
        # the seller can switch orders off for a goods advert
        r = self.client.patch(f"{API}/orders/settings/{self.ref}/", {"accepts_orders": False}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.logout()
        self.assertIsNone(self.client.get(f"{API}/listings/{self.ref}/").data["ordering"])
        self.assertEqual(self._order().status_code, 400)

    def test_only_the_seller_edits_settings_and_stock(self):
        self.login(self.buyer)
        self.assertEqual(self.client.get(f"{API}/orders/settings/{self.ref}/").status_code, 404)
        self.login(self.seller)
        r = self.client.patch(f"{API}/orders/settings/{self.ref}/", {"accepts_orders": True, "in_stock": 7}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.ad.refresh_from_db()
        self.assertEqual(self.ad.quantity, 7)
        r = self.client.patch(f"{API}/orders/settings/{self.ref}/", {"pickup": False, "delivery": False}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_order_lands_in_the_sellers_messages_with_a_card(self):
        self._enable()
        r = self._order()
        self.assertEqual(r.status_code, 201, r.data)
        ref = r.data["reference"]
        self.assertTrue(ref.startswith("ORD-"))
        self.assertEqual(r.data["total"], "2400000.00")
        order = Order.objects.get(reference=ref)
        msg = Message.objects.get(conversation=order.conversation)
        self.assertIn(ref, msg.body)
        self.assertTrue(Notification.objects.filter(user=self.seller, kind="new_order").exists())
        self.login(self.seller)
        conv = self.client.get(f"{API}/conversations/{order.conversation_id}/")
        card = conv.data["messages"][-1]["order"]
        self.assertEqual((card["reference"], card["kind"], card["status"]), (ref, "placed", "new"))
        listed = self.client.get(f"{API}/orders/", {"role": "seller", "status": "open"})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(self.client.get(f"{API}/orders/summary/").data["seller_new"], 1)

    def test_full_flow_takes_stock_and_allows_one_review(self):
        self._enable()
        ref = self._order(quantity=3, fulfilment="delivery", district="", address="Plot 4 Gweri Road").data
        self.assertIn("district", str(ref))  # delivery needs a district
        from apps.locations.models import District
        d = District.objects.create(name="Zz Test District", slug="zz-test-district")
        ref = self._order(quantity=3, fulfilment="delivery", district=d.id, address="Plot 4 Gweri Road").data["reference"]
        self.login(self.seller)
        r = self.client.post(f"{API}/orders/{ref}/accept/")
        self.assertEqual(r.data["status"], "accepted")
        self.ad.refresh_from_db()
        self.assertEqual((self.ad.quantity, self.ad.status), (0, "sold"))
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/ready/").data["status"], "ready")
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/delivered/").data["status"], "delivered")
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/complete/").status_code, 400)  # seller cannot confirm
        self.login(self.buyer)
        r = self.client.post(f"{API}/orders/{ref}/complete/")
        self.assertEqual(r.data["status"], "completed")
        self.assertIn("review", r.data["actions"])
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/review/", {"rating": 5, "comment": "Fast"}, format="json").status_code, 200)
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/review/", {"rating": 4}, format="json").status_code, 400)
        self.assertEqual(SellerReview.objects.get().rating, 5)
        r = self.client.get(f"{API}/orders/reviews/{public_id_of(self.seller)}/")
        self.assertEqual(r.data["rating"], {"average": 5.0, "count": 1})

    def test_decline_and_cancel_give_stock_back(self):
        self._enable()
        ref = self._order(quantity=3).data["reference"]
        self.login(self.seller)
        self.client.post(f"{API}/orders/{ref}/accept/")
        self.assertEqual(self.client.post(f"{API}/orders/{ref}/decline/", {"reason": ""}, format="json").status_code, 400)
        r = self.client.post(f"{API}/orders/{ref}/decline/", {"reason": "Sold in the shop"}, format="json")
        self.assertEqual(r.data["status"], "declined")
        self.ad.refresh_from_db()
        self.assertEqual((self.ad.quantity, self.ad.status), (3, "published"))
        ref2 = self._order(quantity=1).data["reference"]
        r = self.client.post(f"{API}/orders/{ref2}/cancel/", {"reason": "Found one nearer"}, format="json")
        self.assertEqual(r.data["status"], "cancelled")

    def test_rules_own_advert_duplicates_and_privacy(self):
        self._enable()
        self.login(self.seller)
        r = self.client.post(f"{API}/orders/", {"listing": self.ref, "quantity": 1, "fulfilment": "pickup",
                                                "phone": "0772123456"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self._order(quantity=9).status_code, 400)
        ref = self._order().data["reference"]
        self.assertEqual(self._order().status_code, 400)  # one open order per advert
        self.login(make_user(email="other@example.com"))
        self.assertEqual(self.client.get(f"{API}/orders/{ref}/").status_code, 404)

    def test_daily_job_closes_unanswered_orders(self):
        self._enable()
        ref = self._order().data["reference"]
        Order.objects.filter(reference=ref).update(created_at=timezone.now() - timedelta(days=5))
        call_command("orders_daily", verbosity=0)
        self.assertEqual(Order.objects.get(reference=ref).status, "cancelled")

    def test_notification_category_exists(self):
        from apps.communications.catalog import category_of
        self.assertEqual(category_of("new_order"), "orders")
        self.assertEqual(category_of("order_update"), "orders")
        self.assertEqual(OrderSettings.objects.count(), 0)


def public_id_of(user):
    from apps.sellers.models import public_id_for
    return public_id_for(user)
