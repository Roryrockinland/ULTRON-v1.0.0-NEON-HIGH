PLUGIN_META = {
    "name": "US English & Executive Speech Coach",
    "command": "english",
    "description": "Provides instant US English pronunciation cues and executive phrasing drills."
}


def execute(args: str) -> str:
    phrase = (args or "").strip()
    if not phrase:
        return "[ENGLISH COACH] Usage: /english <sentence_to_polish>"
    polished = phrase[0].upper() + phrase[1:]
    if polished[-1] not in ".!?":
        polished += "."
    return (
        f"[US ENGLISH COACH]\n"
        f"Original : {phrase}\n"
        f"Polished : \"{polished}\" — Speak with clear stress on content words, lowered pitch cadence, and steady executive pacing."
    )
