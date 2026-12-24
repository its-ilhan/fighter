"""Checks that pictures and sounds become a video that a phone can play."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import make_clip                                             # noqa: E402

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None


class Clip(unittest.TestCase):
    def test_sounds_land_at_their_time(self):
        track = make_clip.mix_sounds([[0.5, "hit_heavy"], [0.9, "no_such_sound"], [5.0, "ko"]], 2.0)
        self.assertEqual(len(track), 2 * make_clip.RATE)
        self.assertEqual(float(np.abs(track[:make_clip.RATE // 2 - 10]).max()), 0.0)
        self.assertGreater(float(np.abs(track[make_clip.RATE // 2:][:4000]).max()), 0.2)

    @unittest.skipIf(imageio_ffmpeg is None, "run setup_avatars.bat for the video part")
    def test_video(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name) / "ছবি folder"             # names with other letters have to work too
            folder.mkdir()
            for i in range(45):
                picture = np.full((1280, 720, 3), (i * 5, 80, 160), np.uint8)
                (folder / f"{i:05d}.jpg").write_bytes(cv2.imencode(".jpg", picture)[1].tobytes())
            (folder / "clip.json").write_text(json.dumps({"fps": 30, "pictures": 45, "sounds": [[0.2, "ko"]], "music": "street"}))
            out = Path(name) / "new" / "KO 2026.mp4"
            make_clip.main(folder, out)
            about = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(out)], capture_output=True, text=True, errors="replace").stderr
        self.assertRegex(about, r"h264.*yuv420p.*720x1280")
        self.assertRegex(about, r"aac.*stereo")
        seconds = float(re.search(r"Duration: 00:00:(\d+\.\d+)", about).group(1))
        self.assertAlmostEqual(seconds, 1.5, delta=0.1)


if __name__ == "__main__":
    unittest.main()
