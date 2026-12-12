import pikepdf
import pypdfium2 as pdfium

from piano.pdf import A4, ink_bbox, pairs, prepare


def make_pdf(path, pages=3):
    pdf = pikepdf.Pdf.new()
    for _ in range(pages):
        page = pdf.add_blank_page(page_size=(612, 792))
        page.obj.Contents = pdf.make_stream(b"0 g 100 200 200 400 re f")
    pdf.save(path)


def test_ink_bbox(tmp_path):
    make_pdf(tmp_path / "a.pdf", 1)
    x0, y0, x1, y1 = ink_bbox(pdfium.PdfDocument(str(tmp_path / "a.pdf"))[0])
    assert (
        90 <= x0 <= 100 and 190 <= y0 <= 200 and 300 <= x1 <= 310 and 600 <= y1 <= 610
    )


def test_prepare_scales_to_a4_and_fills_height(tmp_path):
    make_pdf(tmp_path / "a.pdf", 3)
    out = prepare(tmp_path / "a.pdf", tmp_path / "out.pdf")
    doc = pdfium.PdfDocument(str(out))
    assert len(doc) == 3
    w, h = doc[0].get_size()
    assert abs(w - A4[0]) < 1 and abs(h - A4[1]) < 1
    _, y0, _, y1 = ink_bbox(doc[0])
    assert y1 - y0 > A4[1] - 60


def test_two_up_halves_page_count(tmp_path):
    make_pdf(tmp_path / "a.pdf", 3)
    doc = pdfium.PdfDocument(
        str(prepare(tmp_path / "a.pdf", tmp_path / "o.pdf", twoup=True))
    )
    assert len(doc) == 2
    w, h = doc[0].get_size()
    assert w > h


def test_pairs():
    assert pairs(3) == [(0, 1), (2, None)]
    assert pairs(4, fourhands=True) == [(None, 0), (1, 2), (3, None)]
