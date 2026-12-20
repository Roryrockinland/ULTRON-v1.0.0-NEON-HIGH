<div align="center">

# ⚡ ULTRON v1.0.0 — NEON HIGH Edition

<img width="2720" height="1530" alt="Gemini_Generated_Image" src="https://github.com/user-attachments/assets/62cd4fdf-79bd-4aea-b007-3213acd71288" />
<img width="2720" height="1530" alt="Gemini_Generated_Image(1)" src="https://github.com/user-attachments/assets/6f3887d5-4465-42c8-974e-67edd6d237ec" />
<img width="2720" height="1530" alt="Gemini_Generated_Image(2)" src="https://github.com/user-attachments/assets/e1129d4a-48d2-43fe-81a7-70c7df26d3e3" />

**Pure-Python Autonomous Holographic Desktop AI Core**  
*Voice-First · Self-Learning SQLite Memory · 60 FPS PySide6 NEON HIGH HUD · Agent Desk (file, screen, input) · Instant Start-Menu Launch · Rapid AI Coding in VS Code · Full PC & Smart Home Control*

[![Version](https://img.shields.io/badge/Release-v1.0.0-A855F7?style=for-the-badge)](https://github.com)
[![Edition](https://img.shields.io/badge/Mode-NEON%20HIGH-22D3EE?style=for-the-badge)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/Desktop%20HUD-PySide6%20Native-10B981?style=for-the-badge)](https://doc.qt.io/qtforpython-6/)
[![License: MIT](https://img.shields.io/badge/License-MIT-FACC15?style=for-the-badge)](LICENSE)

> **Engine Architecture & Developer:** **Rory Prayana (`RORYROCKINLAND`)**  
> **Primary Cloud AI Router (ClassAI Referral):** [**Register ClassAI (`minimax-m2.7`) →**](https://router.classai.id?aff=RORYPR8OJ)

</div>

---

## 🧠 Why ULTRON v1.0.0?

**ULTRON v1.0.0 (NEON HIGH Edition)** is a **100% native Python desktop AI assistant** — zero browser tabs, zero Electron bloat, and zero cloud lock-in. It launches directly onto your desktop with a **60 FPS PySide6 holographic interface**, a **Gemini Neon offline core engine**, **two-way voice conversation with live mouth-grid lip-sync**, **self-learning SQLite memory**, **an Agent Desk that reads your screen, repairs your code and drives your mouse and keyboard**, **instant Start-Menu launching of any installed program**, **rapid AI coding inside VS Code with Undo/Redo**, and **Sandbox Guard confirmation** for every high-risk PC operation.

It works **100% offline** with no API key at all. Add a key and the cloud brain takes over the deep reasoning.

---

## ✨ Key Features

### 🔮 1. Pure-Python 60 FPS `NEON HIGH` Desktop HUD
* **Zero Browser Dependency:** Runs natively on Windows 11, Linux, and macOS via **PySide6** with graceful automatic CLI fallback (`--cli`).
* **5 Concentric Animated Orbital Rings:** Inner Core Arcs, 60-Tick Facial Data Ring, 72 Orbiting Neon Particles, Outer Voice-Reactive Bloom Ring, and a live `0–100%` Malware Radar Scanner Ring.
* **9-State Holographic State Machine:**  
  `LOCKDOWN > LEARNING > SCANNING > SPEAKING > THINKING > LISTENING > ANGRY > IRRITATED > ONLINE`
* **Red-But-Alive Palette:** Every state owns its **own red-based palette** with warm copper and amber accents — vivid, never boring, and deliberately **out of rainbow territory** (measured hue span < 150°).
* **Mouse-Hide + 5-Second Screensaver Side-Blur Mode:** Toggle **Auto-Hide 5s** to hide ULTRON's face whenever you move your mouse to work — while ULTRON stays `ONLINE` and voice-active — then watch ULTRON reappear automatically after **5 seconds idle** with frosted neon side-blur framing.
* **Cursor Parallax & Custom Face Overlay:** Eyes track your cursor smoothly; drop an optional `assets/ultron-face-reference.png` or rely on the built-in procedural cybernetic helmet.

### 🖤 2. The Face Is the Primary Visual
* The **mouth face asset (`assets/ultron-face-mouth.png`) is the primary visual** — small, slightly transparent, sitting at the centre of the ring.
* A live **equaliser is layered on top**, masked to the face **silhouette** by its alpha channel (a soft cut-out, **never** a rectangle).
* The **speech flash is masked the same way**, and the mouth **blooms brighter while talking**.
* The ring itself sits **outside the head**, base red, reacting to all 9 states.

### 🎙️ 3. Voice-First Persona, Startup Attribution & Condescending Scoff
* **Two-Way Voice Core:** Offline ULTRON-cadence TTS (`pyttsx3` / Windows SAPI5) + Microphone STT (`SpeechRecognition`, supporting **US English** and **silent Indonesian adaptation**) with hands-free loop and instant barge-in interrupt.
* **Mouth Grid Lip-Sync:** Vocalizer bars pulse dynamically to speech cadence and staccato scoff bursts.
* **First-Speech Creator Sign-Off:** Right after completing its startup greeting, ULTRON speaks creator attribution (*"Engine architecture and development by Rory Prayana, RORYROCKINLAND."*) once per session.
* **Condescending Laugh on Vague Prompts:** Feed ULTRON gibberish or lazy half-baked commands and it responds with a cold *"Heh."* / *"Hah."* scoff, angled sneer brow, and `0ms` zero-token dismissal.

### 🌐 4. Bilingual — English Default, Indonesian Fully Understood
* The persona speaks **English by default** and answers in English unless you speak Indonesian.
* **Indonesian is fully understood**, including text-speak and half sentences (`buka vscode`, `kecilkan suara`, `klik kanan`, `tampilkan riwayat saya`).
* Language detection is silent — ULTRON never announces which language it detected or which brain answered.

### ⚡ 5. Short, Dense Replies — No Narration, No Dates
* Answers are **one or two sentences, or a tight list.** No preamble, no restating the question, no explaining the steps it just took.
* **No timestamps are ever quoted back at you.** Ask it to recall a past instruction and you get the fact, not a log line.
* It **never names the model, provider or backend** it used, and never volunteers creator credit outside the one-time spoken greeting and this README.

### 🖥️ 6. The Agent Desk — Specialists That Actually Work
Three dedicated agents own three domains, dispatched automatically from plain language (English **or** Indonesian):

#### 📁 File Agent — `/files`, `/scan`, `/find`
| Command | What it does |
| :--- | :--- |
| `scan <path>` | Lists a folder with a count per file kind (python, docs, images…) |
| `find <name>` | Locates a file anywhere under a root, pruning caches and `node_modules` so results arrive in milliseconds |
| `tree <path>` | An indented directory outline |
| `open <path>` | Opens with the default application |
| `run <path>` | Executes `.py` (in the current venv), `.bat`, `.cmd`, `.ps1`, `.sh`, and binaries — **and refuses everything else** (a `.txt` never reaches a shell) |
| `info <path>` | Size, modified time, kind |

#### 🧿 Screen Agent — `/screen`
* While minimised, ULTRON **keeps a fresh capture** of what you were looking at.
* `read the code on screen` — reads the visible code, and is **honest about how**:
  * detects the open editor from the window title (VS Code, Notepad, `*app.py`, `*●` dirty markers),
  * **reads the real file from disk** (the strongest path — exact source, not a lossy screenshot),
  * and says plainly when no local OCR exists instead of guessing.
* `fix the code on my screen` — finds the file, repairs it **in place**, validates it, and opens it in your VS Code.

#### 🖱️ Input Agent — `/mouse`, `/type`, `/key`
| Command | What it does |
| :--- | :--- |
| `pos` | Reports the real cursor position and screen size |
| `move <x> <y>` | Moves the pointer |
| `click <x> <y> [right] [double]` | Real click — `klik kanan` works too |
| `scroll <n>` | Scrolls the focused window |
| `/type <text>` | Types literal text, Unicode-safe |
| `/key <combo>` | `ctrl+s`, `alt+tab`, `win+r`, `enter`, function keys |
* Built on **ctypes/win32**, so it works with **no extra package installed**.

### 🚀 7. Instantly Launches Any Program — via the Start Menu
* At startup ULTRON **scans your Windows Start Menu once** (typically **~168 programs in ~66 ms**) and caches it, so every later launch is an in-memory lookup (**~2 µs**).
* **Start Menu is the FIRST choice**, because it is the same list Windows' own search uses: no PATH quirks, no registry indirection.
* A **trustworthiness filter** stops fuzzy matches launching the wrong program. It correctly accepts `vscode` → *Visual Studio Code* and `cmd` → *Command Prompt*, and rejects `vscode` → an unrelated editor or `cmd` → *Git CMD*.
* Built-ins without shortcuts (Calculator, Notepad, Paint, Settings) fall through to PATH / registry / URI and still open correctly.

### 🧬 8. Gemini Neon Offline Engine + Self-Learning SQLite Memory
* **First-Install PC System Learning:** Automatically probes OS, CPU/RAM tier, VS Code CLI, Git, Node, Ollama, and workspace directories into `config/ultron_memory.db` on installation.
* **Self-Learning Since Install:** Remembers verified commands, bug fixes, operational rules, and your evolving technical preferences & likes.
* **Past Directive Recall & Full History Display:** Reminds you when you issue a command similar to a past directive (**only when you actually ask about the past**), and displays your complete history on command (`/history`, *"show my history"*, *"tampilkan riwayat saya"*).
* **0ms Zero-Token Offline Bank:** A massive instant response library — **100 instant responses** — that works completely offline without spending a single API token.

### 💻 9. AI Rapid Coding Studio (VS Code + Real Files + Undo/Redo)
* Uses your active AI provider (`ClassAI`, `Gemini`, `DeepSeek`, `Qwen`, `NVIDIA NIM`, or local `Ollama`) to write real files with real extensions (`.py`, `.js`, `.html`, `.css`, `.json`, etc.) inside `workspace/`.
* Streams code rapidly onto the HUD, saves cleanly to disk, validates Python AST / JSON automatically, and opens the file straight in **VS Code** (`code -r`).
* Edits **real files in the real VS Code you already have installed** — ULTRON has no in-app code studio and never replaces your editor.
* Full per-file **Revision, Undo, and Redo** stacks:
  * `/code calculator.py Build a scientific CLI calculator`
  * `/revise Add unit conversion and error handling`
  * `/undo` & `/redo`
  * `/repair` / `/fix` / `/fixcode`

### 🛡️ 10. Full PC Control, Media, Smart Home & Varied Sandbox Guard
* **Explicit Confirmation Gate (18 EN/ID Authoritative Prompts):** High-risk operations (`shutdown`, `restart`, `delete file`, `rm -rf`, `format`, `reg delete`) are locked by Sandbox Guard and require explicit confirmation via voice, text, or the HUD `[CONFIRM EXECUTION]` / `[CANCEL]` buttons.
* **PC & Media Automation:** Open programs (`open vscode`, `buka notepad`), launch **Task Manager** (`open task manager`), control OS **volume** (`volume 60`, `kecilkan suara`, `mute`), control **media playback** (`play pause`, `next track`), and open validated **URLs/websites** (`open youtube`, `https://github.com`).
* **Smart Home, Bluetooth & HDMI/Cast Plugin (`/smarthome`):** Controls local Home Assistant LAN lights, OS Bluetooth settings, and Windows HDMI `DisplaySwitch` / Wireless TV Cast.

### 🪟 11. Tray Life & Ambient Awareness
* **Minimising parks ULTRON in the system tray** (double-click to restore) while voice, gestures, alarms and the screen agent keep running.
* On the way into the tray it **captures the current screen**, so "what was I looking at?" and "fix the code on my screen" still have an answer.
* Cursor-hide and the **5-second screensaver side-blur** keep the HUD out of your way while you work.

### 🤖 12. Remote AI Control
* A connected AI can drive a **curated allow-list of ULTRON actions** — a controlled remote, not a blank cheque. Only read-only and additive actions are exposed.

### 📦 13. 23 Integrated Core Modules
`memory_core` · `window_manager` · `alarm_watcher` · `ambient_watch` · `writing_studio` · `form_assistant` · `tutor_solver` · `screen_recorder` · `vault_backup` · `ai_installer` · `dev_lab` · `login_assistant` · `gesture_hub` · `clap_wake` · `ocr_reader` · `game_assist` · `voice_engine` · `vision_watch` · `doctor_lab` · `updater_lab` · **`file_agent_module`** · **`screen_agent_module`** · **`input_agent_module`**

### 🎬 14. Hands-Free Extras
* **Gesture control with the real camera** (`mediapipe`, gesture model auto-downloaded).
* **Clap-to-wake** through the microphone.
* **Background malware scan** with a `0–100%` radar ring and heuristic remediation.
* **5-stage deep research** (`/research`), **OSINT recon** (`/osint`), **English tutor**, and a **voice-output DSP pipeline** for pitch and resonance.

---

### 🧩 3-Layer Hybrid Intelligence (Offline Library + Zero-Ollama Offline AI + Online AI)
ULTRON v1.0.0 separates intelligence into **3 independent layers** so you are never locked into a single dependency:
1. **Layer 1 — `OFFLINE_LIB` (0ms Zero-Token):** Wicked Response Bank + Gemini Neon Offline Core + PC/Media/Smart Home automation + SQLite Self-Learning Memory.
2. **Layer 2 — `OFFLINE_AI` (Native Python `.gguf` — Zero Ollama Required!):** Runs quantized `.gguf` models (`Qwen 2.5 Coder 1.5B/7B`, `Qwen 2.5 3B`, `Llama 3.2 3B`) directly inside Python via `llama-cpp-python` with live parameter tuning (`temperature`, `top_p`, `max_tokens`, `n_ctx`, `n_gpu_layers`, and presets like `CODING_PRECISION` or `LOW_RAM_CPU`).
3. **Layer 3 — `ONLINE_AI` (Cloud Neural Routers):** NVIDIA NIM (priority 1), ClassAI (`minimax-m2.7` via [https://router.classai.id?aff=RORYPR8OJ](https://router.classai.id?aff=RORYPR8OJ)), Google Gemini, DeepSeek, or Qwen.

If a complex prompt exceeds Layer 1 and neither Layer 2 nor Layer 3 is configured yet, ULTRON automatically presents an interactive choice to install/activate Offline AI or connect Online AI.

---

### 🧠 Dual-Brain Synergy (Left Brain: Offline Library + Right Brain: NVIDIA NIM)
ULTRON v1.0.0 runs a **complementary Dual-Brain architecture** where both hemispheres operate together:
* **Left Brain (`OFFLINE_LIB` — `wicked_library.py` + `neon_engine.py`):** Handles instant `0ms` responses, deterministic intent classification, silent EN/ID language detection, PC/media heuristics, and local state modulation.
* **Right Brain (`ONLINE_AI` — NVIDIA NIM Priority 1):** Receives the Left Brain's structured context block (`[DUAL-BRAIN SYNCHRONIZATION — LEFT BRAIN ACTIVE]`) alongside SQLite Core Memory to handle deep reasoning, rapid coding in VS Code, screen reading and repair, and AI email drafting.

---

## 🏗️ Architecture Overview

```text
ULTRON-v1.0.0/
├── main.py                        # Entry point (--cli / --discover / --self-test / --install-deps)
├── install.bat / install.sh       # Silent Auto-Installer + First-Install PC Discovery
├── run_ultron.bat                 # Quick Windows Launcher
├── requirements.txt               # Core deps (optional extras documented inside)
├── .env.example                   # API Keys, ClassAI Referral & Smart Home config
├── LICENSE                        # MIT License (Copyright 2026 Rory Prayana)
├── core/
│   ├── engine/
│   │   ├── router_engine.py       # Central Orchestrator, Agent Desk & Sandbox Confirmation Gate
│   │   ├── neon_engine.py         # Gemini Neon Offline Library (NEON HIGH Preset)
│   │   ├── wicked_library.py      # 0ms Offline Response Bank, Scoff & Confirmation Prompts
│   │   ├── memory_manager.py      # Self-Learning SQLite DB (Core, Focus, History, Preferences)
│   │   ├── code_studio.py         # AI Rapid Coding, VS Code Launch, AST Check & Undo/Redo
│   │   ├── system_scanner.py      # PC Telemetry, Start-Menu Index, Apps/Volume/Media/URLs
│   │   ├── ai_providers.py        # Tiered Router: NVIDIA -> ClassAI -> Gemini -> DeepSeek -> Qwen -> Ollama
│   │   ├── bootstrap.py           # Silent dependency installer / repair
│   │   ├── language_model.py      # Language detection, completion & clarify gating
│   │   ├── text_normalizer.py     # EN/ID normalisation & text-speak handling
│   │   ├── irritation_engine.py   # Anti-Spam & 4-Level Escalating Mood Engine (L0-L3)
│   │   ├── malware_remediator.py  # Background Process & File Heuristic Threat Scanner (0-100%)
│   │   ├── deep_research.py       # 5-Stage Investigation Engine (PLAN -> VERIFY)
│   │   ├── sandbox_guard.py       # Explicit confirmation gate for risky actions
│   │   ├── remote_control.py      # Allow-listed actions a connected AI may drive
│   │   ├── tool_invoker.py        # Tool catalogue exposed to the model
│   │   ├── module_loader.py       # The 23-module core registry
│   │   ├── plugin_manager.py      # Dynamic Auto-Discovery Plugin Loader
│   │   ├── desktop_control.py     # Real mouse / keyboard / window / capture (ctypes + win32)
│   │   ├── file_agent.py          # scan / find / tree / open / run / info
│   │   ├── screen_agent.py        # Read on-screen code, repair it in place
│   │   └── offline_ai_engine.py   # Native GGUF inference (Layer 2)
│   └── modules/                   # 23 loadable capability modules
├── desktop_ui/
│   ├── core_canvas.py             # 60 FPS PySide6 NEON HIGH Face, 5 Rings & Side-Blur Screensaver
│   ├── app_window.py              # Frameless Desktop HUD, Tray, Ambient Capture & Drawers
│   ├── ultron_face.py             # Face renderer, alpha-masked equaliser & flash
│   ├── ultron_voice.py            # Voice DSP (pitch / resonance)
│   ├── voice_engine.py            # Two-Way STT/TTS Engine + Mouth Grid Lip-Sync
│   └── mic_capture.py             # PortAudio capture (no PyAudio wheel needed)
├── agents/                        # Modular Markdown Sub-Agents (coder, sysadmin, research)
├── plugins/                       # Hot-Loadable Plugins (smarthome, osint, english, code, email)
├── assets/
│   ├── ultron-face-mouth.png      # Primary face visual (alpha cut-out)
│   └── models/gesture_recognizer.task   # MediaPipe gesture model (auto-downloaded)
├── tools/                         # Developer probes (face shaping, mic/voice diagnostics)
└── tests/                         # 120 automated end-to-end tests
```

---

## 🚀 Installation

### Option A — Install from Git (recommended)

**1. Check your prerequisites**

* **Python 3.10 or newer** — [python.org/downloads](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** during installation.
* **Git** — [git-scm.com/downloads](https://git-scm.com/downloads). Verify with `git --version`.
* **VS Code** (optional, for the coding studio) — [code.visualstudio.com](https://code.visualstudio.com/).

**2. Clone the repository**

```bash
git clone https://github.com/roryrockinland/ULTRON-v1.0.0.git
cd ULTRON-v1.0.0
```

If you downloaded the release **zip** instead, simply extract it and open a terminal inside the extracted folder — every step below is identical.

**3. Run the silent installer**

**Windows:**
```bat
install.bat
```

**Linux / macOS:**
```bash
chmod +x install.sh
./install.sh
```

The installer does everything **without asking a single question**:

| Step | What happens |
| :--- | :--- |
| 1 | Creates every runtime folder (`reports\`, `config\`, `backups\`, `captures\`, `workspace\`, `assets\models\`) **before** any logging, so the log is never lost |
| 2 | Finds a working Python launcher (`py`, `python`, or `python3`) |
| 3 | Creates `.venv` |
| 4 | Installs each dependency **one package at a time**, so one unavailable wheel degrades a single feature instead of blocking boot |
| 5 | Tries the optional native GGUF runtime (`llama-cpp-python`) — failure is harmless |
| 6 | Downloads the MediaPipe gesture model (~8 MB) |
| 7 | Copies `.env.example` → `.env` if missing |
| 8 | Profiles the machine (`--discover`) and runs the module self-test |

Everything is logged to `reports/install.log`. Re-running it is a near-instant no-op, and you can repair dependencies at any time:

```bash
python main.py --install-deps
```

**4. (Optional) Give it a cloud brain**

ULTRON works **100% offline** immediately via its `0ms` Wicked Library, Gemini Neon Engine, SQLite Memory, and PC Controls. To unlock full cloud reasoning, 5-stage Deep Research, screen repair and AI Rapid Coding:

1. Register for **ClassAI (`minimax-m2.7`)** using the official creator referral link:  
   👉 **[https://router.classai.id?aff=RORYPR8OJ](https://router.classai.id?aff=RORYPR8OJ)**
2. Open `.env` and paste your key into `CLASSAI_API_KEY=` (or use `NVIDIA_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `QWEN_API_KEY`, or a local `Ollama`).
3. To install **Layer 2 (offline GGUF)** instead or as well:
   ```bash
   /ai_install_offline
   /ai_models
   /ai_params temperature=0.4 top_p=0.9
   ```

> `.env` is git-ignored. **Never commit your keys.**

**5. Launch ULTRON**

```bash
# Windows — uses .venv automatically
run_ultron.bat

# Any platform
python main.py

# Terminal CLI mode (headless)
python main.py --cli
```

### Option B — Manual install (if the scripts are blocked)

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
python main.py --install-deps
python main.py --self-test
python main.py
```

### 🧯 Troubleshooting the install

| Symptom | Fix |
| :--- | :--- |
| `'python' is not recognized` | Reinstall Python with **"Add python.exe to PATH"** ticked, or use the `py` launcher. |
| `install.bat` closes instantly | Run it from a terminal (`cmd` in the folder), not by double-click. |
| A package fails to install | Harmless — that single feature degrades. See `reports/install.log`, then run `python main.py --install-deps` again. |
| `pytesseract` / `pygetwindow` / `PyAudio` unavailable | Expected on Python 3.15 (no wheels published yet). ULTRON uses built-in win32 and `sounddevice` instead; OCR degrades honestly. |
| Blank window on Linux | Install the Qt libs: `sudo apt install libxcb-cursor0 libegl1`. |
| No microphone audio | Run `python tools/diagnose_mic.py`; some drivers deliver near-silent input. |

---

## ⌨️ Essential Commands (Voice or Text)

| Category | Example Commands |
| :--- | :--- |
| **Memory & History** | `/history`, *"tampilkan riwayat saya"*, *"show my history"*, `/focus <goal>`, `/teach`, `/profile`, `/knowledge`, `/forget` |
| **Agent Desk — Files** | `/files scan <path>`, `/find main.py`, `/files tree <path>`, `/files run build.py`, `/files info <path>` |
| **Agent Desk — Screen** | `/screen look`, `/screen read`, *"read the code on screen"*, *"fix the code on my screen"*, `/screen capture` |
| **Agent Desk — Input** | `/mouse pos`, `/mouse move 400 300`, `/mouse click 400 300 right`, `/type hello`, `/key ctrl+s` |
| **AI Rapid Coding** | `/code hello.py Create a FastAPI server`, `/revise Add health check`, `/undo`, `/redo`, `/open_vscode`, `/repair`, `/fix`, `/fixcode` |
| **PC & Media Control** | `open task manager`, `open vscode`, `buka calculator`, `volume 40`, `kecilkan suara`, `mute`, `play pause`, `open youtube`, `https://github.com` |
| **Sandbox-Guarded Actions** | `shutdown`, `restart`, `delete file temp.txt` *(requires explicit confirmation!)* |
| **Security & Research** | `/scan`, `/research <topic>`, `/osint github.com`, `/clipboard` |
| **Smart Home & Hardware** | `/smarthome lights on`, `/smarthome bluetooth connect`, `/smarthome hdmi extend`, `/smarthome tv cast` |
| **Writing & Tutoring** | `/write`, `/proofread`, `/solve <question>`, `/form`, `/login` |
| **Voice, Vision & Gesture** | `/voice`, `/gesture`, `/clap`, `/vision`, `/ocr`, `/rec`, `/win` |
| **AI Configuration** | `/ai_mode`, `/ai_models`, `/ai_params`, `/offline`, `/library`, `/modules`, `/status`, `/doctor check` |
| **Mood & Persona** | `/reset_mood`, `status`, `classai` |

---

## 🔥 NVIDIA NIM API Setup (Primary Cloud Brain)
ULTRON v1.0.0 supports **NVIDIA NIM API** (`https://integrate.api.nvidia.com/v1`) as **Priority 1** for Layer 3 Cloud AI:
1. Open [NVIDIA Build](https://build.nvidia.com) and generate your API key.
2. Open your `.env` file (copied from `.env.example`) and set:
   ```env
   NVIDIA_API_KEY=nvapi-your-key-here
   NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
   NVIDIA_MODEL=meta/llama-3.1-70b-instruct
   ```
3. Launch ULTRON (`python main.py`) — the left HUD panel will automatically display `NVIDIA NIM (meta/llama-3.1-70b-instruct)`.

The panel shows the **AI name, base URL, model and API key** for the active provider. NVIDIA always sits at the top of the list.

---

## 📧 Email Assistant Setup (Read / AI Draft / Send)
ULTRON includes a built-in **Email Assistant** plugin (`plugins/email_assistant.py`) using standard Python `imaplib` and `smtplib`:
1. For Gmail, enable **2-Step Verification** and create an **App Password** at `https://myaccount.google.com/apppasswords`.
2. Add your credentials into `.env`:
   ```env
   EMAIL_ADDRESS=your_email@gmail.com
   EMAIL_APP_PASSWORD=your_16_char_app_password
   EMAIL_IMAP_SERVER=imap.gmail.com
   EMAIL_IMAP_PORT=993
   EMAIL_SMTP_SERVER=smtp.gmail.com
   EMAIL_SMTP_PORT=465
   ```
3. **Email Commands (Voice or Text):**
   * `/email read 5` — Read the 5 latest emails from your inbox.
   * `/email draft recipient@example.com | Project status update` — Ask ULTRON AI to compose a clean email draft.
   * `/email send recipient@example.com | Subject | Message body` — Sends the email **after Sandbox Guard confirmation** (`confirm` / `cancel`).

---

## 🧪 Run Automated Verification Tests

```bash
# Full suite (120 tests)
python -m unittest discover -s tests -v

# Built-in self-test: every module, every plugin, every command
python main.py --self-test
```

The self-test prints one line per core module and finishes with
`SELF-TEST PASSED: 23 core modules OK, 5 external plugins OK`, plus the command and Voice-to-Voice check counts. All **120 tests pass** (1 benign skip) on a clean extraction with no `.env` and no `.venv`.

---

## 🎯 Design Principles

1. **Honest over optimistic.** If ULTRON could not read the screen, run the script, or launch the app, it says exactly that — it never fakes success.
2. **Works offline first.** No key, no internet, no problem — the offline library answers and every local agent still runs.
3. **One place per rule.** One desktop-control layer holds every safety rule; one Start-Menu index serves every launch; one trustworthiness filter guards it.
4. **Act, don't narrate.** It does the thing and reports a line, instead of explaining how it would do the thing.

---

## 👤 Creator & License

* **Creator of Engine Architecture & Developer:** **Rory Prayana (`RORYROCKINLAND`)**
* **Socials:** Instagram & TikTok `@roryrockinland`
* **ClassAI Referral:** [https://router.classai.id?aff=RORYPR8OJ](https://router.classai.id?aff=RORYPR8OJ)
* **License:** Released under the permissive [**MIT License**](LICENSE).

---

<div align="center">

**Program & System Architecture by Rory Prayana (`RORYROCKINLAND`) & Powered by Gemini & MiniMax**

</div>
