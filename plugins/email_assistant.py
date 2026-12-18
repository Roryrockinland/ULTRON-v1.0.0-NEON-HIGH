import os
import imaplib
import smtplib
import email
from email.header import decode_header
from email.message import EmailMessage
from typing import List, Dict, Any

PLUGIN_META = {
    "name": "Email Assistant (Read / Draft / Send)",
    "command": "email",
    "description": "Reads inbox via IMAP, drafts emails with ULTRON AI, and sends via SMTP (with confirmation)."
}


def _decode_str(value: str) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded = []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(str(part))
    return "".join(decoded)


def get_email_config() -> Dict[str, Any]:
    return {
        "address": os.getenv("EMAIL_ADDRESS", "").strip(),
        "password": os.getenv("EMAIL_APP_PASSWORD", "").strip(),
        "imap_server": os.getenv("EMAIL_IMAP_SERVER", "imap.gmail.com").strip(),
        "imap_port": int(os.getenv("EMAIL_IMAP_PORT", "993")),
        "smtp_server": os.getenv("EMAIL_SMTP_SERVER", "smtp.gmail.com").strip(),
        "smtp_port": int(os.getenv("EMAIL_SMTP_PORT", "465")),
    }


def is_configured() -> bool:
    cfg = get_email_config()
    return bool(cfg["address"] and cfg["password"])


def read_inbox(limit: int = 5) -> str:
    cfg = get_email_config()
    if not is_configured():
        return (
            "[EMAIL // NOT CONFIGURED]\n"
            "Set EMAIL_ADDRESS and EMAIL_APP_PASSWORD inside `.env` first.\n"
            "For Gmail: enable 2-Step Verification -> create an App Password at https://myaccount.google.com/apppasswords"
        )
    try:
        mail = imaplib.IMAP4_SSL(cfg["imap_server"], cfg["imap_port"])
        mail.login(cfg["address"], cfg["password"])
        mail.select("INBOX")
        status, messages = mail.search(None, "ALL")
        if status != "OK" or not messages or not messages[0]:
            mail.logout()
            return "[EMAIL // INBOX] Your inbox is empty."

        msg_ids = messages[0].split()
        recent_ids = msg_ids[-limit:][::-1]
        lines = [f"[EMAIL // INBOX — Latest {len(recent_ids)} message(s)]"]
        for idx, mid in enumerate(recent_ids, 1):
            _, data = mail.fetch(mid, "(RFC822)")
            for response_part in data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    subj = _decode_str(msg.get("Subject", "(No Subject)"))
                    sender = _decode_str(msg.get("From", "Unknown"))
                    date_hdr = msg.get("Date", "")
                    body_preview = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                                body_preview = part.get_payload(decode=True).decode("utf-8", errors="replace").strip()
                                break
                    else:
                        payload = msg.get_payload(decode=True)
                        if payload:
                            body_preview = payload.decode("utf-8", errors="replace").strip()
                    snippet = " ".join(body_preview.split())[:140]
                    lines.append(f"{idx}. From: {sender}\n   Subject: {subj}\n   Date: {date_hdr}\n   Preview: {snippet}...")
        mail.logout()
        return "\n".join(lines)
    except Exception as exc:
        return f"[EMAIL // IMAP ERROR] {exc}"


def send_email(to_addr: str, subject: str, body: str) -> Dict[str, Any]:
    cfg = get_email_config()
    if not is_configured():
        return {
            "ok": False,
            "message": "EMAIL_ADDRESS and EMAIL_APP_PASSWORD are not set inside `.env`."
        }
    try:
        msg = EmailMessage()
        msg["From"] = cfg["address"]
        msg["To"] = to_addr.strip()
        msg["Subject"] = subject.strip()
        msg.set_content(body.strip())

        with smtplib.SMTP_SSL(cfg["smtp_server"], cfg["smtp_port"]) as smtp:
            smtp.login(cfg["address"], cfg["password"])
            smtp.send_message(msg)
        return {"ok": True, "message": f"Email sent to {to_addr} with subject '{subject}'."}
    except Exception as exc:
        return {"ok": False, "message": f"SMTP send error: {exc}"}


def execute(args: str) -> str:
    raw = (args or "").strip()
    low = raw.lower()
    if not raw or low in {"read", "inbox", "cek", "baca"}:
        return read_inbox(limit=5)
    if low.startswith("read "):
        try:
            n = max(1, min(20, int(raw.split()[1])))
        except Exception:
            n = 5
        return read_inbox(limit=n)
    if low.startswith("send "):
        # Format: /email send to@example.com | Subject | Body
        payload = raw[5:].strip()
        parts = [p.strip() for p in payload.split("|", 2)]
        if len(parts) < 3:
            return "[EMAIL] Usage: /email send recipient@example.com | Subject | Message body"
        res = send_email(parts[0], parts[1], parts[2])
        return f"[EMAIL // {'SENT' if res['ok'] else 'ERROR'}] {res['message']}"
    return (
        "[EMAIL ASSISTANT USAGE]\n"
        "  /email read [count]                               -> Read latest emails from Inbox (IMAP)\n"
        "  /email draft recipient@mail.com | Topic / Intent  -> Draft an email using ULTRON AI\n"
        "  /email send recipient@mail.com | Subject | Body   -> Send an email via SMTP"
    )
