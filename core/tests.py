"""
Automated tests for Nestora.  Run with:   python manage.py test

They cover the new features: private data, uploads, budget maths, palette,
chatbot, wishlist safety and the consultation form.
"""
import io
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .design_engine import ROOMS, STYLES, build_budget, build_palette, parse_budget, recommend_products
from .chatbot import reply_for, parse_amount
from .models import Consultation, RoomPhoto, SavedDesign, Wishlist

TEMP_MEDIA = tempfile.mkdtemp()


def make_jpeg(width=800, height=600, colour=(225, 215, 200), name="room.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class NestoraTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", "Str0ng-pass-123")
        self.bob = User.objects.create_user("bob", "bob@example.com", "Str0ng-pass-456")

    def generate(self, user_client, **extra):
        data = {"photo": make_jpeg(), "room_type": "bedroom", "style": "modern",
                "colour_name": "sage green", "budget": "50000", "preferences": ["Bed", "Lighting"]}
        data.update(extra)
        return user_client.post(reverse("studio_generate"), data)

    # ---- pages
    def test_public_pages_open(self):
        for name in ("home", "budget_planner", "colour_palette", "recommendations", "my_wishlist"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_private_pages_ask_for_login(self):
        for name in ("studio", "gallery", "dashboard"):
            response = self.client.get(reverse(name))
            self.assertContains(response, "Please log in")

    # ---- upload + generate
    def test_upload_and_generate(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        response = self.generate(self.client)
        self.assertEqual(response.status_code, 302)
        design = SavedDesign.objects.get(user=self.alice)
        self.assertEqual(design.mode, "preview")
        self.assertEqual(design.budget, 50000)
        self.assertEqual(self.client.get(response.url).status_code, 200)

    def test_rejects_non_image(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        bad = SimpleUploadedFile("room.jpg", b"this is not an image", content_type="image/jpeg")
        response = self.generate(self.client, photo=bad)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(RoomPhoto.objects.count(), 0)

    def test_rejects_huge_file(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        big = SimpleUploadedFile("room.jpg", b"0" * (6 * 1024 * 1024), content_type="image/jpeg")
        self.assertEqual(self.generate(self.client, photo=big).status_code, 400)

    # ---- privacy
    def test_users_cannot_open_each_others_data(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        self.generate(self.client)
        design = SavedDesign.objects.get(user=self.alice)
        self.client.logout()

        self.client.login(username="bob", password="Str0ng-pass-456")
        for url in (
            reverse("design_detail", args=[design.pk]),
            reverse("design_compare", args=[design.pk]),
            reverse("private_media", args=["design", design.pk]),
            reverse("private_media", args=["photo", design.photo_id]),
        ):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.client.post(reverse("design_delete", args=[design.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("design_favourite", args=[design.pk])).status_code, 404)
        self.assertTrue(SavedDesign.objects.filter(pk=design.pk).exists())

    def test_anonymous_cannot_open_media(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        self.generate(self.client)
        design = SavedDesign.objects.get(user=self.alice)
        self.client.logout()
        response = self.client.get(reverse("private_media", args=["design", design.pk]))
        self.assertContains(response, "Please log in")

    def test_delete_removes_design(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        self.generate(self.client)
        design = SavedDesign.objects.get(user=self.alice)
        self.client.post(reverse("design_delete", args=[design.pk]))
        self.assertFalse(SavedDesign.objects.filter(pk=design.pk).exists())

    # ---- budget / palette / recommendations
    def test_budget_adds_up(self):
        for room in ROOMS:
            plan = build_budget(room, 123457)
            self.assertEqual(sum(r["amount"] for r in plan["rows"]), 123457)

    def test_parse_budget(self):
        self.assertEqual(parse_budget("₹50,000"), 50000)
        self.assertIsNone(parse_budget("abc"))
        self.assertIsNone(parse_budget("10"))

    def test_budget_page(self):
        response = self.client.get(reverse("budget_planner"), {"room": "bedroom", "budget": "50000"})
        self.assertContains(response, "22,500")  # 45% furniture

    def test_palette_hex_codes(self):
        for style in STYLES:
            palette = build_palette("bedroom", style, "navy blue")
            for group in ("walls", "furniture", "complementary"):
                for c in palette[group]:
                    self.assertRegex(c["hex"], r"^#[0-9A-F]{6}$")

    def test_recommendations_fit_budget(self):
        items = recommend_products("bedroom", "modern", 30000)
        self.assertLessEqual(sum(i["price"] for i in items), 30000)

    # ---- chatbot
    def test_chatbot_endpoint(self):
        response = self.client.post(reverse("chat"), data='{"message": "bedroom budget 50k"}',
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("50,000", response.json()["reply"])

    def test_chatbot_amounts(self):
        self.assertEqual(parse_amount("1.5 lakh"), 150000)
        self.assertEqual(parse_amount("₹50,000"), 50000)
        self.assertNotIn("<script", reply_for("<script>alert(1)</script> bedroom"))

    # ---- forms and wishlist
    def test_consultation_saves_time_and_user(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        response = self.client.post(reverse("consultation"), {
            "name": "Alice", "email": "alice@example.com", "phone": "9999999999",
            "room_type": "Bedroom", "budget": "Below ₹50,000",
            "preferred_date": "2099-01-01", "preferred_time": "Morning", "message": "Hi"})
        self.assertTrue(response.json()["success"])
        c = Consultation.objects.get()
        self.assertEqual((c.preferred_time, c.user), ("Morning", self.alice))

    def test_wishlist_blocks_javascript_links(self):
        self.client.login(username="alice", password="Str0ng-pass-123")
        self.client.post(reverse("add_to_wishlist"), {
            "product_name": "Lamp", "product_link": "javascript:alert(1)", "product_image": ""})
        self.assertEqual(Wishlist.objects.get().product_link, "")

    def test_signup_rejects_weak_password(self):
        response = self.client.post(reverse("signup"), {"username": "carol", "email": "c@example.com", "password": "12345678"})
        self.assertFalse(response.json()["success"])
        self.assertFalse(User.objects.filter(username="carol").exists())
