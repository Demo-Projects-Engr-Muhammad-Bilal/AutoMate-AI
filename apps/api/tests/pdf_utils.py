"""Build small, valid text PDFs for tests (no extra dependencies)."""


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: list[list[str]]) -> bytes:
    objects: list[bytes] = []
    page_ids = []
    font_id = 3
    next_id = 4
    page_objs = []
    for lines in pages:
        stream = "BT /F1 11 Tf 50 780 Td 14 TL " + " ".join(f"({_escape(l)}) Tj T*" for l in lines) + " ET"
        content_id, page_id = next_id, next_id + 1
        next_id += 2
        page_ids.append(page_id)
        page_objs.append((content_id, f"<< /Length {len(stream.encode('latin-1'))} >>\nstream\n{stream}\nendstream"))
        page_objs.append((page_id, f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                                   f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"))
    kids = " ".join(f"{i} 0 R" for i in page_ids)
    all_objs = [(1, "<< /Type /Catalog /Pages 2 0 R >>"),
                (2, f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>"),
                (3, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
                *page_objs]
    all_objs.sort()
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for num, body in all_objs:
        offsets[num] = len(out)
        out += f"{num} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(all_objs) + 1}\n0000000000 65535 f \n".encode()
    for num in range(1, len(all_objs) + 1):
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(all_objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
