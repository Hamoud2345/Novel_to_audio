# narrator

Turn a novel (PDF) into a **multi-voice audiobook** using local, open-source
text-to-speech. The narrator reads the prose, detects who is speaking each line
of dialogue, and gives each character their own voice — all offline, no API keys.

```
PDF ──▶ extract ──▶ clean ──▶ chapters ──▶ segment ──▶ attribute ──▶ cast ──▶ synth ──▶ assemble ──▶ chapter MP3s
       (pypdf)    (de-hyphenate,  (Chapter N /  (narration vs   (who speaks  (speaker→  (local   (concat +
                   strip headers)  ROMAN)        "dialogue")      each line)   voice)    TTS)     pauses)
```

## Why this design

- **Local & free.** The real voice engine is [Kokoro](https://github.com/hexgrad/kokoro)
  (~82M params, Apache-2.0, runs on CPU) with many male/female English voices —
  ideal for casting characters.
- **Pluggable backends.** TTS sits behind a small interface
  (`narrator.tts.base.TTSBackend`). Four are included:
  - **`voxtral`** — Mistral's Voxtral-4B-TTS (open-weight, CC BY-NC 4.0); top-tier
    quality, served over an OpenAI-compatible endpoint (local vLLM or Mistral API).
    Needs a 16GB+ GPU locally, or an API key.
  - **`kokoro`** — high-quality local neural voices (downloads ~330MB of weights
    from HuggingFace on first run; runs on CPU).
  - **`espeak`** — fully offline formant synthesis via the `espeak-ng` binary.
    Robotic, but **no download** and real multi-voice audio anywhere.
  - **`silent`** — dependency-free, renders correctly-timed silence for dev/CI.
- **No ffmpeg required.** MP3 output is encoded with `lameenc` (a pip wheel).
- **Multi-voice without an LLM.** Dialogue attribution uses speech-verb tags
  (`"…," said Holmes`), pronoun resolution (`"…," he muttered` → most recent male
  speaker), and turn-taking in untagged exchanges. Name variants are unified
  (`Captain Reynolds` → `Reynolds`).

## Install

```bash
pip install -e .            # core pipeline (silent backend works immediately)
pip install -e ".[kokoro]"  # add the real local neural TTS
pip install -e ".[dev]"     # tests
```

For the best Kokoro quality, also install the `espeak-ng` system package
(used to pronounce out-of-vocabulary words), e.g. `apt install espeak-ng`.

## Usage

Preview the detected chapters and cast — fast, needs no model:

```bash
narrator cast book.pdf
```

```
Chapters (2):
  [01] Chapter 1  (9 segments, 4 dialogue)
  [02] Chapter 2  (9 segments, 5 dialogue)

Cast (3):
  Narrator   -> narrator
  Reynolds   -> m1
  Mary       -> f1
```

Render the audiobook with the real local model:

```bash
narrator run book.pdf --backend kokoro --out audiobook/
```

Render with **Voxtral (Mistral TTS)** — highest quality. By default this targets
the **Mistral hosted API**; just provide a key (no GPU needed):

```bash
export MISTRAL_API_KEY=...        # from https://console.mistral.ai/
narrator run book.pdf --backend voxtral --out audiobook/
```

The backend **discovers your account's voices** (`GET /v1/audio/voices`) and
auto-assigns them by gender — `m*` → male, `f*` → female, narrator → neutral —
so casting works out of the box. Pin specific voices with `voxtral_voices` in the
config (internal id → a voice `id` or `slug`, e.g. `{ "m1": "en_paul_neutral" }`).
Each voice is tried by UUID `id` first, then `slug`.

Hear it in ~2 minutes without the full pipeline:

```bash
pip install mistralai && export MISTRAL_API_KEY=...
python scripts/mistral_tts_demo.py     # lists voices, writes voxtral_*.mp3
```

**Run it locally instead** (open-weight, CC BY-NC 4.0): point at a local server —
```bash
vllm serve mistralai/Voxtral-4B-TTS-2603 --omni        # needs vLLM>=0.18 + 16GB GPU
narrator run book.pdf --backend voxtral \
  -c <(echo 'voxtral_base_url: http://localhost:8000/v1
voxtral_model: mistralai/Voxtral-4B-TTS-2603')
```
No GPU? The community CPU port (`voxtral-server` / `voxtral-tts.c`) exposes the
same API — experimental and slow, good for overnight batches. For fast CPU
rendering, prefer `kokoro`.

Render real audio offline with no downloads (needs `espeak-ng` installed):

```bash
narrator run book.pdf --backend espeak --out audiobook/
```

Dry-run the entire pipeline with the dependency-free backend (produces
correctly-timed silent MP3s plus a `manifest.json` and `cast.txt`):

```bash
narrator run book.pdf --backend silent --out draft/
```

> **Note on `kokoro`:** the model weights are fetched from `huggingface.co` on
> first use. In a restricted/offline environment that blocks HuggingFace, either
> pre-download the model where you have access (set `HF_HOME` and copy the cache
> in) or use the `espeak` backend, which needs no download.

Single-voice (classic audiobook) instead of multi-voice:

```bash
narrator run book.pdf --single-voice
```

### Config file

All tuning lives in `narrator.config.Config` and can be supplied as YAML
(see [`config.example.yaml`](config.example.yaml)):

```bash
narrator run book.pdf -c config.example.yaml
```

You can pin specific characters to specific voices via `voice_overrides`, e.g.
`{ "Sherlock": "m1", "Watson": "m2" }`.

## Output

```
audiobook/
  01_Chapter_1.mp3
  02_Chapter_2.mp3
  manifest.json     # source, backend, sample rate, full cast, per-chapter stats
  cast.txt          # human-readable speaker -> voice mapping
```

## Project layout

```
src/narrator/
  config.py            # Config dataclass (+ YAML)
  pipeline.py          # orchestration: narrate(), cast_preview()
  cli.py               # `narrator run` / `narrator cast`
  extract/             # pdf.py (pypdf), clean.py (de-hyphenate, strip headers)
  structure/           # chapters.py, segment.py, attribution.py, model.py
  voices/              # gender.py (heuristic), casting.py (speaker -> voice)
  tts/                 # base.py, silent.py, kokoro_backend.py
  audio/               # assemble.py (pauses + lameenc MP3)
tests/                 # pytest suite for every stage + end-to-end
```

## How dialogue attribution works

Each dialogue segment is assigned a speaker by, in order of confidence:

1. **Explicit tag** — a speech verb next to a name: `"…," said Holmes` or
   `Watson asked, "…"`.
2. **Pronoun tag** — `"…," he muttered` resolves to the most recently mentioned
   male character (and likewise she/they).
3. **Turn-taking** — an untagged back-and-forth alternates between the two most
   recent distinct speakers.

Anything still unresolved keeps a single stable "unknown speaker" voice. This is
a heuristic, not perfect; for tricky books, set `voice_overrides` or run
`narrator cast` to inspect and adjust.

## Testing

```bash
pytest
```

The suite covers cleaning, chaptering, segmentation, attribution (tags,
pronouns, turn-taking, title unification), casting determinism, MP3 assembly,
and a full end-to-end run on synthetic pages.

## License

MIT.
