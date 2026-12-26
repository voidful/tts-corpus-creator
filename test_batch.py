import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from ttscorpus.batch import build_plan, generate
from ttscorpus.source import MAC


class CorpusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "中文.txt"
        self.source.write_text("\ufeff早安。\r\n\n你好 \n早安。\n再見\n", encoding="utf-8")
        self.dest = self.root / "data"

    def plan(self):
        return build_plan(self.source, self.dest, "android", "zh-TW", True)

    def test_offline_plan(self):
        result = subprocess.check_output([
            sys.executable, "-S", "-m", "ttscorpus", str(self.source),
            "--output", str(self.dest), "--provider", "google-cloud", "--language", "zh-TW",
            "--json", "--deduplicate",
        ])
        plan = json.loads(result)
        self.assertEqual((plan["planned"], plan["characters"], plan["utf8_bytes"]), (3, 7, 21))
        self.assertEqual((plan["blank"], plan["duplicates"]), (1, 1))
        self.assertFalse(self.dest.exists())

    def test_reordering_and_repeats(self):
        plan = build_plan(self.source, self.dest, "mac", "zh-TW")
        self.assertEqual(len({row["file"] for row in plan["items"]}), 4)
        self.source.write_text("再見\n你好\n早安。\n早安。\n", encoding="utf-8")
        reordered = build_plan(self.source, self.dest, "mac", "zh-TW")
        self.assertEqual(sorted(i["file"] for i in plan["items"]),
                         sorted(i["file"] for i in reordered["items"]))

    @patch("subprocess.check_output", return_value="Voice (Taiwan) zh_TW    # test\n")
    def test_voice_name_with_spaces(self, mocked):
        self.assertEqual(MAC().speaker_profile["zh_TW"], ["Voice (Taiwan)"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_resume(self):
        calls = []

        def fake(text, outfile, lang):
            calls.append(text)
            if len(calls) == 2:
                Path(outfile + ".wav").write_bytes(b"partial response")
                return
            with wave.open(outfile + ".wav", "wb") as f:
                f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                f.writeframes(b"\0\0" * 800)

        with self.assertRaisesRegex(RuntimeError, "Line 3"):
            generate(self.plan(), self.dest, fake)
        self.assertEqual(self.plan()["complete"], 1)
        generate(self.plan(), self.dest, fake)
        generate(self.plan(), self.dest, fake)
        self.assertEqual(calls, ["早安。", "你好", "你好", "再見"])
        clip = next(self.dest.rglob("audio.wav"))
        clip.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.plan()
        self.assertEqual(clip.read_bytes(), b"corrupt")
