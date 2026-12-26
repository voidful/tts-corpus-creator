"""Plan a UTF-8 text corpus. Only --run calls a speech provider."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

from .batch import EXTENSIONS, build_plan, generate


def provider(args):
    from .source import AndroidTTS, GoogleCloud, GoogleTTS, MAC

    if args.provider == "mac":
        return MAC(voice=args.voice)
    if args.provider == "android":
        if not args.server:
            raise ValueError("Android generation needs --server URL")
        return AndroidTTS(args.server)
    return GoogleCloud() if args.provider == "google-cloud" else GoogleTTS()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 file with one utterance per line")
    parser.add_argument("--output", type=Path, default=Path("corpus"), help="Corpus directory")
    parser.add_argument("--provider", choices=EXTENSIONS, required=True)
    parser.add_argument("--language", required=True, help="Language code for the selected provider")
    parser.add_argument("--voice", help="Exact installed macOS voice name")
    parser.add_argument("--server", help="Android TTS service URL")
    parser.add_argument("--deduplicate", action="store_true", help="Keep the first copy of each stripped line")
    parser.add_argument("--json", action="store_true", help="Include source text and output paths in a JSON manifest")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    mode.add_argument("--run", action="store_true", help="Synthesize pending lines. May send text and incur charges.")
    args = parser.parse_args()

    def inspect():
        return build_plan(args.input, args.output, args.provider, args.language, args.deduplicate, args.voice)

    try:
        plan = inspect()
        if args.run and plan["pending"]:
            if not shutil.which("ffmpeg"):
                parser.error("Install FFmpeg before synthesis.")
            try:
                backend = provider(args)
            except Exception as exc:
                parser.error(f"Could not start {args.provider} ({type(exc).__name__}). "
                             "Check provider settings and dependencies.")
            generate(plan, args.output, backend)
            plan = inspect()
    except (ValueError, ImportError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        if not args.run:
            print("Preview only. No provider calls or files written.")
        print(f"{plan['planned']} planned, {plan['complete']} complete, {plan['pending']} pending")
        print(f"{plan['blank']} blank lines, {plan['duplicates']} duplicates found")
        print(f"Pending text: {plan['characters']} characters, {plan['utf8_bytes']} UTF-8 bytes")
        for item in plan["items"]:
            print(f"Line {item['line']}  {item['status']}  {args.output / item['file']}")


if __name__ == "__main__":
    main()
