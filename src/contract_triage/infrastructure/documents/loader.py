"""Document loading adapter.

Reads plain-text contracts directly and PDFs via ``pdfplumber`` when available.
PDF support is optional so the core demo runs with a minimal dependency set;
the import is deferred and degrades to a clear error only if a PDF is supplied
without the extra installed.
"""

from __future__ import annotations

from pathlib import Path


class FileDocumentLoader:
    """Implements the :class:`DocumentLoader` port for local files."""

    def load(self, source: str) -> str:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(source)
        if path.suffix.lower() == ".pdf":
            return self._load_pdf(path)
        return path.read_text(encoding="utf-8")

    @staticmethod
    def _load_pdf(path: Path) -> str:
        try:
            import pdfplumber  # deferred: optional dependency
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "Reading PDFs requires 'pdfplumber'. Install with: pip install pdfplumber"
            ) from exc
        with pdfplumber.open(path) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
