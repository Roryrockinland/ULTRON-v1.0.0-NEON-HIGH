from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule


class OCRReaderModule(BaseCoreModule):
    name = "ocr_reader"
    description = "Image & screen text extractor using pytesseract/PIL with safe offline fallback."
    commands = ("/ocr",)

    def __init__(self, context: Dict[str, Any]) -> None:
        super().__init__(context)
        self._has_tesseract = self._can_import("pytesseract")
        self._has_pil = self._can_import("PIL.Image")

    @staticmethod
    def _can_import(pkg: str) -> bool:
        try:
            __import__(pkg)
            return True
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": f"pytesseract={self._has_tesseract}, pil={self._has_pil}"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        parts = shlex.split(args) if args.strip() else ["status"]
        sub = parts[0].lower()
        if sub == "status":
            return f"[OCRReader] pytesseract={self._has_tesseract}, pil={self._has_pil}"
        if sub == "read" and len(parts) >= 2:
            target = Path(parts[1])
            if not target.exists():
                return f"[OCRReader] File not found: {target}"
            if self._has_tesseract and self._has_pil:
                try:
                    import pytesseract
                    from PIL import Image
                    text = pytesseract.image_to_string(Image.open(target)).strip()
                    return f"[OCRReader] Extracted:\n{text or '(no text detected)'}"
                except Exception as exc:
                    return f"[OCRReader] OCR runtime notice: {exc}"
            return f"[OCRReader] File verified ({target.name}); install pytesseract + Pillow for live OCR extraction."
        return "[OCRReader] Usage: /ocr status | read <image_path>"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return OCRReaderModule(context)
