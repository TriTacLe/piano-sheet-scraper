from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
from pikepdf import Page, Pdf, Rectangle

A4 = (595.28, 841.89)
MARGIN = 18.0


def ink_bbox(page, scale: float = 0.5, threshold: int = 200, pad: float = 4.0):
    """Bounding box of non-white pixels in PDF units, relative to the cropbox origin."""
    w, h = page.get_size()
    img = page.render(scale=scale, grayscale=True).to_pil()
    box = img.point(lambda v: 255 if v < threshold else 0).getbbox()
    if box is None:
        return None
    left, top, right, bottom = box
    return (
        max(0.0, left / scale - pad),
        max(0.0, h - bottom / scale - pad),
        min(w, right / scale + pad),
        min(h, h - top / scale + pad),
    )


def pairs(n: int, fourhands: bool = False) -> list[tuple[int | None, int | None]]:
    # For duets, page 1 is a right-hand page so secondo (left) and primo (right) share a sheet.
    idx: list[int | None] = list(range(n))
    if fourhands:
        idx.insert(0, None)
    if len(idx) % 2:
        idx.append(None)
    return [(idx[i], idx[i + 1]) for i in range(0, len(idx), 2)]


def prepare(src: Path, dst: Path, twoup: bool = False, fourhands: bool = False) -> Path:
    doc = pdfium.PdfDocument(str(src))
    pdf = Pdf.open(src)
    for i, page in enumerate(pdf.pages):
        if int(page.obj.get("/Rotate", 0)) % 360:
            continue
        box = ink_bbox(doc[i])
        if box is None:
            continue
        cx, cy = float(page.cropbox[0]), float(page.cropbox[1])
        rect = pikepdf.Array([cx + box[0], cy + box[1], cx + box[2], cy + box[3]])
        page.mediabox = rect
        page.cropbox = rect
    doc.close()
    out = Pdf.new()
    if twoup:
        w, h = A4[1], A4[0]
        for left, right in pairs(len(pdf.pages), fourhands):
            sheet = Page(out.add_blank_page(page_size=(w, h)))
            if left is not None:
                sheet.add_overlay(
                    pdf.pages[left],
                    Rectangle(MARGIN, MARGIN, w / 2 - MARGIN / 2, h - MARGIN),
                )
            if right is not None:
                sheet.add_overlay(
                    pdf.pages[right],
                    Rectangle(w / 2 + MARGIN / 2, MARGIN, w - MARGIN, h - MARGIN),
                )
    else:
        for page in pdf.pages:
            sheet = Page(out.add_blank_page(page_size=A4))
            sheet.add_overlay(
                page, Rectangle(MARGIN, MARGIN, A4[0] - MARGIN, A4[1] - MARGIN)
            )
    out.save(dst)
    return dst
