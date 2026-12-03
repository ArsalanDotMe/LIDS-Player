"""Tests for karaoke, furigana/romaji readings, noun gender coloring, blur self-test, word popover, Anki, AI, and YouTube captions."""
from __future__ import annotations

import json
import httpx
import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtWidgets import QTextBrowser

from llplayer import services
from llplayer.app import Window
from llplayer.core import Cue, Settings, Timeline, parse_ass_karaoke, parse_vtt_word_timings
from llplayer.linguistics import analyze_subtitle, assign_word_timings
from llplayer.study_store import AnkiCard, VocabularyStore, explain_with_ai, send_to_anki_connect
from llplayer.subtitle_overlay import WordPopover


@pytest.fixture
def window(qtbot, tmp_path):
    settings = Settings(tmp_path / "settings.json")
    settings.data.update(languages_chosen=True, primary_language="en", secondary_language="ja")
    widget = Window(settings)
    qtbot.addWidget(widget)
    widget.show()
    yield widget
    widget.close()


def test_japanese_furigana_and_hepburn_romaji():
    tokens = analyze_subtitle("挑戦しないと絶対勝てないじゃん", "ja")
    surfaces = [t.text for t in tokens]
    assert surfaces == ["挑戦", "しない", "と", "絶対", "勝てない", "じゃん"]
    assert tokens[0].furigana_segments == [("挑戦", "ちょうせん")]
    assert tokens[0].romanization == "chōsen"
    assert tokens[4].furigana_segments == [("勝", "か"), ("てない", "")]
    assert tokens[4].romanization == "katenai"

    tokens2 = analyze_subtitle("今は少しでもボールに触っていたいんだよね", "ja")
    by_text = {t.text: t for t in tokens2}
    assert by_text["今"].furigana_segments == [("今", "いま")]
    assert by_text["は"].romanization == "wa"
    assert by_text["ボール"].romanization == "bōru"
    assert "loanword" in by_text["ボール"].pos
    assert by_text["触って"].furigana_segments == [("触", "さわ"), ("って", "")]


def test_german_and_french_noun_gender_coloring():
    tokens = analyze_subtitle("Wahnsinn. Wie hast du das gemacht?", "de")
    by_text = {t.text: t for t in tokens}
    assert by_text["Wahnsinn"].gender == "m"
    assert by_text["Wahnsinn"].article == "der"
    assert by_text["Wie"].gender == ""
    assert by_text["."].is_punctuation
    assert by_text["?"].is_punctuation

    tokens2 = analyze_subtitle("Die Frau und das Kind haben eine Haustür.", "de")
    by_text2 = {t.text: t for t in tokens2}
    assert (by_text2["Frau"].gender, by_text2["Frau"].article) == ("f", "die")
    assert (by_text2["Kind"].gender, by_text2["Kind"].article) == ("n", "das")
    assert (by_text2["Haustür"].gender, by_text2["Haustür"].article) == ("f", "die")

    fr = analyze_subtitle("Une âme sœur et un dragon.", "fr")
    fr_map = {t.text: t for t in fr}
    assert fr_map["âme"].gender == "f"
    assert fr_map["dragon"].gender == "m"


def test_karaoke_timings_from_ass_vtt_json3_and_estimation():
    # ASS karaoke tags
    ass_words = parse_ass_karaoke(r"{\k50}Hello {\kf100}world", 1000, 2500)
    assert ass_words == [(1000, 1500, "Hello "), (1500, 2500, "world")]

    # WebVTT inline word timestamps (YouTube VTT)
    vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nHello<00:00:01.800><c> world</c>\n"
    vtt_map = parse_vtt_word_timings(vtt)
    assert vtt_map[(1000, 3000)] == [(1000, 1800, "Hello"), (1800, 3000, "world")]

    # YouTube json3 timed captions
    payload = json.dumps({
        "events": [
            {
                "tStartMs": 4000,
                "dDurationMs": 2000,
                "segs": [
                    {"utf8": "挑戦", "tOffsetMs": 0},
                    {"utf8": "しない", "tOffsetMs": 600},
                    {"utf8": "と", "tOffsetMs": 1400},
                ],
            }
        ]
    })
    tl = services.parse_youtube_json3(payload)
    assert len(tl.cues) == 1
    assert tl.cues[0].text == "挑戦しないと"
    assert tl.cues[0].words == [(4000, 4600, "挑戦"), (4600, 5400, "しない"), (5400, 6000, "と")]

    tokens = assign_word_timings(analyze_subtitle("挑戦しないと", "ja"), 4000, 6000, tl.cues[0].words)
    assert tokens[0].start_ms == 4000 and tokens[0].end_ms == 4600
    assert tokens[1].start_ms == 4600 and tokens[1].end_ms == 5400

    # Estimation fallback when no word timings exist
    est = assign_word_timings(analyze_subtitle("Wahnsinn Wie", "de"), 0, 2000, None)
    assert est[0].start_ms == 0 and est[-1].end_ms == 2000
    assert est[0].end_ms == est[1].start_ms


def test_youtube_captions_discovery_and_remote_loading(window, qtbot, monkeypatch):
    json3_ja = json.dumps({
        "events": [{"tStartMs": 0, "dDurationMs": 3000, "segs": [{"utf8": "ボール", "tOffsetMs": 0}, {"utf8": "に", "tOffsetMs": 1500}]}]
    }).encode()
    vtt_en = b"WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nTo the ball.\n"

    def handler(request):
        if "lang=ja" in str(request.url):
            return httpx.Response(200, content=json3_ja)
        return httpx.Response(200, content=vtt_en)

    real_client = httpx.Client
    monkeypatch.setattr(services.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(services, "subtitle_tracks", lambda _src: [])

    info = {
        "http_headers": {"User-Agent": "test"},
        "subtitles": {
            "ja": [{"ext": "vtt", "url": "https://yt.test/sub?lang=ja&fmt=vtt"}, {"ext": "json3", "url": "https://yt.test/sub?lang=ja&fmt=json3", "name": "Japanese"}],
            "en": [{"ext": "vtt", "url": "https://yt.test/sub?lang=en", "name": "English"}],
        },
        "automatic_captions": {
            "ja": [{"ext": "json3", "url": "https://yt.test/auto?lang=ja", "name": "Japanese"}],
        },
    }
    subs = services._extract_online_subtitles(info)
    manual_ja = next(t for t in subs if t["language"] == "ja" and not t["auto"])
    assert manual_ja["ext"] == "json3"

    resolved = services.ResolvedURL("https://yt.test/video.mp4", subtitles=subs)
    window.open_media(resolved, "YouTube Demo")
    qtbot.waitUntil(lambda: bool(window.timelines[0].cues) and bool(window.timelines[1].cues), timeout=4000)
    assert window.timelines[0].cues[0].text == "To the ball."
    assert window.timelines[1].cues[0].text == "ボールに"
    assert window.timelines[1].cues[0].words == [(0, 1500, "ボール"), (1500, 3000, "に")]
    # Manual subtitle was chosen over auto-caption
    assert not window.track_boxes[1].currentData()[1]["auto"]


def test_local_language_tagged_sidecars_autoload(window, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(services, "subtitle_tracks", lambda _src: [])
    video = tmp_path / "episode.mp4"
    video.write_bytes(b"")
    Timeline([Cue(0, 2000, "Hello there")]).export(str(tmp_path / "episode.en.srt"))
    Timeline([Cue(0, 2000, "こんにちは")]).export(str(tmp_path / "episode.ja.srt"))
    window.open_media(str(video))
    qtbot.waitUntil(lambda: bool(window.timelines[0].cues) and bool(window.timelines[1].cues), timeout=3000)
    assert window.timelines[0].cues[0].text == "Hello there"
    assert window.timelines[1].cues[0].text == "こんにちは"


def test_interactive_overlay_karaoke_calm_and_blur_peek(window, qtbot):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QEnterEvent

    window.timelines = [
        Timeline([Cue(0, 3000, "But you can't win if you don't try.")]),
        Timeline([Cue(0, 3000, "挑戦しないと絶対勝てないじゃん")]),
    ]
    window.tick()
    assert window.study_overlay.isVisible()
    assert len(window.study_overlay.karaoke.tokens) == 6
    assert window.study_overlay.translation.text() == "But you can't win if you don't try."

    # Sweep karaoke & Calm style toggle
    window.cycle_karaoke_mode()
    assert window.settings.data["karaoke_mode"] == "Sweep"
    window.cycle_subtitle_style()
    assert window.settings.data["subtitle_style"] == "Calm"
    assert window.study_overlay.karaoke.subtitle_style == "Calm"

    # Blur translation to test yourself + hover to peek
    window.toggle_blur_translation()
    assert window.settings.data["blur_translation"] is True
    assert window.study_overlay.translation._blur.isEnabled() is True
    window.study_overlay.translation.enterEvent(QEnterEvent(QPointF(), QPointF(), QPointF()))
    assert window.study_overlay.translation._blur.isEnabled() is False
    window.study_overlay.translation.leaveEvent(QEvent(QEvent.Type.Leave))
    assert window.study_overlay.translation._blur.isEnabled() is True

    # Classic mode switches back to classic labels
    window.cycle_subtitle_style()
    assert window.settings.data["subtitle_style"] == "Classic"
    assert not window.study_overlay.isVisible()
    assert window.labels[1].isVisible()


def test_word_popover_known_anki_pronounce_and_ai(window, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(services.Translator, "translate", lambda _self, word: "ball")
    monkeypatch.setattr("llplayer.app.lookup_dictionary", lambda *a, **kw: {
        "reading": "ぼーる", "romanization": "bōru", "context_meaning": "ball",
        "entries": [("noun", ["ball", "sphere"])], "note": 'noun · loanword ("ball")', "emoji": "🏀",
    })
    anki_requests = []
    def anki_handler(request):
        body = json.loads(request.content)
        anki_requests.append(body["action"])
        return httpx.Response(200, json={"result": 1001, "error": None})
    anki_client = httpx.Client(transport=httpx.MockTransport(anki_handler))
    monkeypatch.setattr("llplayer.study_store.httpx.Client", lambda **kwargs: anki_client)

    pronounced = []
    monkeypatch.setattr(window, "pronounce_word", lambda w, lang, slow=False: pronounced.append((w, lang, slow)))

    window.timelines = [
        Timeline([Cue(0, 4000, "but I just wanted to play for a little while longer.")]),
        Timeline([Cue(0, 4000, "今は少しでもボールに触っていたいんだよね")]),
    ]
    window.tick()
    token = next(t for t in window.study_overlay.karaoke.tokens if t.text == "ボール")
    window.lookup("ボール", 1, token=token)
    assert isinstance(window.lookup_dialog, WordPopover)
    popover = window.lookup_dialog
    browser = popover.findChild(QTextBrowser)
    qtbot.waitUntil(lambda: browser.toPlainText() == "ball", timeout=2000)

    # Say and Slowly buttons
    popover.say_button.click()
    popover.slow_button.click()
    assert pronounced == [("ボール", "ja", False), ("ボール", "ja", True)]

    # I know this persistence
    popover.known_button.click()
    assert window.vocab.is_known("ja", "ボール")
    reloaded = VocabularyStore(window.vocab.path)
    assert reloaded.is_known("ja", "ボール")

    # + Anki button (AnkiConnect + local store + TSV export)
    popover.anki_button.click()
    qtbot.waitUntil(lambda: "Added to Anki" in popover.anki_button.text(), timeout=2000)
    assert anki_requests == ["createDeck", "addNote"]
    assert window.vocab.has_anki_card("ja", "ボール")
    tsv_path = tmp_path / "deck.tsv"
    assert window.vocab.export_anki_tsv(tsv_path, "Japanese Shows") == 1
    tsv_text = tsv_path.read_text(encoding="utf-8")
    assert "#deck:Japanese Shows" in tsv_text and "ボール" in tsv_text and "ball" in tsv_text

    # Explain with AI (local structured fallback when Google provider is selected)
    popover.ai_button.click()
    qtbot.waitUntil(lambda: popover.ai_label.isVisible() and "Grammar:" in popover.ai_label.text(), timeout=2000)
    popover.close()


def test_ai_explainer_with_openai_provider(monkeypatch):
    client = httpx.Client(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": "• Meaning: madness/amazing\n• Masculine noun (der Wahnsinn)"}}]})
    ))
    monkeypatch.setattr("llplayer.study_store.httpx.Client", lambda **kwargs: client)
    settings = {"provider": "OpenAI", "endpoint": "https://api.openai.com/v1", "model": "gpt-4o-mini", "api_key": "test"}
    result = explain_with_ai("Wahnsinn", "German", "English", "Wahnsinn.", "Amazing!", settings)
    assert "der Wahnsinn" in result
