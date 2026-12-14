"""Run with a read-only input stream and no provider environment."""

import json
import re
import resource
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path

LIMIT = 1_200_000
OCR = Path(__file__).resolve().parents[4] / ".cache/recognize"


def unpack_guard(buf):
    with zipfile.ZipFile(buf) as z:
        items = z.infolist()
        if len(items) > 3000 or sum(i.file_size for i in items) > 96 * 1024**2:
            raise ValueError("压缩文档解包后过大")
    buf.seek(0)


def parse(raw, ext, ocr):
    buf = BytesIO(raw)
    units = []
    warnings = []
    length = 0

    def add(label, text, page=None, method="text"):
        nonlocal length
        length += len(text)
        if length > LIMIT or len(units) >= 12000:
            raise ValueError("超出文本或段落上限，请拆分文件")
        units.append(dict(page_or_section=label, raw_text=text, page=page, method=method))

    if ext == "pdf":
        import pymupdf as pdf

        pdf.TOOLS.mupdf_display_errors(False)
        pdf.TOOLS.mupdf_display_warnings(False)
        with pdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise ValueError("请先解密 PDF")
            if doc.page_count > 500:
                raise ValueError("PDF 超过 500 页")
            sparse = []
            recognized = []
            for n, p in enumerate(doc, 1):
                text = p.get_text()
                if len(text) > 120000:
                    raise ValueError("单页文字过长")
                method = "text"
                # Detect ruled tables, preserving the text layer for audit.
                if 4 <= len(p.get_drawings()) < 500 and len(text) < 8000:
                    try:
                        tables = p.find_tables(strategy="lines_strict").tables
                        for t in tables[:8]:
                            if t.row_count >= 2 and t.col_count >= 2:
                                text += "\n" + t.to_markdown()
                    except Exception:
                        warnings.append(f"第 {n} 页表格结构不确定")

                def content(s):
                    return re.sub(r"中国大学\s*MOOC|\s+", "", s, flags=re.I)

                if len(content(text)) < 55 and ocr and OCR.exists():
                    try:
                        scale = 1550 / max(p.rect.width, p.rect.height)
                        png = p.get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=False).tobytes("png")
                        scan = subprocess.run(
                            [OCR],
                            input=png,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL,
                            timeout=7,
                            check=True,
                        ).stdout.decode()
                        if len(content(scan)) > len(content(text)) + 5:
                            text = text + "\n" + scan
                            method = "ocr"
                            recognized.append(n)
                    except (OSError, subprocess.SubprocessError):
                        ocr = False
                        warnings.append("本机 OCR 不可用，仅保留文字层")
                if len(content(text)) < 22:
                    sparse.append(n)
                add(f"第 {n} 页", text, n, method)
            warnings.append("已提取可读文字，图片、公式与复杂表格可能缺失或错位，请对照原页。")
            if recognized:
                warnings.append(f"有 {len(recognized)} 页补充了本机 OCR，识别文字可能有误。")
            if sparse:
                warnings.append(
                    f"{len(sparse)} 页文字稀少，需核对第 "
                    + "、".join(map(str, sparse[:15]))
                    + (" 等页" if len(sparse) > 15 else " 页")
                )
    elif ext == "pptx":
        from pptx import Presentation

        unpack_guard(buf)
        ppt = Presentation(buf)
        if len(ppt.slides) > 500:
            raise ValueError("幻灯片超过 500 张")

        def lines(shapes):
            for s in shapes:
                if s.has_table:
                    for row in s.table.rows:
                        yield " | ".join(c.text for c in row.cells)
                elif s.has_text_frame:
                    yield s.text
                elif hasattr(s, "shapes"):
                    yield from lines(s.shapes)

        for i, slide in enumerate(ppt.slides, 1):
            add(f"幻灯片 {i}", "\n".join(lines(slide.shapes)), i)
        warnings.append("仅解析文本框和表格，请核对图表、公式、图片和备注。")
    elif ext == "docx":
        from docx import Document
        from docx.text.paragraph import Paragraph

        unpack_guard(buf)
        doc = Document(buf)
        para = table = 0
        for block in doc.iter_inner_content():
            if isinstance(block, Paragraph):
                para += 1
                if block.text.strip():
                    add(f"段落 {para}", block.text)
            else:
                table += 1
                add(f"表格 {table}", "\n".join(" | ".join(c.text for c in r.cells) for r in block.rows))
        warnings.append("按正文段落和表格编号定位。嵌入公式、图片、页眉及批注请查原件。")
    elif ext in ("txt", "md", "markdown"):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            text = raw.decode("gb18030")
        if "\x00" in text or len(text) > LIMIT:
            raise ValueError("请上传 UTF-8 文本，最多 120 万字符")
        for n, part in enumerate(re.split(r"(?m)(?=^#{1,6} )|\n\s*\n", text), 1):
            if part.strip():
                add(f"段落 {n}", part)
        if "![" in text:
            warnings.append("未抓取 Markdown 中的外部图片。")
    return dict(units=units, warnings=warnings)


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (85, 90))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2,) * 2)
    try:
        data = parse(sys.stdin.buffer.read(32 * 1024**2 + 1), sys.argv[1], sys.argv[2] == "1")
        print(json.dumps(data, ensure_ascii=False))
    except Exception as e:
        safe = (
            str(e)
            if type(e) is ValueError
            and re.match(r"^(请|压缩|PDF 超过|幻灯片超过|超出文本|单页文字)", str(e))
            else "解析失败，请检查文件格式、编码或加密状态"
        )
        print(json.dumps({"error": safe}))
