"""Anyone may post a report, so what it says about its photo is never trusted."""

import unittest

from app.routers.reports import PHOTOS, photo_extension, photo_file


class PhotoTest(unittest.TestCase):
    def test_a_stored_photo_is_found(self):
        self.assertEqual(photo_file("/uploads/reports/7_ab12cd34.jpg"), PHOTOS / "7_ab12cd34.jpg")

    def test_no_address_leads_out_of_the_photo_folder(self):
        for address in ("app/main.py", "/uploads/../tayari.db", "../../etc/passwd", "/etc/passwd"):
            with self.subTest(address):
                self.assertEqual(photo_file(address).parent, PHOTOS)

    def test_photos_keep_their_type(self):
        self.assertEqual(photo_extension("report_7.jpg"), ".jpg")
        self.assertEqual(photo_extension("IMG_1.PNG"), ".png")

    def test_anything_else_is_stored_as_a_photo(self):
        for name in ("page.html", "drawing.svg", "script.js", "photo", "photo.jpg.html"):
            with self.subTest(name):
                self.assertEqual(photo_extension(name), ".jpg")
