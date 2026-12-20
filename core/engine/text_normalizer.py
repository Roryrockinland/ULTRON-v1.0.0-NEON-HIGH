"""
Conversation normalizer for ULTRON.

The router used to match user text literally, which meant every phrasing
variant needed its own hand-written pattern. In practice people type
"how are u", "hows it going", "opem calculator", "can you open chrome" — and
all of those fell through to the cloud, where they failed with the generic
"can't process that right now" notice.

This module turns messy, human input into a canonical form ONCE, before any
matching happens, so both the offline library and the PC-command router see
clean text. It never changes meaning: it only expands abbreviations, repairs
common typos, drops politeness wrappers, and removes punctuation noise.
"""

from __future__ import annotations

import re
from typing import Optional

# Multi-word phrases that normalise to a canonical form. Applied to the whole
# string before word mapping, because "how you doing" and "how are you doing"
# mean the same thing but share no per-word mapping.
PHRASE_MAP = (
    (r"^how (you|u) doing$", "how are you doing"),
    (r"^how (are )?(you|u)( doing)?$", "how are you"),
    (r"^how (is|s) it going$", "how is it going"),
    (r"^(you|u) okay$", "how are you"),
    (r"^are you (ok|okay)$", "how are you"),
    (r"^how do (you|u) do$", "how are you"),
    (r"^(what is|whats|what's) up$", "what is up"),
    (r"^(i am|im) (fine|good|ok|okay|great|alright|not bad)$", "i am good"),
    (r"^(i am|im) (tired|exhausted|sleepy)$", "i am tired"),
    (r"^(thank you|thanks|thx|ty)( (a lot|so much|very much))?$", "thank you"),
    (r"^(good|gm|morning)$", "good morning"),
    (r"^(good|gn|night)$", "good night"),
)

WORD_MAP = {
    # ---- English shorthand / chat-speak ----
    "u": "you", "ur": "your", "r": "are", "ya": "you", "yu": "you",
    "wat": "what", "wut": "what", "wht": "what", "whay": "what",
    "wanna": "want to", "gonna": "going to", "gotta": "got to",
    "dont": "do not", "doesnt": "does not", "didnt": "did not",
    "cant": "cannot", "couldnt": "could not", "wouldnt": "would not",
    "isnt": "is not", "arent": "are not", "wasnt": "was not",
    "im": "i am", "ive": "i have", "id": "i would", "ill": "i will",
    "youre": "you are", "theyre": "they are", "weve": "we have",
    "hows": "how is", "whats": "what is", "thats": "that is",
    "lets": "let us", "heres": "here is", "theres": "there is",
    "pls": "please", "plz": "please", "plss": "please",
    "thx": "thanks", "ty": "thanks", "tnx": "thanks",
    "abt": "about", "b4": "before", "bc": "because", "coz": "because",
    "cuz": "because", "msg": "message", "approx": "approximately",
    "info": "information", "app": "app", "apps": "apps",
    # ---- greetings / fillers ----
    "sup": "what is up", "yo": "hello", "helo": "hello", "hii": "hi",
    "hiii": "hi", "heyyy": "hey", "heyy": "hey",
    "ok": "okay", "k": "okay", "okey": "okay",
    "btw": "by the way", "imo": "in my opinion", "asap": "as soon as possible",
    # ---- imperative verbs that mean the same as "open" ----
    "run": "open", "launch": "open", "start": "open", "execute": "open",
    "jalankan": "buka", "nyalakan": "buka", "buka": "buka",
    # ---- greeting variants that are not single words are handled below ----
    # ---- Indonesian shorthand ----
    "yg": "yang", "tdk": "tidak", "gak": "tidak", "ga": "tidak",
    "gk": "tidak", "engga": "tidak", "enggak": "tidak",
    "udh": "sudah", "udah": "sudah", "sdh": "sudah",
    "blm": "belum", "brp": "berapa", "brapa": "berapa",
    "gmn": "gimana", "gmana": "gimana", "gimana": "bagaimana",
    "knp": "kenapa", "napa": "kenapa", "krn": "karena",
    "tolong": "tolong", "dong": "", "sih": "", "deh": "",
    "aja": "saja", "bgt": "banget", "sgt": "sangat",
    "hlm": "halaman", "sy": "saya", "aq": "aku", "gw": "aku", "gue": "aku",
    "km": "kamu", "kmu": "kamu", "lu": "kamu", "lo": "kamu",
    "jd": "jadi", "jgn": "jangan", "skrg": "sekarang", "skrng": "sekarang",
    "bs": "bisa", "bsa": "bisa", "hrs": "harus", "hrus": "harus",
    "trs": "terus", "trus": "terus",
}

# Common misspellings of the things ULTRON is asked to control. These are
# checked with word-level distance, so "calculater" and "caculator" both
# collapse onto "calculator" without touching unrelated words.
CANONICAL_TERMS = {
    "calculator", "notepad", "chrome", "browser", "explorer", "terminal",
    "powershell", "spotify", "discord", "paint", "excel", "word", "vscode",
    "volume", "mute", "shutdown", "restart", "reboot", "youtube", "github",
    "google", "gmail", "instagram", "tiktok", "chatgpt", "gemini", "screenshot",
    "clipboard",
    # Command verbs, both languages. Without these a typo'd verb loses the
    # whole instruction: "tolog bukak vscod" repaired the app name but left
    # "bukak", so nothing matched and the request fell through to the model.
    "open", "buka", "buka", "jalankan", "play", "search", "scan", "show",
}

# Politeness wrappers that carry no instruction. Removing them means
# "can you open chrome" and "open chrome" take the same code path.
POLITE_PREFIXES = (
    "can you", "could you", "would you", "will you", "do you mind",
    "please can you", "please could you", "i want to", "i wanna",
    "i would like to", "i need to", "i want you to", "can u", "could u",
    "are you able to", "would you please", "kindly", "please",
    "tolong", "bisa kamu", "bisakah kamu", "coba", "tolong bantu",
    "saya mau", "aku mau", "gue mau", "mau",
)

# Trailing politeness / filler that adds no meaning.
TRAILING_FILLERS = (
    "please", "pls", "plz", "for me", "now", "thanks", "thank you",
    "dong", "ya", "yah", "sih", "deh", "kak", "bro", "gan", "ultron",
)


def _is_one_typo_away(word: str, target: str) -> bool:
    """
    True when `word` differs from `target` by one insertion, deletion,
    substitution, or a single adjacent transposition ("opne" -> "open").
    """
    if word == target:
        return False
    if abs(len(word) - len(target)) > 1:
        return False
    if len(word) == len(target):
        diffs = [i for i in range(len(word)) if word[i] != target[i]]
        if len(diffs) == 1:
            return True
        # Adjacent swap: exactly two neighbouring positions are swapped.
        if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
            i, j = diffs
            return word[i] == target[j] and word[j] == target[i]
        return False
    return _word_distance(word, target) == 1


def _word_distance(a: str, b: str) -> int:
    """Levenshtein distance between two lowercase words."""
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(
                previous[j] + 1,          # deletion
                current[j - 1] + 1,       # insertion
                previous[j - 1] + (ca != cb),  # substitution
            ))
        previous = current
    return previous[-1]


def _repair_terms(text: str) -> str:
    """Repair near-miss spellings of controllable app/feature names."""
    words = text.split()
    repaired = []
    for word in words:
        core = word.strip(".,!?;:")
        if len(core) >= 3 and core.isalpha():
            # Repair onto "open" first, before the app-name dictionary: a
            # typo'd verb ("opne", "opeen", "opem") matters more than guessing
            # which app was meant.
            if len(core) >= 3 and core[0] == "o" and _is_one_typo_away(core, "open"):
                repaired.append(word.replace(core, "open"))
                continue
            if len(core) < 5:
                repaired.append(word)
                continue
            best: Optional[str] = None
            best_dist = 99
            for term in CANONICAL_TERMS:
                if core == term:
                    best, best_dist = None, 0
                    break
                dist = _word_distance(core, term)
                if dist < best_dist:
                    best, best_dist = term, dist
            if best is not None:
                allowed = 1 if len(core) < 9 else 2
                # Four-letter verbs ("buka", "open", "play") get one extra edit:
                # "buak" is a two-edit distance and was silently ignored, which
                # killed an otherwise unambiguous "buak vscode".
                if len(core) <= 4 and len(best) <= 4 and best_dist <= 2:
                    allowed = 2
                if 0 < best_dist <= allowed:
                    repaired.append(word.replace(core, best))
                    continue
        repaired.append(word)
    return " ".join(repaired)


# Indonesian verb suffixes that carry no extra meaning: "bukain", "bukakan",
# "bukaan" all mean "buka". Collapsing them lets an inflected verb reach the
# same intent as the plain one.
_ID_VERB_SUFFIXES = ("kannya", "innya", "kannya", "kan", "in", "nya")
_ID_VERBS = {
    "buka", "bukak", "bukain", "bukakan", "bukaan", "bukalah",
    "jalankan", "jalankn", "jalanin", "launch",
    "tutup", "mematikan", "nyalakan", "padamkan",
}


def _normalize_verbs(text: str) -> str:
    """Collapse Indonesian verb inflections onto their root form."""
    out = []
    for word in text.split():
        core = word.strip(".,!?;:")
        if core in _ID_VERBS:
            stem = core
            for suf in _ID_VERB_SUFFIXES:
                if stem.endswith(suf) and len(stem) - len(suf) >= 3:
                    stem = stem[: -len(suf)]
                    break
            if stem in {"buka", "bukak"}:
                stem = "buka"
            out.append(word.replace(core, stem))
        else:
            out.append(word)
    return " ".join(out)


def _strip_politeness(text: str) -> str:
    """Remove leading request wrappers and trailing filler, repeatedly."""
    changed = True
    while changed:
        changed = False
        for prefix in sorted(POLITE_PREFIXES, key=len, reverse=True):
            if text.startswith(prefix + " "):
                text = text[len(prefix) + 1:].lstrip()
                changed = True
                break
        for suffix in TRAILING_FILLERS:
            if text.endswith(" " + suffix):
                text = text[: -(len(suffix) + 1)].rstrip()
                changed = True
                break
    return text


def normalize(text: str, strip_politeness: bool = True) -> str:
    """
    Return the canonical form of `text`.

    strip_politeness=False keeps "can you" / "please" in place, which the
    offline library needs when deciding whether a sentence is small talk
    rather than a command.

    The result is for MATCHING only. It is lowercased, so it must never be
    stored as the user's message: names like "Rory" would be flattened.
    """
    raw = (text or "").lower().strip()
    if not raw:
        return ""

    # Arithmetic and equations must survive untouched. The tokeniser below is
    # built for words and silently drops + * = ^, so "solve 2x + 3 = 11" became
    # "solve 2x 3 11" and the solver received an unsolvable string. Word-shorthand
    # rewriting would also turn "calculate" into "calculator".
    stripped_lead = re.sub(r"^\s*(please\s+)?(solve|calculate|compute|hitung)\s+", "", raw)
    if stripped_lead and re.fullmatch(r"[\dxyz+\-*/^=().\s]+", stripped_lead) and re.search(r"[+\-*/^=]", stripped_lead):
        return re.sub(r"\s+", " ", raw).strip()

    # Normalise punctuation: keep word characters, spaces and a few symbols
    # that matter for commands (drive colons, dots in paths/domains).
    cleaned = raw.replace("’", "'").replace("`", "'")
    # Expand contractions BEFORE tokenising, so "how's" -> "how is" and
    # "don't" -> "do not" rather than relying on a lookup of the split form.
    cleaned = re.sub(r"\b(how|what|that|it|there|here|let|he|she|who)'s\b", r"\1 is", cleaned)
    cleaned = re.sub(r"\b(do|does|did|is|are|was|were|could|would|should|ca|wo|ai)'nt\b", r"\1 not", cleaned)
    cleaned = re.sub(r"\bcannot\b", "cannot", cleaned)
    cleaned = re.sub(r"\b(i|you|we|they)'re\b", r"\1 are", cleaned)
    cleaned = re.sub(r"\b(i|you|we|they)'ve\b", r"\1 have", cleaned)
    cleaned = re.sub(r"\b(i|you|he|she|we|they)'ll\b", r"\1 will", cleaned)
    cleaned = re.sub(r"\bi'm\b", "i am", cleaned)
    cleaned = cleaned.replace("'", "")
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Expand whole-word shorthand. Done before punctuation is stripped so
    # "what's" is handled as one token.
    tokens = re.findall(r"[a-z0-9%.:/\\_\-']+", cleaned)
    expanded = []
    for token in tokens:
        bare = token.strip("'")
        if bare in WORD_MAP:
            replacement = WORD_MAP[bare]
            if replacement:
                expanded.append(replacement)
        else:
            expanded.append(token)
    result = " ".join(expanded)

    # Drop leftover apostrophes ("how's" -> "how is" already handled above).
    result = result.replace("'", "")
    result = _normalize_verbs(result)
    result = _repair_terms(result)

    # Canonical form for a handful of multi-word phrases.
    for pattern, replacement in PHRASE_MAP:
        if re.match(pattern + r"\s*[.?!]*$", result):
            result = replacement
            break

    if strip_politeness:
        result = _strip_politeness(result)

    return re.sub(r"\s+", " ", result).strip()
