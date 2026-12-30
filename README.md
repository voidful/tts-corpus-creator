# tts-corpus-creator

Plan one utterance per line, generate audio and resume interrupted batches.
Start with a preview. No provider, credentials, FFmpeg or third-party Python
packages are needed to count lines and see output names.

[Examples](examples) · [Dependencies](requirements.txt)

## Preview a Chinese corpus

Run from this checkout with Python 3.9+.

```sh
python -m ttscorpus examples/zh-TW.txt --provider mac --language zh-TW --output corpus --deduplicate
```

The [sample](examples/zh-TW.txt) contains one blank line and one duplicate.
The preview lists **3 pending clips**, 7 Unicode characters and 21 UTF-8
bytes. Omitting `--deduplicate` retains four clips, including both copies of
the repeated sentence. Lines are trimmed, blank lines skipped, and distinct
punctuation or spelling is preserved.

* The default and `--dry-run` only read files. `--json` emits a manifest
  with original line numbers, text, filenames and status. Keep it private
  if the input contains sensitive text.
* Character and byte counts cover pending text, not prices, provider quotas
  or billed units. Retried requests may incur charges even if no audio arrives.
* Use a separate output directory for each provider account, server or voice
  configuration. Only one writer should run per directory.

## Generate and resume

Install the FFmpeg executable and the selected provider's dependencies.
Adding **`--run`** starts synthesis. External services receive your text
and may charge your account.

```sh
# Local macOS example. List installed voices first.
say -v '?'
python -m ttscorpus examples/zh-TW.txt --provider mac --language zh-TW \
  --output corpus --deduplicate --run
```

Each complete directory contains `audio.mp3` or `audio.wav` and `record.json`.
The ID depends on provider, language, requested voice, trimmed text and
occurrence number. Reordering rows preserves clip paths. The default
macOS voice is the first installed match. For reproducibility, specify
`--voice` with the full name from `say -v '?'`.

Rerun the same command after an interruption. Each clip is decoded with
FFmpeg before publishing the directory. The next preview checks its SHA-256
against the saved record. An altered clip or incomplete record stops the
batch before synthesis. Inspect it or select a new directory. Removing
a line from the source does not delete any recordings. Preview again
with `--json` to list only the current selection.

## Providers

| `--provider` | Setup | Output |
| --- | --- | --- |
| `mac` | macOS `say` and FFmpeg with libmp3lame | MP3 |
| `android` | `pip install requests` and `--server URL` for your [Android server](https://github.com/voidful/android-tts-server) | WAV |
| `gtts` | `pip install gtts` and network access | MP3 |
| `google-cloud` | `pip install google-cloud-texttospeech` and credentials configured outside the project | MP3 |

Pass a language code supported by that provider. Preview does not query
voices or authenticate. Google Cloud uses randomized voice and prosody
settings, so a new run in another directory may sound different.

For individual clips the Python adapters are still callable. For example,
on macOS with an installed Taiwanese Mandarin voice and a new output path

```python
from ttscorpus.source import MAC

speaker = MAC()
speaker("早安。", "morning", lang="zh-TW")
```

Run `python -m unittest -v test_batch` for local tests. The resume test
generates small WAV fixtures and never calls a speech service.
