"""
JARVIS - Document Processor
Извлечение текста из документов для RAG и контекста агентов:
- .txt, .md - plain text
- .pdf - через PyPDF2 / pdfminer
- .docx - через python-docx
- .json, .csv - структурированные данные
"""

import os
import json
import csv
import io
from pathlib import Path
from typing import Dict, List, Optional, Any


class DocumentProcessor:
    """Обработчик документов - извлекает текст из разных форматов."""

    SUPPORTED_EXTENSIONS = {
        ".txt": "_extract_txt",
        ".md": "_extract_txt",
        ".py": "_extract_txt",
        ".json": "_extract_json",
        ".csv": "_extract_csv",
        ".pdf": "_extract_pdf",
        ".docx": "_extract_docx",
    }

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.max_chars_per_document = self.config.get("max_chars_per_document", 50000)

    def process(self, file_path: str) -> Dict:
        """Извлечь текст из документа."""
        path = Path(file_path)
        if not path.exists():
            return {"status": "error", "message": f"Файл не найден: {file_path}"}

        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            return {
                "status": "error",
                "message": f"Неподдерживаемый формат: {ext}"
            }

        method_name = self.SUPPORTED_EXTENSIONS[ext]
        method = getattr(self, method_name)

        try:
            result = method(str(path))
            result["file_path"] = str(path)
            result["file_name"] = path.name
            result["file_size"] = path.stat().st_size
            result["extension"] = ext
            result["processed_at"] = __import__("datetime").datetime.now().isoformat()
            return result
        except Exception as e:
            return {
                "status": "error",
                "message": f"Ошибка обработки {file_path}: {str(e)}"
            }

    def process_folder(self, folder_path: str, recursive: bool = True) -> List[Dict]:
        """Обработать все документы в папке."""
        folder = Path(folder_path)
        if not folder.exists():
            return []

        pattern = "**/*" if recursive else "*"
        results = []
        for file_path in folder.glob(pattern):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
                continue
            results.append(self.process(str(file_path)))
        return results

    # === Извлечение текста ===

    def _extract_txt(self, file_path: str) -> Dict:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return {
            "status": "ok",
            "content": content[: self.max_chars_per_document],
            "char_count": len(content),
            "method": "plain_text"
        }

    def _extract_json(self, file_path: str) -> Dict:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        content = json.dumps(data, ensure_ascii=False, indent=2)
        return {
            "status": "ok",
            "content": content[: self.max_chars_per_document],
            "char_count": len(content),
            "method": "json",
            "structured": True
        }

    def _extract_csv(self, file_path: str) -> Dict:
        rows = []
        with open(file_path, "r", encoding="utf-8", errors="ignore", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
        content = "\n".join([json.dumps(r, ensure_ascii=False) for r in rows])
        return {
            "status": "ok",
            "content": content[: self.max_chars_per_document],
            "char_count": len(content),
            "method": "csv",
            "row_count": len(rows),
            "structured": True
        }

    def _extract_pdf(self, file_path: str) -> Dict:
        """Извлечение текста из PDF."""
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(file_path)
            pages = []
            for page in reader.pages:
                pages.append(page.extract_text() or "")
            content = "\n".join(pages)
            return {
                "status": "ok",
                "content": content[: self.max_chars_per_document],
                "char_count": len(content),
                "page_count": len(reader.pages),
                "method": "pdf"
            }
        except ImportError:
            try:
                import pdfminer.high_level
                content = pdfminer.high_level.extract_text(file_path)
                return {
                    "status": "ok",
                    "content": content[: self.max_chars_per_document],
                    "char_count": len(content),
                    "method": "pdf"
                }
            except ImportError:
                return {
                    "status": "error",
                    "message": "PDF поддержка требует PyPDF2 или pdfminer.six"
                }

    def _extract_docx(self, file_path: str) -> Dict:
        """Извлечение текста из DOCX."""
        try:
            from docx import Document
            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            content = "\n".join(paragraphs)
            return {
                "status": "ok",
                "content": content[: self.max_chars_per_document],
                "char_count": len(content),
                "paragraph_count": len(paragraphs),
                "method": "docx"
            }
        except ImportError:
            return {
                "status": "error",
                "message": "DOCX поддержка требует python-docx"
            }


def create_document_processor(config: Optional[Dict] = None) -> DocumentProcessor:
    return DocumentProcessor(config)
