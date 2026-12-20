import sys
import time
import threading
import webbrowser
from pathlib import Path
from typing import Dict, Any, Optional

from PySide6.QtCore import Qt, QTimer, Signal, QObject, QEvent
from PySide6.QtGui import QFont, QCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QComboBox, QFrame,
    QProgressBar, QStackedLayout
)

from desktop_ui.core_canvas import UltronNeonCanvas
from desktop_ui.voice_engine import UltronVoiceEngine


class UiBridge(QObject):
    reply_ready = Signal(dict)
    mouth_updated = Signal(float, bool)
    speech_started = Signal()
    speech_ended = Signal()
    listen_changed = Signal(bool)
    transcript_received = Signal(str)
    voice_notice = Signal(str)
    code_stream_chunk = Signal(str, str)


DARK_GLASS_STYLE = """
QFrame#GlassPanel {
    background-color: rgba(11, 12, 24, 198);
    border: 1px solid rgba(168, 85, 247, 130);
    border-radius: 14px;
}
QFrame#ConfirmBanner {
    background-color: rgba(127, 29, 29, 225);
    border: 1px solid rgba(248, 113, 113, 220);
    border-radius: 12px;
}
QLabel {
    color: #E9E4FF;
    font-family: Consolas, 'Segoe UI', monospace;
}
QLineEdit {
    background-color: rgba(18, 20, 38, 235);
    color: #F8FAFC;
    border: 1px solid rgba(56, 189, 248, 160);
    border-radius: 10px;
    padding: 8px 12px;
    font-family: Consolas, 'Segoe UI', monospace;
    font-size: 13px;
}
QTextEdit {
    background-color: rgba(8, 10, 20, 210);
    color: #E2E8F0;
    border: 1px solid rgba(168, 85, 247, 90);
    border-radius: 10px;
    padding: 8px;
    font-family: Consolas, monospace;
    font-size: 12px;
}
QPushButton {
    background-color: rgba(88, 28, 135, 190);
    color: #F8FAFC;
    border: 1px solid rgba(192, 132, 252, 160);
    border-radius: 9px;
    padding: 6px 12px;
    font-family: Consolas, 'Segoe UI', monospace;
    font-weight: bold;
    font-size: 11px;
}
QPushButton:hover {
    background-color: rgba(126, 34, 206, 230);
    border-color: #38BDF8;
}
QPushButton#DangerBtn {
    background-color: rgba(185, 28, 28, 220);
    border-color: #FCA5A5;
}
QPushButton#AccentBtn {
    background-color: rgba(8, 145, 178, 210);
    border-color: #67E8F9;
}
QComboBox {
    background-color: rgba(18, 20, 38, 230);
    color: #E9E4FF;
    border: 1px solid rgba(168, 85, 247, 140);
    border-radius: 8px;
    padding: 4px 10px;
    font-family: Consolas, monospace;
    font-size: 11px;
}
QProgressBar {
    background-color: rgba(15, 23, 42, 220);
    border: 1px solid rgba(56, 189, 248, 120);
    border-radius: 6px;
    text-align: center;
    color: #E0F2FE;
    font-size: 10px;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #A855F7, stop:1 #22D3EE);
    border-radius: 5px;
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

        self.title_lbl = QLabel("ULTRON v1.0.0  //  NEON HIGH CORE  //  RORYROCKINLAND")
        self.title_lbl.setFont(QFont("Consolas", 11, QFont.Bold))
        self.state_badge = QLabel("STATE: ONLINE")
        self.state_badge.setStyleSheet("color: #22D3EE; font-weight: bold;")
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
        self.provider_lbl = QLabel("AI Core: Initializing...")
        self.provider_lbl.setWordWrap(True)
        self.focus_lbl = QLabel("Focus: Primary Operational Session")
        self.focus_lbl.setWordWrap(True)
        self.mood_lbl = QLabel("Mood: Level 0 (ONLINE)")
        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 100)
        self.scan_bar.setValue(0)
        self.scan_bar.setFormat("Threat Sentry: %p%")

        l_lay.addWidget(self.provider_lbl)

        # 3-Layer AI Switcher (AUTO | OFFLINE_LIB | OFFLINE_AI | ONLINE_AI)
        ai_mode_row = QHBoxLayout()
        ai_mode_lbl = QLabel("AI Layer:")
        self.ai_mode_combo = QComboBox()
        self.ai_mode_combo.addItems(["AUTO", "OFFLINE_LIB", "OFFLINE_AI", "ONLINE_AI"])
        self.ai_mode_combo.currentTextChanged.connect(self._on_ai_mode_changed)
        ai_mode_row.addWidget(ai_mode_lbl)
        ai_mode_row.addWidget(self.ai_mode_combo, 1)
        l_lay.addLayout(ai_mode_row)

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
        self.chat_log = QTextEdit()
        self.chat_log.setReadOnly(True)
        l_lay.addWidget(self.chat_log, 1)

        mid_row.addWidget(self.left_panel)
        mid_row.addStretch(1)

        # Right Drawer (Live Code Stream + History Inspector + Confirmation Banner)
        self.right_panel = QFrame()
        self.right_panel.setObjectName("GlassPanel")
        self.right_panel.setFixedWidth(360)
        r_lay = QVBoxLayout(self.right_panel)
        r_lay.setContentsMargins(12, 12, 12, 12)
        r_lay.setSpacing(8)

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
        r_lay.addWidget(self.confirm_banner)

        self.code_header = QLabel("LIVE CODE STUDIO & MEMORY VIEWER")
        r_lay.addWidget(self.code_header)

        code_btns = QHBoxLayout()
        b_undo = QPushButton("UNDO")
        b_undo.clicked.connect(lambda: self._send_command("/undo"))
        b_redo = QPushButton("REDO")
        b_redo.clicked.connect(lambda: self._send_command("/redo"))
        b_vsc = QPushButton("VS CODE")
        b_vsc.clicked.connect(lambda: self._send_command("/open_vscode"))
        code_btns.addWidget(b_undo)
        code_btns.addWidget(b_redo)
        code_btns.addWidget(b_vsc)
        r_lay.addLayout(code_btns)

        self.code_view = QTextEdit()
        self.code_view.setReadOnly(True)
        self.code_view.setPlaceholderText("Live rapid AI coding stream & complete user history appear here...")
        r_lay.addWidget(self.code_view, 1)

        mid_row.addWidget(self.right_panel)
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

        self.loop_btn = QPushButton("HANDS-FREE: OFF")
        self.loop_btn.clicked.connect(self._toggle_hands_free)

        self.mute_btn = QPushButton("VOICE: ON")
        self.mute_btn.clicked.connect(self._toggle_mute)

        self.agent_combo = QComboBox()
        self.agent_combo.addItems(["auto", "coder_agent", "sysadmin_agent", "research_agent"])

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText(
            "Speak or type directive... (/code app.py ..., /history, open task manager, volume 50, play pause)"
        )
        self.input_box.returnPressed.connect(self._on_submit_text)

        self.send_btn = QPushButton("EXECUTE")
        self.send_btn.clicked.connect(self._on_submit_text)

        b_lay.addWidget(self.mic_btn)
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
        self.provider_lbl.setText(f"AI Core: {pinfo['primary_provider']}")
        self._sync_ai_controls(pinfo)
        self.focus_lbl.setText(f"Focus: {briefing['locked_goal']}")
        self._append_log("SYSTEM", briefing["briefing"])
        self._append_log("ULTRON", briefing["voice_greeting"])
        self.voice.speak(briefing["voice_greeting"], lang="en")

    def _append_log(self, sender: str, text: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.chat_log.append(f"[{ts}] <b>{sender}:</b> {text}")
        sb = self.chat_log.verticalScrollBar()
        sb.setValue(sb.maximum())


    def _sync_ai_controls(self, pinfo: Dict[str, Any]) -> None:
        mode = pinfo.get("active_mode", "AUTO")
        idx = self.ai_mode_combo.findText(mode)
        if idx >= 0:
            self.ai_mode_combo.blockSignals(True)
            self.ai_mode_combo.setCurrentIndex(idx)
            self.ai_mode_combo.blockSignals(False)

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
        self.right_panel.setVisible(not self.minimal_face_mode)
        self.minimal_btn.setText("FACE ONLY: ON" if self.minimal_face_mode else "FACE ONLY: OFF")

    def _toggle_right_drawer(self) -> None:
        self.right_panel.setVisible(not self.right_panel.isVisible())

    def _toggle_hands_free(self) -> None:
        self.voice.hands_free_loop = not self.voice.hands_free_loop
        self.loop_btn.setText("HANDS-FREE: ON" if self.voice.hands_free_loop else "HANDS-FREE: OFF")

    def _toggle_mute(self) -> None:
        self.voice.muted = not self.voice.muted
        if self.voice.muted:
            self.voice.stop_speaking()
        self.mute_btn.setText("VOICE: MUTED" if self.voice.muted else "VOICE: ON")

    def _trigger_voice_listen(self) -> None:
        hint = "id-ID" if getattr(self, "last_lang", "id") == "id" else "en-US"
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
            res = self.router.handle_message(self.chat_id, text, sub_agent=sub_agent, auto_exec=True)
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

        if tele.get("ai_info"):
            self.provider_lbl.setText(f"AI Core: {tele['ai_info']['primary_provider']}")
        self.focus_lbl.setText(f"Focus: {tele.get('locked_goal', '-')}")
        self.mood_lbl.setText(f"Mood: Level {self.current_irritation} ({tele.get('mood', 'ONLINE')})")
        self._append_log("ULTRON", reply)

        # History viewer update
        if res.get("history_payload"):
            self.right_panel.setVisible(True)
            self.code_header.setText("COMPLETE USER DIRECTIVE HISTORY")
            self.code_view.setPlainText(reply)

        # Sandbox Guard confirmation banner
        pending = res.get("pending_confirmation")
        if pending:
            self.right_panel.setVisible(True)
            self.confirm_lbl.setText(f"SANDBOX GUARD LOCKED:\n{pending['action_desc']}")
            self.confirm_banner.show()
        else:
            self.confirm_banner.hide()

        self._refresh_visual_state(scoff=scoff)
        self.voice.speak(reply, lang=lang, scoff=scoff)

    def _on_code_stream_chunk(self, filename: str, content: str) -> None:
        self.right_panel.setVisible(True)
        self.code_header.setText(f"LIVE RAPID CODING // {filename}")
        self.code_view.setPlainText(content)
        sb = self.code_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_speech_start(self) -> None:
        self.is_speaking = True
        self._refresh_visual_state()

    def _on_speech_end(self) -> None:
        self.is_speaking = False
        self._refresh_visual_state()
        if self.voice.hands_free_loop and not self.voice.muted and self.current_irritation < 3:
            QTimer.singleShot(350, self._trigger_voice_listen)

    def _on_listen_changed(self, active: bool) -> None:
        self.is_listening = active
        self.mic_btn.setText("LISTENING..." if active else "MIC: SPEAK")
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
        if hasattr(self.router, 'shutdown'):
            self.router.shutdown()
        super().closeEvent(event)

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
    win = UltronDesktopWindow(router=router, face_image_path=face_image_path)
    win.show()
    return app.exec()
