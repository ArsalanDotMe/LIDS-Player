"""Vocabulary tracking, Anki integration, pronunciation audio, dictionary & AI explanation."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote

import httpx

from .linguistics import WordToken, word_emoji
from .native_tools import data_dir


@dataclass
class AnkiCard:
    word: str
    language: str
    meaning: str = ""
    reading: str = ""
    romanization: str = ""
    context_meaning: str = ""
    sentence: str = ""
    translation: str = ""
    pos: str = ""
    gender: str = ""
    article: str = ""
    media_title: str = ""
    timestamp_ms: int = 0
    created_at: str = ""

    def front_html(self) -> str:
        parts = []
        if self.article:
            color = {"m": "#68b5ff", "f": "#f472b6", "n": "#4ade80"}.get(self.gender, "#eef4ff")
            parts.append(f'<div style="font-size:28px;font-weight:700"><span style="color:{color}">{html.escape(self.article)}</span> {html.escape(self.word)}</div>')
        else:
            parts.append(f'<div style="font-size:30px;font-weight:700">{html.escape(self.word)}</div>')
        if self.sentence:
            parts.append(f'<div style="margin-top:10px;font-size:16px;opacity:0.85">{html.escape(self.sentence)}</div>')
        return "".join(parts)

    def back_html(self) -> str:
        parts = []
        readings = " · ".join(x for x in (self.reading, self.romanization) if x)
        if readings:
            parts.append(f'<div style="font-size:15px;opacity:0.8">{html.escape(readings)}</div>')
        if self.meaning:
            parts.append(f'<div style="font-size:22px;font-weight:700;margin-top:6px">{html.escape(self.meaning)}</div>')
        if self.context_meaning and self.context_meaning.casefold() != self.meaning.casefold():
            parts.append(f'<div style="font-size:15px;margin-top:4px">In this line: {html.escape(self.context_meaning)}</div>')
        if self.pos:
            parts.append(f'<div style="font-size:13px;opacity:0.75;margin-top:4px">{html.escape(self.pos)}</div>')
        if self.translation:
            parts.append(f'<div style="margin-top:10px;font-size:15px">{html.escape(self.translation)}</div>')
        if self.media_title:
            seconds = max(0, self.timestamp_ms) // 1000
            stamp = f"{seconds // 60}:{seconds % 60:02}"
            parts.append(f'<div style="margin-top:8px;font-size:12px;opacity:0.6">{html.escape(self.media_title)} ({stamp})</div>')
        return "".join(parts)


class VocabularyStore:
    """Persist known words and queued Anki flashcards in the user's app data directory."""

    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "vocabulary.json")
        self._known: dict[str, set[str]] = {}
        self._cards: list[dict] = []
        self.load()

    def load(self):
        self._known = {}
        self._cards = []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError, OSError):
            return
        for lang, words in (payload.get("known_words") or {}).items():
            if isinstance(words, list):
                self._known[str(lang)] = {str(w) for w in words if w}
        cards = payload.get("anki_cards") or []
        if isinstance(cards, list):
            self._cards = [dict(c) for c in cards if isinstance(c, dict) and c.get("word")]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "known_words": {lang: sorted(words) for lang, words in sorted(self._known.items()) if words},
            "anki_cards": self._cards,
        }
        fd, name = tempfile.mkstemp(dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, ensure_ascii=False)
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    @staticmethod
    def _key(word: str, lemma: str = "") -> str:
        return (lemma or word).strip().casefold()

    def is_known(self, language: str, word: str, lemma: str = "") -> bool:
        lang = (language or "und").split("-")[0].lower()
        bucket = self._known.get(lang, set())
        return self._key(word, lemma) in bucket or word.strip().casefold() in bucket

    def set_known(self, language: str, word: str, known: bool, lemma: str = "") -> bool:
        lang = (language or "und").split("-")[0].lower()
        bucket = self._known.setdefault(lang, set())
        key = self._key(word, lemma)
        surface_key = word.strip().casefold()
        if known:
            if key:
                bucket.add(key)
            if surface_key:
                bucket.add(surface_key)
        else:
            bucket.discard(key)
            bucket.discard(surface_key)
        self.save()
        return known

    def toggle_known(self, language: str, word: str, lemma: str = "") -> bool:
        return self.set_known(language, word, not self.is_known(language, word, lemma), lemma)

    def known_count(self, language: str | None = None) -> int:
        if language is None:
            return sum(len(words) for words in self._known.values())
        lang = language.split("-")[0].lower()
        return len(self._known.get(lang, set()))

    def add_anki_card(self, card: AnkiCard) -> bool:
        if not card.created_at:
            card.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        record = asdict(card)
        lang = (card.language or "und").split("-")[0].lower()
        key = (lang, card.word.strip().casefold())
        for idx, existing in enumerate(self._cards):
            if ((existing.get("language") or "und").split("-")[0].lower(), existing.get("word", "").strip().casefold()) == key:
                self._cards[idx] = record
                self.save()
                return False
        self._cards.append(record)
        self.save()
        return True

    def has_anki_card(self, language: str, word: str) -> bool:
        lang = (language or "und").split("-")[0].lower()
        key = (lang, word.strip().casefold())
        return any(
            ((c.get("language") or "und").split("-")[0].lower(), c.get("word", "").strip().casefold()) == key
            for c in self._cards
        )

    def anki_cards(self) -> list[dict]:
        return list(self._cards)

    def card_count(self) -> int:
        return len(self._cards)

    def export_anki_tsv(self, destination: str | Path, deck_name: str = "LIDS Player") -> int:
        """Write an Anki-native TSV import file with HTML front/back & deck header."""
        target = Path(destination)
        lines = [
            "#separator:tab",
            "#html:true",
            f"#deck:{deck_name}",
            "#tags column:3",
        ]
        for raw in self._cards:
            card = AnkiCard(**{k: raw.get(k, getattr(AnkiCard, k, "")) for k in AnkiCard.__dataclass_fields__})
            front = card.front_html().replace("\t", " ").replace("\n", "<br>")
            back = card.back_html().replace("\t", " ").replace("\n", "<br>")
            lang_tag = (card.language or "study").split("-")[0].lower()
            tags = f"lids-player {lang_tag}"
            lines.append(f"{front}\t{back}\t{tags}")
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(self._cards)


def send_to_anki_connect(
    card: AnkiCard,
    url: str = "http://127.0.0.1:8765",
    deck: str = "LIDS Player",
    model: str = "Basic",
) -> int:
    """Send a flashcard directly to a running Anki instance via AnkiConnect v6."""
    endpoint = (url or "http://127.0.0.1:8765").strip()
    lang_tag = (card.language or "study").split("-")[0].lower()
    with httpx.Client(timeout=4.0) as client:
        create = client.post(endpoint, json={"action": "createDeck", "version": 6, "params": {"deck": deck}})
        create.raise_for_status()
        note = {
            "deckName": deck,
            "modelName": model,
            "fields": {"Front": card.front_html(), "Back": card.back_html()},
            "options": {"allowDuplicate": False, "duplicateScope": "deck"},
            "tags": ["lids-player", lang_tag],
        }
        response = client.post(endpoint, json={"action": "addNote", "version": 6, "params": {"note": note}})
        response.raise_for_status()
        body = response.json()
        if body.get("error"):
            raise RuntimeError(str(body["error"]))
        return int(body.get("result") or 0)


def fetch_tts_audio(word: str, language: str) -> Path:
    """Download and cache pronunciation MP3 via Google Translate TTS."""
    lang = (language or "en").split("_")[0]
    cache_dir = data_dir() / "tts_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = sha256(f"{lang}:{word}".encode("utf-8")).hexdigest()[:16]
    target = cache_dir / f"{lang}-{digest}.mp3"
    if target.is_file() and target.stat().st_size > 128:
        return target
    params = {"ie": "UTF-8", "client": "tw-ob", "tl": lang, "q": word}
    headers = {"User-Agent": "Mozilla/5.0"}
    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        response = client.get("https://translate.google.com/translate_tts", params=params, headers=headers)
        response.raise_for_status()
        if not response.content:
            raise RuntimeError("Empty TTS response")
        tmp = target.with_suffix(".mp3.part")
        tmp.write_bytes(response.content)
        tmp.replace(target)
    return target


def speak_offline_fallback(word: str, language: str, slow: bool = False) -> bool:
    """Best-effort OS TTS fallback when network TTS is unavailable."""
    lang = (language or "en").split("-")[0].lower()
    if sys.platform == "darwin" and shutil.which("say"):
        args = ["say"]
        if slow:
            args += ["-r", "120"]
        args.append(word)
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    for tool in ("espeak-ng", "espeak"):
        binary = shutil.which(tool)
        if binary:
            rate = "115" if slow else "165"
            subprocess.Popen([binary, "-v", lang, "-s", rate, word], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    if sys.platform == "win32":
        rate = -4 if slow else 0
        escaped = word.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Speech;"
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            f"$s.Rate={rate};$s.Speak('{escaped}')"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-Command", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


def lookup_dictionary(
    word: str,
    source_lang: str,
    target_lang: str,
    sentence: str = "",
    translation: str = "",
    token: WordToken | None = None,
) -> dict:
    """Fetch structured dictionary entries, reading and contextual gloss for a word."""
    lang = (source_lang or "auto").split("-")[0].lower()
    target = (target_lang or "en").split("-")[0].lower()
    info = {
        "word": word,
        "lemma": token.lemma if token and token.lemma else word,
        "reading": (token.full_reading or token.reading) if token else "",
        "romanization": token.romanization if token else "",
        "pos": token.pos if token else "",
        "gender": token.gender if token else "",
        "article": token.article if token else "",
        "context_meaning": "",
        "entries": [],  # list of (pos, [definitions])
        "note": "",
        "emoji": word_emoji(word, token.lemma if token else ""),
    }
    if info["article"] and info["pos"]:
        info["note"] = f"{info['pos']} ({info['article']} {word})"
    elif info["pos"]:
        info["note"] = info["pos"]

    try:
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            # 1. Google dictionary endpoint (returns primary translation, POS & alternate meanings)
            resp = client.get(
                "https://translate.googleapis.com/translate_a/single",
                params=[
                    ("client", "gtx"), ("sl", lang or "auto"), ("tl", target),
                    ("dt", "t"), ("dt", "bd"), ("dt", "rm"), ("q", word),
                ],
            )
            if resp.is_success:
                data = resp.json()
                if isinstance(data, list) and data and isinstance(data[0], list):
                    gloss = "".join(row[0] for row in data[0] if row and row[0]).strip()
                    if gloss:
                        info["context_meaning"] = gloss
                        if not info["emoji"]:
                            info["emoji"] = word_emoji(word, info["lemma"], gloss)
                    # Transliteration if missing
                    if not info["romanization"]:
                        for row in data[0]:
                            if len(row) >= 4 and isinstance(row[3], str) and row[3].strip():
                                info["romanization"] = row[3].strip()
                                break
                if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
                    for group in data[1]:
                        if isinstance(group, list) and len(group) >= 2:
                            pos_name = str(group[0] or "")
                            terms = [str(t) for t in (group[1] or [])[:5] if t]
                            if terms:
                                info["entries"].append((pos_name, terms))
                    if not info["pos"] and info["entries"]:
                        info["pos"] = info["entries"][0][0]

            # 2. For Japanese, enrich with Jisho dictionary senses & loanword notes
            if lang == "ja" or any("\u3040" <= c <= "\u9fff" for c in word):
                query_term = info["lemma"] or word
                jisho = client.get("https://jisho.org/api/v1/search/words", params={"keyword": query_term})
                if jisho.is_success:
                    jdata = jisho.json().get("data") or []
                    if jdata:
                        first = jdata[0]
                        jp = (first.get("japanese") or [{}])[0]
                        if jp.get("reading") and not info["reading"]:
                            info["reading"] = jp["reading"]
                        j_entries = []
                        for sense in (first.get("senses") or [])[:4]:
                            pos_list = ", ".join(sense.get("parts_of_speech") or [])
                            defs = sense.get("english_definitions") or []
                            if defs:
                                j_entries.append((pos_list.lower() or info["pos"] or "definition", defs[:4]))
                        if j_entries:
                            info["entries"] = j_entries
                            if not info["context_meaning"]:
                                info["context_meaning"] = j_entries[0][1][0]
                                if not info["emoji"]:
                                    info["emoji"] = word_emoji(word, info["lemma"], info["context_meaning"])
                        # Build concise note
                        senses0 = (first.get("senses") or [{}])[0]
                        pos0 = (senses0.get("parts_of_speech") or [info["pos"] or ""])[0].lower()
                        if "loanword" in info["pos"] and info["context_meaning"]:
                            info["note"] = f'noun · loanword ("{info["context_meaning"]}")'
                        elif pos0:
                            info["note"] = pos0
    except (httpx.HTTPError, ValueError, KeyError, OSError):
        pass

    return info


_LLM_PROVIDERS = {"Ollama", "OpenAI", "LM Studio", "KoboldCpp", "Claude", "LiteLLM", "OpenAI compatible"}


def _resolve_llm_config(settings: dict) -> tuple[str, str, str, str] | None:
    """Return (provider, endpoint, model, api_key) if an LLM provider is configured."""
    provider = settings.get("provider", "")
    if provider in _LLM_PROVIDERS and settings.get("endpoint"):
        return provider, settings["endpoint"], settings.get("model", ""), settings.get("api_key", "")
    profiles = settings.get("provider_profiles") or {}
    for candidate in ("OpenAI", "Ollama", "LM Studio", "Claude", "LiteLLM", "KoboldCpp", "OpenAI compatible"):
        prof = profiles.get(candidate)
        if isinstance(prof, dict) and prof.get("endpoint") and (candidate in ("Ollama", "LM Studio", "KoboldCpp") or prof.get("api_key")):
            return candidate, prof["endpoint"], prof.get("model", ""), prof.get("api_key", "")
    return None


def explain_with_ai(
    word: str,
    source_lang: str,
    target_lang: str,
    sentence: str,
    translation: str,
    settings: dict,
    token: WordToken | None = None,
    gloss: str = "",
) -> str:
    """Explain a word's grammar, nuance and meaning in context using a configured LLM or structured fallback."""
    llm = _resolve_llm_config(settings)
    if llm:
        provider, endpoint, model, api_key = llm
        endpoint = endpoint.rstrip("/")
        system = (
            f"You are a concise, clear language tutor explaining a {source_lang} word in {target_lang}. "
            "Respond in 3 short bullet points: (1) Meaning in this line, (2) Grammar/form/gender breakdown, "
            "(3) Usage tip. Keep it under 90 words total."
        )
        user = f"Word: {word}"
        if token and token.lemma and token.lemma != word:
            user += f" (dictionary form: {token.lemma})"
        if token and (token.full_reading or token.romanization):
            user += f" [{token.full_reading or ''} / {token.romanization or ''}]"
        if sentence:
            user += f"\nSentence: {sentence}"
        if translation:
            user += f"\nTranslation: {translation}"
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        with httpx.Client(timeout=35.0) as client:
            if provider == "Ollama":
                resp = client.post(endpoint + "/api/chat", json={"model": model or "llama3.2", "messages": messages, "stream": False})
                resp.raise_for_status()
                return resp.json()["message"]["content"].strip()
            resp = client.post(
                endpoint + "/chat/completions",
                headers={"Authorization": "Bearer " + api_key} if api_key else {},
                json={"model": model or "gpt-4o-mini", "messages": messages, "temperature": 0.2},
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()

    # Structured local linguistic explanation fallback when no LLM provider is configured
    lines = []
    if gloss:
        lines.append(f"• Meaning: {gloss}")
    if token:
        details = []
        if token.pos:
            details.append(token.pos)
        if token.article:
            details.append(f'article "{token.article}"')
        if token.lemma and token.lemma != word:
            details.append(f'base form "{token.lemma}"')
        if token.full_reading and token.full_reading != word:
            details.append(f"reading: {token.full_reading}")
        if token.romanization:
            details.append(f"pronunciation: {token.romanization}")
        if details:
            lines.append("• Grammar: " + " · ".join(details))
    if sentence:
        lines.append(f'• In context: "{sentence}"')
        if translation:
            lines.append(f'  → "{translation}"')
    lines.append("• Tip: Configure Ollama, LM Studio, or an OpenAI-compatible provider in Settings → Translation for full AI explanations.")
    return "\n".join(lines)
