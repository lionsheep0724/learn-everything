"""Shared source storage and retrieval practice for Obsidian."""
import hashlib
import re
import shutil


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def archive(src, vault):
    folder = vault / "학습 자료"
    if folder.resolve().parent != vault:
        raise ValueError("학습 자료 경로를 확인하세요.")
    key = digest(src)
    stem = re.sub(r'[\\/:*?"<>|#\[\]^\x00-\x1f]', "_", src.stem)[:60].strip(" .") or "Source"
    suffix = " - " + key[:16]
    name = stem + suffix
    ext = src.suffix.lower()
    for candidate in sorted(folder.iterdir()) if folder.is_dir() else ():
        if (candidate.suffix.lower() == ext and candidate.stem.endswith(suffix)
                and not candidate.is_symlink() and candidate.is_file() and digest(candidate) == key):
            name = candidate.stem
            break
    original = folder / (name + ext)
    note = folder / (name + (".index.md" if ext == ".md" else ".md"))
    if original.is_symlink() or note.is_symlink() or (original.exists() and digest(original) != key):
        raise ValueError("기존 자료와 경로 충돌")
    if note.exists() and not original.exists():
        raise ValueError("인덱스에 연결된 원본이 없습니다. 기존 노트를 확인하세요.")
    return original, note, key


def study_sections(overview, sources, index_title):
    """Build two views of the same source-backed facts without extra files."""
    guide, cards, rows = [], [], []
    seen = set()
    for line in overview:
        if not line.startswith("@card|"):
            guide.append(line)
            continue
        parts = [field.strip() for field in line.split("|")]
        if len(parts) != 6 or not all(parts) or not parts[1].isdecimal():
            raise ValueError("카드 형식은 @card|위치|검색어|질문|답|구별 기준 입니다.")
        _, page, term, question, answer, distinction = parts
        if not 1 <= int(page) <= len(sources):
            raise ValueError(f"카드 근거 위치 범위 오류 ({page})")
        normalized = " ".join(question.casefold().split())
        if normalized in seen:
            raise ValueError(f"중복 질문 ({question})")
        seen.add(normalized)
        link = sources[int(page) - 1]
        hint = "" if distinction == "-" else f"\n> **구별 기준**　{distinction}"
        cards.append(f"**{len(cards)+1}. {question}**\n\n> [!check]- 정답 확인\n"
                     f"> {answer}{hint}\n> \n> {link}")
        table_link = link.replace("|", r"\|")
        rows.append(f"| {term} | {answer} | {distinction} | {table_link} |")
    if not guide:
        raise ValueError("학습 지도 내용이 필요합니다.")
    intro = "## 학습 지도\n\n" + "\n".join(guide)
    if not cards:
        raise ValueError("셀프 테스트와 암기 요약표에 근거가 있는 @card가 필요합니다. 판독 전에는 archive만 사용하세요.")
    return ("[[#셀프 테스트]] · [[#암기 요약표]] · [[#학습 지도]] · [[#" + index_title + "]]\n\n"
            "## 셀프 테스트\n\n" + "\n\n".join(cards) +
            "\n\n## 암기 요약표\n\n| 용어 · 검색어 | 핵심 답 | 구별 기준 | 근거 |\n"
            "| --- | --- | --- | --- |\n" + "\n".join(rows) + "\n\n" + intro)


def check_note(note):
    """Check generated sections without counting headings in the source text."""
    if not note.is_file():
        raise ValueError(f"자료 노트 미등록 · {note}")
    found = set()
    section = ""
    with note.open(encoding="utf-8-sig") as content:
        for line in content:
            if line.startswith("## "):
                section = line[3:].strip()
            elif section == "학습 지도" and line.strip() and not line.startswith("    "):
                found.add(section)
            elif section == "셀프 테스트" and line.startswith("> [!check]-"):
                found.add(section)
            elif (section == "암기 요약표" and line.startswith("| ")
                  and not line.startswith(("| ---", "| 용어 · 검색어")) and line.count("|") >= 5):
                found.add(section)
            if len(found) == 3:
                return
    missing = [name for name in ("학습 지도", "암기 요약표", "셀프 테스트") if name not in found]
    raise ValueError(f"{note} · 누락 또는 형식 확인 필요 · {', '.join(missing)}")


def preserve(src, original, key):
    original.parent.mkdir(exist_ok=True)
    if original.exists():
        return
    with src.open("rb") as incoming, original.open("xb") as target:
        shutil.copyfileobj(incoming, target)
    if digest(original) != key:
        raise ValueError("복사본 검증 실패. 원본을 확인하세요.")


def save_pair(src, original, note, key, body):
    preserve(src, original, key)
    with note.open("x", encoding="utf-8") as f:
        f.write(body)
    check_note(note)
    print(note)
