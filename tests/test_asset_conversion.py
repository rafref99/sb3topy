import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from sb3topy import config
from sb3topy.unpacker.convert import Convert


class AssetConversionTests(unittest.TestCase):
    def test_missing_costume_fallback_is_saved_in_assets_directory(self):
        with tempfile.TemporaryDirectory() as output_dir:
            assets_dir = os.path.join(output_dir, "assets")
            os.makedirs(assets_dir)

            converter = Convert.__new__(Convert)
            converter.output_dir = output_dir
            converter.config = config.snapshot_config()

            md5ext = f"{'a' * 32}.png"
            original, converted = converter.convert_costume(md5ext)

            self.assertEqual(original, md5ext)
            self.assertEqual(converted, f"{'a' * 32}-fallback.png")
            self.assertTrue(os.path.isfile(os.path.join(assets_dir, converted)))
            self.assertFalse(os.path.exists(os.path.join(output_dir, converted)))

    def test_mp3_output_name_preserves_hash_characters(self):
        with tempfile.TemporaryDirectory() as output_dir:
            assets_dir = os.path.join(output_dir, "assets")
            os.makedirs(assets_dir)

            converter = Convert.__new__(Convert)
            converter.output_dir = output_dir
            converter.convert_timeout = None
            converter.config = SimpleNamespace(
                MP3_COMMAND="converter {INPUT} {OUTPUT}",
                RECONVERT_SOUNDS=False,
            )

            md5ext = f"{'a' * 31}3.mp3"
            expected = f"{'a' * 31}3-mp3.wav"
            with open(os.path.join(assets_dir, expected), "wb") as sound_file:
                sound_file.write(b"wav")

            with mock.patch("sb3topy.unpacker.convert.subprocess.run") as run:
                converted = converter.convert_mp3(md5ext)

            self.assertEqual(converted, expected)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
