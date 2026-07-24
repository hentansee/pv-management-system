"""PDF / 图片合并工具（源 pypdf + fitz + PIL 三库容错）

从光伏管理系统 pv_solar_manager/materials/package_builder.py 移植。
支持把多张图片 / 多个 PDF 合并为单个 PDF；可选把所有页归一为 A4 纵向。

依赖（系统 Python 已装，部署需在 requirements.txt 追加）：
    pypdf, PyMuPDF(fitz), Pillow(PIL)

缺少依赖时对应能力降级（图片合并/PDF 旋转不可用），但基础 PDF 合并仍可工作。
"""

from __future__ import annotations

import os
import shutil
import tempfile
from io import BytesIO

try:
    from pypdf import PdfReader, PdfWriter
    HAS_PYPDF = True
except ImportError:  # pragma: no cover
    HAS_PYPDF = False

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:  # pragma: no cover
    HAS_PIL = False

try:
    import fitz  # PyMuPDF — 作为 pypdf 的备选 PDF 读取器 / 横向旋转工具
    HAS_FITZ = True
except ImportError:  # pragma: no cover
    HAS_FITZ = False


# ── 统一输出为 A4 纵向 ─────────────────────────────────────────
A4_PORTRAIT = (595.28, 841.89)
A4_RENDER_DPI = 200

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tiff"}
PDF_EXTENSIONS = {".pdf"}


def _fit_image_to_a4_portrait(img) -> "object":
    """把任意图片等比缩放居中贴合到 A4 纵向白底画布。横向图片先顺时针旋转 90°。"""
    if not HAS_PIL:  # pragma: no cover
        raise RuntimeError("图片合并需要 Pillow：pip install Pillow")
    target_w = int(A4_PORTRAIT[0] * A4_RENDER_DPI / 72.0)
    target_h = int(A4_PORTRAIT[1] * A4_RENDER_DPI / 72.0)
    canvas = Image.new("RGB", (target_w, target_h), (255, 255, 255))
    iw, ih = img.size
    if iw <= 0 or ih <= 0:
        return canvas
    if iw > ih:
        img = img.transpose(Image.ROTATE_270)
        iw, ih = img.size
    ratio = min(target_w / iw, target_h / ih)
    new_w = max(1, int(iw * ratio))
    new_h = max(1, int(ih * ratio))
    resized = img.resize((new_w, new_h), Image.LANCZOS)
    canvas.paste(resized, ((target_w - new_w) // 2, (target_h - new_h) // 2))
    return canvas


def _rotate_landscape_to_portrait(fitz_page) -> bytes:
    """横向 PDF 页 → 内容顺时针旋转 90° → 输出纵向 PDF 字节。纵向页原样输出。"""
    import math

    rot = fitz_page.rotation % 360
    if rot not in (0, 90, 180, 270):
        rot = 0

    src_w = float(fitz_page.rect.width)
    src_h = float(fitz_page.rect.height)

    if rot in (90, 270):
        eff_w, eff_h = src_h, src_w
    else:
        eff_w, eff_h = src_w, src_h

    is_landscape_effective = eff_w > eff_h

    cancel_rot = (-rot) % 360 if rot != 0 else 0
    landscape_fix = 90 if is_landscape_effective else 0
    total_deg = cancel_rot + landscape_fix

    if total_deg == 0:
        parent = fitz_page.parent
        page_idx = _find_page_index(parent, fitz_page)
        out_doc = fitz.open()
        out_doc.insert_pdf(parent, from_page=page_idx, to_page=page_idx)
        buf = BytesIO()
        out_doc.save(buf)
        out_doc.close()
        buf.seek(0)
        return buf.read()

    rad = math.radians(total_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)

    turns = round(total_deg / 90) % 4
    if turns in (1, 3):
        new_w, new_h = src_h, src_w
    else:
        new_w, new_h = src_w, src_h

    center_x = src_w / 2
    center_y = src_h / 2

    mat = fitz.Matrix(
        cos_a, sin_a, -sin_a, cos_a,
        center_x * (1 - cos_a) + center_y * sin_a,
        center_y * (1 - cos_a) - center_x * sin_a,
    )

    parent = fitz_page.parent
    page_idx = _find_page_index(parent, fitz_page)
    out_doc = fitz.open()
    new_page = out_doc.new_page(width=new_w, height=new_h)
    new_page.show_pdf_page(fitz.Rect(0, 0, new_w, new_h), parent, page_idx, mat)

    buf = BytesIO()
    out_doc.save(buf)
    out_doc.close()
    buf.seek(0)
    return buf.read()


def _find_page_index(parent, target_page) -> int:
    """在父文档中查找目标页的索引（兼容不同 fitz 版本）。"""
    for i in range(len(parent)):
        if parent[i].xref == target_page.xref:
            return i
    return 0


def _normalize_pdf_page_to_a4(page) -> "object":
    """把任意方向的 PDF 页等比 contain 居中贴合到 A4 纵向画布（前置：横向已旋转）。"""
    from pypdf import PageObject, Transformation

    w = float(page.mediabox.width)
    h = float(page.mediabox.height)
    if w <= 0 or h <= 0:
        return PageObject.create_blank_page(
            width=A4_PORTRAIT[0], height=A4_PORTRAIT[1]
        )
    ratio = min(A4_PORTRAIT[0] / w, A4_PORTRAIT[1] / h)
    tx = (A4_PORTRAIT[0] - w * ratio) / 2
    ty = (A4_PORTRAIT[1] - h * ratio) / 2
    new_page = PageObject.create_blank_page(
        width=A4_PORTRAIT[0], height=A4_PORTRAIT[1]
    )
    new_page.merge_transformed_page(
        page, Transformation().scale(ratio).translate(tx, ty)
    )
    return new_page


def ensure_pdf_portrait(pdf_path: str) -> bool:
    """后处理：把 PDF 中所有有效横向页右旋 90° 变纵向。覆盖原文件。

    返回是否做了修正。缺少 fitz 时无法修正，返回 False（静默降级）。
    """
    if not HAS_FITZ or not os.path.exists(pdf_path):  # pragma: no cover
        return False
    doc = fitz.open(pdf_path)
    needs_fix = any(doc[i].rect.width > doc[i].rect.height for i in range(len(doc)))
    if not needs_fix:
        doc.close()
        return False

    out_doc = fitz.open()
    for i in range(len(doc)):
        p = doc[i]
        if p.rect.width > p.rect.height:
            corrected_bytes = _rotate_landscape_to_portrait(p)
            sub_doc = fitz.open(stream=corrected_bytes, filetype="pdf")
            out_doc.insert_pdf(sub_doc)
            sub_doc.close()
        else:
            out_doc.insert_pdf(doc, from_page=i, to_page=i)
    doc.close()
    out_doc.save(pdf_path, garbage=4, deflate=True)
    out_doc.close()
    return True


def _can_read_pdf(pdf_path: str) -> tuple[bool, str]:
    """尝试用 pypdf → fitz 备选打开 PDF，返回 (是否可读, 错误原因)"""
    if not HAS_PYPDF:  # pragma: no cover
        return False, "pypdf 未安装"
    try:
        reader = PdfReader(pdf_path)
        _ = len(reader.pages)
        return True, ""
    except Exception:
        pass

    if HAS_FITZ:
        try:
            doc = fitz.open(pdf_path)
            ok = len(doc) > 0
            doc.close()
            if ok:
                return True, ""
        except Exception:
            pass

    try:
        reader = PdfReader(pdf_path)
        _ = len(reader.pages)
    except Exception as e:
        err = str(e).strip() or type(e).__name__
        if "Boolean" in err:
            err = "PDF 内部对象损坏（Boolean 对象解析失败）"
        elif "Could not read" in err:
            err = f"PDF 格式损坏：{err}"
        return False, err
    return False, "PDF 无法解析（pypdf 和 fitz 均失败）"


def merge_files_to_pdf(
    candidates: list[dict],
    output_path: str,
    normalize_to_a4: bool = False,
) -> dict:
    """合并所有候选文件为单个 PDF（源文件原样合并，不做任何变换）

    Args:
        candidates: [{"src": 路径, "label": 名称}, ...]
        output_path: 输出 PDF 路径
        normalize_to_a4: 合并后是否把所有页归一为 A4 纵向（需 fitz）

    Returns:
        {"success", "pages", "files_merged", "files_skipped", "output_path"}
    """
    if not HAS_PYPDF:  # pragma: no cover
        return {
            "success": False,
            "pages": 0,
            "files_merged": 0,
            "files_skipped": [(c.get("src", ""), "pypdf 未安装") for c in candidates],
            "output_path": output_path,
        }

    writer = PdfWriter()
    files_merged = 0
    files_skipped: list[tuple[str, str]] = []

    for c in candidates:
        src = c.get("src", "")
        if not src or not os.path.exists(src):
            files_skipped.append((src, "文件不存在"))
            continue

        ext = os.path.splitext(src)[1].lower()
        try:
            if ext in IMAGE_EXTENSIONS:
                _add_image_page(writer, src)
                files_merged += 1
            elif ext in PDF_EXTENSIONS:
                readable, err = _can_read_pdf(src)
                if not readable:
                    files_skipped.append((src, f"PDF 无法读取：{err}"))
                    continue
                _append_pdf(writer, src)
                files_merged += 1
            else:
                files_skipped.append((src, f"不支持的格式 {ext}"))
        except Exception as e:
            err = str(e).strip() or type(e).__name__
            files_skipped.append((src, f"合并失败：{err}"))

    # ── 原子写入 ──
    out_dir = os.path.dirname(output_path) or "."
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(suffix=".pdf", dir=out_dir, prefix="_tmp_pdf_")
    try:
        with os.fdopen(fd, "wb") as f:
            writer.write(f)
        shutil.move(tmp_path, output_path)
    except OSError:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    if normalize_to_a4:
        ensure_pdf_portrait(output_path)

    return {
        "success": files_merged > 0,
        "pages": len(writer.pages),
        "files_merged": files_merged,
        "files_skipped": files_skipped,
        "output_path": output_path,
    }


def _add_image_page(writer, image_path: str) -> None:
    """图片原样加入（仅 EXIF 纠偏，不做缩放/归一/旋转）"""
    if not HAS_PIL:  # pragma: no cover
        raise RuntimeError("图片合并需要 Pillow：pip install Pillow")
    img = Image.open(image_path)
    from PIL import ImageOps
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    buf = BytesIO()
    img.save(buf, format="PDF")
    buf.seek(0)
    reader = PdfReader(buf)
    for page in reader.pages:
        writer.add_page(page)


def _append_pdf(writer, pdf_path: str) -> None:
    """PDF 原页逐页加入，不做任何变换。优先 fitz，失败降级 pypdf。"""
    if HAS_FITZ:
        try:
            doc = fitz.open(pdf_path)
            for i in range(len(doc)):
                sub = fitz.Document()
                sub.insert_pdf(doc, from_page=i, to_page=i)
                buf = BytesIO()
                sub.save(buf, garbage=4, deflate=True)
                sub.close()
                buf.seek(0)
                sub_reader = PdfReader(buf)
                for page in sub_reader.pages:
                    writer.add_page(page)
            doc.close()
            return
        except Exception:
            pass

    reader = PdfReader(pdf_path)
    for page in reader.pages:
        writer.add_page(page)
