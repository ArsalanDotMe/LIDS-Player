"""Linguistic tokenization, readings, romanization, noun gender and karaoke alignment."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import re
import unicodedata


@dataclass
class WordToken:
    text: str
    start_char: int
    end_char: int
    start_ms: int = 0
    end_ms: int = 0
    reading: str = ""
    full_reading: str = ""
    romanization: str = ""
    lemma: str = ""
    pos: str = ""
    gender: str = ""  # "m", "f", "n", or ""
    article: str = ""  # e.g. "der", "die", "das", "le", "la", "el"
    is_punctuation: bool = False
    furigana_segments: list[tuple[str, str]] = field(default_factory=list)


_KANJI_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\u3005]")
_JAPANESE_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
_KANA_RE = re.compile(r"[\u3040-\u30ff]")
_HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
_GREEK_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def has_kanji(text: str) -> bool:
    return bool(_KANJI_RE.search(text))


def katakana_to_hiragana(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def _is_punctuation_only(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return all(unicodedata.category(ch).startswith(("P", "S", "Z")) for ch in stripped)


# Hepburn romanization tables (Hiragana input)
_DIGRAPHS = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo",
    "てぃ": "ti", "でぃ": "di", "とぅ": "tu", "どぅ": "du",
    "うぃ": "wi", "うぇ": "we", "うぉ": "wo",
    "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo",
    "ちぇ": "che", "しぇ": "she", "じぇ": "je",
    "つぁ": "tsa", "つぃ": "tsi", "つぇ": "tse", "つぉ": "tso",
}

_MONOGRAPHS = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "wi", "ゑ": "we", "を": "o", "ん": "n",
    "ゔ": "vu",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ゃ": "ya", "ゅ": "yu", "ょ": "yo",
}

_MACRON = {"a": "ā", "i": "ī", "u": "ū", "e": "ē", "o": "ō"}


def kana_to_romaji(kana: str, *, is_particle: bool = False, surface: str = "") -> str:
    """Convert Hiragana or Katakana reading to Hepburn romaji with macrons."""
    if not kana:
        return ""
    hira = katakana_to_hiragana(kana)
    if is_particle:
        if hira == "は":
            return "wa"
        if hira == "へ":
            return "e"
        if hira == "を":
            return "o"
    # Special common words where spelling preserves vowel sequence nicely
    if surface == "さあ" or hira == "さあ":
        return "sā"
    if surface == "でしょう" or hira == "でしょう":
        return "deshou"

    result: list[str] = []
    i = 0
    n = len(hira)
    while i < n:
        ch = hira[i]
        if ch in ("っ", "ッ"):
            # Sokuon: double next consonant
            nxt = hira[i + 1:i + 3]
            rom = _DIGRAPHS.get(nxt) or _MONOGRAPHS.get(hira[i + 1:i + 2], "")
            if rom:
                if rom.startswith("ch"):
                    result.append("t")
                elif rom[0] in "bcdfghjklmnpqrstvwxyz":
                    result.append(rom[0])
            i += 1
            continue
        if ch == "ー":
            if result and result[-1] and result[-1][-1] in _MACRON:
                result[-1] = result[-1][:-1] + _MACRON[result[-1][-1]]
            i += 1
            continue
        pair = hira[i:i + 2]
        if pair in _DIGRAPHS:
            rom = _DIGRAPHS[pair]
            i += 2
        elif ch in _MONOGRAPHS:
            rom = _MONOGRAPHS[ch]
            i += 1
        else:
            result.append(ch)
            i += 1
            continue

        # Handle long vowels (ou -> ō, oo -> ō, uu -> ū, aa -> ā) except when
        # it looks like an explicit verb stem ending in -ou unless Sino-Japanese.
        if result and rom in ("u", "o", "a"):
            prev = result[-1]
            if prev.endswith("o") and rom in ("u", "o"):
                result[-1] = prev[:-1] + "ō"
                continue
            if prev.endswith("u") and rom == "u":
                result[-1] = prev[:-1] + "ū"
                continue
            if prev.endswith("a") and rom == "a":
                result[-1] = prev[:-1] + "ā"
                continue
        if result and result[-1] == "n" and rom and rom[0] in "aiueoy":
            result[-1] = "n'"
        result.append(rom)
    return "".join(result)


def build_furigana_segments(surface: str, hira_reading: str) -> list[tuple[str, str]]:
    """Align furigana strictly over Kanji runs inside a Japanese word."""
    if not surface or not hira_reading or not has_kanji(surface):
        return [(surface, "")]
    surf_hira = katakana_to_hiragana(surface)
    if surf_hira == hira_reading:
        return [(surface, "")]

    # Strip matching prefix kana
    prefix_len = 0
    while (prefix_len < len(surface) and prefix_len < len(hira_reading)
           and not has_kanji(surface[prefix_len])
           and surf_hira[prefix_len] == hira_reading[prefix_len]):
        prefix_len += 1

    # Strip matching suffix kana
    suffix_len = 0
    while (suffix_len < len(surface) - prefix_len
           and suffix_len < len(hira_reading) - prefix_len
           and not has_kanji(surface[len(surface) - 1 - suffix_len])
           and surf_hira[len(surface) - 1 - suffix_len] == hira_reading[len(hira_reading) - 1 - suffix_len]):
        suffix_len += 1

    segments: list[tuple[str, str]] = []
    if prefix_len:
        segments.append((surface[:prefix_len], ""))
    mid_surface = surface[prefix_len:len(surface) - suffix_len if suffix_len else len(surface)]
    mid_reading = hira_reading[prefix_len:len(hira_reading) - suffix_len if suffix_len else len(hira_reading)]
    if mid_surface:
        segments.append((mid_surface, mid_reading if has_kanji(mid_surface) else ""))
    if suffix_len:
        segments.append((surface[len(surface) - suffix_len:], ""))
    return segments or [(surface, hira_reading)]


# Korean Revised Romanization
_KO_INITIAL = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_KO_MEDIAL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"]
_KO_FINAL = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "l", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"]


def romanize_hangul(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            idx = code - 0xAC00
            out.append(_KO_INITIAL[idx // 588] + _KO_MEDIAL[(idx % 588) // 28] + _KO_FINAL[idx % 28])
        else:
            out.append(ch)
    return "".join(out)


_CYRILLIC_MAP = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}

_GREEK_MAP = {
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i",
    "θ": "th", "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x",
    "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y",
    "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o",
}


def romanize_script(text: str) -> str:
    if _HANGUL_RE.search(text):
        return romanize_hangul(text)
    if _CYRILLIC_RE.search(text):
        return "".join(_CYRILLIC_MAP.get(ch.lower(), ch) for ch in text)
    if _GREEK_RE.search(text):
        stripped = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
        return "".join(_GREEK_MAP.get(ch, ch) for ch in stripped)
    return ""


# Japanese POS translation from Janome
_JA_POS_MAP = {
    "名詞": "noun",
    "動詞": "verb",
    "形容詞": "adjective",
    "形容動詞": "na-adjective",
    "副詞": "adverb",
    "助詞": "particle",
    "助動詞": "auxiliary",
    "接続詞": "conjunction",
    "感動詞": "interjection",
    "連体詞": "determiner",
    "接頭詞": "prefix",
    "記号": "punctuation",
    "フィラー": "filler",
}

_janome_tokenizer = None


def _get_janome():
    global _janome_tokenizer
    if _janome_tokenizer is None:
        from janome.tokenizer import Tokenizer
        _janome_tokenizer = Tokenizer()
    return _janome_tokenizer


def _tokenize_japanese(text: str) -> list[WordToken]:
    tokenizer = _get_janome()
    raw_tokens = []
    pos = 0
    for tok in tokenizer.tokenize(text):
        surface = tok.surface
        start = text.find(surface, pos)
        if start < 0:
            continue
        end = start + len(surface)
        pos = end
        parts = tok.part_of_speech.split(",")
        major = parts[0] if parts else ""
        sub = parts[1] if len(parts) > 1 else ""
        reading = tok.reading if tok.reading and tok.reading != "*" else surface
        base = tok.base_form if tok.base_form and tok.base_form != "*" else surface
        raw_tokens.append(dict(
            surface=surface, start=start, end=end,
            major=major, sub=sub, reading=reading, base=base,
            infl_form=tok.infl_form,
        ))

    # Merge natural study compounds so conjugated verbs/adjectives stay together
    # like "しない", "勝てない", "触って", "いたい", "大丈夫だ", "でしょう".
    merged = []
    for item in raw_tokens:
        if not merged:
            merged.append(item)
            continue
        prev = merged[-1]
        contiguous = prev["end"] == item["start"]
        if contiguous and _should_merge_ja(prev, item):
            prev["surface"] += item["surface"]
            prev["end"] = item["end"]
            prev["reading"] += item["reading"]
            # Preserve content-word lemma/pos
            prev["merged_parts"] = prev.get("merged_parts", 1) + 1
            continue
        merged.append(item)

    tokens: list[WordToken] = []
    for item in merged:
        surface = item["surface"]
        if not surface.strip():
            continue
        is_punct = item["major"] == "記号" or _is_punctuation_only(surface)
        hira = "" if is_punct else katakana_to_hiragana(item["reading"])
        is_part = item["major"] == "助詞" and item.get("merged_parts", 1) == 1
        romaji = "" if is_punct else kana_to_romaji(hira, is_particle=is_part, surface=surface)
        segments = [(surface, "")] if is_punct else build_furigana_segments(surface, hira)
        furi = "".join(r for _, r in segments)
        pos_label = _JA_POS_MAP.get(item["major"], "")
        if item["major"] == "名詞" and not has_kanji(surface) and all("\u30a0" <= c <= "\u30ff" or c == "ー" for c in surface):
            pos_label = "noun · loanword"
        tokens.append(WordToken(
            text=surface,
            start_char=item["start"],
            end_char=item["end"],
            reading=furi,
            full_reading=hira,
            romanization=romaji,
            lemma=item["base"],
            pos=pos_label,
            is_punctuation=is_punct,
            furigana_segments=segments,
        ))
    return tokens


def _should_merge_ja(prev: dict, cur: dict) -> bool:
    """Merge tightly-bound conjugations & auxiliaries into learner-friendly units."""
    pm, cm = prev["major"], cur["major"]
    cs = cur["surface"]
    # Attach auxiliary verbs/negatives/desideratives to verbs, adjectives, and na-nouns
    if pm in ("動詞", "形容詞", "助動詞"):
        if cm == "助動詞" and cs in ("ない", "たい", "た", "だ", "ます", "まし", "ません", "う", "よう", "れる", "られる", "せる", "させる", "ぬ", "ん", "ず", "そう", "らしい", "です", "でしょ", "だろ"):
            return True
        if cm == "助詞" and cur["sub"] == "接続助詞" and cs in ("て", "で", "ちゃ", "じゃ"):
            return True
        if cm == "動詞" and cur["sub"] == "非自立" and cs in ("て", "てる", "ている", "てた", "ちゃう", "じゃう", "しまう"):
            return True
        if cm == "名詞" and cur["sub"] == "非自立" and cs in ("そう",):
            return True
    # Merge "大丈夫" + "だ" / "でしょう" ("でしょ" + "う") / "じゃ" + "ん"
    if pm == "名詞" and prev["sub"] == "形容動詞語幹" and cm == "助動詞" and cs in ("だ", "な", "です"):
        return True
    if prev["surface"] == "でしょ" and cs == "う":
        return True
    if prev["surface"] == "じゃ" and cs == "ん":
        return True
    # Merge polite prefix + short noun like お茶 -> keep separate or merged cleanly
    return False


# ---------------------------------------------------------------------------
# German (and French / Spanish) Noun Gender Lexicon & Heuristics
# ---------------------------------------------------------------------------

# High-frequency German non-nouns that may appear capitalized at sentence start
_DE_NON_NOUNS = {
    "aber", "ach", "alle", "allein", "allem", "allen", "aller", "alles", "als",
    "also", "am", "an", "andere", "anderem", "anderen", "anderer", "anderes",
    "anders", "auch", "auf", "aus", "außer", "bald", "bei", "beide", "beiden",
    "beim", "bereits", "besonders", "besser", "bestimmt", "bevor", "bin", "bis",
    "bist", "bitte", "bleib", "bleibt", "bloß", "brauche", "brauchst", "braucht",
    "da", "dabei", "dadurch", "dafür", "dagegen", "daher", "damals", "damit",
    "danach", "danke", "dann", "daran", "darauf", "daraus", "darf", "darfst",
    "darin", "darum", "darüber", "das", "dass", "daß", "davon", "davor", "dazu",
    "dein", "deine", "deinem", "deinen", "deiner", "deines", "dem", "den", "denen",
    "denk", "denke", "denkst", "denkt", "denn", "der", "deren", "des", "deshalb",
    "dessen", "dich", "die", "dies", "diese", "diesem", "diesen", "dieser",
    "dieses", "dir", "doch", "dort", "drei", "drin", "du", "durch", "dürfen",
    "eben", "echt", "egal", "eigentlich", "ein", "eine", "einem", "einen",
    "einer", "eines", "einfach", "einige", "einigen", "einiges", "einmal", "eins",
    "endlich", "entweder", "er", "erst", "erste", "ersten", "es", "etwa", "etwas",
    "euch", "euer", "eure", "euren", "falls", "fast", "fertig", "finde", "findest",
    "findet", "fort", "früh", "früher", "für", "ganz", "ganze", "ganzen", "gar",
    "geb", "gebe", "geben", "gegen", "geh", "gehe", "gehen", "gehst", "geht",
    "genau", "genug", "gerade", "gern", "gerne", "gestern", "gib", "gibt", "ging",
    "gleich", "glaube", "glaubst", "glaubt", "gut", "gute", "gutem", "guten",
    "guter", "gutes", "hab", "habe", "haben", "habt", "hallo", "halt", "hast",
    "hat", "hatte", "hatten", "hattest", "hattet", "her", "herein", "heute",
    "hey", "hier", "hin", "hinter", "hoch", "hoffe", "hör", "höre", "hörst",
    "hört", "ich", "ihm", "ihn", "ihnen", "ihr", "ihre", "ihrem", "ihren",
    "ihrer", "ihres", "im", "immer", "in", "indem", "ins", "irgend", "irgendwie",
    "irgendwo", "ist", "ja", "je", "jede", "jedem", "jeden", "jeder", "jedes",
    "jedoch", "jemals", "jemand", "jemanden", "jene", "jenem", "jenen", "jener",
    "jenes", "jetzt", "kam", "kamen", "kann", "kannst", "kaum", "kein", "keine",
    "keinem", "keinen", "keiner", "keines", "klar", "klein", "kleine", "komm",
    "komme", "kommen", "kommst", "kommt", "konnte", "konnten", "können", "könnt",
    "könnte", "kurz", "lang", "lange", "längst", "lass", "lasse", "lassen",
    "lasst", "lässt", "leider", "leise", "letzte", "letzten", "lieb", "lieber",
    "los", "mach", "mache", "machen", "machst", "macht", "machte", "mag", "magst",
    "mal", "man", "manche", "manchmal", "mehr", "mein", "meine", "meinem",
    "meinen", "meiner", "meines", "meist", "meistens", "mich", "mir", "mit",
    "möchte", "möchten", "möchtest", "möglich", "morgen", "muss", "musst",
    "musste", "mussten", "müssen", "müsst", "na", "nach", "nachdem", "nah",
    "nämlich", "natürlich", "neben", "nehm", "nehme", "nehmen", "nein", "neu",
    "neue", "neuen", "nicht", "nichts", "nie", "niemals", "niemand", "nimm",
    "nimmt", "noch", "nun", "nur", "ob", "oben", "obwohl", "oder", "oft", "oh",
    "ohne", "okay", "ok", "paar", "plötzlich", "pro", "recht", "rechts",
    "richtig", "ruhig", "sag", "sage", "sagen", "sagst", "sagt", "sagte",
    "sagten", "schau", "schaut", "schlecht", "schließlich", "schnell", "schon",
    "schön", "schöne", "sechs", "seh", "sehe", "sehen", "sehr", "sei", "seid",
    "sein", "seine", "seinem", "seinen", "seiner", "seines", "seit", "seitdem",
    "selber", "selbst", "sich", "sicher", "sie", "sieben", "sieh", "siehst",
    "sieht", "sind", "so", "sobald", "sofort", "sogar", "solange", "solch",
    "solche", "soll", "sollen", "sollst", "sollt", "sollte", "sollten",
    "sondern", "sonst", "sowie", "sowieso", "spät", "später", "stark", "statt",
    "steh", "stehe", "stehen", "steht", "still", "stimmt", "super", "tief",
    "toll", "trotz", "trotzdem", "tschüss", "tu", "tun", "tust", "tut", "über",
    "überall", "überhaupt", "übrigens", "um", "und", "uns", "unser", "unsere",
    "unserem", "unseren", "unserer", "unten", "unter", "viel", "viele", "vielen",
    "vielleicht", "vier", "voll", "vom", "von", "vor", "vorbei", "vorher",
    "während", "wahr", "wahrscheinlich", "wann", "war", "waren", "warst", "wart",
    "warte", "warten", "warum", "was", "weder", "weg", "wegen", "weil", "weiß",
    "weißt", "weit", "weiter", "welche", "welchem", "welchen", "welcher",
    "welches", "wem", "wen", "wenig", "wenige", "weniger", "wenigstens", "wenn",
    "wer", "werde", "werden", "werdest", "werdet", "weshalb", "wessen", "wie",
    "wieder", "wieso", "will", "willst", "wir", "wird", "wirklich", "wirst",
    "wisst", "wo", "woher", "wohin", "wohl", "wollen", "wollt", "wollte",
    "wollten", "worauf", "worüber", "worum", "wovon", "wozu", "wurde", "wurden",
    "würde", "würden", "würdest", "zehn", "ziemlich", "zu", "zuerst", "zum",
    "zur", "zurück", "zusammen", "zwar", "zwei", "zwischen", "zwölf",
}

# Curated core German noun gender dictionary (singular & common nouns)
# m = masculine (der), f = feminine (die), n = neuter (das)
_DE_GENDER_LEXICON: dict[str, str] = {
    # Masculine (der)
    "abend": "m", "abschied": "m", "abschnitt": "m", "abstand": "m", "albtraum": "m",
    "alkohol": "m", "alltag": "m", "anfang": "m", "angriff": "m", "anruf": "m",
    "anspruch": "m", "antrag": "m", "anzug": "m", "apfel": "m", "april": "m",
    "ärger": "m", "arm": "m", "artikel": "m", "arzt": "m", "atem": "m",
    "aufbau": "m", "auftrag": "m", "augenblick": "m", "august": "m", "ausdruck": "m",
    "ausflug": "m", "ausgang": "m", "ausweis": "m", "autor": "m",
    "bahnhof": "m", "ball": "m", "band": "m", "bart": "m", "bau": "m", "bauch": "m",
    "baum": "m", "beamte": "m", "bedarf": "m", "befehl": "m", "beginn": "m",
    "begriff": "m", "beitrag": "m", "berg": "m", "bericht": "m", "beruf": "m",
    "besitz": "m", "besuch": "m", "besucher": "m", "betrag": "m", "betrieb": "m",
    "beweis": "m", "bewohner": "m", "bezug": "m", "blick": "m", "blitz": "m",
    "boden": "m", "bogen": "m", "brand": "m", "brief": "m", "bruder": "m",
    "brunnen": "m", "bürger": "m", "bus": "m",
    "charakter": "m", "chef": "m", "computer": "m",
    "dank": "m", "daumen": "m", "dezember": "m", "dieb": "m", "dienst": "m",
    "dienstag": "m", "direktor": "m", "doktor": "m", "donner": "m", "donnerstag": "m",
    "drache": "m", "drachen": "m", "dreh": "m", "druck": "m", "duft": "m", "durst": "m",
    "ehemann": "m", "eimer": "m", "eindruck": "m", "einfluss": "m", "eingang": "m",
    "einkauf": "m", "einsatz": "m", "eintritt": "m", "einwohner": "m", "elefant": "m",
    "empfang": "m", "engel": "m", "enkel": "m", "entschluss": "m", "erfolg": "m",
    "ernst": "m", "ersatz": "m", "experte": "m",
    "faden": "m", "fahrer": "m", "fall": "m", "februar": "m", "fehler": "m",
    "feind": "m", "fels": "m", "felsen": "m", "film": "m", "finger": "m",
    "fisch": "m", "fleck": "m", "flügel": "m", "flug": "m", "flughafen": "m",
    "flur": "m", "fluss": "m", "fortschritt": "m", "freitag": "m", "fremde": "m",
    "freund": "m", "friede": "m", "frieden": "m", "frühling": "m", "führer": "m",
    "fuß": "m", "fußball": "m",
    "gang": "m", "garten": "m", "gast": "m", "geburtstag": "m", "gedanke": "m",
    "gegensatz": "m", "gegenstand": "m", "gegner": "m", "geist": "m", "genuss": "m",
    "geruch": "m", "geschmack": "m", "gewinn": "m", "gipfel": "m", "glaube": "m",
    "glauben": "m", "gott": "m", "graben": "m", "grad": "m", "griff": "m",
    "großvater": "m", "grund": "m", "gruß": "m", "gürtel": "m",
    "hafen": "m", "hahn": "m", "hals": "m", "halt": "m", "hammer": "m",
    "handel": "m", "hass": "m", "haufen": "m", "haushalt": "m", "held": "m",
    "helfer": "m", "herbst": "m", "herd": "m", "herr": "m", "himmel": "m",
    "hinweis": "m", "hof": "m", "honig": "m", "hügel": "m", "humor": "m",
    "hund": "m", "hunger": "m", "hut": "m",
    "inhalt": "m", "irrtum": "m",
    "jäger": "m", "januar": "m", "job": "m", "juli": "m", "junge": "m", "juni": "m",
    "käfer": "m", "kaffee": "m", "käfig": "m", "kaiser": "m", "kalender": "m",
    "kamerad": "m", "kamm": "m", "kampf": "m", "kanal": "m", "kandidat": "m",
    "kapitän": "m", "käse": "m", "kasten": "m", "kater": "m", "kauf": "m",
    "keller": "m", "kellner": "m", "kerl": "m", "kern": "m", "kessel": "m",
    "klang": "m", "klumpen": "m", "knabe": "m", "knochen": "m", "knopf": "m",
    "knoten": "m", "koch": "m", "koffer": "m", "kollege": "m", "könig": "m",
    "kontakt": "m", "kopf": "m", "korb": "m", "körper": "m", "krach": "m",
    "kragen": "m", "kreis": "m", "krieg": "m", "krieger": "m", "kuchen": "m",
    "kühlschrank": "m", "kummer": "m", "kunde": "m", "künstler": "m", "kurs": "m",
    "kuss": "m",
    "laden": "m", "lärm": "m", "lauf": "m", "laut": "m", "lehrer": "m", "leib": "m",
    "leiter": "m", "leser": "m", "löffel": "m", "lohn": "m", "löwe": "m",
    "magen": "m", "mai": "m", "maler": "m", "mangel": "m", "mann": "m",
    "mantel": "m", "markt": "m", "marsch": "m", "märz": "m", "meister": "m",
    "mensch": "m", "meter": "m", "mieter": "m", "minister": "m", "mist": "m",
    "mitarbeiter": "m", "mittag": "m", "mittwoch": "m", "moment": "m", "monat": "m",
    "mond": "m", "montag": "m", "mord": "m", "mörder": "m", "morgen": "m",
    "motor": "m", "müll": "m", "mund": "m", "musiker": "m", "muskel": "m", "mut": "m",
    "nachbar": "m", "nachmittag": "m", "nachteil": "m", "nacken": "m", "nagel": "m",
    "name": "m", "namen": "m", "nebel": "m", "neffe": "m", "neid": "m", "nerv": "m",
    "norden": "m", "notfall": "m", "november": "m", "nutzen": "m",
    "ofen": "m", "offizier": "m", "oktober": "m", "onkel": "m", "opa": "m",
    "orden": "m", "ort": "m", "osten": "m", "ozean": "m",
    "palast": "m", "papa": "m", "park": "m", "partner": "m", "pass": "m",
    "patient": "m", "pfeil": "m", "pfennig": "m", "pilz": "m", "plan": "m",
    "planet": "m", "platz": "m", "polizist": "m", "postbote": "m", "präsident": "m",
    "preis": "m", "priester": "m", "prinz": "m", "professor": "m", "prozess": "m",
    "pullover": "m", "punkt": "m",
    "quatsch": "m",
    "rabe": "m", "rahmen": "m", "rand": "m", "rang": "m", "rasen": "m", "rat": "m",
    "rauch": "m", "raum": "m", "regen": "m", "reichtum": "m", "reifen": "m",
    "reis": "m", "reiz": "m", "rekord": "m", "rest": "m", "retter": "m",
    "richter": "m", "riegel": "m", "riese": "m", "ring": "m", "ritter": "m",
    "rock": "m", "roman": "m", "rücken": "m", "rucksack": "m", "ruf": "m",
    "ruhm": "m", "rumpf": "m",
    "saal": "m", "sack": "m", "saft": "m", "salat": "m", "samstag": "m",
    "sand": "m", "sänger": "m", "sarg": "m", "satz": "m", "schacht": "m",
    "schaden": "m", "schädel": "m", "schal": "m", "schalter": "m", "schatten": "m",
    "schatz": "m", "schaum": "m", "schauspieler": "m", "schein": "m", "scherz": "m",
    "schlaf": "m", "schlag": "m", "schlamm": "m", "schleier": "m", "schlitten": "m",
    "schluck": "m", "schluss": "m", "schlüssel": "m", "schmerz": "m", "schmuck": "m",
    "schmutz": "m", "schnabel": "m", "schnaps": "m", "schnee": "m", "schnitt": "m",
    "schock": "m", "schoß": "m", "schrank": "m", "schreck": "m", "schrecken": "m",
    "schrei": "m", "schritt": "m", "schuh": "m", "schüler": "m", "schuss": "m",
    "schutz": "m", "schwamm": "m", "schwanz": "m", "schweiß": "m", "schwindel": "m",
    "schwung": "m", "see": "m", "segen": "m", "sekretär": "m", "sender": "m",
    "september": "m", "sessel": "m", "sieg": "m", "sieger": "m", "sinn": "m",
    "sitz": "m", "sohn": "m", "soldat": "m", "sommer": "m", "sonntag": "m",
    "spaß": "m", "spaziergang": "m", "speck": "m", "speer": "m", "spiegel": "m",
    "spieler": "m", "spion": "m", "sport": "m", "spott": "m", "spruch": "m",
    "sprung": "m", "staat": "m", "stab": "m", "stachel": "m", "stahl": "m",
    "stall": "m", "stamm": "m", "stand": "m", "start": "m", "staub": "m",
    "stein": "m", "stempel": "m", "stern": "m", "stich": "m", "stiefel": "m",
    "stier": "m", "stift": "m", "stil": "m", "stock": "m", "stoff": "m",
    "stolz": "m", "stoß": "m", "strahl": "m", "strand": "m", "strauß": "m",
    "streifen": "m", "streik": "m", "streit": "m", "stress": "m", "strich": "m",
    "strick": "m", "strom": "m", "strumpf": "m", "student": "m", "stuhl": "m",
    "sturm": "m", "sturz": "m", "süden": "m", "supermarkt": "m",
    "tabak": "m", "tag": "m", "takt": "m", "tanz": "m", "tänzer": "m", "täter": "m",
    "tau": "m", "tausch": "m", "tee": "m", "teich": "m", "teig": "m", "teil": "m",
    "teller": "m", "tempel": "m", "teppich": "m", "termin": "m", "test": "m",
    "teufel": "m", "text": "m", "thron": "m", "tiefgang": "m", "tiger": "m",
    "tipp": "m", "tisch": "m", "titel": "m", "tod": "m", "ton": "m", "topf": "m",
    "träger": "m", "trank": "m", "transport": "m", "traum": "m", "treffer": "m",
    "trick": "m", "trieb": "m", "tritt": "m", "tropfen": "m", "trost": "m",
    "trotz": "m", "trupp": "m", "tunnel": "m", "turm": "m", "typ": "m",
    "übergang": "m", "überfall": "m", "überblick": "m", "überfluss": "m",
    "umfang": "m", "umgang": "m", "umschlag": "m", "umstand": "m", "umweg": "m",
    "umzug": "m", "unfall": "m", "unsinn": "m", "untergang": "m", "untergrund": "m",
    "unterricht": "m", "unterschied": "m", "urlaub": "m", "ursprung": "m",
    "vater": "m", "verband": "m", "verdacht": "m", "verein": "m", "verfasser": "m",
    "vergleich": "m", "verkauf": "m", "verkäufer": "m", "verkehr": "m",
    "verlag": "m", "verlauf": "m", "verlust": "m", "verrat": "m", "verräter": "m",
    "vers": "m", "verstand": "m", "versuch": "m", "vertrag": "m", "vertreter": "m",
    "verwandte": "m", "vogel": "m", "vorfall": "m", "vorgang": "m", "vorhang": "m",
    "vormittag": "m", "vorname": "m", "vorrat": "m", "vorschlag": "m", "vorteil": "m",
    "vortrag": "m", "vorwand": "m", "vorwurf": "m",
    "wagen": "m", "wahn": "m", "wahnsinn": "m", "wald": "m", "wandel": "m",
    "wechsel": "m", "wecker": "m", "weg": "m", "wein": "m", "weltkrieg": "m",
    "wert": "m", "westen": "m", "wettbewerb": "m", "wettkampf": "m", "widerstand": "m",
    "wille": "m", "willen": "m", "wind": "m", "winkel": "m", "winter": "m",
    "wirbel": "m", "wirt": "m", "witz": "m", "wolf": "m", "wunsch": "m",
    "wurf": "m", "wurm": "m", "würfel": "m",
    "zahn": "m", "zauber": "m", "zauberer": "m", "zaun": "m", "zeh": "m",
    "zeitpunkt": "m", "zeitraum": "m", "zettel": "m", "zeuge": "m", "ziegel": "m",
    "zirkus": "m", "zoll": "m", "zoo": "m", "zorn": "m", "zucker": "m",
    "zufall": "m", "zug": "m", "zugang": "m", "zuhörer": "m", "zusammenhang": "m",
    "zuschauer": "m", "zustand": "m", "zwang": "m", "zweck": "m", "zweifel": "m",
    "zweig": "m", "zwerg": "m", "zwilling": "m",
    # Feminine (die)
    "absicht": "f", "acht": "f", "adresse": "f", "ahnung": "f", "aktion": "f",
    "ampel": "f", "angst": "f", "ankunft": "f", "anlage": "f", "anleitung": "f",
    "anmeldung": "f", "annahme": "f", "anrede": "f", "ansicht": "f", "antwort": "f",
    "anzeige": "f", "apotheke": "f", "arbeit": "f", "art": "f", "ärztin": "f",
    "asche": "f", "atmosphäre": "f", "aufgabe": "f", "aufnahme": "f", "ausbildung": "f",
    "ausfahrt": "f", "ausgabe": "f", "auskunft": "f", "ausnahme": "f", "aussage": "f",
    "aussicht": "f", "ausstellung": "f", "auswahl": "f", "autobahn": "f",
    "bäckerei": "f", "bahn": "f", "bande": "f", "bank": "f", "bar": "f",
    "basis": "f", "batterie": "f", "bedeutung": "f", "bedingung": "f", "begegnung": "f",
    "behörde": "f", "bekanntschaft": "f", "beleuchtung": "f", "bemerkung": "f",
    "beratung": "f", "beschäftigung": "f", "beschreibung": "f", "beschwerde": "f",
    "besserung": "f", "bestellung": "f", "betreuung": "f", "beute": "f",
    "bevölkerung": "f", "bewegung": "f", "beziehung": "f", "bibliothek": "f",
    "biene": "f", "bildung": "f", "birne": "f", "bitte": "f", "blase": "f",
    "blume": "f", "bluse": "f", "blüte": "f", "bohne": "f", "bombe": "f",
    "botschaft": "f", "box": "f", "branche": "f", "braut": "f", "breite": "f",
    "bremse": "f", "brille": "f", "brücke": "f", "brust": "f", "bucht": "f",
    "bude": "f", "bühne": "f", "burg": "f", "bürste": "f", "butter": "f",
    "chance": "f", "chemie": "f", "couch": "f", "creme": "f",
    "dame": "f", "datei": "f", "dauer": "f", "decke": "f", "demo": "f",
    "demokratie": "f", "dichtung": "f", "diskussion": "f", "distanz": "f",
    "dosis": "f", "droge": "f", "drohung": "f", "dusche": "f",
    "ebene": "f", "ecke": "f", "ehe": "f", "ehefrau": "f", "ehre": "f",
    "eiche": "f", "eile": "f", "einheit": "f", "einladung": "f", "einnahme": "f",
    "einrichtung": "f", "einsamkeit": "f", "einsicht": "f", "einstellung": "f",
    "eintrittskarte": "f", "eisenbahn": "f", "energie": "f", "entdeckung": "f",
    "ente": "f", "entfernung": "f", "entscheidung": "f", "entschuldigung": "f",
    "enttäuschung": "f", "entwicklung": "f", "erbse": "f", "erde": "f",
    "erfahrung": "f", "erfindung": "f", "erinnerung": "f", "erkältung": "f",
    "erkenntnis": "f", "erklärung": "f", "erlaubnis": "f", "erleichterung": "f",
    "ernährung": "f", "ernte": "f", "eröffnung": "f", "erwartung": "f",
    "erzählung": "f", "erziehung": "f", "etage": "f", "eule": "f", "existenz": "f",
    "explosion": "f",
    "fabrik": "f", "fackel": "f", "fähigkeit": "f", "fahne": "f", "fähre": "f",
    "fahrt": "f", "falle": "f", "falte": "f", "familie": "f", "fantasie": "f",
    "farbe": "f", "fassade": "f", "fassung": "f", "faust": "f", "feder": "f",
    "fee": "f", "feier": "f", "ferne": "f", "ferse": "f", "festung": "f",
    "figur": "f", "filiale": "f", "firma": "f", "fläche": "f", "flamme": "f",
    "flasche": "f", "fliege": "f", "flotte": "f", "flucht": "f", "flut": "f",
    "folge": "f", "forderung": "f", "form": "f", "formel": "f", "forschung": "f",
    "fortsetzung": "f", "frage": "f", "frau": "f", "freiheit": "f", "freizeit": "f",
    "fremdsprache": "f", "freude": "f", "freundin": "f", "freundschaft": "f",
    "frist": "f", "frisur": "f", "front": "f", "frucht": "f", "führung": "f",
    "fülle": "f", "funktion": "f", "furcht": "f",
    "gabel": "f", "galerie": "f", "gans": "f", "garage": "f", "garantie": "f",
    "gardine": "f", "gasse": "f", "gattung": "f", "geburt": "f", "geduld": "f",
    "gefahr": "f", "gegend": "f", "gegenwart": "f", "geige": "f", "geisel": "f",
    "gelegenheit": "f", "gemeinde": "f", "gemeinschaft": "f", "genehmigung": "f",
    "generation": "f", "gerechtigkeit": "f", "geschichte": "f", "gesellschaft": "f",
    "gestalt": "f", "geste": "f", "gesundheit": "f", "gewalt": "f", "gewerkschaft": "f",
    "gewohnheit": "f", "gitarre": "f", "glocke": "f", "glut": "f", "gnade": "f",
    "grafik": "f", "grammatik": "f", "grenze": "f", "grippe": "f", "größe": "f",
    "großmutter": "f", "großstadt": "f", "grube": "f", "grundlage": "f", "gruppe": "f",
    "gurke": "f", "güte": "f",
    "habe": "f", "hälfte": "f", "halle": "f", "haltung": "f", "hand": "f",
    "handlung": "f", "handschrift": "f", "handtasche": "f", "härte": "f",
    "hauptrolle": "f", "hauptstadt": "f", "hausaufgabe": "f", "haustür": "f",
    "haut": "f", "heimat": "f", "heirat": "f", "heizung": "f", "herde": "f",
    "herkunft": "f", "herrschaft": "f", "herstellung": "f", "hexe": "f",
    "hilfe": "f", "hinsicht": "f", "hitze": "f", "hochzeit": "f", "hoffnung": "f",
    "höhe": "f", "höhle": "f", "hölle": "f", "hose": "f", "hüfte": "f",
    "hülle": "f", "hütte": "f",
    "idee": "f", "identität": "f", "illusion": "f", "industrie": "f", "infektion": "f",
    "information": "f", "initiative": "f", "innenstadt": "f", "insel": "f",
    "instanz": "f", "intelligenz": "f", "ironie": "f",
    "jacke": "f", "jagd": "f", "jahreszeit": "f", "jugend": "f", "justiz": "f",
    "kabine": "f", "kälte": "f", "kamera": "f", "kammer": "f", "kampagne": "f",
    "kanne": "f", "kante": "f", "kapelle": "f", "kappe": "f", "karriere": "f",
    "karte": "f", "kartoffel": "f", "kasse": "f", "katastrophe": "f", "kategorie": "f",
    "katze": "f", "kehle": "f", "kerze": "f", "kette": "f", "kindheit": "f",
    "kirche": "f", "kirsche": "f", "kiste": "f", "klage": "f", "klammer": "f",
    "klappe": "f", "klasse": "f", "kleidung": "f", "klinge": "f", "klingel": "f",
    "klinik": "f", "kneipe": "f", "kohle": "f", "kollegin": "f", "kombination": "f",
    "komödie": "f", "konferenz": "f", "konkurrenz": "f", "konsequenz": "f",
    "kontrolle": "f", "kopie": "f", "kost": "f", "kraft": "f", "krähe": "f",
    "krankheit": "f", "krawatte": "f", "kreatur": "f", "kreide": "f", "kreuzung": "f",
    "krise": "f", "kritik": "f", "krone": "f", "kröte": "f", "küche": "f",
    "kugel": "f", "kuh": "f", "kulisse": "f", "kultur": "f", "kunde": "f",
    "kündigung": "f", "kunst": "f", "kuppel": "f", "kur": "f", "kurve": "f",
    "küste": "f", "kutsche": "f",
    "ladung": "f", "lage": "f", "lampe": "f", "landkarte": "f", "landschaft": "f",
    "landwirtschaft": "f", "länge": "f", "langeweile": "f", "last": "f",
    "laterne": "f", "laune": "f", "lawine": "f", "lebensmittel": "f", "leber": "f",
    "legende": "f", "lehre": "f", "lehrerin": "f", "leiche": "f", "leidenschaft": "f",
    "leine": "f", "leistung": "f", "leitung": "f", "lektion": "f", "lektüre": "f",
    "liebe": "f", "lieferung": "f", "liga": "f", "linie": "f", "lippe": "f",
    "list": "f", "liste": "f", "literatur": "f", "lücke": "f", "luft": "f",
    "lüge": "f", "lunge": "f", "lust": "f",
    "macht": "f", "magie": "f", "mahlzeit": "f", "mähne": "f", "malerei": "f",
    "mama": "f", "mannschaft": "f", "mappe": "f", "mark": "f", "marke": "f",
    "marmelade": "f", "maschine": "f", "maske": "f", "masse": "f", "maßnahme": "f",
    "mathematik": "f", "matratze": "f", "mauer": "f", "maus": "f", "medizin": "f",
    "mehrheit": "f", "meile": "f", "meinung": "f", "meldung": "f", "melodie": "f",
    "menge": "f", "menschheit": "f", "messe": "f", "methode": "f", "miete": "f",
    "milch": "f", "milliarde": "f", "million": "f", "mine": "f", "minute": "f",
    "mischung": "f", "mission": "f", "mitte": "f", "mitteilung": "f", "mode": "f",
    "möglichkeit": "f", "moral": "f", "mücke": "f", "mühe": "f", "mühle": "f",
    "münze": "f", "musik": "f", "mutter": "f", "mütze": "f",
    "nachfrage": "f", "nachricht": "f", "nacht": "f", "nadel": "f", "nähe": "f",
    "nahrung": "f", "naht": "f", "narbe": "f", "nase": "f", "nation": "f",
    "natur": "f", "neigung": "f", "niere": "f", "nische": "f", "norm": "f",
    "not": "f", "note": "f", "notiz": "f", "nudel": "f", "null": "f", "nummer": "f",
    "nuss": "f",
    "oberfläche": "f", "ohnmacht": "f", "oma": "f", "oper": "f", "operation": "f",
    "opposition": "f", "orange": "f", "ordnung": "f", "organisation": "f", "orgel": "f",
    "packung": "f", "panik": "f", "panne": "f", "partei": "f", "partie": "f",
    "party": "f", "pause": "f", "peitsche": "f", "pension": "f", "periode": "f",
    "perle": "f", "person": "f", "persönlichkeit": "f", "perspektive": "f",
    "pfanne": "f", "pfeife": "f", "pflanze": "f", "pflege": "f", "pflicht": "f",
    "pforte": "f", "pfote": "f", "pfütze": "f", "phase": "f", "philosophie": "f",
    "physik": "f", "pille": "f", "pistole": "f", "pizza": "f", "plage": "f",
    "planung": "f", "platte": "f", "pleite": "f", "poesie": "f", "politik": "f",
    "polizei": "f", "portion": "f", "position": "f", "post": "f", "postkarte": "f",
    "pracht": "f", "praxis": "f", "predigt": "f", "premiere": "f", "presse": "f",
    "prinzessin": "f", "probe": "f", "produktion": "f", "provinz": "f",
    "prüfung": "f", "psychologie": "f", "pumpe": "f", "puppe": "f",
    "qual": "f", "qualität": "f", "quelle": "f", "quittung": "f",
    "rache": "f", "rakete": "f", "ratte": "f", "raupe": "f", "reaktion": "f",
    "realität": "f", "rechnung": "f", "rede": "f", "reform": "f", "regel": "f",
    "regierung": "f", "region": "f", "reihe": "f", "reise": "f", "reklame": "f",
    "religion": "f", "rente": "f", "reparatur": "f", "republik": "f", "reserve": "f",
    "rettung": "f", "revolution": "f", "richtung": "f", "rinde": "f", "rippe": "f",
    "robbe": "f", "rolle": "f", "rose": "f", "route": "f", "routine": "f",
    "rücksicht": "f", "ruhe": "f", "ruine": "f", "runde": "f", "rüstung": "f",
    "saat": "f", "sache": "f", "sage": "f", "säge": "f", "sahne": "f", "saison": "f",
    "saite": "f", "salbe": "f", "sammlung": "f", "sandale": "f", "säule": "f",
    "säure": "f", "schachtel": "f", "schale": "f", "scham": "f", "schande": "f",
    "schar": "f", "schaufel": "f", "scheibe": "f", "scheidung": "f", "schelle": "f",
    "schere": "f", "scheune": "f", "schicht": "f", "schildkröte": "f", "schlacht": "f",
    "schlange": "f", "schleife": "f", "schlucht": "f", "schminke": "f", "schnecke": "f",
    "schnur": "f", "schokolade": "f", "schönheit": "f", "schrift": "f", "schublade": "f",
    "schuld": "f", "schule": "f", "schülerin": "f", "schulter": "f", "schürze": "f",
    "schüssel": "f", "schwäche": "f", "schwalbe": "f", "schwangerschaft": "f",
    "schwelle": "f", "schwester": "f", "schwierigkeit": "f", "seele": "f",
    "sehnsucht": "f", "seide": "f", "seife": "f", "seite": "f", "sekunde": "f",
    "sendung": "f", "serie": "f", "serviette": "f", "seuche": "f", "sicherheit": "f",
    "sicht": "f", "siedlung": "f", "silbe": "f", "sitte": "f", "situation": "f",
    "sitzung": "f", "skizze": "f", "socke": "f", "sohle": "f", "sonne": "f",
    "sorge": "f", "sorte": "f", "soße": "f", "spannung": "f", "speise": "f",
    "speisekarte": "f", "spende": "f", "sperre": "f", "spinne": "f", "spitze": "f",
    "sprache": "f", "spritze": "f", "spur": "f", "stadt": "f", "stange": "f",
    "stärke": "f", "station": "f", "statue": "f", "stelle": "f", "stellung": "f",
    "steuer": "f", "stille": "f", "stimme": "f", "stimmung": "f", "stirn": "f",
    "störung": "f", "strafe": "f", "straße": "f", "straßenbahn": "f", "strategie": "f",
    "strecke": "f", "strenge": "f", "strieme": "f", "strömung": "f", "strophe": "f",
    "struktur": "f", "stube": "f", "studentin": "f", "studie": "f", "stufe": "f",
    "stunde": "f", "stute": "f", "stütze": "f", "suche": "f", "sucht": "f",
    "summe": "f", "sünde": "f", "suppe": "f", "sympathie": "f", "szene": "f",
    "tabelle": "f", "tablette": "f", "tafel": "f", "tagung": "f", "taktik": "f",
    "tankstelle": "f", "tante": "f", "tapete": "f", "tasche": "f", "tasse": "f",
    "taste": "f", "tat": "f", "tätigkeit": "f", "tatsache": "f", "taube": "f",
    "täuschung": "f", "technik": "f", "teilnahme": "f", "temperatur": "f",
    "tendenz": "f", "terrasse": "f", "theke": "f", "theorie": "f", "therapie": "f",
    "tiefe": "f", "tinte": "f", "tochter": "f", "toilette": "f", "tomate": "f",
    "tonne": "f", "torte": "f", "tour": "f", "tradition": "f", "tragödie": "f",
    "träne": "f", "trauer": "f", "trennung": "f", "treppe": "f", "treue": "f",
    "trommel": "f", "trompete": "f", "truppe": "f", "tube": "f", "tugend": "f",
    "tulpe": "f", "tür": "f", "tüte": "f",
    "übung": "f", "überraschung": "f", "übersetzung": "f", "überzeugung": "f",
    "uhr": "f", "umgebung": "f", "umwelt": "f", "unabhängigkeit": "f",
    "ungeduld": "f", "uniform": "f", "union": "f", "universität": "f",
    "unordnung": "f", "unruhe": "f", "unschuld": "f", "unterhaltung": "f",
    "unterkunft": "f", "unterlage": "f", "unterschrift": "f", "unterstützung": "f",
    "untersuchung": "f", "urkunde": "f", "ursache": "f",
    "variante": "f", "vase": "f", "verabredung": "f", "veränderung": "f",
    "veranstaltung": "f", "verantwortung": "f", "verbesserung": "f", "verbindung": "f",
    "verbreitung": "f", "verdauung": "f", "vereinbarung": "f", "verfassung": "f",
    "verfügung": "f", "vergangenheit": "f", "vergebung": "f", "verhandlung": "f",
    "verletzung": "f", "verlobung": "f", "vermutung": "f", "vernunft": "f",
    "verpackung": "f", "verpflichtung": "f", "versammlung": "f", "versicherung": "f",
    "version": "f", "verspätung": "f", "verstärkung": "f", "verteidigung": "f",
    "verteilung": "f", "vertretung": "f", "verwaltung": "f", "verwandtschaft": "f",
    "verwendung": "f", "verwirrung": "f", "verzweiflung": "f", "vielfalt": "f",
    "villa": "f", "voraussetzung": "f", "vorbereitung": "f", "vorfahrt": "f",
    "vorlesung": "f", "vorliebe": "f", "vorschrift": "f", "vorsicht": "f",
    "vorstellung": "f", "vorwahl": "f",
    "waage": "f", "wache": "f", "waffe": "f", "wahl": "f", "wahrheit": "f",
    "wahrnehmung": "f", "währung": "f", "wand": "f", "wanderung": "f", "wange": "f",
    "wanne": "f", "ware": "f", "wärme": "f", "warnung": "f", "wäsche": "f",
    "weide": "f", "weihnacht": "f", "weile": "f", "weise": "f", "weisheit": "f",
    "weite": "f", "welle": "f", "welt": "f", "wende": "f", "wendung": "f",
    "werbung": "f", "werkstatt": "f", "weste": "f", "wette": "f", "wiege": "f",
    "wiese": "f", "wildnis": "f", "wimper": "f", "wirklichkeit": "f", "wirkung": "f",
    "wirtschaft": "f", "wissenschaft": "f", "witwe": "f", "woche": "f", "wohnung": "f",
    "wolke": "f", "wolle": "f", "wunde": "f", "würde": "f", "wurst": "f",
    "wurzel": "f", "wüste": "f", "wut": "f",
    "zahl": "f", "zahlung": "f", "zange": "f", "zehe": "f", "zeichnung": "f",
    "zeile": "f", "zeit": "f", "zeitschrift": "f", "zeitung": "f", "zelle": "f",
    "zentrale": "f", "zerstörung": "f", "ziege": "f", "zigarette": "f",
    "zitrone": "f", "zone": "f", "zucht": "f", "zuflucht": "f", "zufriedenheit": "f",
    "zukunft": "f", "zulassung": "f", "zunahme": "f", "zuneigung": "f", "zunge": "f",
    "zusammenarbeit": "f", "zustimmung": "f", "zutat": "f", "zuversicht": "f",
    "zwiebel": "f",
    # Neuter (das)
    "abenteuer": "n", "abkommen": "n", "abonnement": "n", "abitur": "n", "abo": "n",
    "album": "n", "alphabet": "n", "alter": "n", "amt": "n", "andenken": "n",
    "angebot": "n", "anliegen": "n", "ansehen": "n", "argument": "n", "atmen": "n",
    "atom": "n", "auge": "n", "ausland": "n", "ausmaß": "n", "aussehen": "n",
    "auto": "n",
    "baby": "n", "bad": "n", "badezimmer": "n", "band": "n", "bauwerk": "n",
    "becken": "n", "bedürfnis": "n", "bein": "n", "beispiel": "n", "benzin": "n",
    "bett": "n", "bewusstsein": "n", "bier": "n", "bild": "n", "bistro": "n",
    "blatt": "n", "blech": "n", "blei": "n", "blut": "n", "boot": "n",
    "brett": "n", "brot": "n", "brötchen": "n", "buch": "n", "büro": "n",
    "café": "n", "chaos": "n", "chinesisch": "n",
    "dach": "n", "darlehen": "n", "datum": "n", "denkmal": "n", "detail": "n",
    "deutsch": "n", "ding": "n", "dokument": "n", "dorf": "n", "drama": "n",
    "dreieck": "n", "drittel": "n", "duell": "n", "dunkel": "n", "dutzend": "n",
    "echo": "n", "ehepaar": "n", "ei": "n", "eigentum": "n", "einkommen": "n",
    "eis": "n", "eisen": "n", "element": "n", "elend": "n", "ende": "n",
    "englisch": "n", "enkelkind": "n", "entgegenkommen": "n", "erbe": "n",
    "erdbeben": "n", "ereignis": "n", "ergebnis": "n", "erlebnis": "n", "erz": "n",
    "essen": "n", "exemplar": "n", "exil": "n", "experiment": "n",
    "fach": "n", "fahrrad": "n", "fahrzeug": "n", "fass": "n", "feld": "n",
    "fell": "n", "fenster": "n", "fernsehen": "n", "fest": "n", "fett": "n",
    "feuer": "n", "feuerwerk": "n", "fieber": "n", "finale": "n", "fleisch": "n",
    "flugzeug": "n", "format": "n", "formular": "n", "forum": "n", "foto": "n",
    "foyer": "n", "französisch": "n", "fräulein": "n", "fremdwort": "n",
    "frühstück": "n", "fundament": "n", "futter": "n",
    "gas": "n", "gebäude": "n", "gebet": "n", "gebiet": "n", "gebirge": "n",
    "gebot": "n", "gedächtnis": "n", "gedicht": "n", "gefängnis": "n", "gefäß": "n",
    "gefühl": "n", "gegenteil": "n", "gehalt": "n", "geheimnis": "n", "gehirn": "n",
    "gehör": "n", "gelände": "n", "geländer": "n", "geld": "n", "gelenk": "n",
    "gemälde": "n", "gemüse": "n", "gen": "n", "genie": "n", "gepäck": "n",
    "gerät": "n", "geräusch": "n", "gericht": "n", "gerücht": "n", "geschäft": "n",
    "geschenk": "n", "geschirr": "n", "geschlecht": "n", "geschöpf": "n",
    "geschoss": "n", "geschwister": "n", "gesetz": "n", "gesicht": "n",
    "gespenst": "n", "gespräch": "n", "geständnis": "n", "getränk": "n",
    "getreide": "n", "gewebe": "n", "gewehr": "n", "gewerbe": "n", "gewicht": "n",
    "gewissen": "n", "gewitter": "n", "gewürz": "n", "gift": "n", "gitter": "n",
    "glas": "n", "gleichgewicht": "n", "gleis": "n", "glied": "n", "glück": "n",
    "gold": "n", "grab": "n", "gras": "n", "grauen": "n", "grundstück": "n",
    "gut": "n", "gutachten": "n", "gymnasium": "n",
    "haar": "n", "halstuch": "n", "handtuch": "n", "handwerk": "n", "handy": "n",
    "haus": "n", "haustier": "n", "heer": "n", "heft": "n", "heim": "n",
    "hemd": "n", "herz": "n", "heu": "n", "hindernis": "n", "hirn": "n",
    "hobby": "n", "holz": "n", "horn": "n", "hotel": "n", "huhn": "n",
    "ideal": "n", "image": "n", "individuum": "n", "insekt": "n", "institut": "n",
    "instrument": "n", "interesse": "n", "internet": "n", "interview": "n",
    "jahr": "n", "jahrhundert": "n", "jahrzehnt": "n", "japanisch": "n", "jubiläum": "n",
    "kabel": "n", "kalb": "n", "kapitel": "n", "kapital": "n", "klima": "n",
    "kaninchen": "n", "kennzeichen": "n", "kind": "n", "kinn": "n", "kino": "n",
    "kissen": "n", "klavier": "n", "kleid": "n", "kleingeld": "n", "kloster": "n",
    "knie": "n", "kochbuch": "n", "komitee": "n", "komma": "n", "kompliment": "n",
    "konzept": "n", "konzert": "n", "konto": "n", "korn": "n", "kostüm": "n",
    "krankenhaus": "n", "kraut": "n", "kreuz": "n", "kriterium": "n", "küken": "n",
    "kunstwerk": "n", "kupfer": "n",
    "labor": "n", "lachen": "n", "lager": "n", "lamm": "n", "land": "n",
    "leben": "n", "leder": "n", "leid": "n", "leinen": "n", "lexikon": "n",
    "licht": "n", "lied": "n", "limit": "n", "lineal": "n", "lob": "n",
    "loch": "n", "lokal": "n", "los": "n",
    "mädchen": "n", "magazin": "n", "mahl": "n", "mal": "n", "manuskript": "n",
    "märchen": "n", "maß": "n", "material": "n", "maul": "n", "medikament": "n",
    "medium": "n", "meer": "n", "mehl": "n", "menü": "n", "merkmal": "n",
    "messer": "n", "metall": "n", "mikrofon": "n", "militär": "n", "milieu": "n",
    "mineralwasser": "n", "ministerium": "n", "missverständnis": "n", "mitglied": "n",
    "mitleid": "n", "mittagessen": "n", "mittel": "n", "mittelalter": "n",
    "möbel": "n", "modell": "n", "molekül": "n", "monster": "n", "moor": "n",
    "moos": "n", "motiv": "n", "motorrad": "n", "motto": "n", "museum": "n",
    "muster": "n",
    "nahrungsmittel": "n", "netz": "n", "netzwerk": "n", "neujahr": "n",
    "niveau": "n", "notizbuch": "n",
    "objekt": "n", "obst": "n", "ohr": "n", "öl": "n", "opfer": "n",
    "orchester": "n", "organ": "n", "original": "n",
    "paar": "n", "paket": "n", "papier": "n", "paradies": "n", "parfüm": "n",
    "parlament": "n", "passwort": "n", "patent": "n", "pech": "n", "personal": "n",
    "pferd": "n", "pflaster": "n", "pfund": "n", "phänomen": "n", "picknick": "n",
    "plakat": "n", "plastik": "n", "podium": "n", "polster": "n", "porträt": "n",
    "porzellan": "n", "potenzial": "n", "praktikum": "n", "prinzip": "n",
    "problem": "n", "produkt": "n", "profil": "n", "programm": "n", "projekt": "n",
    "protokoll": "n", "prozent": "n", "publikum": "n", "pulver": "n",
    "quadrat": "n", "quartal": "n", "quartier": "n", "quiz": "n",
    "rad": "n", "radio": "n", "rathaus": "n", "rätsel": "n", "recht": "n",
    "referat": "n", "regal": "n", "regime": "n", "reh": "n", "reich": "n",
    "rennen": "n", "resort": "n", "restaurant": "n", "resultat": "n", "rezept": "n",
    "rind": "n", "risiko": "n", "ritual": "n", "rohr": "n", "ruder": "n",
    "salz": "n", "schach": "n", "schaf": "n", "schaufenster": "n", "schauspiel": "n",
    "schema": "n", "schicksal": "n", "schiff": "n", "schild": "n", "schilf": "n",
    "schlafzimmer": "n", "schloss": "n", "schmerzmittel": "n", "schwein": "n",
    "schwert": "n", "segel": "n", "seil": "n", "semester": "n", "seminar": "n",
    "sieb": "n", "siegel": "n", "signal": "n", "silber": "n", "skelett": "n",
    "sofa": "n", "spiel": "n", "spielzeug": "n", "spital": "n", "stadion": "n",
    "stadium": "n", "statement": "n", "steuer": "n", "stichwort": "n",
    "stipendium": "n", "stockwerk": "n", "stroh": "n", "stück": "n", "studio": "n",
    "studium": "n", "subjekt": "n", "symbol": "n", "symptom": "n", "system": "n",
    "tagebuch": "n", "tal": "n", "talent": "n", "taschengeld": "n", "taschentuch": "n",
    "taxi": "n", "team": "n", "telefon": "n", "tempo": "n", "tennis": "n",
    "theater": "n", "thema": "n", "ticket": "n", "tier": "n", "tor": "n",
    "training": "n", "treffen": "n", "treppenhaus": "n", "trinken": "n", "tuch": "n",
    "turnier": "n",
    "übel": "n", "ufer": "n", "unbewusste": "n", "unglück": "n", "universum": "n",
    "unkraut": "n", "unrecht": "n", "unternehmen": "n", "unwetter": "n", "urteil": "n",
    "ventil": "n", "verb": "n", "verbot": "n", "verbrechen": "n", "verderben": "n",
    "verfahren": "n", "vergnügen": "n", "verhalten": "n", "verhältnis": "n",
    "verlangen": "n", "vermögen": "n", "versprechen": "n", "verständnis": "n",
    "versteck": "n", "vertrauen": "n", "verzeichnis": "n", "video": "n", "vieh": "n",
    "viertel": "n", "visum": "n", "volk": "n", "vorbild": "n", "vorhaben": "n",
    "vorrecht": "n", "vorurteil": "n", "vorwort": "n",
    "wachs": "n", "wagnis": "n", "wappen": "n", "wasser": "n", "werk": "n",
    "werkzeug": "n", "wesen": "n", "wetter": "n", "wiedersehen": "n", "wild": "n",
    "wissen": "n", "wochenende": "n", "wohl": "n", "wohnzimmer": "n", "wort": "n",
    "wörterbuch": "n", "wrack": "n", "wunder": "n",
    "zeichen": "n", "zeitalter": "n", "zelt": "n", "zentrum": "n", "zeug": "n",
    "zeugnis": "n", "ziel": "n", "zimmer": "n", "zitat": "n", "zuhause": "n",
    "zusammentreffen": "n",
}

_DE_SUFFIX_GENDER: list[tuple[str, str]] = [
    ("schaft", "f"), ("heit", "f"), ("keit", "f"), ("ung", "f"), ("tät", "f"),
    ("tion", "f"), ("sion", "f"), ("ie", "f"), ("ik", "f"), ("ei", "f"),
    ("anz", "f"), ("enz", "f"), ("ur", "f"),
    ("chen", "n"), ("lein", "n"), ("ment", "n"), ("tum", "n"), ("um", "n"),
    ("ismus", "m"), ("ling", "m"), ("sinn", "m"),
]

_FR_GENDER_LEXICON: dict[str, str] = {
    "âme": "f", "sœur": "f", "soeur": "f", "dragon": "m", "terre": "f",
    "gardien": "m", "gardiens": "m", "quête": "f", "chasseresse": "f",
    "homme": "m", "femme": "f", "enfant": "m", "maison": "f", "temps": "m",
    "jour": "m", "nuit": "f", "monde": "m", "vie": "f", "mort": "f",
    "eau": "f", "feu": "m", "main": "f", "cœur": "m", "coeur": "m",
    "ami": "m", "amie": "f", "père": "m", "mère": "f", "frère": "m",
    "ville": "f", "pays": "m", "livre": "m", "voix": "f", "noms": "m",
    "nom": "m", "chemin": "m", "porte": "f", "lumière": "f", "ombre": "f",
    "roi": "m", "reine": "f", "guerre": "f", "paix": "f", "amour": "m",
    "peur": "f", "espoir": "m", "rêve": "m", "vérité": "f", "histoire": "f",
    "fleur": "f", "mer": "f", "ciel": "m", "soleil": "m", "lune": "f",
    "vent": "m", "pluie": "f", "neige": "f", "forêt": "f", "montagne": "f",
}

_ES_GENDER_LEXICON: dict[str, str] = {
    "hombre": "m", "mujer": "f", "niño": "m", "niña": "f", "casa": "f",
    "tiempo": "m", "día": "m", "noche": "f", "mundo": "m", "vida": "f",
    "muerte": "f", "agua": "f", "fuego": "m", "mano": "f", "corazón": "m",
    "amigo": "m", "amiga": "f", "padre": "m", "madre": "f", "hermano": "m",
    "hermana": "f", "ciudad": "f", "país": "m", "libro": "m", "voz": "f",
    "nombre": "m", "camino": "m", "puerta": "f", "luz": "f", "sombra": "f",
    "rey": "m", "reina": "f", "guerra": "f", "paz": "f", "amor": "m",
    "miedo": "m", "esperanza": "f", "sueño": "m", "verdad": "f", "historia": "f",
    "flor": "f", "mar": "m", "cielo": "m", "sol": "m", "luna": "f",
}

_GENDER_ARTICLES = {
    "de": {"m": "der", "f": "die", "n": "das"},
    "fr": {"m": "le", "f": "la"},
    "es": {"m": "el", "f": "la"},
}


def detect_german_gender(word: str, prev_word: str = "") -> str:
    """Detect German grammatical gender (m/f/n) for a capitalized German noun."""
    if not word or not word[0].isupper() or len(word) < 2:
        return ""
    lower = word.casefold()
    if lower in _DE_NON_NOUNS:
        return ""

    # Direct lexicon lookup
    if lower in _DE_GENDER_LEXICON:
        return _DE_GENDER_LEXICON[lower]

    # Common singular genitive/dative/plural stripping for known nouns
    for trim in ("es", "s", "en", "n", "e"):
        if len(lower) > len(trim) + 2 and lower.endswith(trim):
            stem = lower[:-len(trim)]
            if stem in _DE_GENDER_LEXICON:
                return _DE_GENDER_LEXICON[stem]

    # Compound noun head lookup: e.g. "Frühstückstisch" -> "tisch" -> "m"
    if len(lower) >= 6:
        for cut in range(2, len(lower) - 2):
            tail = lower[cut:]
            if len(tail) >= 3 and tail in _DE_GENDER_LEXICON:
                return _DE_GENDER_LEXICON[tail]

    # Preceding determiner context
    prev = prev_word.casefold()
    if prev in ("der", "einen", "diesen", "meinen", "deinen", "seinen", "keinen", "jeden"):
        return "m"
    if prev in ("das", "dieses", "jedes", "welches"):
        return "n"
    if prev in ("eine", "diese", "meine", "deine", "seine", "keine", "jede", "welche"):
        return "f"

    # Productive morphological suffix rules
    for suffix, gender in _DE_SUFFIX_GENDER:
        if len(lower) > len(suffix) + 2 and lower.endswith(suffix):
            return gender

    return ""


def detect_romance_gender(word: str, lang: str, prev_word: str = "") -> str:
    lower = word.casefold()
    if len(lower) < 2:
        return ""
    prev = prev_word.casefold()
    if lang == "fr":
        if lower in _FR_GENDER_LEXICON:
            return _FR_GENDER_LEXICON[lower]
        if prev in ("le", "un", "du", "mon", "ton", "son", "ce", "cet"):
            return "m"
        if prev in ("la", "une", "ma", "ta", "sa", "cette"):
            return "f"
        return ""
    if lang == "es":
        if lower in _ES_GENDER_LEXICON:
            return _ES_GENDER_LEXICON[lower]
        if prev in ("el", "un", "este", "ese", "aquel", "del"):
            return "m"
        if prev in ("la", "una", "esta", "esa", "aquella"):
            return "f"
        return ""
    return ""


def _base_lang(language: str) -> str:
    return (language or "").split("-")[0].split("_")[0].lower()


@lru_cache(maxsize=512)
def analyze_subtitle(text: str, language: str = "", color_gender: bool = True) -> tuple[WordToken, ...]:
    """Segment subtitle text into enriched WordTokens with readings, romaji and noun gender."""
    if not text or not text.strip():
        return ()
    lang = _base_lang(language)

    # Japanese segmentation & readings via Janome
    if lang == "ja" or _JAPANESE_RE.search(text):
        return tuple(_tokenize_japanese(text))

    # Space-delimited & punctuation-aware tokenization for Latin / Cyrillic / Korean / Greek
    pattern = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*|[^\s\w]", re.UNICODE)
    tokens: list[WordToken] = []
    prev_word = ""
    for match in pattern.finditer(text):
        surface = match.group()
        is_punct = _is_punctuation_only(surface)
        gender = ""
        article = ""
        pos = ""
        romaji = ""
        if not is_punct:
            romaji = romanize_script(surface)
            if color_gender:
                if lang == "de":
                    gender = detect_german_gender(surface, prev_word)
                elif lang in ("fr", "es"):
                    gender = detect_romance_gender(surface, lang, prev_word)
                if gender:
                    article = _GENDER_ARTICLES.get(lang, {}).get(gender, "")
                    pos = {"m": "masculine noun", "f": "feminine noun", "n": "neuter noun"}.get(gender, "noun")
        tokens.append(WordToken(
            text=surface,
            start_char=match.start(),
            end_char=match.end(),
            romanization=romaji,
            lemma=surface,
            pos=pos,
            gender=gender,
            article=article,
            is_punctuation=is_punct,
            furigana_segments=[(surface, "")],
        ))
        if not is_punct:
            prev_word = surface
    return tuple(tokens)


def _phonetic_weight(token: WordToken) -> float:
    if token.is_punctuation:
        return 0.15
    basis = token.full_reading or token.romanization or token.text
    # Small kana count less; minimum weight 1.0
    weight = sum(0.35 if ch in "ゃゅょぁぃぅぇぉ" else 1.0 for ch in basis)
    return max(1.0, weight)


def assign_word_timings(
    tokens: list[WordToken] | tuple[WordToken, ...],
    cue_start: int,
    cue_end: int,
    word_timings: list[tuple[int, int, str]] | None = None,
) -> list[WordToken]:
    """Attach start_ms/end_ms to each token using exact word timings or phonetic estimation."""
    result = [WordToken(
        text=t.text, start_char=t.start_char, end_char=t.end_char,
        start_ms=cue_start, end_ms=cue_end, reading=t.reading,
        full_reading=t.full_reading, romanization=t.romanization,
        lemma=t.lemma, pos=t.pos, gender=t.gender, article=t.article,
        is_punctuation=t.is_punctuation, furigana_segments=list(t.furigana_segments),
    ) for t in tokens]
    if not result:
        return result

    duration = max(1, cue_end - cue_start)

    # Exact word-level timings (from YouTube json3/VTT, ASS karaoke, or Whisper word_timestamps)
    if word_timings:
        # Build character-to-time map over concatenated timing chunks
        timed_chars: list[tuple[int, int]] = []
        timed_str_parts: list[str] = []
        for ws, we, wtext in word_timings:
            cleaned = re.sub(r"\s+", "", wtext)
            if not cleaned:
                continue
            w_dur = max(1, we - ws)
            n_chars = len(cleaned)
            for idx, ch in enumerate(cleaned):
                c_start = ws + round(w_dur * idx / n_chars)
                c_end = ws + round(w_dur * (idx + 1) / n_chars)
                timed_chars.append((c_start, max(c_start + 1, c_end)))
                timed_str_parts.append(ch)
        timed_str = "".join(timed_str_parts).casefold()
        if timed_chars:
            cursor = 0
            matched_any = False
            for tok in result:
                clean_tok = re.sub(r"\s+", "", tok.text).casefold()
                if not clean_tok:
                    continue
                found = timed_str.find(clean_tok, cursor)
                if found >= 0 and found - cursor <= 8:
                    tok.start_ms = timed_chars[found][0]
                    tok.end_ms = timed_chars[min(len(timed_chars) - 1, found + len(clean_tok) - 1)][1]
                    cursor = found + len(clean_tok)
                    matched_any = True
            if matched_any:
                # Fill any unmatched punctuation/tokens smoothly from neighbors
                prev_end = cue_start
                for i, tok in enumerate(result):
                    if tok.start_ms == cue_start and tok.end_ms == cue_end and i > 0:
                        tok.start_ms = prev_end
                        nxt_start = next((r.start_ms for r in result[i + 1:] if r.start_ms != cue_start), cue_end)
                        tok.end_ms = max(tok.start_ms + 1, nxt_start)
                    prev_end = tok.end_ms
                return result

    # Proportional phonetic distribution across the cue's duration
    weights = [_phonetic_weight(t) for t in result]
    total = sum(weights) or 1.0
    cursor_ms = float(cue_start)
    for tok, w in zip(result, weights):
        span = duration * (w / total)
        tok.start_ms = round(cursor_ms)
        cursor_ms += span
        tok.end_ms = max(tok.start_ms + 1, round(cursor_ms))
    result[-1].end_ms = max(result[-1].start_ms + 1, cue_end)
    return result


# Subtle emoji hints for concrete nouns in the word popover
_WORD_EMOJIS = {
    "ボール": "🏀", "ball": "🏀", "お茶": "🍵", "茶": "🍵", "tee": "🍵", "tea": "🍵",
    "水": "💧", "wasser": "💧", "eau": "💧", "火": "🔥", "feuer": "🔥", "feu": "🔥",
    "本": "📖", "buch": "📖", "livre": "📖", "犬": "🐕", "hund": "🐕", "猫": "🐈", "katze": "🐈",
    "家": "🏠", "haus": "🏠", "maison": "🏠", "心": "❤️", "herz": "❤️", "cœur": "❤️",
    "太陽": "☀️", "sonne": "☀️", "soleil": "☀️", "月": "🌙", "mond": "🌙", "lune": "🌙",
    "雨": "🌧️", "regen": "🌧️", "pluie": "🌧️", "雪": "❄️", "schnee": "❄️", "neige": "❄️",
    "花": "🌸", "blume": "🌸", "fleur": "🌸", "星": "⭐", "stern": "⭐", "étoile": "⭐",
    "時間": "⏱️", "zeit": "⏱️", "temps": "⏱️", "音楽": "🎵", "musik": "🎵", "musique": "🎵",
    "学校": "🏫", "schule": "🏫", "車": "🚗", "auto": "🚗", "電車": "🚆", "zug": "🚆",
    "ドラゴン": "🐉", "drache": "🐉", "drachen": "🐉", "dragon": "🐉",
    "コーヒー": "☕", "kaffee": "☕", "café": "☕", "パン": "🍞", "brot": "🍞",
    "りんご": "🍎", "apfel": "🍎", "海": "🌊", "meer": "🌊", "mer": "🌊",
    "山": "⛰️", "berg": "⛰️", "森": "🌲", "wald": "🌲", "forêt": "🌲",
    "マフラー": "🧣", "schal": "🧣", "手": "✋", "hand": "✋", "main": "✋",
    "目": "👁️", "auge": "👁️", "友達": "🤝", "freund": "🤝", "ami": "🤝",
}


def word_emoji(word: str, lemma: str = "", translation: str = "") -> str:
    for candidate in (word, lemma, word.casefold(), lemma.casefold(), translation.strip().casefold()):
        if candidate in _WORD_EMOJIS:
            return _WORD_EMOJIS[candidate]
    return ""
