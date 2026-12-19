"""Create separate Obsidian study notes and list due topics. Python 3.9+."""
import argparse
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import sys

def vault_root(explicit=None):
    """Resolve a user selection or the only vault known to desktop Obsidian."""
    choice = explicit or os.getenv("LEARN_EVERYTHING_VAULT")
    if choice:
        root = Path(choice).expanduser().resolve()
    else:
        if sys.platform == "win32":
            config = Path(os.getenv("APPDATA") or Path.home() / "AppData/Roaming")
        elif sys.platform == "darwin":
            config = Path.home() / "Library/Application Support"
        else:
            config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
        settings = config / "obsidian" / "obsidian.json"
        vaults = {}
        if settings.is_file():
            vaults = json.loads(settings.read_text(encoding="utf-8-sig")).get("vaults", {})
        if len(vaults) != 1:
            raise ValueError("저장할 보관함을 --vault 또는 LEARN_EVERYTHING_VAULT로 지정하세요.")
        root = Path(next(iter(vaults.values()))["path"]).resolve()
    if not (root / ".obsidian").is_dir():
        raise ValueError("옵시디언 보관함 경로를 확인하세요.")
    return root


def save(folder, args):
    topic = args.topic.strip()
    if args.body == Path("-"):
        body = sys.stdin.buffer.read().decode("utf-8-sig").replace("\r\n", "\n").strip()
    else:
        body = args.body.read_text(encoding="utf-8-sig").strip()
    if not topic or not body or not 1 <= args.days <= 36500:
        raise ValueError("주제, 본문, 복습 간격(1~36500일)을 확인하세요.")
    now = datetime.now()
    review = now.date() + timedelta(days=args.days)
    title = re.sub(r'[\\/:*?"<>|#\[\]^\x00-\x1f]', '_', topic)[:52].rstrip(". ")
    name = f"LE {now:%Y%m%d-%H%M%S-%f} {title}"
    content = (
        "---\ntags: [learn-everything]\n"
        f"topic: {json.dumps(topic, ensure_ascii=False)}\n"
        f"studied: {now.date()}\nreview: {review}\n---\n\n"
        f"# {title}\n\n{body}\n"
    )
    folder.mkdir(exist_ok=True)
    path = folder / (name + ".md")
    with path.open("x", encoding="utf-8") as out:
        out.write(content)
    print(path)


def due(folder):
    latest = {}
    for path in sorted(folder.glob("LE *.md"), reverse=True):
        if path.is_symlink():
            continue
        try:
            with path.open(encoding="utf-8-sig") as note:
                if note.readline().strip() != "---":
                    continue
                fields = {}
                for line in note:
                    if line.strip() == "---":
                        break
                    key, _, value = line.partition(":")
                    fields[key] = value.strip()
            raw = fields["topic"]
            topic = json.loads(raw) if raw.startswith('"') else raw
            latest.setdefault(topic, (date.fromisoformat(fields["review"]), path))
        except (KeyError, ValueError, OSError) as error:
            print(f"기록 확인 필요 {path} ({error})")
    for review, path in sorted(latest.values()):
        if review <= date.today():
            print(review, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path)
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("due")
    add = commands.add_parser("save")
    add.add_argument("topic")
    add.add_argument("--body", required=True, type=Path)
    add.add_argument("--days", required=True, type=int)
    args = parser.parse_args()
    try:
        vault = vault_root(args.vault)
        folder = vault / "학습 기록"
        if folder.resolve().parent != vault:
            parser.error("학습 기록 경로를 확인하세요.")
        if args.command == "save":
            save(folder, args)
        else:
            due(folder)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
