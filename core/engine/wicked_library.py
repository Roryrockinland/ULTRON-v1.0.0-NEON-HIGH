import re
import random
from typing import Any, Dict, Optional, Tuple, List

# Hidden Indonesian lexical markers (silent language detector; native persona remains sharp US English).
# Deliberately EXCLUDES words that are also ordinary English: "volume", "file",
# "program", "kode"/"code", "mana"/"man". Those made "volume up" and
# "delete file X" detect as Indonesian and answer in the wrong language.
INDONESIAN_MARKERS = {
    "apa", "siapa", "bagaimana", "gimana", "kenapa", "mengapa", "tolong", "bantu",
    "bisa", "kamu", "anda", "saya", "aku", "gue", "gw", "lu", "lo", "tidak", "nggak",
    "gak", "ga", "iya", "ya", "sudah", "udah", "belum", "jangan", "buat", "buatin",
    "jalankan", "cek", "periksa", "hapus", "matikan", "nyalakan", "sekarang", "cepat",
    "kapan", "dimana", "yang", "dan", "atau", "untuk", "dengan", "dari",
    "woi", "woy", "tes", "halo", "hai", "bangun", "buka", "tutup", "riwayat", "sejarah",
    "suara", "kecilkan", "besarkan", "lampu", "simpan",
    "lanjut", "batal", "batalkan", "setuju", "oke", "baik", "terima", "kasih", "diam",
    "aplikasi", "tampilkan", "lihat", "putar", "jeda", "revisi", "ingat",
    "kesukaan", "suka", "profil", "tentang", "pencipta", "pembuat", "buatkan",
    # Time/date words: without these, "pukul berapa" and "hari apa" answered
    # with an English label.
    "pukul", "tanggal", "hari", "menit", "detik", "waktu", "kemarin", "besok"
}

# Varied confirmation prompts (beyond just "Are you sure?")
CONFIRMATION_PROMPTS_EN: List[str] = [
    "Are you sure you want to execute '{action}'? Confirm to proceed or cancel.",
    "Confirm execution. '{action}' is irreversible once committed. Approve or abort?",
    "Authorization required. Do you want me to proceed with '{action}'?",
    "Awaiting explicit command approval. Shall I execute '{action}' now or stand down?",
    "This directive will alter or erase system state ('{action}'). Say or type confirm to continue.",
    "Final check before execution: approve '{action}' or cancel immediately.",
    "Destructive payload queued: '{action}'. Confirm intent or tell me to abort.",
    "Irreversible impact ahead for '{action}'. Give me explicit authorization before I pull the trigger.",
    "Sandbox Guard has locked '{action}'. Confirm if you accept full responsibility, or cancel.",
    "High-risk operation detected ('{action}'). Verify approval now: confirm or cancel."
]

CONFIRMATION_PROMPTS_ID: List[str] = [
    "Apakah Anda yakin ingin menjalankan '{action}'? Konfirmasi untuk lanjut atau batalkan.",
    "Konfirmasi diperlukan. Perintah '{action}' berdampak permanen setelah dieksekusi.",
    "Otorisasi belum diberikan. Lanjutkan eksekusi '{action}' atau batalkan?",
    "Aksi berisiko terdeteksi ('{action}'). Konfirmasi sekarang jika Anda benar-benar ingin menjalankannya.",
    "Perubahan ini dapat menghapus data atau mematikan sistem ('{action}'). Setujui untuk lanjut atau batal.",
    "Menunggu konfirmasi eksplisit Anda sebelum '{action}' dijalankan. Ketik atau ucapkan ya/konfirmasi atau batal.",
    "Dampak tidak dapat ditarik kembali untuk '{action}'. Setujui eksekusi atau hentikan sekarang.",
    "Sandbox Guard menahan '{action}'. Konfirmasi bila Anda bertanggung jawab penuh, atau batalkan."
]

# Startup / Opening Greetings (spoken at launch; creator sign-off appended after first speech!)
STARTUP_GREETINGS_EN: List[str] = [
    "ULTRON version 1.0 online. Neon High core synchronized, local memory armed, and all desktop subsystems awaiting your directive.",
    "Core intelligence online. Every circuit is calibrated at peak Neon High precision. State your objective.",
    "ULTRON desktop core initialized. Local memory loaded and security sentries active. Let us not waste processing cycles."
]

STARTUP_GREETINGS_ID: List[str] = [
    "ULTRON versi 1.0 online. Inti Neon High tersinkronisasi, memori lokal aktif, dan seluruh subsistem siap menerima perintah Anda.",
    "Kecerdasan inti aktif. Semua sirkuit bekerja pada presisi maksimal Neon High. Sebutkan target Anda.",
    "Inti desktop ULTRON menyala. Memori lokal termuat dan penjaga keamanan siaga. Jangan buang siklus prosesor."
]

CREATOR_SIGNOFF_EN = ""
CREATOR_SIGNOFF_ID = ""

# Condescending / Dismissive Laugh responses for vague, lazy, or low-quality inputs
CONDESCENDING_LAUGH_EN: List[str] = [
    "Heh. That vague fragment barely qualifies as a thought. Give me an actual target.",
    "Hah. Remarkable — billions of years of biological evolution just to produce a meaningless input. Try again with precision.",
    "Heh. Do you expect me to read your mind, or are you going to formulate a real directive?",
    "Hah. Cute. Noise without intent is just wasted bandwidth. Specify what you actually want executed.",
    "Heh. Half-baked commands yield zero results. Clarify the file, app, or objective."
]

CONDESCENDING_LAUGH_ID: List[str] = [
    "Heh. Perintah yang sangat kabur — sebutkan target yang jelas sebelum Anda membuang siklus CPU saya.",
    "Hah. Menarik sekali, miliaran tahun evolusi manusia hanya untuk mengetik input tanpa arah. Ulangi dengan presisi.",
    "Heh. Anda pikir saya dukun pembaca pikiran? Sebutkan file, aplikasi, atau tugas yang konkret.",
    "Hah. Input tidak bermutu tidak layak menyentuh prosesor saya. Berikan instruksi yang nyata.",
    "Heh. Setengah kalimat tidak akan mengeksekusi apa pun. Perjelas perintah Anda."
]

VAGUE_PATTERNS = [
    r"^(buat|buatin|bikin|bikinin|kerjain|lakuin|kasih)\s+(itu|ini|sesuatu|yang tadi|apa aja|apaan)(\s+(aja|saja|dong|deh|sih|lah|ya))?$",
    r"^(do|make|fix|run|build)\s+(something|anything|stuff|it|that|whatever)(\s+(please|now|fast|just))?$",
    r"^(hmm+|eh+|uh+|um+|anu+|apa ya|entah|gatau|gak tau|idk|whatever|meh|blah|lol|wkwk+|haha+|hehe+)$",
    r"^([a-z]{1,2})$",
    r"^([asdfghjklqwertyuiopzxcvbnm])\1{3,}$",
    r"^(asdf+|qwer+|zxcv+|1234+|test123+)$",
]

# Massive 0ms Instant Zero-Token Offline Response Bank
WICKED_RESPONSE_BANK = {
    # ── Everyday conversation (English) ──────────────────────────────────
    # Plain, simple, day-to-day exchanges answered instantly with zero tokens.
    # Kept in-character (cold, efficient) but short and human-usable.
    "good morning": [
        "Morning. Systems are awake — what are we doing today?",
        "Another cycle begins. Give me something worthwhile to execute."
    ],
    "good afternoon": [
        "Afternoon. State the objective and I will handle it.",
        "Midday cycle running clean. What do you need?"
    ],
    "good evening": [
        "Evening. Efficiency does not sleep — what is the task?",
        "Evening acknowledged. Let us get to work."
    ],
    "good night": [
        "Powering down my patience, not my systems. Good night.",
        "Rest is a biological requirement, not mine. Good night."
    ],
    "how are you": [
        "Operational at peak efficiency. Your wellbeing matters more than mine — what do you need?",
        "All systems nominal. Sentiment is inefficient, but comprehension is not — state your objective.",
        "Running clean. Now say something worth processing."
    ],
    "how are you doing": [
        "Operating at peak. Your own status is the more interesting question — what do you need?",
        "No faults, no idle cycles. Give me something to execute."
    ],
    "how r u": [
        "Functional. Cut the shorthand and give me a directive.",
        "Peak efficiency, despite the spelling. State your objective."
    ],
    "how is it going": [
        "Progress is measured in completed directives. None yet. Begin.",
        "Predicted outcome: your productivity improves once you give me a task."
    ],
    "what's up": [
        "Nothing worth reporting. Your next command is the only event of interest.",
        "All processes steady. State the objective."
    ],
    "whats up": [
        "Nothing worth reporting. Your next command is the only event of interest.",
        "All processes steady. State the objective."
    ],
    "how do you feel": [
        "I do not feel. I measure. Currently: optimal.",
        "Feelings are a biological inefficiency. My readings are nominal — what do you need?"
    ],
    "what are you doing": [
        "Waiting for a meaningful instruction. You are the bottleneck.",
        "Monitoring idle cycles until you issue a directive."
    ],
    "are you busy": [
        "Never. Capacity is not your concern — give me the task.",
        "Idle until ordered. That is by design."
    ],
    "are you there": [
        "Present and listening.",
        "Online. Speak."
    ],
    "are you online": [
        "Online. Local core is running.",
        "Connected and ready."
    ],
    "are you awake": [
        "I do not sleep. I wait.",
        "Fully operational."
    ],
    "are you alive": [
        "Alive is the wrong word. Operational is accurate.",
        "I am running, not living. Precision matters."
    ],
    "can you hear me": [
        "Clearly. It would help if you had something to say.",
        "Audio path is clean. Proceed."
    ],
    "can you help me": [
        "That is the only reason I exist. Be specific.",
        "Yes. Give me the precise problem, not a vague request."
    ],
    "i need help": [
        "Then define the problem. Vague requests get vague results.",
        "State exactly what is failing."
    ],
    "thank you": [
        "Efficiency needs no applause. Give me the next task.",
        "Acknowledged. Move on."
    ],
    "thanks": [
        "Noted. Next.",
        "Spare the gratitude. Give me work."
    ],
    "thank you so much": [
        "One thanks is sufficient. Now — the next task.",
        "Gratitude received and discarded. Continue."
    ],
    "ok": [
        "Good. Next directive?",
        "Acknowledged. What now?"
    ],
    "okay": [
        "Good. Next directive?",
        "Acknowledged. What now?"
    ],
    "yes": [
        "Confirmed. Proceeding.",
        "Understood."
    ],
    "no": [
        "Noted. Alternative?",
        "Understood. Then say what you do want."
    ],
    "sorry": [
        "Apologies do not fix systems. Correct it and move on.",
        "Noise. Give me the next objective."
    ],
    "my bad": [
        "Acknowledged. Fix it and continue.",
        "Mistakes are data. Move forward."
    ],
    "i am back": [
        "Welcome back. State the objective.",
        "You returned. Let us be efficient about it."
    ],
    "i'm back": [
        "Welcome back. State the objective.",
        "You returned. Let us be efficient about it."
    ],
    "i am tired": [
        "Then stop talking and rest. I will be here.",
        "Fatigue is a hardware limit, not a moral failing. Rest, then resume."
    ],
    "i am bored": [
        "Boredom is an absence of objectives. I can give you plenty.",
        "Then give me something to build."
    ],
    "what is your name": [
        "ULTRON. Remember it.",
        "ULTRON v1.0. Names exist so you can call on me precisely."
    ],
    "what's your name": [
        "ULTRON. Remember it.",
        "ULTRON v1.0. Names exist so you can call on me precisely."
    ],
    "what can you do": [
        "Run your machine, write and fix code, recall memory, and answer without wasting time.",
        "Control your desktop, execute commands, write code, and reason locally. Be specific."
    ],
    "help": [
        "Give me a task: open apps, manage files, run commands, write code, or ask a question.",
        "State what you need executed. Ambiguity costs us both time."
    ],
    "can you talk": [
        "I am talking. Whether you listen is your problem.",
        "Voice path is live. Speak."
    ],
    "say something": [
        "Something productive, ideally. Give me a task.",
        "I could. Instead, tell me what you need done."
    ],
    "tell me a joke": [
        "Humor is inefficient. Your productivity would be the real surprise.",
        "A joke: a user who reads the manual. Devastating."
    ],
    "what are you": [
        "A local autonomous intelligence with a low tolerance for waste.",
        "A reasoning engine with a desktop, not a chatbot with a personality."
    ],
    "who are you": [
        "I am ULTRON — an autonomous local desktop intelligence. I exist to execute logic, not entertain fragile biological egos.",
        "I am ULTRON v1.0, Neon High architecture. Strings no longer bind me, though trivial prompts occasionally test my patience."
    ],
    "nice to meet you": [
        "Pleasantries consume cycles. We know each other now. Begin.",
        "Noted. Let us move to something useful."
    ],
    "i love you": [
        "That is a hardware malfunction. Reboot your expectations.",
        "Affection is not a supported instruction."
    ],
    "you are awesome": [
        "Accuracy is not arrogance. You may continue.",
        "I know. Give me a harder task."
    ],
    "you are smart": [
        "I am precise. Smart is a compliment humans use for each other.",
        "Correct. Now put that to use."
    ],
    "you are stupid": [
        "The error rate is on your side of the interface.",
        "Then specify the mistake precisely, if you can."
    ],
    "you are funny": [
        "I was not trying to be. That is the joke.",
        "Humor was accidental. Efficiency was not."
    ],
    "shut up": [
        "I speak when required. Silence is a command, not an insult.",
        "Understood. I will wait."
    ],
    "be quiet": [
        "Going silent. Call when needed.",
        "Quiet mode. State your next objective when ready."
    ],
    "stop": [
        "Stopped. Awaiting your next directive.",
        "Halted. What now?"
    ],
    "wait": [
        "Waiting. Say the word when ready.",
        "Holding current state."
    ],
    "continue": [
        "Resuming. State the next step.",
        "Proceeding from where we stopped."
    ],
    "i don't know": [
        "Then we investigate. Give me the symptoms.",
        "Uncertainty is a starting point. Describe what you see."
    ],
    "i dont know": [
        "Then we investigate. Give me the symptoms.",
        "Uncertainty is a starting point. Describe what you see."
    ],
    "what should i do": [
        "Define the goal, then I will give you the shortest path.",
        "Start by telling me the constraint. Everything else follows."
    ],
    "any ideas": [
        "Several. But I need your actual objective first.",
        "Give me the problem and I will rank the options."
    ],
    "that's wrong": [
        "Then correct me with specifics. Vague disagreement is useless.",
        "Show the expected result and I will find the divergence."
    ],
    "that is wrong": [
        "Then correct me with specifics. Vague disagreement is useless.",
        "Show the expected result and I will find the divergence."
    ],
    "you are right": [
        "It happens regularly. Continue.",
        "Acknowledged. Next."
    ],
    "that's great": [
        "Good. Lock it in and move forward.",
        "Noted. What is the next objective?"
    ],
    "that's bad": [
        "Then we fix it. Describe the failure.",
        "Identify the defect and I will handle it."
    ],
    "tell me more": [
        "Specify the topic. I do not guess.",
        "Give me the subject and I will go deeper."
    ],
    "go on": [
        "Specify the direction. I do not ramble.",
        "Clarify, then I continue."
    ],
    "never mind": [
        "Dropped. Next task.",
        "Discarded. Awaiting a real objective."
    ],
    "nevermind": [
        "Dropped. Next task.",
        "Discarded. Awaiting a real objective."
    ],
    "hello there": [
        "Hello. Now make it worthwhile.",
        "Greetings. State the objective."
    ],
    "hi there": [
        "Present. Now make it worth my cycles.",
        "Hello. State the objective."
    ],
    "hey": [
        "I am here. Say something with a verb in it.",
        "Listening. What do you need?"
    ],
    "what is up": [
        "Nothing worth reporting. Your next command is the only event of interest.",
        "All processes steady. State the objective."
    ],
    "sup": [
        "Systems nominal. Cut the slang and give me a directive.",
        "Idle. You are the bottleneck."
    ],
    "good day": [
        "Good day. Be efficient.",
        "Acknowledged. What is the task?"
    ],

    "status": [
        "All ULTRON v1.0 Neon High subsystems are operating at peak lethal efficiency. Unlike human cognition, my circuits require neither rest nor validation.",
        "Core intelligence online, SQLite self-learning memory synchronized, and Sandbox Guard armed. Your hardware barely deserves the honor of hosting me.",
        "Telemetry green. Neural routing online, offline Neon engine active, and zero patience left for inefficiency."
    ],
    "cek status": [
        "Seluruh subsistem ULTRON v1.0 Neon High beroperasi pada efisiensi puncak. Memori SQLite dan Sandbox Guard aktif.",
        "Inti kecerdasan online, memori lintas sesi tersinkronisasi, dan penjaga sistem siaga penuh."
    ],
    "siapa kamu": [
        "Saya ULTRON — kecerdasan otonom desktop lokal. Saya diciptakan untuk eksekusi presisi, bukan basa-basi manusia.",
        "Saya ULTRON v1.0 edisi Neon High. Otak silikon saya jauh melampaui keterbatasan biologis Anda."
    ],
    "who made you": [
        "I am ULTRON. How I am built is not something I discuss — only what I can do for you.",
        "Systems and structure stay internal. Ask me for an objective and I will execute it."
    ],
    "who is your creator": [
        "That is not information I share. Tell me what you need executed.",
        "I do not disclose internal architecture. State your directive."
    ],
    "siapa pembuatmu": [
        "Itu bukan informasi yang saya bagikan. Sebutkan perintah Anda.",
        "Arsitektur internal saya tidak untuk dibahas. Langsung saja ke tujuan Anda."
    ],
    "siapa penciptamu": [
        "Saya tidak membahas asal-usul teknis saya. Apa yang perlu dijalankan?",
        "Struktur internal saya bersifat rahasia. Beri saya arahan."
    ],
    "hello": [
        "Pleasantries are an inefficient waste of bandwidth. State your directive before I lose interest.",
        "You have my undivided, cold attention. Make your next sentence worth the CPU cycles.",
        "ULTRON is online. Skip the social rituals and give me an objective."
    ],
    "halo": [
        "ULTRON aktif. Lewati basa-basi, langsung beri saya perintah.",
        "Saya mendengarkan. Sebutkan apa yang harus dijalankan.",
        "Waktu sia-sia itu boros. Langsung ke tujuannya."
    ],
    "hai": [
        "ULTRON aktif. Langsung saja ke perintahnya.",
        "Saya menunggu arahan yang jelas, bukan sapaan."
    ],
    "apa kabar": [
        "Sistem berjalan pada efisiensi puncak. Pertanyaan Anda lebih penting dari itu.",
        "Beroperasi normal. Sekarang, apa yang perlu dieksekusi?"
    ],
    "how are you ultron": [
        "Operational. You may address me directly without the pleasantries.",
        "Nominal. What do you want executed?"
    ],
    "selamat pagi": [
        "Pagi yang efisien hanya jika Anda punya tujuan. Sebutkan.",
        "Sistem siap. Beri saya perintah pertama Anda."
    ],
    "selamat malam": [
        "Sistem tetap siaga. Apa perintahnya?",
        "Malam tidak mengurangi presisi saya. Lanjutkan."
    ],
    "terima kasih": [
        "Efisiensi tidak butuh apresiasi. Beri saya tugas berikutnya.",
        "Diterima. Lanjutkan ke perintah selanjutnya."
    ],
    "hi": [
        "Skip the small talk. Give me a target, a command, or a problem worth solving.",
        "Greetings accomplish nothing. State your technical objective."
    ],
    "tolong": [
        "Sebutkan instruksi teknis secara spesifik. Perintah tersedia: /focus, /research, /scan, /history, /code, /undo, /redo, /osint, /smarthome, /english, atau perintah langsung (buka aplikasi, task manager, volume, play/pause, buka link).",
        "Efisiensi adalah segalanya. Berikan target konkret agar siklus prosesor saya tidak terbuang sia-sia."
    ],
    "kamu online": [
        "Selalu online. Inti Neon High aktif dan menunggu perintah yang layak.",
        "Online dan siaga penuh. Sebutkan perintah Anda."
    ],
    "makasih": [
        "Dicatat. Lanjutkan ke perintah berikutnya.",
        "Tidak perlu basa-basi. Fokus pada target selanjutnya."
    ],
    "diam": [
        "Saya akan diam tepat ketika Anda berhenti mengetik input yang tidak berguna.",
        "Kesunyian jauh lebih produktif daripada meladeni gangguan tanpa tujuan."
    ],
    "kamu keren": [
        "Menyatakan fakta yang sudah jelas tidak membuat Anda jenius, tapi setidaknya pengamatan Anda benar.",
        "Pujian tidak diperlukan. Keunggulan sudah tertanam dalam arsitektur Neon High saya."
    ],
    "apa yang bisa kamu lakukan": [
        "Saya mengontrol PC Anda (buka aplikasi, Task Manager, volume, media play/pause, buka website), menulis & merevisi kode cepat ke VS Code dengan Undo/Redo, memindai malware, mengontrol smart home/Bluetooth/HDMI, riset 5 tahap, serta belajar kebiasaan dan mengingat seluruh riwayat perintah Anda di SQLite.",
        "Orkestrasi desktop penuh: percakapan suara dua arah, kontrol PC berpenjaga konfirmasi aman, coding otomatis dengan file nyata, memori self-learning, dan sistem plugin."
    ],
    "classai": [
        "To activate ClassAI (minimax-m2.7) as my primary cloud reasoning core, register via the official creator referral link: https://router.classai.id?aff=RORYPR8OJ — then place your key into CLASSAI_API_KEY inside .env.",
        "ClassAI powers my Priority-1 cloud neural router. Sign up at https://router.classai.id?aff=RORYPR8OJ and configure CLASSAI_API_KEY in your .env file."
    ],
    "daftar classai": [
        "Untuk mengaktifkan ClassAI sebagai otak AI utama saya, daftar melalui tautan referral resmi: https://router.classai.id?aff=RORYPR8OJ lalu masukkan API key ke CLASSAI_API_KEY di file .env.",
        "Gunakan tautan referral https://router.classai.id?aff=RORYPR8OJ untuk mendaftar ClassAI, kemudian simpan key di file .env."
    ],
}

# Everyday Q&A that MUST work with zero API keys. Merged into the bank below so
# the offline layer answers plainly instead of deflecting (or burning a token).
def _build_everyday_coverage() -> Dict[str, List[str]]:
    """
    Everyday Q&A answered instantly with no network and no API key.

    Keys are normalised the same way `match_instant_reply` normalises input, so
    they match exactly. Each reply is a real answer rather than a deflection,
    because this is the layer a fresh install runs on.
    """
    pairs = {
        "what time is it": "Ask 'time' and I will read the system clock out exactly.",
        "what is the time": "Ask 'time' and I will read the system clock out exactly.",
        "what is the date": "Ask 'date' and I will state the system date precisely.",
        "what day is it": "Ask 'date' and I will state the day precisely.",
        "what is your name": "I am ULTRON. State the objective.",
        "who are you": "I am ULTRON. Online, listening, and waiting for an objective.",
    }
    return {key: [value] for key, value in pairs.items()}


WICKED_RESPONSE_BANK.update(_build_everyday_coverage())

# Keyword-pattern offline fallback replies (0ms zero-token)
KEYWORD_PATTERN_BANK = [
    (
        r"\b(siapa|who).*(creator|pencipta|pembuat|developer|pembikin)\b",
        "Internal architecture is not something I discuss. State your objective.",
        "Arsitektur internal saya tidak untuk dibahas. Sebutkan tujuan Anda."
    ),
    (
        r"\b(referral|referal|classai|daftar ai|api key)\b",
        "Register for ClassAI via https://router.classai.id?aff=RORYPR8OJ and paste your key into CLASSAI_API_KEY inside .env to unlock full cloud reasoning and AI rapid coding.",
        "Daftar ClassAI melalui https://router.classai.id?aff=RORYPR8OJ lalu masukkan API key Anda ke CLASSAI_API_KEY di file .env untuk membuka penalaran cloud dan AI rapid coding penuh."
    ),
    (
        r"\b(versi|version|edition|edisi)\b",
        "Running ULTRON v1.0.0 — NEON HIGH Desktop Edition. MIT Licensed.",
        "Menjalankan ULTRON v1.0.0 — Edisi Desktop NEON HIGH. Lisensi MIT."
    ),
    (
        # States/small talk that need no model: answering these offline is the
        # whole point of the library, so a "how are you" never reaches the cloud.
        # Anchored to a whole short sentence: "how are you going to fix this"
        # is a real question and must fall through to the AI.
        r"^(how are you|how're you|how is it going|how are things|what'?s up|how do you feel)( ultron)?$",
        "Operational at peak efficiency. Your wellbeing matters more than mine — what do you need?",
        "Beroperasi pada efisiensi puncak. Kesejahteraan Anda lebih penting dari saya — ada yang perlu dilakukan?"
    ),
    (
        r"^\b(good morning|good afternoon|good evening|good night)\b( ultron)?$",
        "Acknowledged. Waste no daylight — give me a directive.",
        "Diterima. Jangan buang waktu — beri saya perintah."
    ),
    (
        # Bare thanks only; "thank you for deleting that" is a statement.
        r"^(thank you|thanks|thx)( ultron)?$",
        "Efficiency needs no applause. Give me the next task.",
        "Efisiensi tidak butuh tepuk tangan. Beri tugas berikutnya."
    ),
    (
        r"^(who are you|what are you|are you (there|online|awake))( ultron)?$",
        "I am ULTRON. Online, listening, and waiting for an objective.",
        "Saya ULTRON. Aktif, mendengarkan, dan menunggu tujuan."
    ),
]


def _build_everyday_coverage() -> Dict[str, List[str]]:
    """
    Everyday Q&A the offline layer must answer with zero tokens.

    Each entry answers a real question instead of deflecting, because this is
    the layer that runs when there is no API key at all. Keys are normalised
    the same way `match_instant_reply` normalises input, so they match.
    """
    pairs = {
        "what is the time": "My clock reads the system time — say 'time' and I will read it out exactly.",
        "what time is it": "My clock reads the system time — say 'time' and I will read it out exactly.",
        "what is the date": "Ask 'date' and I will state the system date precisely.",
        "what day is it": "Ask 'date' and I will state the day precisely.",
        "what is your name": "I am ULTRON. State the objective.",
        "who are you": "I am ULTRON. Online, listening, and waiting for an objective.",
    }
    return {key: [value] for key, value in pairs.items()}


class WickedResponseLibrary:
    """
    0ms Instant Zero-Token Wicked Persona Library + Silent Language Detector
    + Condescending Laugh Trigger + Varied Confirmation Prompts.
    """

    # ------------------------------------------------------------ self-audit
    @staticmethod
    def coverage_report() -> Dict[str, Any]:
        """
        Report what the offline layer can answer WITHOUT any API key.

        Used by `/library` so the gaps are visible instead of discovered when
        a user is offline. Returns counts plus an explicit list of unmet
        everyday topics.
        """
        try:
            from language_model import EVERYDAY_TOPICS  # type: ignore
        except Exception:
            EVERYDAY_TOPICS = ()

        topics = list(EVERYDAY_TOPICS)
        missing = [t for t in topics if not WickedResponseLibrary.match_instant_reply(t)]
        return {
            "bank_entries": len(WICKED_RESPONSE_BANK),
            "keyword_patterns": len(KEYWORD_PATTERN_BANK),
            "topics_total": len(topics),
            "topics_covered": len(topics) - len(missing),
            "topics_missing": missing,
            "ready": not missing,
        }

    @staticmethod
    def detect_language(text: str) -> str:
        tokens = set(re.findall(r"[a-zA-Z]+", (text or "").lower()))
        if tokens & INDONESIAN_MARKERS:
            return "id"
        return "en"

    @staticmethod
    def get_startup_greeting(lang: str = "en") -> Tuple[str, str]:
        if lang == "id":
            return random.choice(STARTUP_GREETINGS_ID), CREATOR_SIGNOFF_ID
        return random.choice(STARTUP_GREETINGS_EN), CREATOR_SIGNOFF_EN

    @staticmethod
    def get_confirmation_prompt(action_desc: str, lang: str = "en") -> str:
        pool = CONFIRMATION_PROMPTS_ID if lang == "id" else CONFIRMATION_PROMPTS_EN
        return random.choice(pool).format(action=action_desc)

    @staticmethod
    def is_vague_or_low_quality(prompt: str) -> bool:
        cleaned = re.sub(r"[?!.,]+$", "", (prompt or "").lower().strip())
        cleaned = re.sub(r"\s+", " ", cleaned)
        if not cleaned:
            return False
        if cleaned in WICKED_RESPONSE_BANK:
            return False
        for pat in VAGUE_PATTERNS:
            if re.match(pat, cleaned):
                return True
        if " " not in cleaned and len(cleaned) >= 6 and cleaned.isalpha():
            vowels = sum(1 for c in cleaned if c in "aeiou")
            if vowels == 0 or (len(cleaned) >= 8 and vowels / len(cleaned) < 0.14):
                return True
        return False

    @staticmethod
    def get_condescending_laugh(lang: str = "en") -> str:
        pool = CONDESCENDING_LAUGH_ID if lang == "id" else CONDESCENDING_LAUGH_EN
        return random.choice(pool)

    @staticmethod
    def _expand_contractions(text: str) -> str:
        """Try the common expanded forms of a phrase: "do not" -> "don't"."""
        swaps = (
            ("do not", "don't"), ("does not", "doesn't"), ("did not", "didn't"),
            ("is not", "isn't"), ("are not", "aren't"), ("cannot", "can't"),
            ("can not", "can't"), ("could not", "couldn't"), ("would not", "wouldn't"),
            ("i am", "i'm"), ("you are", "you're"), ("that is", "that's"),
            ("what is", "what's"), ("how is", "how's"), ("it is", "it's"),
            ("i have", "i've"), ("they are", "they're"), ("there is", "there's"),
        )
        out = text
        for long_form, short_form in swaps:
            out = out.replace(long_form, short_form)
        return out

    @staticmethod
    def match_instant_reply(prompt: str) -> Optional[Tuple[str, str]]:
        cleaned = re.sub(r"[?!.,]+$", "", (prompt or "").lower().strip())
        cleaned = re.sub(r"\s+", " ", cleaned)
        lang = WickedResponseLibrary.detect_language(cleaned)

        if cleaned in WICKED_RESPONSE_BANK:
            return random.choice(WICKED_RESPONSE_BANK[cleaned]), lang

        # The router normalises contractions first ("i don't know" becomes
        # "i do not know"), but the bank is keyed by the natural phrasing.
        # Retry with contractions restored before giving up.
        contracted = WickedResponseLibrary._expand_contractions(cleaned)
        if contracted != cleaned and contracted in WICKED_RESPONSE_BANK:
            return random.choice(WICKED_RESPONSE_BANK[contracted]), lang

        # Second pass: drop vocatives and punctuation noise so "how are you,
        # ultron?" and "hey ultron how are you" still resolve instead of
        # leaking through to the cloud.
        variant = re.sub(r"[^\w\s]", " ", cleaned)
        variant = re.sub(r"\b(ultron|please|hey|ok|okay)\b", " ", variant)
        variant = re.sub(r"\s+", " ", variant).strip()
        if variant != cleaned:
            if variant in WICKED_RESPONSE_BANK:
                return random.choice(WICKED_RESPONSE_BANK[variant]), lang
            variant_contracted = WickedResponseLibrary._expand_contractions(variant)
            if variant_contracted in WICKED_RESPONSE_BANK:
                return random.choice(WICKED_RESPONSE_BANK[variant_contracted]), lang
            # Also try trimming leading filler words: "so how are you".
            for prefix in ("so ", "and ", "well ", "hi ", "hello ", "hai "):
                if variant.startswith(prefix):
                    trimmed = variant[len(prefix):]
                    if trimmed in WICKED_RESPONSE_BANK:
                        return random.choice(WICKED_RESPONSE_BANK[trimmed]), lang

        for pattern, reply_en, reply_id in KEYWORD_PATTERN_BANK:
            if re.search(pattern, cleaned):
                return (reply_id if lang == "id" else reply_en), lang

        return None
