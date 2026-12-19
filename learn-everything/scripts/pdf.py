"""Inspect a PDF locally and pair it with a page index in Obsidian."""
import argparse
import base64
import hashlib
import io
from pathlib import Path
import re
import shutil
import sys

sys.dont_write_bytecode = True
from notes import vault_root


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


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


def archive(src, vault):
    folder = vault / "학습 자료"
    if folder.resolve().parent != vault:
        raise ValueError("학습 자료 경로를 확인하세요.")
    key = digest(src)
    stem = re.sub(r'[\\/:*?"<>|#\[\]^\x00-\x1f]', "_", src.stem)[:60].strip(" .") or "PDF"
    suffix = " - " + key[:16]
    name = stem + suffix
    for candidate in sorted(folder.glob("*.pdf")):
        if not candidate.is_symlink() and candidate.stem.endswith(suffix) and digest(candidate) == key:
            name = candidate.stem
            break
    pdf = folder / (name + ".pdf")
    note = folder / (name + ".md")
    if pdf.is_symlink() or note.is_symlink() or (pdf.exists() and digest(pdf) != key):
        raise ValueError("기존 자료와 경로 충돌")
    if note.exists() and not pdf.exists():
        raise ValueError("인덱스에 연결된 원본이 없습니다. 기존 노트를 확인하세요.")
    return pdf, note, key


def study_sections(overview, pdf, page_count):
    """Build two views of the same source-backed facts without extra files."""
    guide, cards, rows = [], [], []
    seen = set()
    for line in overview:
        if not line.startswith("@card|"):
            guide.append(line)
            continue
        parts = [field.strip() for field in line.split("|")]
        if len(parts) != 6 or not all(parts) or not parts[1].isdecimal():
            raise ValueError("카드 형식은 @card|쪽수|검색어|질문|답|구별 기준 입니다.")
        _, page, term, question, answer, distinction = parts
        if not 1 <= int(page) <= page_count:
            raise ValueError(f"카드 근거 쪽수 범위 오류 ({page})")
        normalized = " ".join(question.casefold().split())
        if normalized in seen:
            raise ValueError(f"중복 질문 ({question})")
        seen.add(normalized)
        link = f"[[학습 자료/{pdf.name}#page={int(page)}|p.{int(page)}]]"
        hint = "" if distinction == "-" else f"\n> **구별 기준**　{distinction}"
        cards.append(f"**{len(cards)+1}. {question}**\n\n> [!check]- 정답 확인\n"
                     f"> {answer}{hint}\n> \n> {link}")
        table_link = link.replace("|", r"\|")
        rows.append(f"| {term} | {answer} | {distinction} | {table_link} |")
    if not guide:
        raise ValueError("학습 지도 내용이 필요합니다.")
    intro = "## 학습 지도\n\n" + "\n".join(guide)
    if not cards:
        return intro
    return ("[[#셀프 테스트]] · [[#암기 요약표]] · [[#학습 지도]] · [[#페이지별 인덱스]]\n\n"
            "## 셀프 테스트\n\n" + "\n\n".join(cards) +
            "\n\n## 암기 요약표\n\n| 용어 · 검색어 | 핵심 답 | 구별 기준 | 근거 |\n"
            "| --- | --- | --- | --- |\n" + "\n".join(rows) + "\n\n" + intro)


def register(src, doc, pdf, note, key):
    lines = [s.strip() for s in sys.stdin.buffer.read().decode("utf-8-sig").splitlines() if s.strip()]
    if len(lines) < len(doc) + 1:
        raise ValueError(f"개요와 {len(doc)}개 페이지 설명이 필요합니다.")
    overview, entries = lines[:-len(doc)], lines[-len(doc):]
    if any(re.match(r"^\d+\s*\|", line) for line in overview):
        raise ValueError("개요와 페이지 설명의 경계를 확인하세요.")
    guide = study_sections(overview, pdf, len(doc))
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
    pdf.parent.mkdir(exist_ok=True)
    if not pdf.exists():
        with src.open("rb") as original, pdf.open("xb") as target:
            shutil.copyfileobj(original, target)
    if digest(pdf) != key:
        raise ValueError("원본이 변경되어 등록을 중단했습니다.")
    with note.open("x", encoding="utf-8") as f:
        f.write(body)
    print(note)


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
