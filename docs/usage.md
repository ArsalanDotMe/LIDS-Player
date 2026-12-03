# Using LIDS Player

On first launch, choose the primary language you speak and the secondary language you’re learning. Change either in **Settings → Languages**.

## Opening local videos and YouTube URLs

Open or drop a local video, audio file, or subtitle file (`Ctrl+O`), or open a YouTube or other supported online video URL (`Ctrl+L` or paste with `Ctrl+V`). Shift-drop loads secondary subtitles.

- **Local files:** LIDS Player automatically detects embedded subtitle tracks and language-tagged sidecar files alongside the video (such as `episode.ja.srt` and `episode.en.srt`, or a default `episode.srt`).
- **YouTube & online videos:** `yt-dlp` resolves video and audio streams and discovers both manual subtitles and automatic captions (preferring word-timed `json3` captions when available for accurate karaoke). Manual subtitles matching your chosen languages are selected automatically; additional manual tracks and an **Auto-captions** submenu appear under **Subtitles → Change…**. If an online video requires sign-in or age/bot verification, pick your browser under **Settings → Playback → Online video browser cookies** (and make sure Node.js, Deno, or Bun is installed for YouTube JS challenge solving).

In language setup or **Settings → Languages**, enable automatic translation if you want LIDS Player to translate the primary track whenever subtitles in your learning language are missing. Open **Subtitles** to see both sources. Each row’s **Change…** menu lets you select embedded or online tracks, find or load subtitles, generate them from speech, translate the other language, or turn the row off. **More** contains Study & style, timing offsets, subtitle export, Anki deck export, and audio track selection.

## Interactive study overlay

Click **Style** in the bottom control bar (or open **Settings → Study & Anki**) to customize the overlay live while watching:

- **Subtitle style (`G`):**
  - **Tiles:** each word sits in a clean dark rounded chip with punctuation kept outside tiles.
  - **Calm:** floating typography with no individual word boxes — only hovered, tapped, or active karaoke words receive a subtle translucent pill.
  - **Classic:** LIDS Player’s original selectable text boxes.
- **Karaoke highlighting (`K`):**
  - **Word:** lights up the currently spoken word with a teal highlight pill.
  - **Sweep:** smoothly sweeps a teal fill from left to right across the active word.
  - **Off:** disables live karaoke highlighting.
  - Exact word timing is used automatically when available (YouTube `json3` / VTT inline word tags, ASS `{\k}` / `{\kf}` karaoke tags, and `faster-whisper` word timestamps); otherwise LIDS Player estimates per-word timing phonetically across each cue.
- **Readings above & below every word:** toggle Japanese furigana aligned over Kanji (`Show readings`) and Hepburn romaji / script transliteration (`Show romanization`) independently. Korean Hangul, Cyrillic, and Greek scripts also receive transliteration.
- **Noun gender coloring:** color German (`der` blue, `die` pink, `das` green), French (`le` / `la`), and Spanish (`el` / `la`) nouns by grammatical gender.
- **Blur translation (`B`):** click **Blur** in the bottom bar or press **B** to blur the native translation line so you can test your comprehension. Hover or click the blurred line at any time to peek at the translation.
- **Text size & background:** adjust study text size, translation size, backdrop opacity, and backdrop preset (**Card**, **Solid**, or **Minimal**).

## Word lookup, pronunciation, Anki, and AI explanations

Tap any word tile in the subtitle overlay (or click a word in the transcript) to open the draggable **Word lookup** popover (playback pauses automatically when **Pause on lookup** is enabled):

- **Say / Slowly:** listen to pronunciation audio at normal speed (**Say**) or 0.65× speed (**Slowly**), cached locally with OS speech fallback when offline.
- **Gloss & Dictionary meaning:** displays the translation, contextual line gloss (**In this line**), part of speech / gender article badge, and an expandable **Dictionary meaning** section.
- **I know this:** marks the word (and its base lemma) as known in your local vocabulary store (`vocabulary.json`). Known words display a subtle teal indicator bar under their tile.
- **+ Anki:** sends a formatted flashcard (word, reading/romaji, gender article, meaning, sentence, translation, media title, and timestamp) straight to Anki if **AnkiConnect** is running at the configured URL (default `http://127.0.0.1:8765`), and always saves the card to your local queue. Export queued cards at any time via **Style → Export Anki…**, **Subtitles → More → Export Anki deck**, or the **Export Anki deck** action — the resulting `.tsv` file includes `#separator:tab`, `#html:true`, and `#deck:` headers ready for direct import into Anki Desktop or AnkiMobile.
- **Explain with AI:** asks your configured LLM provider (Ollama, LM Studio, OpenAI, Claude gateway, LiteLLM, KoboldCpp, or any OpenAI-compatible endpoint) for a concise explanation of the word’s meaning, grammar, and nuance in the current sentence. When no LLM is configured, LIDS Player provides a structured local grammatical breakdown.

Click a transcript timestamp to seek, or search both languages as you type. Right-click any word tile, classic subtitle selection, or transcript row to copy, translate, or open custom browser searches. Enable automatic copying in Settings for browser dictionary extensions such as Yomitan and 10ten.

## Speech subtitles, OCR, and export

**Generate from speech** publishes results while it works, starting near playback. The chunk length defaults to 20 seconds and can be changed in Settings. Seeking prioritizes the new position. Either track can receive speech subtitles or supply the text for translation. Context length and translation prompts are configurable. Image-based subtitles are prepared for lookup around the current position. **Export subtitles** saves text, OCR, ASR, or translated results as SRT with the current delay applied.

Settings controls study & Anki options, independent subtitle fonts, outlines, colors, placement and bitmap scales, multiple word searches, translation profiles, speech engines, OCR language, credentials, and keyboard shortcuts. Multiple shortcuts can be separated by semicolons. **F1** opens the cheat sheet.

## Features

| Feature | Implementation |
| --- | --- |
| Local video/audio & network playback | Qt Multimedia with its FFmpeg backend; audio output selection, language priority, delay, looping, frame stepping, reverse, recording, zoom, rotation and custom aspect ratios |
| YouTube & online sites | `yt-dlp` resolves combined or separate video/audio streams (with JS runtime / EJS support and optional browser cookies) plus manual and automatic captions (`json3`, VTT, SRT); a local loopback proxy preserves request headers, seeking, and HLS playlists |
| Interactive word-tile & calm subtitles | Custom-rendered **Tiles**, **Calm**, and **Classic** overlays with **Word** and **Sweep** karaoke synced to `json3`/VTT/ASS/Whisper word timestamps or phonetic timing |
| Readings & transliteration | Offline Japanese morphological segmentation (`janome`) with Kanji-aligned furigana and Hepburn romaji, plus Korean, Cyrillic, and Greek transliteration |
| Noun gender coloring | Grammatical gender highlighting for German (`der`/`die`/`das`), French, and Spanish nouns |
| Blur-to-test translation | Gaussian-blurred native translation line (`B`) with hover or click to reveal |
| Word popover, TTS, Anki & AI | Draggable popover with **Say** / **Slowly** pronunciation audio, contextual & dictionary meanings, persistent **I know this** vocabulary tracking, **AnkiConnect** + Anki `.tsv` export, and **Explain with AI** |
| Dual text & bitmap subtitles | Embedded tracks through PyAV; SRT, ASS/SSA, VTT and other text formats through pysubs2; FFmpeg palette-aware PGS, DVD/VobSub, DVB and XSUB bitmap subtitles |
| Subtitle seeking, search, delay, repeat & pause | Independent primary/secondary timelines, paired searchable transcript, repeat line, and pause at cue end |
| Speech recognition | `faster-whisper` (with word timestamps) and bundled `whisper.cpp` with Metal acceleration on macOS; incremental results and downloadable models |
| OCR | Bundled Tesseract with language downloads, plus Apple Vision on macOS |
| Translation & AI providers | Google, Bing, Azure, DeepL, DeepLX, Ollama, OpenAI, LM Studio, KoboldCpp, Claude gateway, LiteLLM and custom OpenAI-compatible endpoints |
| Context-aware translation | Configurable preceding lines and prompt accompany each LLM request |
| Browser dictionary extensions | Automatic clipboard copy workflow for Yomitan / 10ten plus custom search URLs |
| Subtitle downloader | OpenSubtitles REST API, with API key, account sign-in and language selection |
| Exports | SRT export for text, speech, OCR, and translations; Anki `.tsv` deck export for saved flashcards |
| Dark theme and shortcut customization | Persistent settings, live **Style** panel, and built-in **F1** cheat sheet |

ASS inline bold, italic, underline, strikeout and color remain selectable. Bitmap cues appear as decoding progresses, and seeking prioritizes the new position. Advanced ASS animation and typesetting are outside the player’s supported inline styles. New, clone and restart window actions preserve playback workflows.

## Service setup

Google uses a public translation endpoint. The Bing public endpoint currently returns 404; its adapter reports this and suggests Azure or another provider. Availability and rate limits belong to those services. For other translation and **Explain with AI** providers, set the base URL, model, target language code and key in **Settings → Translation**. Examples:

| Provider | Base URL |
| --- | --- |
| OpenAI | `https://api.openai.com/v1` |
| Ollama | `http://localhost:11434` |
| LM Studio | `http://localhost:1234/v1` |
| DeepL Free | `https://api-free.deepl.com` |
| Azure | Your Azure Translator endpoint |

Claude uses an OpenAI-compatible gateway. Set the Azure region in Settings when your resource requires it. Credentials are saved in the user’s app configuration directory with owner-only file permissions on Unix. They are not stored in the repository or OS keychain.

### AnkiConnect setup

1. Install the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on in Anki Desktop and keep Anki open.
2. In **Settings → Study & Anki**, confirm the AnkiConnect URL (default `http://127.0.0.1:8765`), deck name (default `LIDS Player`), and note type (default `Basic`).
3. Tap any word and click **+ Anki**. If Anki is closed, cards are still saved locally and can be exported to an Anki-ready `.tsv` file from **Style → Export Anki…**.

### Speech and OCR models

Use **Settings → Speech & OCR → Download Whisper model** to save a model for either engine. For `faster-whisper`, choose a model name such as `tiny`, `base` or `small`, or a local model directory. The first run downloads it from Hugging Face. The macOS bundle includes `whisper-cli` and Tesseract. For source runs, prepare them with `scripts/build_tools.py` or configure executable paths. Select a local GGML model or download one in Settings. Tesseract includes English; download other languages in Settings using codes such as `jpn`. Apple Vision uses macOS’s installed recognition languages.
