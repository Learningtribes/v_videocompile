
import os
import shutil
import sys
import unittest

"""
build test

"""
sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))
    )
from v_videocompile import FFMPEG_SHA256, FFMPEG_URL, VideoCompile


class BuildTest(unittest.TestCase):
    """
    Simple build test -- checks 'check', and that the pin is intact.
    """

    def setUp(self):
        self.V = VideoCompile()

    def test_check_matches_reality(self):
        """
        check() must agree with whether ffmpeg is actually on PATH.

        Presence is decided by shutil.which, not by `os.system('ffmpeg')`:
        bare `ffmpeg` prints its usage banner and exits 1 even when installed,
        so the exit code says nothing about presence.
        """
        present = shutil.which('ffmpeg') is not None
        self.assertEqual(self.V.check(), present)

    def test_pin_is_the_production_build(self):
        """The URL and checksum must describe the 4.2.1 artefact, not a moving tag."""
        self.assertIn('old-releases', FFMPEG_URL)
        self.assertIn('4.2.1', FFMPEG_URL)
        self.assertNotIn('ffmpeg-release', FFMPEG_URL)
        self.assertEqual(len(FFMPEG_SHA256), 64)


def main():
    unittest.main()


if __name__ == '__main__':
    sys.exit(main())
