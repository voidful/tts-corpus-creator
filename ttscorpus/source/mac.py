from collections import defaultdict
from pathlib import Path
import subprocess
import tempfile


class MAC:
    def __init__(self, voice=None):
        self.voice = voice
        self.speaker_profile = self.build_voices_profile()

    def build_voices_profile(self):
        profiles = defaultdict(list)
        output = subprocess.check_output(["say", "-v", "?"], text=True)
        for line in output.splitlines():
            # A name can contain spaces and a parenthesized locale.
            fields = line.partition("#")[0].strip().rsplit(None, 1)
            if len(fields) == 2:
                name, locale = fields
                profiles[locale].append(name)
        return profiles

    def __call__(self, text, outfile, lang="en_US"):
        voices = self.speaker_profile.get(lang.replace("-", "_"), [])
        if not voices:
            raise ValueError(f"No installed voice for {lang}. Inspect say -v '?'.")
        if self.voice and self.voice not in voices:
            raise ValueError(f"Voice {self.voice!r} is not installed for {lang}.")
        output = Path(f"{outfile}.mp3")
        with tempfile.TemporaryDirectory(dir=output.parent) as folder:
            clip = Path(folder) / "speech.aiff"
            subprocess.run(["say", "-v", self.voice or voices[0], "-o", str(clip)],
                           input=text, text=True, check=True)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(clip),
                            "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", str(output)],
                           check=True)
