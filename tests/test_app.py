import io
import re
import unittest

from PIL import Image

import app


class AdminUploadTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        self.original_password = app.app.config.get("ADMIN_PASSWORD")
        app.app.config["ADMIN_PASSWORD"] = "test-admin-password"
        self.existing_uploads = set(app.UPLOAD_FOLDER.glob("*.webp"))

    def tearDown(self):
        app.app.config["ADMIN_PASSWORD"] = self.original_password
        for path in set(app.UPLOAD_FOLDER.glob("*.webp")) - self.existing_uploads:
            path.unlink()

    def csrf_token(self, response):
        match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
        self.assertIsNotNone(match)
        return match.group(1).decode()

    def sign_in(self):
        response = self.client.get("/admin")
        return self.client.post(
            "/admin",
            data={
                "csrf_token": self.csrf_token(response),
                "password": "test-admin-password",
            },
            follow_redirects=True,
        )

    def test_public_page_has_no_upload_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b'name="picture"', response.data)
        self.assertNotIn(b'href="/admin"', response.data)

    def test_admin_requires_password_before_upload(self):
        response = self.client.get("/admin")
        self.assertIn(b'name="password"', response.data)

        upload_response = self.client.post("/admin/upload")
        self.assertEqual(upload_response.status_code, 302)
        self.assertEqual(upload_response.headers["Location"], "/admin")

    def test_wrong_password_does_not_sign_in(self):
        response = self.client.get("/admin")
        response = self.client.post(
            "/admin",
            data={
                "csrf_token": self.csrf_token(response),
                "password": "wrong-password",
            },
        )

        self.assertIn(b"password didn&#39;t match", response.data)
        self.assertNotIn(b'name="picture"', response.data)

    def test_authenticated_admin_can_upload_image(self):
        response = self.sign_in()
        self.assertIn(b"Manage the reveal.", response.data)
        csrf = self.csrf_token(response)

        image_data = io.BytesIO()
        Image.new("RGB", (4, 4), "purple").save(image_data, format="PNG")
        image_data.seek(0)
        upload_response = self.client.post(
            "/admin/upload",
            data={
                "csrf_token": csrf,
                "picture": (image_data, "picture.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(upload_response.status_code, 200)
        self.assertIn(b"Picture uploaded.", upload_response.data)
        self.assertIn(b'class="image-frame"', self.client.get("/").data)
        image = app.latest_image()
        self.assertIsNotNone(image)
        with Image.open(image) as saved_image:
            self.assertEqual(saved_image.format, "WEBP")

    def test_admin_upload_rejects_missing_csrf_token(self):
        self.sign_in()
        response = self.client.post(
            "/admin/upload",
            data={"picture": (io.BytesIO(b"not an image"), "picture.png")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"refresh and try again", response.data)


if __name__ == "__main__":
    unittest.main()
