"""Reading PDF files: how many pages they have, and pictures of those pages.

A file that cannot be used raises a ValueError with a message for the person using the page.
"""
import os
import struct
import threading
import zlib
from contextlib import closing
from functools import lru_cache

import pypdfium2
from pypdfium2 import raw

# The longest side of a page picture, in pixels.
SMALLEST_IMAGE = 64
LARGEST_IMAGE = 3840

# PDFium must only be used by one thread at a time.
_pdfium_lock = threading.Lock()


def file_version(path):
    """Return a value that changes whenever the file does."""
    try:
        details = os.stat(path)
    except OSError:
        raise ValueError(f"{os.path.basename(path)} cannot be found. It may have been moved or deleted.") from None
    return f"{details.st_mtime_ns:x}-{details.st_size:x}"


def page_count(path):
    """Count the pages, reading the file again only after it changes."""
    version = file_version(path)
    with _pdfium_lock:
        return _count_pages(path, version)


def page_image(path, page, size):
    """Return a page as a PNG whose longest side is the given number of pixels."""
    size = max(SMALLEST_IMAGE, min(LARGEST_IMAGE, size))
    version = file_version(path)
    with _pdfium_lock:
        return _draw_page(path, version, page, size)


# The version is not used below, but makes a changed file count as a new one.

@lru_cache(maxsize=32)
def _count_pages(path, version):
    with _open_pdf(path) as pdf:
        if not len(pdf):
            raise ValueError(f"{os.path.basename(path)} has no pages.")
        return len(pdf)


@lru_cache(maxsize=16)
def _draw_page(path, version, page, size):
    with _open_pdf(path) as pdf:
        if not 1 <= page <= len(pdf):
            raise ValueError(f"{os.path.basename(path)} has no page {page}.")
        try:
            pdf_page = pdf[page - 1]
            bitmap = pdf_page.render(scale=size / max(pdf_page.get_size()), rev_byteorder=True)
            return _encode_png(bitmap)
        except (pypdfium2.PdfiumError, ZeroDivisionError):
            raise ValueError(f"Page {page} of {os.path.basename(path)} cannot be shown.") from None


def _open_pdf(path):
    """Open a PDF. PDFium reads only the parts it needs, so this is quick for large files."""
    name = os.path.basename(path)
    try:
        return closing(pypdfium2.PdfDocument(path))
    except pypdfium2.PdfiumError as e:
        if e.err_code == raw.FPDF_ERR_PASSWORD:
            raise ValueError(f"{name} is protected by a password.") from None
        raise ValueError(f"{name} cannot be opened. Check that it is a PDF you have access to.") from None
    except OSError:
        raise ValueError(f"{name} cannot be opened.") from None


def _encode_png(bitmap):
    """Save an RGB bitmap losslessly, so text stays sharp on a large screen."""
    pixels = memoryview(bitmap.buffer).cast("B")
    row_length = bitmap.width * 3
    # Each row starts with a byte naming its filter; 0 is none.
    rows = b"".join(
        b"\0" + bytes(pixels[start:start + row_length])
        for start in range(0, bitmap.height * bitmap.stride, bitmap.stride)
    )

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return b"".join((
        b"\x89PNG\r\n\x1a\n",
        chunk(b"IHDR", struct.pack(">IIBBBBB", bitmap.width, bitmap.height, 8, 2, 0, 0, 0)),
        chunk(b"IDAT", zlib.compress(rows, 1)),
        chunk(b"IEND", b""),
    ))
