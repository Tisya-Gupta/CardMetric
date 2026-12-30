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


def first_picture(data: bytes) -> bytes | None:
    """The largest picture on the first page, for PDFs that are only a scan."""
    try:
        images = [i.data for i in PdfReader(io.BytesIO(data)).pages[0].images if i.data]
    except Exception:  # pypdf can fail in many ways on unusual pictures; there is then nothing to read
        return None
    return max(images, key=len, default=None)
