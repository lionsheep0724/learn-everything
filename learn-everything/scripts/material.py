"""Index text and timed transcripts and search review tables across formats."""
import argparse
from pathlib import Path
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
from notes import vault_root
from study_source import archive, check_note, preserve, save_pair, study_sections

TEXT = {".txt", ".md", ".markdown"}
SUBS = {".vtt", ".srt"}
STAMP = re.compile(r"^(?:(\d+):)?([0-5]\d):([0-5]\d)(?:[.,](\d{1,3}))?$")


def milliseconds(stamp):
    match = STAMP.fullmatch(stamp)
    if not match:
        raise ValueError(f"잘못된 자막 시각 {stamp}")
    h, m, s, fraction = match.groups("0")
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(fraction.ljust(3, "0"))


def read_slides(source):
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError as err:
        raise ValueError("PPTX 분석에는 requirements-slides.txt 설치가 필요합니다.") from err

    def parts(shapes):
        for shape in shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from parts(shape.shapes)
            elif shape.has_table:
                for row in shape.table.rows:
                    yield " | ".join(cell.text for cell in row.cells)
            elif shape.has_text_frame:
                yield shape.text.strip()
            else:
                yield "[그림·차트 등 원본 확인 필요]"

    slides = []
    for i, slide in enumerate(Presentation(str(source)).slides, 1):
        lines = list(parts(slide.shapes))
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame
            if notes is not None and notes.text.strip():
                lines.append("[발표자 노트] " + notes.text.strip())
        text = "\n".join(filter(None, lines))
        slides.append((f"슬라이드 {i}", text or "[본문 텍스트 없음 · 원본 확인 필요]"))
    if not slides:
        raise ValueError("슬라이드가 없습니다.")
    return slides


def read_segments(source, encoding):
    if source.suffix.lower() == ".pptx":
        return read_slides(source)
    raw = source.read_text(encoding=encoding).lstrip("\ufeff").strip()
    if not raw:
        raise ValueError("빈 자료입니다.")
    if source.suffix.lower() in TEXT:
        return [(f"문단 {i}", part.strip()) for i, part in
                enumerate(re.split(r"\n[ \t]*\n+", raw), 1) if part.strip()]
    if source.suffix.lower() not in SUBS:
        raise ValueError("자막은 SRT/VTT, 전사문은 TXT/MD를 사용하세요.")
    segments = []
    for block in re.split(r"\n[ \t]*\n+", raw):
        lines = block.strip().splitlines()
        if not lines or lines[0].startswith(("NOTE ", "STYLE", "REGION", "WEBVTT")):
            continue
        if "-->" not in lines[0]:
            lines = lines[1:]
        if not lines or "-->" not in lines[0]:
            raise ValueError("자막 구간 형식을 확인하세요.")
        start, end = (s.strip() for s in lines[0].split("-->", 1))
        if not end or milliseconds(start) >= milliseconds(end.split()[0]):
            raise ValueError("자막 종료 시각을 확인하세요.")
        content = " ".join(lines[1:]).strip()
        if content:
            segments.append((start.replace(",", "."), content))
    if not segments:
        raise ValueError("읽을 수 있는 자막 구간이 없습니다.")
    return segments


def register(args, sections, original, note, key, subtitle):
    lines = [s.strip() for s in sys.stdin.buffer.read().decode("utf-8-sig").splitlines() if s.strip()]
    manual = [s.split("|", 2) for s in lines if s.startswith("@segment|")]
    if manual:
        if sections or any(len(x) != 3 or not x[1].strip() or not x[2].strip() for x in manual):
            raise ValueError("직접 확인한 구간은 자동 추출과 분리해 @segment|위치|내용 형식으로 입력하세요.")
        sections = [(x[1].strip().replace("#", " ").replace("]", " ").replace("[", " "), x[2])
                    for x in manual]
        lines = [s for s in lines if not s.startswith("@segment|")]
    if not sections:
        raise ValueError("원본은 보존했습니다. 확인한 구간이나 전사문을 추가한 뒤 등록하세요.")
    labels = [f"구간 {i} · {label}" for i, (label, _) in enumerate(sections, 1)]
    links = [f"[[#{label}|{label}]]" for label in labels]
    guide = study_sections(lines, links, "구간별 인덱스")
    origin = f"[[학습 자료/{original.name}|원본 자료]]"
    if subtitle:
        origin += f" · [[학습 자료/{subtitle.name}|자막·전사 원본]]"
    body = [f"---\ntags: [learning-source]\nsha256: '{key}'\n---",
            "# " + original.stem.rsplit(" - ", 1)[0],
            origin, guide, "## 구간별 인덱스"]
    for title, (_, text) in zip(labels, sections):
        literal = "\n".join("    " + line for line in text.splitlines())
        body.append(f"### {title}\n\n{literal}")
    save_pair(args.file, original, note, key, "\n\n".join(body) + "\n")


def normalized(s):
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def search(vault, query, limit):
    folder = vault / "학습 자료"
    if folder.resolve().parent != vault or not normalized(query):
        raise ValueError("자료 경로와 검색어를 확인하세요.")
    hits = 0
    for path in sorted(folder.glob("*.md")):
        if path.is_symlink():
            continue
        with path.open(encoding="utf-8-sig", errors="replace") as f:
            if f.readline().strip() != "---":
                continue
            for line in f:
                if line.strip() == "---":
                    break
            inside = False
            for row in f:
                if row.startswith("## "):
                    if inside:
                        break
                    inside = row.strip() == "## 암기 요약표"
                elif inside and row.startswith("| ") and not row.startswith(("| ---", "| 용어 · 검색어")):
                    if normalized(query) in normalized(row):
                        print(path.name, row.strip())
                        hits += 1
                        if hits >= limit:
                            return
    if not hits:
        print("암기 요약표 일치 없음. 자료 인덱스와 원문을 검색하세요.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("archive", "read", "lookup", "register", "find", "check"))
    parser.add_argument("source", help="자료 경로 또는 find 검색어")
    parser.add_argument("--vault", type=Path)
    parser.add_argument("--transcript", type=Path)
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.first < 1 or args.count < 1:
            raise ValueError("구간 번호와 개수는 1 이상이어야 합니다.")
        if args.action == "find":
            return search(vault_root(args.vault), args.source, args.count)
        args.file = Path(args.source)
        ext = args.file.suffix.lower()
        if not args.file.is_file():
            raise ValueError("자료 파일을 확인하세요.")
        subtitle = None
        if args.action != "read":
            vault = vault_root(args.vault)
            original, note, key = archive(args.file, vault)
            if args.action == "check":
                check_note(note)
                print(note)
                return
            if args.action in ("archive", "register"):
                preserve(args.file, original, key)
                print(original)
                if args.transcript:
                    subtitle, _, subkey = archive(args.transcript, vault)
                    preserve(args.transcript, subtitle, subkey)
                    print(subtitle)
                if args.action == "archive":
                    return
            if note.exists() or args.action == "lookup":
                if args.action == "register":
                    check_note(note)
                    print("기존 노트 유지")
                print(note if note.exists() else "미등록")
                return
        data = args.transcript or args.file
        sections = read_segments(data, args.encoding) if data.suffix.lower() in TEXT | SUBS | {".pptx"} else []
        if args.action == "read":
            if not sections:
                raise ValueError("이 형식은 직접 판독하거나 --transcript로 자막·전사문을 지정하세요.")
            print(f"총 {len(sections)}구간")
            for i, (label, text) in enumerate(sections[args.first-1:args.first-1+args.count], args.first):
                print(f"{i} | {label} | {text}")
        else:
            register(args, sections, original, note, key, subtitle)
    except (OSError, ValueError, LookupError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
