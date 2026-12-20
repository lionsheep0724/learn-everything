"""Transcribe a recording locally to a new UTF-8 SRT file."""
import argparse
from pathlib import Path


def stamp(ms):
    hours, rem = divmod(ms, 3600000)
    minutes, rem = divmod(rem, 60000)
    seconds, ms = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--language", help="ko, en, ... (default: detect)")
    parser.add_argument("--model", choices=("tiny", "base", "small", "medium"), default="small")
    args = parser.parse_args()
    if not args.audio.is_file() or args.output.suffix.lower() != ".srt" or args.output.exists():
        parser.error("녹음 파일과 새 .srt 출력 경로를 확인하세요.")
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(args.audio), language=args.language,
                                      vad_filter=False, condition_on_previous_text=False)
    cues = []
    for segment in segments:
        text = " ".join(segment.text.split())
        start, end = round(segment.start * 1000), round(segment.end * 1000)
        if text and end > start:
            cues.append(f"{len(cues)+1}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    if not cues:
        parser.error("인식된 발화가 없습니다. 녹음과 언어 설정을 확인하세요.")
    with args.output.open("x", encoding="utf-8") as out:
        out.write("\n".join(cues))
    print(f"{info.language} · {len(cues)}구간 · {args.output}")


if __name__ == "__main__":
    main()
