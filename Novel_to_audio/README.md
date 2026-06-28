# Novel to Audio

Turn a novel or book into narrated audio.

**Pipeline:** book file (`.txt` / `.pdf` / `.epub`) → **Mistral** cleans the raw
text into narration-ready prose → **edge-tts** reads it aloud into MP3 files
(one per chapter).

> Mistral is a text model, so it can't make sound itself. Its job here is to fix
> messy extraction (page numbers, broken line-wraps, headers/footers) and produce
> clean prose. The free Microsoft **edge-tts** engine does the actual narration.

## Setup

```bash
cd Novel_to_audio
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then add your Mistral API key
```

Get a Mistral API key at https://console.mistral.ai/.

## Usage

```bash
# Full run (Mistral cleanup + narration)
python main.py path/to/book.epub

# Try one chapter first
python main.py book.pdf --max-chapters 1

# Skip Mistral (narrate the raw text directly)
python main.py book.txt --no-clean

# Pick a different voice / speed
python main.py book.epub --voice en-GB-RyanNeural --rate -5%

# See available voices
python main.py --list-voices
```

Audio files land in `output/` by default.

## Options

| Flag | Description |
|------|-------------|
| `-o, --out` | Output directory (default `output/`) |
| `-v, --voice` | edge-tts voice (default `en-US-AndrewMultilingualNeural`) |
| `-r, --rate` | Speech rate, e.g. `-10%` or `+15%` |
| `-m, --model` | Mistral model id (default `mistral-small-latest`) |
| `--no-clean` | Skip the Mistral cleaning step |
| `--max-chapters N` | Only process the first N chapters (good for testing) |
| `--list-voices` | List English voices and exit |

## How it's organized

```
novel_to_audio/
  extract.py    # .txt/.pdf/.epub -> chapters of raw text
  narrate.py    # Mistral cleans each chapter for reading aloud
  tts.py        # edge-tts turns text into MP3
  pipeline.py   # orchestrates everything + CLI
main.py         # entry point
```
