from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from app.services.artwork import save_concert_image
from app.services.auth import Actor, AuthorizationError
from app.views.home import concert_image_path


class ConcertArtworkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        patcher = patch(
            "app.services.artwork.ARTWORK_DIRECTORY",
            Path(self.directory.name),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _image_bytes() -> bytes:
        content = BytesIO()
        Image.new("RGB", (80, 60), "#d65a87").save(content, format="PNG")
        return content.getvalue()

    def test_admin_upload_is_normalized_and_saved_per_concert(self) -> None:
        admin = Actor(user_id=1, full_name="Test Admin", role="ADMIN")

        saved_path = save_concert_image(admin, 42, self._image_bytes())

        self.assertEqual(saved_path, Path(self.directory.name) / "concert-42.jpg")
        with Image.open(saved_path) as saved_image:
            self.assertEqual(saved_image.format, "JPEG")
            self.assertEqual(saved_image.size, (80, 60))
        self.assertEqual(concert_image_path(42), saved_path)

    def test_non_admin_cannot_save_concert_artwork(self) -> None:
        finance = Actor(user_id=2, full_name="Test Finance", role="FINANCE")

        with self.assertRaises(AuthorizationError):
            save_concert_image(finance, 42, self._image_bytes())

        self.assertFalse(any(Path(self.directory.name).iterdir()))

    def test_invalid_image_is_rejected(self) -> None:
        admin = Actor(user_id=1, full_name="Test Admin", role="ADMIN")

        with self.assertRaisesRegex(ValueError, "not a valid supported image"):
            save_concert_image(admin, 42, b"not an image")


if __name__ == "__main__":
    unittest.main()
