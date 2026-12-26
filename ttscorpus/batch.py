"""Build an offline plan and resume completed, verified utterances."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

EXTENSIONS = {"mac": "mp3", "android": "wav", "google-cloud": "mp3", "gtts": "mp3"}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            result.update(block)
    return result.hexdigest()


def completed(item, output):
    clip = output / item["file"]
    folder = clip.parent
    if not os.path.lexists(folder):
        return False
    metadata = folder / "record.json"
    if (not folder.is_symlink() and metadata.is_file() and not metadata.is_symlink()
            and clip.is_file() and not clip.is_symlink() and clip.stat().st_size):
        saved = json.loads(metadata.read_text(encoding="utf-8"))
        if (isinstance(saved, dict) and saved.get("id") == item["id"]
                and saved.get("text") == item["text"] and saved.get("file") == item["file"]
                and saved.get("sha256") == digest(clip)):
            return True
    raise ValueError(f"Existing clip is incomplete or changed: {folder}. "
                     "Inspect it or choose a new output directory.")


def build_plan(source, output, provider, language, deduplicate=False, voice=None):
    if provider not in EXTENSIONS or not language.strip():
        raise ValueError("Choose a provider and a nonempty language.")
    if voice and provider != "mac":
        raise ValueError("--voice selects an installed macOS voice only.")
    output = Path(output)
    if output.exists() and not output.is_dir():
        raise ValueError(f"Output must be a directory: {output}")
    seen, items = Counter(), []
    blank = duplicates = 0
    with Path(source).open(encoding="utf-8-sig") as lines:
        for line, raw in enumerate(lines, 1):
            text = raw.strip()
            if not text:
                blank += 1
                continue
            seen[text] += 1
            if seen[text] > 1:
                duplicates += 1
                if deduplicate:
                    continue
            key = json.dumps([provider, language, voice, text, seen[text]], ensure_ascii=False)
            identifier = hashlib.sha256(key.encode()).hexdigest()
            item = {
                "id": identifier, "line": line, "text": text,
                "file": f"{identifier[:24]}/audio.{EXTENSIONS[provider]}",
            }
            item["status"] = "complete" if completed(item, output) else "pending"
            items.append(item)
    if not items:
        raise ValueError("No nonempty utterances.")
    pending = [item["text"] for item in items if item["status"] == "pending"]
    return {
        "provider": provider, "language": language, "voice": voice,
        "blank": blank, "duplicates": duplicates, "planned": len(items),
        "complete": len(items) - len(pending), "pending": len(pending),
        "characters": sum(len(t) for t in pending), "utf8_bytes": sum(len(t.encode()) for t in pending),
        "items": items,
    }


def validate_audio(clip):
    if not clip.is_file() or clip.is_symlink():
        raise ValueError(f"Provider did not produce {clip.name}")
    check = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
         "-i", str(clip), "-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if check.returncode or not check.stdout:
        raise ValueError(f"No decodable audio in {clip.name}")


def generate(plan, output, backend):
    """A completed item is a directory containing both audio and its receipt."""
    output = Path(output)
    todo = [item for item in plan["items"] if not completed(item, output)]
    if not todo:
        return
    if not shutil.which("ffmpeg"):
        raise RuntimeError("Install FFmpeg before synthesis to verify each output.")
    output.mkdir(parents=True, exist_ok=True)
    for item in todo:
        dest = output / item["file"]
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            stage = Path(tmp) / "take"
            stage.mkdir()
            try:
                backend(item["text"], str(stage / "audio"), lang=plan["language"])
                clip = stage / dest.name
                validate_audio(clip)
            except Exception as exc:
                raise RuntimeError(f"Line {item['line']} failed ({type(exc).__name__}). "
                                   "Check the provider and rerun to resume.") from exc
            record = {k: item[k] for k in ("line", "text", "id", "file")}
            record.update(provider=plan["provider"], language=plan["language"],
                          voice=plan["voice"], sha256=digest(clip))
            (stage / "record.json").write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            stage.rename(dest.parent)
