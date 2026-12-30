import io

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_PAGES = 200


class UnreadablePdf(ValueError):
    pass


def pdf_pages(data: bytes, max_pages: int = MAX_PAGES) -> list[str]:
    """The text layer of each page. Scanned pages give empty strings."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UnreadablePdf("The PDF is password protected")
        if len(reader.pages) > max_pages:
            raise UnreadablePdf(f"The PDF has more than {max_pages} pages")
        return [(page.extract_text() or "").replace("\x00", "") for page in reader.pages]
    except UnreadablePdf:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, RecursionError, OSError) as exc:
        raise UnreadablePdf("The PDF could not be read") from exc
