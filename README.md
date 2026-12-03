<p align="center">
  <img src="llplayer/assets/icon.svg" alt="LIDS Player logo" width="112" height="112">
</p>

# LIDS Player

Learn languages while watching local videos or YouTube. Follow dialogue with karaoke word highlighting, readings above every word, noun gender coloring, blur-to-test translations, one-tap word lookup with Anki export and AI explanations, and a searchable dual-language transcript.

LIDS stands for **Language Immersion via Dual Subtitles**. Inspired by [umlx5h/LLPlayer](https://github.com/umlx5h/LLPlayer), this project brings an interactive language-learning workflow to a native cross-platform player.

![LIDS Player playing Sintel with Japanese karaoke word tiles, furigana, romaji, English translation, and a searchable transcript](docs/screenshots/player.png)

*Sintel* © copyright Blender Foundation · [durian.blender.org](https://durian.blender.org/) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Download

Get the early preview from [GitHub Releases](https://github.com/ArsalanDotMe/LIDS-Player/releases).

| Platform | How to run |
| --- | --- |
| Windows x64 | Extract the Windows ZIP and open `LIDS Player.exe`. Keep the extracted folder together. |
| macOS Apple Silicon | Open the DMG and drag `LIDS Player.app` to Applications. A ZIP is also available. The preview is not notarized; you may need to allow it in System Settings → Privacy & Security. |
| Linux | Follow the [build and run from source guide](docs/building.md#linux-build-and-run-from-source). |

This is an early preview. Expect bugs and changes to settings between releases. Speech models download separately when first used. Translation and AI explanation providers may require an account or API key.

## Watch and learn

- **Karaoke word highlighting:** every word lights up as it is spoken in **Word** or smooth **Sweep** karaoke mode — synced to YouTube word-timed captions (`json3`/VTT), ASS karaoke tags, Whisper word timestamps, or smart phonetic timing on any SRT/VTT/ASS file.
- **Readings above & below every word:** automatic Japanese furigana aligned directly over Kanji and Hepburn romaji below every word (plus Korean, Cyrillic, and Greek transliteration).
- **Tap any word · save to Anki:** click any word to open a draggable study card with **Say** and **Slowly** pronunciation audio, contextual & expandable dictionary meanings, known-word tracking (**I know this**), direct **AnkiConnect** sync or **Anki TSV deck export**, and **Explain with AI**.
- **Blur your language to test yourself:** blur the translation line (`B` or the **Blur** button) and hover or click to reveal it when you want to check your comprehension.
- **Noun gender coloring:** automatically color German (`der` blue, `die` pink, `das` green), French, and Spanish nouns by grammatical gender.
- **Your text size, your background:** switch between **Tiles**, **Calm**, and **Classic** subtitle styles, resize study and translation text independently, and customize backdrop style (**Card**, **Solid**, **Minimal**) and opacity live from **Style**.
- **Local files & YouTube videos:** open or drop local videos (auto-loading embedded tracks and language-tagged sidecars like `movie.ja.srt` and `movie.en.srt`) or open any YouTube / online URL with automatic manual & auto-caption discovery.
- **Speech subtitles, translation & OCR:** generate subtitles as you watch with faster-whisper or whisper.cpp, translate with Google, DeepL, Azure, Ollama, LM Studio, or OpenAI-compatible services, turn bitmap subtitles into text with OCR, and export any track as SRT.

## Interactive study workflow

### Tap any word for audio, dictionary, Anki, and AI explanations

Click any word tile in the subtitle overlay (or in the transcript) to pause playback and inspect it. Hear normal or slowed pronunciation (**Say** / **Slowly**), expand dictionary definitions, mark words you already know, send flashcards straight to Anki via AnkiConnect (or export an Anki `.tsv` deck), or ask an LLM to explain the word in context.

![Word lookup popover showing kanji reading, Say and Slowly pronunciation buttons, dictionary definitions, I know this, Anki export, and Explain with AI](docs/screenshots/word-popover.png)

### Calm style, sweep karaoke, and blur-to-test

Switch to **Calm** style with **Sweep** karaoke for a distraction-free overlay, and press **B** (or click **Blur**) to blur your native translation until you hover or click to peek.

![Calm subtitle style with smooth sweep karaoke and blurred English translation for self-testing](docs/screenshots/blur-calm-sweep.png)

### Noun gender coloring for German, French, and Spanish

When studying German, nouns are colored by grammatical gender — masculine (`der`) in blue, feminine (`die`) in pink, and neuter (`das`) in green — with punctuation kept cleanly outside word tiles.

![German subtitles with nouns colored by grammatical gender: Drache in blue, Schwert in green, and Welt in pink](docs/screenshots/german-genders.png)

### Customize style, size, background, and subtitles

Open **Style** in the player bar to tune word style, karaoke mode, language aids, text sizes, and backdrop opacity in real time. Open **Subtitles** to pick embedded tracks, YouTube/online captions, local files, speech generation, or live translation.

<table>
  <tr>
    <td align="center" width="52%">
      <img src="docs/screenshots/study-style.png" alt="Study and style appearance panel with Tiles, Calm, Classic, karaoke modes, language aids, text sizes, background opacity, and Anki export" width="320">
      <br><sub><strong>Study &amp; style</strong> live appearance controls</sub>
    </td>
    <td align="center" width="48%">
      <img src="docs/screenshots/subtitles.png" alt="The subtitle picker showing dual Japanese and English online subtitle tracks" width="340">
      <br><sub><strong>Subtitles</strong> picker for local, embedded, and YouTube captions</sub>
    </td>
  </tr>
</table>

## Getting started

1. Choose the language you speak and the language you’re learning on first launch.
2. Open or drop a local video, or click **Open URL…** (`Ctrl+L`) and paste a YouTube link.
3. Open **Subtitles** to choose embedded or YouTube captions, load local files (Shift-drop loads the secondary track), generate subtitles from speech, or translate the other track.
4. Click **Style** to pick **Tiles** or **Calm**, **Word** or **Sweep** karaoke, readings, gender colors, text size, and background opacity, or press **B** to blur translations.
5. Tap any word to hear it, inspect definitions, mark it known, save it to Anki, or explain it with AI.

Press **F1** for all shortcuts. See the [usage and service setup guide](docs/usage.md) for YouTube setup, AnkiConnect, AI explanations, translation providers, speech models, OCR, and subtitle controls.

## Build and contribute

See [building from source](docs/building.md) for Linux, macOS, and Windows setup, native packaging, and playback checks. Development uses Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --python 3.12.13 --extra asr --extra dev --locked
uv run --no-sync llplayer
```

Install FFmpeg first for speech extraction and image subtitles. Read [CONTRIBUTING.md](CONTRIBUTING.md) before contributing.

## Credits and license

Thanks to [umlx5h/LLPlayer](https://github.com/umlx5h/LLPlayer) for the inspiration. The original project has its own code, assets, identity, and license.

The current first-party code and authored assets use the [MIT license](LICENSE). Bundled dependencies retain their own licenses, including LGPL components. See [third-party notices](THIRD_PARTY_NOTICES.md) for attribution, source, and redistribution details.
