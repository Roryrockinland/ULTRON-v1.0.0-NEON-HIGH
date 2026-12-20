import sys
import time
import threading
import webbrowser
from pathlib import Path
from typing import Dict, Any, Optional

from PySide6.QtCore import Qt, QTimer, Signal, QObject, QEvent
from PySide6.QtGui import QFont, QCursor, QIcon, QPixmap, QPainter, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QComboBox, QFrame,
    QProgressBar, QStackedLayout, QSystemTrayIcon, QMenu
)

from desktop_ui.ultron_face import UltronNeonCanvas
from desktop_ui.ultron_voice import UltronVoiceEngine


class UiBridge(QObject):
    reply_ready = Signal(dict)
    mouth_updated = Signal(float, bool)
    speech_started = Signal()
    speech_ended = Signal()
    listen_changed = Signal(bool)
    transcript_received = Signal(str)
    voice_notice = Signal(str)
    code_stream_chunk = Signal(str, str)


# ULTRON runs red. The palette is a single accent family (crimson core, hot
# ember highlight, near-black red glass) so every panel, input and button reads
# as one machine rather than a rainbow of HUD widgets.
DARK_GLASS_STYLE = """
QFrame#GlassPanel {
    background-color: rgba(22, 6, 10, 205);
    border: 1px solid rgba(255, 60, 70, 140);
    border-radius: 14px;
}
QFrame#ConfirmBanner {
    background-color: rgba(120, 16, 22, 232);
    border: 1px solid rgba(255, 120, 120, 225);
    border-radius: 12px;
}
QLabel {
    color: #FFE3E3;
    font-family: Consolas, 'Segoe UI', monospace;
}
QLineEdit {
    background-color: rgba(30, 8, 12, 238);
    color: #FFF1F1;
    border: 1px solid rgba(255, 70, 80, 170);
    border-radius: 10px;
    padding: 8px 12px;
    font-family: Consolas, 'Segoe UI', monospace;
    font-size: 13px;
}
QLineEdit:focus {
    border: 1px solid rgba(255, 130, 130, 235);
}
QTextEdit {
    background-color: rgba(14, 4, 7, 215);
    color: #FFD9D9;
    border: 1px solid rgba(255, 60, 70, 100);
    border-radius: 10px;
    padding: 8px;
    font-family: Consolas, monospace;
    font-size: 12px;
}
QPushButton {
    background-color: rgba(120, 18, 26, 205);
    color: #FFF1F1;
    border: 1px solid rgba(255, 100, 100, 175);
    border-radius: 9px;
    padding: 6px 12px;
    font-family: Consolas, 'Segoe UI', monospace;
    font-weight: bold;
    font-size: 11px;
}
QPushButton:hover {
    background-color: rgba(180, 28, 38, 240);
    border-color: #FF8C8C;
}
QPushButton:pressed {
    background-color: rgba(220, 40, 50, 255);
}
QPushButton#DangerBtn {
    background-color: rgba(200, 20, 30, 235);
    border-color: #FF9A9A;
}
QPushButton#AccentBtn {
    background-color: rgba(255, 70, 80, 215);
    border-color: #FFC2C2;
    color: #1A0206;
}
QComboBox {
    background-color: rgba(30, 8, 12, 235);
    color: #FFE3E3;
    border: 1px solid rgba(255, 70, 80, 150);
    border-radius: 8px;
    padding: 4px 10px;
    font-family: Consolas, monospace;
    font-size: 11px;
}
QComboBox QAbstractItemView {
    background-color: rgba(30, 8, 12, 250);
    color: #FFE3E3;
    selection-background-color: rgba(190, 30, 40, 240);
    border: 1px solid rgba(255, 70, 80, 170);
}
QProgressBar {
    background-color: rgba(28, 8, 12, 225);
    border: 1px solid rgba(255, 70, 80, 130);
    border-radius: 6px;
    text-align: center;
    color: #FFE3E3;
    font-size: 10px;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8E0F1A, stop:1 #FF3C46);
    border-radius: 5px;
}
QScrollBar:vertical {
    background: rgba(20, 5, 8, 180);
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 60, 70, 170);
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


class UltronDesktopWindow(QMainWindow):
    """
    ULTRON v1.0.0 — NEON HIGH Pure Python Desktop Window.
    Runs directly on the desktop without any web browser tab.
    Includes:
    - Mouse-Hide + 5-Second Screensaver Side-Blur Auto-Mode (with Pin HUD toggle)
    - Live Voice Conversation + Mouth Grid Lip-Sync + Startup Creator Attribution
    - Live Rapid Coding Stream Viewer + History Drawer + Sandbox Guard Confirm Banner
    """

    def __init__(self, router, chat_id: str = "desktop_main", face_image_path: Optional[str] = None):
        super().__init__()
        self.router = router
        self.chat_id = chat_id
        self.bridge = UiBridge()

        self.setWindowTitle("ULTRON v1.0.0 // NEON HIGH Desktop Core")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(DARK_GLASS_STYLE)

        self.auto_hide_screensaver: bool = False  # Starts pinned so user immediately sees HUD; toggleable anytime!
        self.minimal_face_mode: bool = False
        self.last_mouse_move_ts: float = time.time()
        self.last_mouse_pos = QCursor.pos()
        self.is_thinking: bool = False
        self.is_speaking: bool = False
        self.is_listening: bool = False
        self.current_irritation: int = 0
        self.learning_flash_until: float = 0.0
        # Minimising must NOT kill ULTRON: it goes to the system tray and keeps
        # running in the background so voice, gestures and alarms continue.
        self._tray: Optional[QSystemTrayIcon] = None
        self._tray_hint_shown: bool = False
        self._quitting: bool = False
        # The last screen capture taken when ULTRON was minimised, so the screen
        # agent can read what the user was looking at when they ask.
        self.last_ambient_capture: Optional[dict] = None

        # Hook rapid coding stream to HUD
        self.router.on_code_stream_chunk = lambda fname, code: self.bridge.code_stream_chunk.emit(fname, code)

        # Voice Engine
        self.last_lang: str = 'id'
        self.voice = UltronVoiceEngine(
            on_speech_start=lambda: self.bridge.speech_started.emit(),
            on_speech_end=lambda: self.bridge.speech_ended.emit(),
            on_mouth_level=lambda lvl, scoff: self.bridge.mouth_updated.emit(lvl, scoff),
            on_listen_state=lambda active: self.bridge.listen_changed.emit(active),
            on_transcript=lambda txt: self.bridge.transcript_received.emit(txt),
            on_voice_error=lambda err: self.bridge.voice_notice.emit(err),
        )

        if hasattr(self.router, 'attach_voice_engine'):
            self.router.attach_voice_engine(self.voice)
        self._build_ui(face_image_path)
        self._connect_signals()

        # Global mouse-idle watcher (checks every 120ms for Mouse-Hide + 5s Screensaver Side-Blur)
        self.idle_timer = QTimer(self)
        self.idle_timer.timeout.connect(self._poll_mouse_and_telemetry)
        self.idle_timer.start(120)

        self.showFullScreen()
        QTimer.singleShot(450, self._run_startup_sequence)
        # Warn early and clearly if the microphone chain is broken, instead of
        # letting "MIC: SPEAK" fail silently.
        QTimer.singleShot(1600, self._report_mic_health)

    def _report_mic_health(self) -> None:
        try:
            from desktop_ui.mic_capture import backend_available, default_input_name

            if not backend_available():
                self._append_log(
                    "MIC", "Microphone backend missing. Install it with: pip install sounddevice"
                )
                return
            name = default_input_name()
            if name is None:
                self._append_log("MIC", "No microphone device detected. Typing still works.")
                return
            if not self.voice.stt_available:
                self._append_log(
                    "MIC",
                    f"Input device found ({name}) but speech recognition is unavailable; typing still works.",
                )
                return
            self._append_log(
                "MIC",
                f"Microphone ready: {name}. Hands-free listening starts after the greeting. Audio is sent to Google for transcription.",
            )
        except Exception as exc:
            self._append_log("MIC", f"Microphone check failed: {exc}")

    def _build_ui(self, face_image_path: Optional[str]) -> None:
        root = QWidget(self)
        self.setCentralWidget(root)
        stack = QStackedLayout(root)
        stack.setStackingMode(QStackedLayout.StackAll)

        # Layer 1: Fullscreen 60 FPS NEON HIGH Canvas
        self.canvas = UltronNeonCanvas(self, face_image_path=face_image_path)
        stack.addWidget(self.canvas)

        # Layer 2: Translucent Glass HUD Controls Overlay
        self.hud_layer = QWidget(self)
        self.hud_layer.setAttribute(Qt.WA_TranslucentBackground, True)
        outer = QVBoxLayout(self.hud_layer)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(10)

        # --- TOP BAR ---
        top_frame = QFrame()
        top_frame.setObjectName("GlassPanel")
        top_layout = QHBoxLayout(top_frame)
        top_layout.setContentsMargins(14, 8, 14, 8)

        self.title_lbl = QLabel("ULTRON v1.0.0  //  NEON HIGH CORE")
        self.title_lbl.setFont(QFont("Consolas", 11, QFont.Bold))
        self.state_badge = QLabel("STATE: ONLINE")
        self.state_badge.setStyleSheet("color: #FF5A64; font-weight: bold;")
        self.tele_lbl = QLabel("CPU: --% | RAM: --%")

        self.mode_btn = QPushButton("MODE: PINNED HUD")
        self.mode_btn.setToolTip("Switch to Mouse-Hide + 5s Screensaver Side-Blur Mode")
        self.mode_btn.clicked.connect(self._toggle_screensaver_mode)

        self.minimal_btn = QPushButton("FACE ONLY: OFF")
        self.minimal_btn.setToolTip("Toggle Minimal Face HUD (hides side panels, keeps face + bottom dock)")
        self.minimal_btn.clicked.connect(self._toggle_minimal_face_mode)

        self.drawer_btn = QPushButton("CODE / HISTORY")
        self.drawer_btn.clicked.connect(self._toggle_right_drawer)

        self.min_btn = QPushButton("_")
        self.min_btn.setFixedWidth(32)
        self.min_btn.clicked.connect(self.showMinimized)

        self.exit_btn = QPushButton("X")
        self.exit_btn.setObjectName("DangerBtn")
        self.exit_btn.setFixedWidth(32)
        self.exit_btn.clicked.connect(self.close)

        top_layout.addWidget(self.title_lbl)
        top_layout.addStretch()
        top_layout.addWidget(self.state_badge)
        top_layout.addSpacing(12)
        top_layout.addWidget(self.tele_lbl)
        top_layout.addSpacing(12)
        top_layout.addWidget(self.mode_btn)
        top_layout.addWidget(self.minimal_btn)
        top_layout.addWidget(self.drawer_btn)
        top_layout.addWidget(self.min_btn)
        top_layout.addWidget(self.exit_btn)
        outer.addWidget(top_frame)

        # --- MIDDLE ROW (Left Telemetry | Center Transparent Face Area | Right Code & History Drawer) ---
        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        # Left Panel
        self.left_panel = QFrame()
        self.left_panel.setObjectName("GlassPanel")
        self.left_panel.setFixedWidth(285)
        l_lay = QVBoxLayout(self.left_panel)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

        l_lay.addWidget(QLabel("SYSTEM TELEMETRY & MEMORY"))
        self.focus_lbl = QLabel("Focus: Primary Operational Session")
        self.focus_lbl.setWordWrap(True)
        self.mood_lbl = QLabel("Mood: Level 0 (ONLINE)")
        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 100)
        self.scan_bar.setValue(0)
        self.scan_bar.setFormat("Threat Sentry: %p%")

        l_lay.addWidget(self.focus_lbl)
        l_lay.addWidget(self.mood_lbl)
        l_lay.addWidget(self.scan_bar)

        # AI is always AUTO: the local library answers first and the cloud is
        # only reached when it has nothing. There is no layer to choose from or
        # to display, so the mode switch is informational only.
        ai_mode_row = QHBoxLayout()
        ai_mode_lbl = QLabel("Mode:")
        ai_mode_lbl.setStyleSheet("color: #B98A8A;")
        self.ai_mode_combo = QComboBox()
        self.ai_mode_combo.addItem("AUTO")
        self.ai_mode_combo.setEnabled(False)
        self.ai_mode_combo.setToolTip("Local library first, cloud only when needed.")
        ai_mode_row.addWidget(ai_mode_lbl)
        ai_mode_row.addWidget(self.ai_mode_combo, 1)
        l_lay.addLayout(ai_mode_row)

        l_lay.addWidget(QLabel("CLOUD AI — PROVIDER · BASE URL · MODEL · KEY"))
        self.cloud_provider_combo = QComboBox()
        self.cloud_provider_combo.setToolTip(
            "Choose the cloud AI provider (NVIDIA NIM is listed first). "
            "Providers with a stored key are marked; others can be configured below."
        )
        self.cloud_provider_combo.currentIndexChanged.connect(self._on_cloud_provider_changed)
        l_lay.addWidget(self.cloud_provider_combo)

        self.cloud_model_combo = QComboBox()
        self.cloud_model_combo.setEditable(True)
        self.cloud_model_combo.setToolTip("Select a model for this provider, or type any model ID it supports.")
        self.cloud_model_combo.currentIndexChanged.connect(self._refresh_cloud_detail)
        self.cloud_model_combo.editTextChanged.connect(lambda _t: self._refresh_cloud_detail())
        l_lay.addWidget(self.cloud_model_combo)

        # Explicit, always-visible detail block for the current selection. Each
        # row is its own widget so the user can see exactly which AI, endpoint,
        # model and key state is in effect without opening anything.
        self.ai_detail_name = QLabel("AI      : —")
        self.ai_detail_url = QLabel("Base URL: —")
        self.ai_detail_model = QLabel("Model   : —")
        self.ai_detail_key = QLabel("API Key : —")
        for lbl in (self.ai_detail_name, self.ai_detail_url, self.ai_detail_model, self.ai_detail_key):
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl.setStyleSheet("color: #FFD9D9; font-size: 11px;")
            l_lay.addWidget(lbl)

        key_row = QHBoxLayout()
        self.cloud_key_edit = QLineEdit()
        self.cloud_key_edit.setEchoMode(QLineEdit.Password)
        self.cloud_key_edit.setPlaceholderText("API key (stored in .env)")
        self.cloud_key_edit.setToolTip("Paste this provider's API key. It is saved to .env and never displayed again.")
        self.cloud_key_save_btn = QPushButton("SAVE KEY")
        self.cloud_key_save_btn.setToolTip("Save the key for the selected provider and enable it immediately.")
        self.cloud_key_save_btn.clicked.connect(self._save_cloud_key)
        key_row.addWidget(self.cloud_key_edit, 1)
        key_row.addWidget(self.cloud_key_save_btn)
        l_lay.addLayout(key_row)

        cloud_row = QHBoxLayout()
        self.cloud_apply_btn = QPushButton("USE AI")
        self.cloud_apply_btn.setToolTip("Route online AI requests to this provider and model.")
        self.cloud_apply_btn.clicked.connect(self._apply_cloud_settings)
        cloud_row.addWidget(self.cloud_apply_btn, 1)
        l_lay.addLayout(cloud_row)

        self.cloud_status_lbl = QLabel("Select a provider, model, and key.")
        self.cloud_status_lbl.setWordWrap(True)
        l_lay.addWidget(self.cloud_status_lbl)

        # Offline GGUF Model Selector + Parameter Preset (Zero Ollama!)
        off_mdl_row = QHBoxLayout()
        self.off_model_combo = QComboBox()
        self.off_model_combo.setToolTip("Select local .gguf model in assets/models/ or catalog ID")
        self.off_preset_combo = QComboBox()
        self.off_preset_combo.addItems(["BALANCED", "CODING_PRECISION", "CREATIVE_WICKED", "LOW_RAM_CPU"])
        b_apply_ai = QPushButton("SET AI")
        b_apply_ai.setFixedWidth(54)
        b_apply_ai.clicked.connect(self._apply_offline_ai_settings)
        off_mdl_row.addWidget(self.off_model_combo, 1)
        off_mdl_row.addWidget(self.off_preset_combo)
        off_mdl_row.addWidget(b_apply_ai)
        l_lay.addLayout(off_mdl_row)

        l_lay.addWidget(self.focus_lbl)
        l_lay.addWidget(self.mood_lbl)
        l_lay.addWidget(self.scan_bar)

        # Quick Actions Grid
        btn_row1 = QHBoxLayout()
        b_hist = QPushButton("HISTORY")
        b_hist.clicked.connect(lambda: self._send_command("/history"))
        b_tm = QPushButton("TASK MGR")
        b_tm.clicked.connect(lambda: self._send_command("open task manager"))
        btn_row1.addWidget(b_hist)
        btn_row1.addWidget(b_tm)
        l_lay.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        b_media = QPushButton("PLAY/PAUSE")
        b_media.clicked.connect(lambda: self._send_command("play pause"))
        b_scan = QPushButton("SCAN PC")
        b_scan.clicked.connect(lambda: self._send_command("/scan"))
        btn_row2.addWidget(b_media)
        btn_row2.addWidget(b_scan)
        l_lay.addLayout(btn_row2)

        b_classai = QPushButton("REGISTER CLASSAI (REFERRAL)")
        b_classai.setObjectName("AccentBtn")
        b_classai.clicked.connect(lambda: webbrowser.open("https://router.classai.id?aff=RORYPR8OJ"))
        l_lay.addWidget(b_classai)

        l_lay.addWidget(QLabel("VOICE & CHAT LOG"))

        # Sandbox confirmation gate. It lived in the removed right panel; it
        # belongs here because acting on it must never depend on a panel the
        # user can collapse.
        self.confirm_banner = QFrame()
        self.confirm_banner.setObjectName("ConfirmBanner")
        cb_lay = QVBoxLayout(self.confirm_banner)
        self.confirm_lbl = QLabel("SANDBOX GUARD: Confirmation Required")
        self.confirm_lbl.setWordWrap(True)
        cb_btns = QHBoxLayout()
        b_yes = QPushButton("CONFIRM EXECUTION")
        b_yes.setObjectName("DangerBtn")
        b_yes.clicked.connect(lambda: self._resolve_confirmation(True))
        b_no = QPushButton("CANCEL / ABORT")
        b_no.clicked.connect(lambda: self._resolve_confirmation(False))
        cb_btns.addWidget(b_yes)
        cb_btns.addWidget(b_no)
        cb_lay.addWidget(self.confirm_lbl)
        cb_lay.addLayout(cb_btns)
        self.confirm_banner.hide()
        l_lay.addWidget(self.confirm_banner)

        self.chat_log = QTextEdit()
        self.chat_log.setReadOnly(True)
        l_lay.addWidget(self.chat_log, 1)

        mid_row.addWidget(self.left_panel)
        mid_row.addStretch(1)

        # The right-hand code studio is GONE. ULTRON has no editor of its own: it
        # reads the screen, edits real files, and opens the user's installed VS
        # Code. A permanent VS Code panel on the right wasted a third of the
        # window and implied an editor that does not exist.
        #
        # What genuinely needs a home still has one:
        #   * the sandbox confirmation gate lives in the left panel (it must be
        #     clickable, so it can never depend on a panel the user may hide),
        #   * directive history and live code output are shown in the chat log.
        self.code_header = QLabel("")
        self.code_header.hide()
        self.code_view = QTextEdit()
        self.code_view.setReadOnly(True)
        self.code_view.hide()

        outer.addLayout(mid_row, 1)

        # --- BOTTOM VOICE & COMMAND DOCK ---
        bottom_frame = QFrame()
        bottom_frame.setObjectName("GlassPanel")
        b_lay = QHBoxLayout(bottom_frame)
        b_lay.setContentsMargins(12, 8, 12, 8)
        b_lay.setSpacing(8)

        self.mic_btn = QPushButton("MIC: SPEAK")
        self.mic_btn.setObjectName("AccentBtn")
        self.mic_btn.clicked.connect(self._trigger_voice_listen)

        # Push-to-talk: records a fixed window with automatic gain. This is the
        # fallback that still works when the microphone is very quiet.
        self.ptt_btn = QPushButton("HOLD TO TALK")
        self.ptt_btn.setToolTip(
            "Records 5 seconds with automatic gain, then sends the transcript.\n"
            "Use this when MIC: SPEAK hears nothing."
        )
        self.ptt_btn.clicked.connect(self._trigger_push_to_talk)

        self.loop_btn = QPushButton("HANDS-FREE: OFF")
        self.loop_btn.clicked.connect(self._toggle_hands_free)

        self.mute_btn = QPushButton("VOICE: ON")
        self.mute_btn.clicked.connect(self._toggle_mute)

        self.agent_combo = QComboBox()
        self.agent_combo.addItems(["auto", "coder_agent", "sysadmin_agent", "research_agent"])

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText(
            "Speak or type a directive... (/code app.py build X, /fix, /vscode, open task manager, volume 50)"
        )
        self.input_box.returnPressed.connect(self._on_submit_text)

        self.send_btn = QPushButton("EXECUTE")
        self.send_btn.clicked.connect(self._on_submit_text)

        b_lay.addWidget(self.mic_btn)
        b_lay.addWidget(self.ptt_btn)
        b_lay.addWidget(self.loop_btn)
        b_lay.addWidget(self.mute_btn)
        b_lay.addWidget(self.agent_combo)
        b_lay.addWidget(self.input_box, 1)
        b_lay.addWidget(self.send_btn)
        outer.addWidget(bottom_frame)

        stack.addWidget(self.hud_layer)
        stack.setCurrentIndex(1)

    def _connect_signals(self) -> None:
        self.bridge.reply_ready.connect(self._handle_router_reply)
        self.bridge.mouth_updated.connect(self.canvas.set_mouth_level)
        self.bridge.speech_started.connect(self._on_speech_start)
        self.bridge.speech_ended.connect(self._on_speech_end)
        self.bridge.listen_changed.connect(self._on_listen_changed)
        self.bridge.transcript_received.connect(self._on_voice_transcript)
        self.bridge.voice_notice.connect(lambda m: self._append_log("VOICE", m))
        self.bridge.code_stream_chunk.connect(self._on_code_stream_chunk)

    def _run_startup_sequence(self) -> None:
        briefing = self.router.get_opening_briefing(chat_id=self.chat_id, lang="en")
        pinfo = briefing["provider_info"]
        self._sync_ai_controls(pinfo)
        self.focus_lbl.setText(f"Focus: {briefing['locked_goal']}")
        self._append_log("SYSTEM", briefing["briefing"])
        self._append_log("ULTRON", briefing["voice_greeting"])
        self.voice.speak(briefing["voice_greeting"], lang="en", on_complete=self._start_hands_free)

    def _start_hands_free(self) -> None:
        self.voice.start_voice_conversation(chat_id=self.chat_id, lang_hint="id-ID")

    def _append_log(self, sender: str, text: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.chat_log.append(f"[{ts}] <b>{sender}:</b> {text}")
        sb = self.chat_log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _sync_ai_controls(self, pinfo: Dict[str, Any]) -> None:
        self._sync_cloud_controls(pinfo)

        off_st = pinfo.get("offline_ai", {})
        self.off_model_combo.clear()
        local_files = [m["filename"] for m in off_st.get("local_models", [])]
        for lf in local_files:
            self.off_model_combo.addItem(lf)
        for cat in off_st.get("catalog", []):
            if not cat.get("installed"):
                self.off_model_combo.addItem(f"[DL] {cat['id']}")
        sel = off_st.get("selected_model_file", "")
        if sel:
            sidx = self.off_model_combo.findText(sel)
            if sidx >= 0:
                self.off_model_combo.setCurrentIndex(sidx)

    def _sync_cloud_controls(self, pinfo: Dict[str, Any]) -> None:
        options = pinfo.get("cloud_options") or []
        # Keep the full catalogue visible (NVIDIA first) so every provider can
        # be selected and given a key, not just those already configured.
        self.cloud_provider_combo.blockSignals(True)
        self.cloud_provider_combo.clear()
        for o in options:
            mark = "✓" if o.get("configured") else "key needed"
            self.cloud_provider_combo.addItem(f"{o['name']}  ·  {mark}", o["id"])
        self.cloud_provider_combo.blockSignals(False)

        preferred = pinfo.get("selected_cloud")
        ids = [o["id"] for o in options]
        if preferred not in ids:
            preferred = next((o["id"] for o in options if o.get("configured")), ids[0] if ids else None)
        if preferred:
            idx = self.cloud_provider_combo.findData(preferred)
            if idx >= 0:
                self.cloud_provider_combo.blockSignals(True)
                self.cloud_provider_combo.setCurrentIndex(idx)
                self.cloud_provider_combo.blockSignals(False)

        self._update_cloud_controls_from_selection(options)
        if pinfo.get("selected_cloud"):
            selected = next((o for o in options if o["id"] == pinfo["selected_cloud"]), None)
            if selected:
                self.cloud_status_lbl.setText(f"Active: {selected['name']} / {selected['model']}")

    def _update_cloud_controls_from_selection(self, options: list) -> None:
        pid = self.cloud_provider_combo.currentData()
        opt = next((o for o in options if o["id"] == pid), None)
        if not opt:
            return
        current = opt.get("model") or (opt.get("models") or [""])[0]
        models = list(opt.get("models") or [])
        if current and current not in models:
            models.insert(0, current)
        self.cloud_model_combo.blockSignals(True)
        self.cloud_model_combo.clear()
        self.cloud_model_combo.addItems(models)
        if current:
            self.cloud_model_combo.setCurrentText(current)
        self.cloud_model_combo.blockSignals(False)

        self.cloud_key_edit.clear()
        if opt.get("configured"):
            self.cloud_key_edit.setPlaceholderText(f"Key stored for {opt['name']} — paste a new one to replace")
            self.cloud_key_edit.setEnabled(True)
            self.cloud_key_save_btn.setText("REPLACE")
        else:
            self.cloud_key_edit.setPlaceholderText(f"Paste {opt['name']} API key")
            self.cloud_key_edit.setEnabled(True)
            self.cloud_key_save_btn.setText("SAVE KEY")
        self.cloud_apply_btn.setEnabled(bool(opt.get("configured")))
        self._refresh_cloud_detail(opt)

    def _refresh_cloud_detail(self, opt: Optional[dict] = None) -> None:
        """Fill the AI / Base URL / Model / Key detail block for the selection."""
        if opt is None:
            pid = self.cloud_provider_combo.currentData()
            options = self.router.providers.get_active_provider_info().get("cloud_options", [])
            opt = next((o for o in options if o["id"] == pid), None) or {}
        name = opt.get("name") or "—"
        base_url = opt.get("base_url") or "not set for this provider"
        model = self.cloud_model_combo.currentText().strip() or opt.get("model") or "—"
        if opt.get("configured"):
            key_state = "stored (hidden)"
        else:
            key_state = "not set — paste one below"
        self.ai_detail_name.setText(f"AI      : {name}")
        self.ai_detail_url.setText(f"Base URL: {base_url}")
        self.ai_detail_model.setText(f"Model   : {model}")
        self.ai_detail_key.setText(f"API Key : {key_state}")

    def _on_cloud_provider_changed(self, index: int) -> None:
        options = self.router.providers.get_active_provider_info().get("cloud_options", [])
        self._update_cloud_controls_from_selection(options)

    def _save_cloud_key(self) -> None:
        pid = self.cloud_provider_combo.currentData()
        key = self.cloud_key_edit.text().strip()
        if not pid:
            self.cloud_status_lbl.setText("Choose a provider first.")
            return
        if not key:
            self.cloud_status_lbl.setText("Paste an API key before saving.")
            return
        try:
            self.router.providers.save_cloud_key(pid, key)
        except Exception as exc:
            self.cloud_status_lbl.setText(str(exc))
            return
        self.cloud_key_edit.clear()
        info = self.router.providers.get_active_provider_info()
        self._sync_cloud_controls(info)
        self.cloud_status_lbl.setText("Key saved. Press USE AI to activate this provider.")

    def _apply_cloud_settings(self) -> None:
        pid = self.cloud_provider_combo.currentData()
        model = self.cloud_model_combo.currentText().strip()
        if not pid or not model:
            self.cloud_status_lbl.setText("Choose a provider and a model.")
            return
        try:
            self.router.providers.select_cloud(pid, model)
            info = self.router.providers.get_active_provider_info()
            self._sync_ai_controls(info)
            self.cloud_status_lbl.setText(f"Active: {pid} / {model}")
        except Exception as exc:
            self.cloud_status_lbl.setText(str(exc))

    def _on_ai_mode_changed(self, mode_text: str) -> None:
        self._send_command(f"/ai_mode {mode_text}")

    def _apply_offline_ai_settings(self) -> None:
        mdl = self.off_model_combo.currentText().strip()
        preset = self.off_preset_combo.currentText().strip()
        if mdl.startswith("[DL] "):
            cat_id = mdl[5:].strip()
            self._send_command(f"/ai_download {cat_id}")
            return
        cmd = f"/ai_params preset={preset}"
        if mdl:
            cmd += f" model={mdl}"
        self._send_command(cmd)

    def _toggle_screensaver_mode(self) -> None:
        self.auto_hide_screensaver = not self.auto_hide_screensaver
        if self.auto_hide_screensaver:
            self.mode_btn.setText("MODE: AUTO-HIDE 5s")
            self._append_log("HUD", "Auto-Hide + 5-second Screensaver Side-Blur enabled. Move mouse to hide face; idle 5s to summon.")
        else:
            self.mode_btn.setText("MODE: PINNED HUD")
            self.canvas.set_visibility_mode(True, False)
            self.hud_layer.setVisible(True)

    def _toggle_minimal_face_mode(self) -> None:
        self.minimal_face_mode = not self.minimal_face_mode
        self.left_panel.setVisible(not self.minimal_face_mode)
        self.minimal_btn.setText("FACE ONLY: ON" if self.minimal_face_mode else "FACE ONLY: OFF")

    def _toggle_right_drawer(self) -> None:
        # The right drawer (VS Code studio) was removed. The button now toggles
        # the left control panel, which is the only drawer that still exists.
        self.left_panel.setVisible(not self.left_panel.isVisible())

    def _toggle_hands_free(self) -> None:
        if self.voice.hands_free_loop:
            self.voice.stop_voice_conversation()
        else:
            self._start_hands_free()
        self.loop_btn.setText("HANDS-FREE: ON" if self.voice.hands_free_loop else "HANDS-FREE: OFF")

    def _toggle_mute(self) -> None:
        self.voice.muted = not self.voice.muted
        if self.voice.muted:
            self.voice.stop_speaking()
        self.mute_btn.setText("VOICE: MUTED" if self.voice.muted else "VOICE: ON")

    def _trigger_voice_listen(self) -> None:
        hint = "id-ID" if getattr(self, "last_lang", "id") == "id" else "en-US"
        self.voice.push_to_talk = False
        self.voice.listen_once(lang_hint=hint)

    def _trigger_push_to_talk(self) -> None:
        """Record a fixed window with automatic gain, then transcribe it."""
        hint = "id-ID" if getattr(self, "last_lang", "id") == "id" else "en-US"
        self.voice.push_to_talk = True
        self.ptt_btn.setText("RECORDING...")
        self._append_log("MIC", "Push-to-talk: recording for 5 seconds. Speak now.")

        def restore():
            self.ptt_btn.setText("HOLD TO TALK")
            self.voice.push_to_talk = False

        QTimer.singleShot(int(self.voice.push_to_talk_seconds * 1000) + 1500, restore)
        self.voice.listen_once(lang_hint=hint)

    def _on_voice_transcript(self, text: str) -> None:
        self._send_command(text)

    def _on_submit_text(self) -> None:
        text = self.input_box.text().strip()
        if not text:
            return
        self.input_box.clear()
        self._send_command(text)

    def _send_command(self, text: str) -> None:
        self._append_log("YOU", text)
        self.is_thinking = True
        self._refresh_visual_state()

        sub = self.agent_combo.currentText()
        sub_agent = None if sub == "auto" else sub

        def worker():
            try:
                res = self.router.handle_message(self.chat_id, text, sub_agent=sub_agent, auto_exec=True)
            except Exception as exc:
                res = {"reply": f"Request failed: {exc}"}
            self.bridge.reply_ready.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _resolve_confirmation(self, approve: bool) -> None:
        self.confirm_banner.hide()

        def worker():
            res = self.router.resolve_pending_confirmation(self.chat_id, approve=approve)
            self.bridge.reply_ready.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _handle_router_reply(self, res: Dict[str, Any]) -> None:
        self.is_thinking = False
        reply = res.get("reply", "")
        tele = res.get("hud_telemetry", {})
        self.current_irritation = int(tele.get("irritation_level", 0))
        lang = tele.get("lang", "en")
        self.last_lang = lang
        scoff = bool(tele.get("scoff", False))

        if tele.get("core_promoted"):
            self.learning_flash_until = time.time() + 3.5

        self.focus_lbl.setText(f"Focus: {tele.get('locked_goal', '-')}")
        self.mood_lbl.setText(f"Mood: Level {self.current_irritation} ({tele.get('mood', 'ONLINE')})")
        self._append_log("ULTRON", reply)

        # History viewer: shown in the left panel, which is the only drawer left.
        if res.get("history_payload"):
            self.left_panel.setVisible(True)
            self._append_log("HISTORY", reply)

        # Sandbox Guard confirmation banner
        pending = res.get("pending_confirmation")
        if pending:
            self.left_panel.setVisible(True)
            self.confirm_lbl.setText(f"SANDBOX GUARD LOCKED:\n{pending['action_desc']}")
            self.confirm_banner.show()
        else:
            self.confirm_banner.hide()

        self._refresh_visual_state(scoff=scoff)
        self.voice.speak(reply, lang=lang, scoff=scoff, on_complete=self.voice.complete_voice_turn)

    def _on_code_stream_chunk(self, filename: str, content: str) -> None:
        # Live code output goes to the chat log now that the right panel is gone.
        tail = content.strip().splitlines()[-12:]
        self._append_log("CODE", f"{filename}\n" + "\n".join(tail))

    def _on_speech_start(self) -> None:
        self.is_speaking = True
        self._refresh_visual_state()

    def _on_speech_end(self) -> None:
        self.is_speaking = False
        self._refresh_visual_state()

    def _on_listen_changed(self, active: bool) -> None:
        self.is_listening = active
        self.mic_btn.setText("LISTENING..." if active else "MIC: SPEAK")
        self.loop_btn.setText("HANDS-FREE: ON" if self.voice.hands_free_loop else "HANDS-FREE: OFF")
        self._refresh_visual_state()

    def _refresh_visual_state(self, scoff: bool = False) -> None:
        scan_st = self.router.remediator.get_status()
        is_scanning = scan_st.get("status") == "SCANNING"
        is_learning = time.time() < self.learning_flash_until
        state = self.router.neon.resolve_state(
            irritation_level=self.current_irritation,
            is_speaking=self.is_speaking,
            is_thinking=self.is_thinking,
            is_listening=self.is_listening,
            is_scanning=is_scanning,
            is_learning=is_learning,
        )
        mod = self.router.neon.get_visual_modulation(state, scoff=scoff)
        self.canvas.apply_neon_modulation(mod)
        self.state_badge.setText(f"STATE: {state}")

    def _poll_mouse_and_telemetry(self) -> None:
        now = time.time()
        cur_pos = QCursor.pos()
        if cur_pos != self.last_mouse_pos:
            self.last_mouse_pos = cur_pos
            self.last_mouse_move_ts = now

        # Cursor parallax normalized [-1, 1]
        if self.width() > 0 and self.height() > 0:
            nx = (cur_pos.x() / max(1, self.width())) * 2.0 - 1.0
            ny = (cur_pos.y() / max(1, self.height())) * 2.0 - 1.0
            self.canvas.set_mouse_normalized(nx, ny)

        # Mouse-Hide + 5-Second Screensaver Side-Blur logic
        if self.auto_hide_screensaver:
            idle_sec = now - self.last_mouse_move_ts
            if idle_sec >= 5.0:
                self.canvas.set_visibility_mode(face_visible=True, screensaver_side_blur=True)
            else:
                # Hide face when mouse moves while ULTRON stays ONLINE & voice-active!
                self.canvas.set_visibility_mode(face_visible=False, screensaver_side_blur=False)
        else:
            self.canvas.set_visibility_mode(face_visible=True, screensaver_side_blur=False)

        # Periodic telemetry & scan progress refresh (~every 1.2s)
        if int(now * 10) % 12 == 0:
            tele = self.router.scanner.get_telemetry()
            self.tele_lbl.setText(f"CPU: {tele['cpu_usage_percent']}% | RAM: {tele['ram_usage_percent']}%")
            scan_st = self.router.remediator.get_status()
            self.scan_bar.setValue(int(scan_st.get("progress", 0)))
            self.canvas.set_scan_progress(int(scan_st.get("progress", 0)))
            if hasattr(self.router, 'poll_background_tick'):
                self.router.poll_background_tick()
            self._refresh_visual_state()

    def closeEvent(self, event) -> None:
        # Closing the window (or the taskbar close button) hides ULTRON to the
        # tray instead of terminating it. Only "Quit" in the tray menu, or
        # `self._quitting`, actually shuts the engine down.
        if not self._quitting and self._tray is not None and self._tray.isVisible():
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                try:
                    self._tray.showMessage(
                        "ULTRON",
                        "Still online. Double-click the tray icon to restore.",
                        QSystemTrayIcon.Information,
                        4000,
                    )
                except Exception:
                    pass
            return
        if hasattr(self.router, 'shutdown'):
            self.router.shutdown()
        super().closeEvent(event)

    # ------------------------------------------------------------ tray
    def changeEvent(self, event) -> None:
        # A minimise (or hide) parks ULTRON in the tray. `event` is retyped
        # because PySide6 exposes the reason on the event object.
        if event.type() == QEvent.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self._park_in_tray)
        super().changeEvent(event)

    def _build_tray_icon(self) -> QIcon:
        """Draw the tray icon in-process: no external asset to ship or lose."""
        pm = QPixmap(64, 64)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        # Red ring + core, matching the HUD.
        p.setPen(QColor(255, 45, 55, 235))
        p.setBrush(QColor(255, 45, 55, 60))
        p.drawEllipse(6, 6, 52, 52)
        p.setBrush(QColor(255, 120, 110))
        p.drawEllipse(24, 24, 16, 16)
        p.end()
        return QIcon(pm)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._build_tray_icon(), self)
        tray.setToolTip("ULTRON v1.0.0 — NEON HIGH")

        menu = QMenu(self)
        act_show = menu.addAction("Restore ULTRON")
        act_show.triggered.connect(self._restore_from_tray)
        act_voice = menu.addAction("Toggle Voice")
        act_voice.triggered.connect(self._tray_toggle_voice)
        act_gesture = menu.addAction("Toggle Gesture Camera")
        act_gesture.triggered.connect(self._tray_toggle_gesture)
        menu.addSeparator()
        act_quit = menu.addAction("Quit ULTRON")
        act_quit.triggered.connect(self._quit_from_tray)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _park_in_tray(self) -> None:
        if self._tray is None:
            self._setup_tray()
        # Snapshot the screen BEFORE hiding. This is the frame ULTRON will read
        # when the user later asks "read the code on screen" — it captures what
        # they were actually looking at, not ULTRON's own window or the desktop
        # behind it. A failure here must never block minimising.
        self._capture_ambient_frame()
        self.hide()
        if self._tray is not None and not self._tray_hint_shown:
            self._tray_hint_shown = True
            try:
                self._tray.showMessage(
                    "ULTRON",
                    "Still online. Double-click the tray icon to restore.",
                    QSystemTrayIcon.Information,
                    4000,
                )
            except Exception:
                pass

    def _capture_ambient_frame(self) -> None:
        """Keep one fresh capture of the screen while ULTRON is minimised."""
        try:
            from screen_agent import capture_now
            res = capture_now()
            if res.get("ok"):
                self.last_ambient_capture = res
        except Exception:
            # Screen capture needs Pillow and a real desktop session. When it is
            # unavailable, the screen agent reports that honestly later instead
            # of ULTRON refusing to minimise.
            pass

    def _tray_toggle_voice(self) -> None:
        try:
            self._send_command("/voice")
        except Exception:
            pass

    def _tray_toggle_gesture(self) -> None:
        try:
            self._send_command("/gesture camera")
        except Exception:
            pass

    def _quit_from_tray(self) -> None:
        self._quitting = True
        if self._tray is not None:
            self._tray.hide()
        self.close()
        QApplication.instance().quit()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            if self.isFullScreen():
                self.showNormal()
                self.resize(1280, 780)
            else:
                self.showFullScreen()
        super().keyPressEvent(event)


def launch_desktop_app(router, face_image_path: Optional[str] = None) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    # Without this, a hidden window keeps the app alive but unreachable.
    app.setQuitOnLastWindowClosed(False)
    win = UltronDesktopWindow(router=router, face_image_path=face_image_path)
    win._setup_tray()
    if win._tray is not None:
        app.setWindowIcon(win._tray.icon())
    win.show()
    return app.exec()
