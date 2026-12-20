"""
ULTRON language layer: bilingual (English + Bahasa Indonesia) understanding
and reconstruction of incomplete, truncated or mis-heard commands.

The job of this module is narrow and local: take a raw user message and answer
three questions without touching a network:

    1. WHICH LANGUAGE is this?  (detect_language)
    2. IS IT COMPLETE?          (is_complete)
    3. IF NOT, WHAT DID THEY MOST LIKELY MEAN?  (complete)

Everything here is deterministic and offline. It exists because users type and
speak like humans: "bukak vscode", "open calcualtor", "jam brapa", "buka vs".
A cloud model can guess, but it costs a round trip, it fails with no
connection, and for a PC command a wrong guess is expensive.

Design rules
------------
* `normalize()` from text_normalizer already repairs known terms. This module
  works on a wider vocabulary (verbs, objects, filler) that normalize() leaves
  alone, and it never rewrites the user's stored message.
* A completion is only applied when it is EXACTLY ONE candidate. Two plausible
  repairs mean the message is ambiguous, and ambiguity is reported, not guessed.
* Nothing here invents content. `complete()` only ever chooses from a fixed
  lexicon, so it cannot hallucinate a program that does not exist.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Bilingual lexicon
# ---------------------------------------------------------------------------

# Command verbs, mapped to a single canonical English form. Detection and
# completion both use this table.
VERBS: Dict[str, str] = {
    # open
    "open": "open", "opne": "open", "opeen": "open", "opem": "open",
    "buka": "open", "bukak": "open", "bukain": "open", "bukakan": "open",
    "bukalah": "open", "bukakanlah": "open", "bukaan": "open",
    "jalankan": "open", "jalanin": "open", "launch": "open", "run": "open",
    "start": "open", "nyalakan": "open", "buka dong": "open",
    "volume_up": "volume_up", "volume_down": "volume_down",
    # Bare app names people actually type. Without these, "kalku" was not a
    # verb and not a noun, so it could not be recognised as a command at all.
    "calc": "calculator", "calk": "calculator", "kalq": "calculator",
    
    "close": "close", "tutup": "close", "tutupin": "close", "exit": "close",
    "quit": "close", "keluar": "close",
    # play
    "play": "play", "putar": "play", "mainkan": "play", "nyalakan lagu": "play",
    "pause": "pause", "jeda": "pause", "stop": "stop", "hentikan": "stop",
    "next": "next", "skip": "next", "lanjut": "next",
    "previous": "previous", "prev": "previous", "kembali": "previous",
    # search
    "search": "search", "cari": "search", "carikan": "search",
    "google": "search", "googling": "search", "temukan": "search",
    # volume
    "volume": "volume", "volume up": "volume_up", "volume down": "volume_down",
    "mute": "mute", "unmute": "unmute", "bisukan": "mute", "senyap": "mute",
    "keraskan": "volume_up", "besarkan": "volume_up", "naikkan": "volume_up",
    "pelankan": "volume_down", "kecilkan": "volume_down", "turunkan": "volume_down",
    # screenshot / capture
    "screenshot": "screenshot", "screenshoot": "screenshot",
    "tangkapan": "screenshot", "tangkep": "screenshot", "jepret": "screenshot",
    # shutdown
    "shutdown": "shutdown", "shut": "shutdown", "matikan": "shutdown",
    "restart": "restart", "reboot": "restart", "ulang": "restart",
    "sleep": "sleep", "tidur": "sleep", "hibernate": "sleep",
    "lock": "lock", "kunci": "lock",
    # Bare app names people actually type. Without these, "kalku" was not a
    # verb and not a noun, so it could not be recognised as a command at all.
    "calc": "calculator", "kalk": "calculator", "kalku": "calculator",
}

# Things a user opens / acts upon. Values are canonical names the rest of the
# system already understands (see APP_ALIASES_WINDOWS / navigation).
NOUNS: Dict[str, str] = {
    "vscode": "vscode", "vs code": "vscode", "vs": "vscode", "vscod": "vscode",
    "vscodenya": "vscode", "code": "vscode", "visual studio code": "vscode",
    "notepad": "notepad", "notepad++": "notepad", "notepadnya": "notepad",
    "calculator": "calculator", "calc": "calculator", "kalkulator": "calculator",
    "kalku": "calculator", "calculatornya": "calculator",
    "chrome": "chrome", "google chrome": "chrome", "crome": "chrome",
    "edge": "edge", "browser": "browser", "firefox": "firefox",
    "spotify": "spotify", "discord": "discord", "paint": "paint",
    "word": "word", "excel": "excel", "powerpoint": "powerpoint",
    "terminal": "terminal", "cmd": "terminal", "powershell": "powershell",
    "explorer": "explorer", "files": "explorer", "folder": "explorer",
    "task manager": "task_manager", "taskmgr": "task_manager",
    "settings": "settings", "pengaturan": "settings",
    "youtube": "youtube", "github": "github", "gmail": "gmail",
    "instagram": "instagram", "tiktok": "tiktok",
    "whatsapp": "whatsapp", "telegram": "telegram",
    "camera": "camera", "kamera": "camera", "mic": "microphone",
    "microphone": "microphone", "mikrofon": "microphone",
    "music": "music", "musik": "music", "song": "music", "lagu": "music",
    "video": "video", "film": "video",
}

# Everyday questions the OFFLINE layer must answer with zero tokens and no
# network. `WickedResponseLibrary.coverage_report()` probes each one against
# the response bank, so a missing entry is reported instead of being discovered
# by a user who has no API key yet.
EVERYDAY_TOPICS = (
    "what time is it",
    "what is the time",
    "what is the date",
    "what day is it",
    "what is your name",
    "how are you",
    "good morning",
    "good night",
    "thank you",
    "who are you",
)

# Words that end a phrase without changing its meaning.
FILLERS = (
    "please", "pls", "plz", "tolong", "tolog", "tolng", "mohon", "dong",
    "ya", "yah", "sih", "deh", "kak", "bro", "gan", "ultron", "hey", "hi",
    "halo", "hello", "sekarang", "now", "for me", "buatku", "buat saya",
    "coba", "silahkan", "silakan", "kindly", "can you", "could you",
    "would you", "i want", "aku mau", "saya mau", "gue mau", "gua mau",
)

# Question words; their presence makes a short message a real question
# rather than a truncated command.
QUESTION_WORDS = {
    "what", "who", "when", "where", "why", "how", "which",
    "apa", "siapa", "kapan", "dimana", "di mana", "kenapa", "mengapa",
    "bagaimana", "gimana", "berapa", "jam", "pukul", "tanggal", "hari",
    "cuaca", "weather", "time", "date",
}

# Interrogative openers that cannot stand alone.
OPEN_QUESTION_OPENERS = (
    "what", "who", "when", "where", "why", "how", "which", "is", "are", "can",
    "could", "would", "will", "do", "does", "did", "should",
    "apa", "siapa", "kapan", "dimana", "di mana", "kenapa", "mengapa",
    "bagaimana", "gimana", "berapa", "apakah", "bisakah", "bisa kah",
)

# Indonesian function words. Their density decides the language when a message
# mixes both ("buka vscode please" is Indonesian with an English courtesy word).
_ID_MARKERS = {
    "bung", "bang", "nya", "aku", "gue", "gua", "saya", "kamu", "kau", "anda",
    "yang", "dan", "atau", "tidak", "tak", "nggak", "enggak", "gak", "ga",
    "sudah", "udah", "belum", "bisa", "boleh", "mau", "ingin", "tolong",
    "terima", "kasih", "makasih", "apa", "siapa", "kapan", "dimana",
    "kenapa", "bagaimana", "gimana", "berapa", "jam", "pukul", "tanggal",
    "hari", "ini", "itu", "ada", "untuk", "dengan", "dari", "ke", "di",
    "kalau", "karena", "juga", "aja", "saja", "banget", "sekali", "dulu",
    "lagi", "sedang", "sudah", "telah", "akan", "harus", "perlu", "punya",
    "buka", "tutup", "cari", "buat", "beri", "kasih", "tolongin", "carikan",
    "sekarang", "nanti", "besok", "kemarin", "sebelumnya",
}

# English function words for the same comparison.
_EN_MARKERS = {
    "the", "a", "an", "is", "are", "was", "were", "do", "does", "did", "can",
    "could", "would", "should", "will", "you", "i", "my", "me", "your", "it",
    "this", "that", "these", "those", "and", "or", "not", "no", "yes",
    "please", "thanks", "thank", "what", "who", "when", "where", "why",
    "how", "which", "open", "close", "search", "play", "show", "tell", "give",
    "there", "here", "now", "then", "with", "for", "from", "to", "of", "on",
    "in", "have", "has", "had", "want", "need", "let", "let's", "us",
}

# Words a speaker commonly trails off on. When one of these is the LAST word
# of a message, the message is very likely unfinished — it is a verb or a
# preposition waiting for its object.
DANGLING_TAIL_WORDS = (
    "open", "close", "buka", "tutup", "search", "cari", "play", "putar",
    "the", "a", "an", "my", "your", "to", "for", "with", "in", "on",
    "yang", "ke", "di", "dari", "untuk", "dengan", "saya", "aku",
    "what", "how", "why", "when", "where", "apa", "bagaimana", "kenapa",
    "kapan", "dimana", "please", "tolong", "tolong", "bisa", "can", "could",
    "i", "want", "mau", "ingin", "and", "dan", "or", "atau",
)


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

def _tokens(text: str) -> List[str]:
    cleaned = []
    for ch in (text or "").lower():
        cleaned.append(ch if (ch.isalnum() or ch in "-'") else " ")
    return [t for t in "".join(cleaned).split() if t]


def _verb_language(token: str) -> Optional[str]:
    """'id' / 'en' when `token` is a language-specific verb, else None."""
    if token in VERBS and VERBS[token] in NOUNS:
        # App aliases live in VERBS so a bare "kalku" is dispatched, but they
        # are nouns, not language signals. A shortened Indonesian form still
        # votes Indonesian: "kalku" -> "kalkulator".
        if token.startswith(("kalk", "kamera", "pengatur", "musik", "peramban")):
            return "id"
        return None
    if token not in VERBS and _best_term(token, VERBS, _allowed_edits(token)) is None:
        return None
    canonical = VERBS.get(token)
    if canonical is None:
        return None
    # Verb spellings are language-tagged in the table, so classify by form.
    if token.startswith(("buk", "jal", "tut", "car", "put", "main", "nyal", "jeda",
                         "hent", "bisuk", "keras", "besar", "naik", "pelan",
                         "keci", "turun", "tang", "tangk", "jep", "matik", "ulang",
                         "tidur", "kunci")):
        return "id"
    return "en"


def detect_language(text: str, default: str = "en") -> str:
    """
    Return "id" for Indonesian, "en" for English.

    Scoring, not keyword-matching: a message is Indonesian when it contains
    more Indonesian function words than English ones. Ties fall through to
    morphology, then to verb form ("buka" vs "open"), then to a default.
    """
    tokens = _tokens(text)
    if not tokens:
        return default

    id_score = sum(1 for t in tokens if t in _ID_MARKERS)
    en_score = sum(1 for t in tokens if t in _EN_MARKERS)

    # Language-specific verbs are the strongest single signal: "putar" is
    # unambiguously Indonesian, and neither its spelling nor its noun ("lagu",
    # also not a function word) appears in the marker sets.
    id_verbs = sum(1 for t in tokens if _verb_language(t) == "id")
    en_verbs = sum(1 for t in tokens if _verb_language(t) == "en")
    if id_verbs != en_verbs:
        id_score += 2 * id_verbs
        en_score += 2 * en_verbs

    if id_score > en_score:
        return "id"
    if en_score > id_score:
        return "en"

    # Tie (or no signal at all): look at morphology. Indonesian words are rich
    # in affixes; "vscodenya", "kalkulatornya", "carikan" cannot be English.
    for t in tokens:
        if t.endswith(("nya", "lah", "kah", "pun")) and len(t) > 4:
            return "id"
        if t.startswith(("meng", "meny", "ber", "ter", "pe", "per")) and len(t) > 6:
            return "id"

    # Last resort: the leading token.
    if tokens[0].startswith(("buk", "jal", "tut", "car", "put", "matik")):
        return "id"
    return default


def confidence(text: str) -> float:
    """
    Rough 0..1 certainty that `detect_language` picked the right language.

    A language-specific verb ("putar", "bukak") is strong evidence on its own,
    so it floors the score higher than a bare function-word majority would.
    """
    tokens = _tokens(text)
    if not tokens:
        return 0.0
    id_score = sum(1 for t in tokens if t in _ID_MARKERS)
    en_score = sum(1 for t in tokens if t in _EN_MARKERS)
    id_verbs = sum(1 for t in tokens if _verb_language(t) == "id")
    en_verbs = sum(1 for t in tokens if _verb_language(t) == "en")
    if id_verbs or en_verbs:
        return 0.85 if abs(id_verbs - en_verbs) > 0 else 0.55
    total = id_score + en_score
    if total == 0:
        return 0.3
    return min(1.0, abs(id_score - en_score) / total + 0.4)


# ---------------------------------------------------------------------------
# Completeness
# ---------------------------------------------------------------------------

def _meaningful_tokens(text: str) -> List[str]:
    """Tokens with filler removed; what is actually being asked."""
    core = (text or "").lower()
    for filler in sorted(FILLERS, key=len, reverse=True):
        core = core.replace(f" {filler} ", " ").replace(f" {filler}", "").replace(f"{filler} ", "")
    return _tokens(core)


def is_complete(text: str) -> Tuple[bool, str]:
    """
    Decide whether a message can stand on its own.

    Returns (complete, reason). The reason is a short internal tag used for
    logging and tests - it is never shown to the user.
    """
    raw = (text or "").strip()
    if not raw:
        return False, "empty"

    core = _meaningful_tokens(raw)
    if not core:
        return False, "filler_only"

    # A single word is almost never a full instruction, unless it is a known
    # verb that the tool layer can dispatch on its own ("screenshot", "mute").
    if len(core) == 1:
        word = core[0]
        if word in VERBS and VERBS[word] in {
            "screenshot", "mute", "unmute", "volume_up", "volume_down",
            "shutdown", "restart", "sleep", "lock", "pause", "stop", "next",
            "previous", "play",
        }:
            return True, "standalone_verb"
        return False, "single_word"

    # Ends on a word that demands a continuation.
    last = core[-1]
    if last in DANGLING_TAIL_WORDS:
        return False, "dangling_tail"

    # An interrogative opener with no question body: "apa itu", "what is",
    # "jam berapa" is complete, but "how about" is not.
    lowered = " ".join(core)
    if len(core) <= 2:
        for opener in OPEN_QUESTION_OPENERS:
            if lowered == opener or lowered.startswith(opener + " "):
                # "apa kabar" / "how are you" style greetings are complete.
                if lowered in {
                    "apa kabar", "how are you", "what time", "jam berapa",
                    "how much", "berapa harga", "what about", "how about",
                }:
                    return True, "greeting"
                return False, "open_question"

    # A verb with nothing to act on: "open", "buka", "buka please".
    if len(core) == 1 and core[0] in VERBS:
        return True, "bare_verb"

    return True, "ok"


# ---------------------------------------------------------------------------
# Completion
# ---------------------------------------------------------------------------

def _best_term(word: str, table: Dict[str, str], max_edits: int) -> Optional[str]:
    """
    Return the single closest key of `table` within `max_edits`, or None.

    Ties are rejected: if two candidates are equally close, the meaning is
    ambiguous and the caller must ask instead of guessing.
    """
    word = word.lower()
    if word in table:
        return word

    scored: List[Tuple[int, str]] = []
    word_len = len(word)
    for key in table:
        key_len = len(key)
        # Prefix rule for short words: "kalku" should reach "kalkulator",
        # whose 10-character key would otherwise be filtered out by the length
        # floor. Require the typed part to be at least 60% of the target and
        # at least 3 characters, so "a" cannot prefix-match anything.
        if table is NOUNS and 3 <= word_len < key_len and word_len >= max(3, key_len * 0.6):
            if key.startswith(word):
                scored.append((1, key))
                continue
        d = _edit_distance(word, key)
        # A candidate must keep a sensible share of the word: "vs" is a real
        # abbreviation for vscode, but "a" is not one edit away from anything.
        if d <= max_edits and key_len >= max(2, word_len // 2):
            scored.append((d, key))
    if not scored:
        return None
    scored.sort()
    if len(scored) > 1 and scored[0][0] == scored[1][0] and scored[0][1] != scored[1][1]:
        return None
    return scored[0][1]


def _edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _allowed_edits(word: str) -> int:
    n = len(word)
    if n <= 3:
        return 0          # "vs" must match by table lookup only
    if n <= 4:
        return 1
    if n <= 7:
        return 2
    return 2


def complete(text: str, ask_language: Optional[str] = None) -> Dict[str, object]:
    """
    Try to turn an incomplete/heard-wrong message into a command.

    Returns a dict with:
        \"rebuilt\"     : canonical, completed sentence (same language as input)
        \"verb\"        : canonical verb, e.g. \"open\", or None
        \"target\"      : canonical object, e.g. \"vscode\", or None
        \"language\"    : \"en\" or \"id\"
        \"changed\"     : whether the rebuilt form differs from the input
        \"confidence\"  : 0..1
        \"needs_clarify\": True when no single interpretation was found
    """
    raw = (text or "").strip()
    lang = ask_language or detect_language(raw)
    tokens = _tokens(raw)

    result: Dict[str, object] = {
        "rebuilt": raw,
        "verb": None,
        "target": None,
        "language": lang,
        "changed": False,
        "confidence": 0.0,
        "needs_clarify": False,
    }
    if not tokens:
        result["needs_clarify"] = True
        return result

    # 1. Locate the verb. Prefer an exact match anywhere; otherwise repair the
    #    FIRST token that is plausibly a verb (commands lead with the verb).
    verb_key: Optional[str] = None
    verb_index: Optional[int] = None
    for i, t in enumerate(tokens):
        if t in VERBS:
            verb_key, verb_index = t, i
            break
    if verb_key is None:
        for i, t in enumerate(tokens[:3]):
            cand = _best_term(t, VERBS, _allowed_edits(t))
            if cand is not None:
                verb_key, verb_index = cand, i
                break

    canonical_verb = VERBS.get(verb_key) if verb_key else None
    if canonical_verb in NOUNS:
        # An app alias ("kalku") found in the verb table is really its object;
        # treat it as a bare noun, which means "open it".
        canonical_verb = None
        verb_index = None
    result["verb"] = canonical_verb

    # 2. Locate the object: the best noun match among the remaining tokens,
    #    including adjacent multi-word names and prefixes ("visual studio",
    #    "task manager", "vs code", "google chrome").
    target_key: Optional[str] = None
    for span in (4, 3, 2, 1):
        if target_key:
            break
        for i in range(0, len(tokens) - span + 1):
            phrase = " ".join(tokens[i:i + span])
            if phrase in NOUNS:
                target_key = phrase
                break
    if target_key is None:
        # Prefix form: "visual studio code" for the key "visual studio".
        best_prefix, best_len = None, 0
        for key in NOUNS:
            words = key.split()
            if len(words) < 2:
                continue
            n = len(words)
            for i in range(0, len(tokens) - n + 1):
                if tokens[i:i + n] == words and len(key) > best_len:
                    best_prefix, best_len = key, len(key)
        if best_prefix:
            target_key = best_prefix
    if target_key is None:
        # The reverse case: the user typed a PREFIX of a multi-word name,
        # e.g. "buka visual studio" for "visual studio code". Only accept a
        # unique match whose leading words appear verbatim in the message.
        prefix_hits = []
        for key in NOUNS:
            words = key.split()
            if len(words) < 2:
                continue
            for k in range(len(words) - 1, 0, -1):
                part = words[:k]
                if len(part) <= len(tokens):
                    for i in range(0, len(tokens) - len(part) + 1):
                        if tokens[i:i + len(part)] == part:
                            prefix_hits.append(key)
                            break
                    else:
                        continue
                    break
        unique_hits = sorted(set(prefix_hits))
        if len(unique_hits) == 1:
            target_key = unique_hits[0]
    if target_key is None:
        for i, t in enumerate(tokens):
            # Skip the verb token itself, and the coarse noise words.
            if verb_index is not None and i == verb_index:
                continue
            if t in {"laptop", "pc", "komputer", "computer", "kompi", "device"}:
                continue
            cand = _best_term(t, NOUNS, _allowed_edits(t))
            if cand is not None:
                target_key = cand
                break

    canonical_target = NOUNS.get(target_key) if target_key else None
    result["target"] = canonical_target

    # 3. Rebuild in the SAME language the user used. ULTRON answers directly
    #    and does not switch language on the user mid-sentence.
    if canonical_verb and canonical_target:
        # An action whose object is only a marker ("show me X", "cari X") must
        # keep the FULL original text: rebuilding it as "search music" would
        # throw away what the user actually wanted.
        keeps_full_text = canonical_verb in {"search", "play"} and (
            len(_meaningful_tokens(raw)) > 3
        ) and canonical_target in {"music", "video"}
        if keeps_full_text:
            result["rebuilt"] = raw
            result["changed"] = False
            result["target"] = None
            result["confidence"] = 0.6
            return result
        if lang == "id":
            rebuilt = f"buka {canonical_target}" if canonical_verb == "open" else f"{canonical_verb} {canonical_target}"
        else:
            rebuilt = f"open {canonical_target}" if canonical_verb == "open" else f"{canonical_verb} {canonical_target}"
        result["rebuilt"] = rebuilt
        result["changed"] = rebuilt.lower() != raw.lower()
        # Confidence: a verb we recognised verbatim is a stronger signal than
        # one we had to repair.
        heard_exact = verb_index is not None and tokens[verb_index] in VERBS
        result["confidence"] = 0.9 if heard_exact else 0.75
        return result

    if canonical_verb and not canonical_target:
        # "buka" with no object: open... what? Ambiguous, not guessable.
        result["needs_clarify"] = canonical_verb in {"open", "close", "search", "play"}
        result["confidence"] = 0.5 if not result["needs_clarify"] else 0.0
        return result

    if canonical_target and not canonical_verb:
        # "vscode" alone: people mean "open vscode".
        result["verb"] = "open"
        if lang == "id":
            result["rebuilt"] = f"buka {canonical_target}"
        else:
            result["rebuilt"] = f"open {canonical_target}"
        result["changed"] = result["rebuilt"].lower() != raw.lower()
        result["confidence"] = 0.7
        return result

    # 4. No verb, no object. If the message is short and ended on a dangling
    #    word, it was cut off mid-thought; otherwise leave it untouched so a
    #    real question still reaches the model.
    complete_flag, reason = is_complete(raw)
    if not complete_flag and len(tokens) <= 4 and not _has_question_word(tokens):
        result["needs_clarify"] = True
    return result


def _has_question_word(tokens: List[str]) -> bool:
    """True when the message is a question that needs no completion."""
    joined = " ".join(tokens)
    return any(w in joined.split() for w in QUESTION_WORDS)


def clarify_question(lang: str, result: Optional[Dict[str, object]] = None) -> str:
    """A short ULTRON-voiced prompt asking for the missing part."""
    verb = (result or {}).get("verb")
    if lang == "id":
        if verb == "open":
            return "Buka apa? Sebutkan nama aplikasinya."
        if verb == "close":
            return "Tutup apa? Sebutkan nama aplikasinya."
        if verb == "search":
            return "Cari apa? Sebutkan kata kuncinya."
        return "Perintahnya belum lengkap. Lanjutkan maksud Anda."
    if verb == "open":
        return "Open what? Name the application."
    if verb == "close":
        return "Close what? Name the application."
    if verb == "search":
        return "Search for what? Give me the keywords."
    return "That instruction is incomplete. Finish your thought."


def describe() -> Dict[str, object]:
    """Machine-readable summary, used by the doctor/health surface."""
    return {
        "languages": ["en", "id"],
        "verbs": len(VERBS),
        "nouns": len(NOUNS),
        "fillers": len(FILLERS),
        "id_markers": len(_ID_MARKERS),
        "en_markers": len(_EN_MARKERS),
    }
