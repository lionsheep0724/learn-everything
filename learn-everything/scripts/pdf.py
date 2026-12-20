"""Inspect a PDF locally and pair it with a page index in Obsidian."""
import argparse
import base64
import io
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from notes import vault_root
from study_source import archive, check_note, save_pair, study_sections


def pages(doc, first, count):
    if not 1 <= first <= len(doc) or count < 1:
        raise ValueError(f"페이지 범위 확인 (1–{len(doc)})")
    return range(first - 1, min(len(doc), first - 1 + count))


def extract(doc, i):
    page = doc[i]
    try:
        return page.get_textpage().get_text_bounded().replace("\r\n", "\n").strip()
    finally:
        page.close()


def view(doc, args):
    from PIL import Image, ImageDraw
    indexes = pages(doc, args.first, args.count or 9)
    width = args.width or (1400 if len(indexes) == 1 else 360)
    if len(indexes) > 16 or not 120 <= width <= 3000:
        raise ValueError("한 번에 최대 16쪽, 폭 120~3000px")
    cols = 1 if len(indexes) == 1 else (2 if len(indexes) <= 4 else 3 if len(indexes) <= 9 else 4)
    rows = (len(indexes) + cols - 1) // cols
    sizes = [doc.get_page_size(i) for i in indexes]
    height = max(int(width * h / w) for w, h in sizes) + 24
    if height * rows * width * cols > 20000000:
        raise ValueError("쪽수나 폭을 줄이세요.")
    sheet = Image.new("RGB", (cols * width, rows * height), "#edf1f5")
    draw = ImageDraw.Draw(sheet)
    for j, i in enumerate(indexes):
        x, y = j % cols * width, j // cols * height
        draw.text((x+4, y+4), f"p. {i+1} / {len(doc)}", fill="#123555")
        page = doc[i]
        try:
            bitmap = page.render(scale=width / sizes[j][0])
            sheet.paste(bitmap.to_pil().crop((0, 0, width, bitmap.height)), (x, y+22))
            bitmap.close()
        finally:
            page.close()
    stream = io.BytesIO()
    sheet.save(stream, "JPEG", quality=90)
    print(base64.b64encode(stream.getvalue()).decode("ascii"))


def register(src, doc, pdf, note, key):
    lines = [s.strip() for s in sys.stdin.buffer.read().decode("utf-8-sig").splitlines() if s.strip()]
    if len(lines) < len(doc) + 1:
        raise ValueError(f"개요와 {len(doc)}개 페이지 설명이 필요합니다.")
    overview, entries = lines[:-len(doc)], lines[-len(doc):]
    if any(re.match(r"^\d+\s*\|", line) for line in overview):
        raise ValueError("개요와 페이지 설명의 경계를 확인하세요.")
    links = [f"[[학습 자료/{pdf.name}#page={n}|p.{n}]]" for n in range(1, len(doc)+1)]
    guide = study_sections(overview, links, "페이지별 인덱스")
    index, raw = [], []
    for i in range(len(doc)):
        n = i + 1
        prefix, _, summary = entries[i].partition("|")
        if prefix.strip() != str(n) or not summary.strip():
            raise ValueError(f"{n}쪽 설명 누락 또는 순서 오류")
        text = extract(doc, i)
        flag = "" if text else " · 내장 텍스트 없음"
        index.append(f"- [[학습 자료/{pdf.name}#page={n}|p.{n}]] {summary.strip()}{flag}")
        if text:
            # Indent as literal Markdown to keep embedded links and headings inert.
            literal = "\n".join("    " + line for line in text.splitlines())
            raw.append(f"### p.{n}\n\n{literal}")
    body = (f"---\ntags: [learning-source]\npages: {len(doc)}\nsha256: '{key}'\n---\n\n"
            f"# {pdf.stem.rsplit(' - ', 1)[0]}\n\n[[학습 자료/{pdf.name}|원본 PDF]]\n\n"
            f"{guide}\n\n## 페이지별 인덱스\n\n" + "\n".join(index)
            + "\n\n## PDF 내장 텍스트\n\n" + "\n\n".join(raw) + "\n")
    save_pair(src, pdf, note, key, body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("info", "view", "text", "lookup", "register"))
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--vault", type=Path)
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--count", type=int)
    parser.add_argument("--width", type=int)
    args = parser.parse_args()
    try:
        if args.action in ("lookup", "register"):
            pdf, note, key = archive(args.pdf, vault_root(args.vault))
            if note.exists() or args.action == "lookup":
                if args.action == "register":
                    check_note(note)
                    print("기존 노트 유지")
                print(note if note.exists() else "미등록")
                return
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(args.pdf) as doc:
            if args.action == "register":
                register(args.pdf, doc, pdf, note, key)
            elif args.action == "view":
                view(doc, args)
            elif args.action == "info":
                empty = [i+1 for i in range(len(doc)) if not extract(doc, i)]
                print(f"{len(doc)} pages; no embedded text: {empty}")
            else:
                for i in pages(doc, args.first, args.count if args.count is not None else 1):
                    print(f"p.{i+1}", extract(doc, i) or "[내장 텍스트 없음]", sep="\n")
    except ImportError:
        parser.error("PDF 도구에 필요한 패키지를 requirements.txt에서 설치하세요.")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
