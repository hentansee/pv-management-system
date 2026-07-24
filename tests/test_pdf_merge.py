import os

from pypdf import PdfReader, PdfWriter

from services.pdf_merge import merge_files_to_pdf, ensure_pdf_portrait


def _make_pdf(path, n_pages=1):
    w = PdfWriter()
    for _ in range(n_pages):
        w.add_blank_page(width=595, height=842)
    with open(path, "wb") as f:
        w.write(f)


def test_merge_two_pdfs(tmp_path):
    p1 = str(tmp_path / "a.pdf")
    p2 = str(tmp_path / "b.pdf")
    _make_pdf(p1, 2)
    _make_pdf(p2, 3)
    out = str(tmp_path / "merged.pdf")

    res = merge_files_to_pdf(
        [{"src": p1, "label": "a"}, {"src": p2, "label": "b"}], out
    )
    assert res["success"] is True
    assert res["files_merged"] == 2
    assert res["pages"] == 5
    assert os.path.exists(out)
    assert len(PdfReader(out).pages) == 5


def test_merge_skips_missing(tmp_path):
    p1 = str(tmp_path / "a.pdf")
    _make_pdf(p1, 1)
    out = str(tmp_path / "m.pdf")

    res = merge_files_to_pdf(
        [{"src": p1, "label": "a"}, {"src": "nope.pdf", "label": "x"}], out
    )
    assert res["success"] is True
    assert res["files_merged"] == 1
    assert ("nope.pdf", "文件不存在") in res["files_skipped"]


def test_merge_image_and_pdf(tmp_path):
    from PIL import Image

    img = str(tmp_path / "p.png")
    Image.new("RGB", (100, 100), (255, 0, 0)).save(img)
    p1 = str(tmp_path / "a.pdf")
    _make_pdf(p1, 1)
    out = str(tmp_path / "m.pdf")

    res = merge_files_to_pdf(
        [{"src": img, "label": "p"}, {"src": p1, "label": "a"}], out
    )
    assert res["success"] is True
    assert res["files_merged"] == 2
    assert len(PdfReader(out).pages) == 2


def test_ensure_pdf_portrait_noop_on_portrait(tmp_path):
    p1 = str(tmp_path / "a.pdf")
    _make_pdf(p1, 1)
    # 纵向页 → 不应修改，返回 False
    assert ensure_pdf_portrait(p1) is False
    assert len(PdfReader(p1).pages) == 1
