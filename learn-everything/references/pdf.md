# PDF 등록과 조회

경로는 설치된 스킬 폴더 기준이다. Python 3.10 이상을 사용한다. PDF용 가상환경은 `~/.codex/venvs/learn-everything`을 우선 확인한다. Windows는 그 아래 `Scripts/python.exe`, macOS와 Linux는 `bin/python`이다. 다른 환경에 두 패키지가 설치돼 있으면 그 환경도 사용할 수 있다. 다음 명령의 python은 해당 실행 파일이다.

## 등록 여부 확인

```text
python -X utf8 scripts/pdf.py lookup "원본.pdf"
python -X utf8 scripts/pdf.py info "원본.pdf"
```

lookup은 파일 내용으로 기존 자료를 찾는다. 결과가 경로면 개요와 페이지 인덱스만 먼저 읽고 관련 부분을 검색한다. 파일명이 바뀌어도 기존 노트를 사용한다. 확인만 요청했거나 보관함이 없으면 lookup과 register를 생략한다.

PDF 도구가 없으면 이미 사용 가능한 로컬 PDF 열람 도구를 활용한다. 설치가 필요하면 다음과 같이 스킬 밖의 전용 가상환경을 사용한다. 시스템 Python 설정은 바꾸지 않는다.

```text
python -m venv <가상환경경로>
<가상환경의 Python> -m pip install -r requirements.txt
```

## 첫 등록

1. info로 총 쪽수와 텍스트가 없는 페이지를 확인한다. 목차, 학습 목표와 필요한 구간만 text로 확인한다. 빈 텍스트는 빈 페이지의 증거가 아니다.
2. view로 1, 10, 19쪽 등에서 시작해 마지막 페이지까지 묶음으로 확인한다. 번호는 PDF 첫 장부터 1로 센다. 큰 문서는 단원별로 나누어 진행하고 누락된 구간을 기록한다.
3. 표의 행·열, 축, 단위, 캡션이나 작은 글자가 핵심이면 해당 쪽을 크게 본다. 모호하면 ‘판독 보류’로 남긴다. 그림을 보고 작성한 설명과 내장 텍스트를 구분한다.
4. 각 쪽에서 검색할 수 있도록 주요 용어와 그림의 의미를 한 줄로 정리한다. 실제로 전체를 훑기 전에는 완료 처리하지 않는다.

```text
python -X utf8 scripts/pdf.py text "원본.pdf" --first 1 --count 3
python -X utf8 scripts/pdf.py view "원본.pdf" --first 1 --count 9 --width 360
python -X utf8 scripts/pdf.py view "원본.pdf" --first 7 --count 1 --width 1600
```

view는 JPEG를 메모리에서 만들어 Base64로 반환한다. 원시 문자열을 대화에 출력하지 않는다. functions.exec에서는 tools.exec_command의 max_output_tokens를 충분히 크게 지정하고 성공한 결과만 `image("data:image/jpeg;base64," + result.output.trim())`로 표시한다. 출력이 잘리면 한 번에 보는 쪽수나 너비를 줄인다. 이미지 도구가 없으면 확인하지 못한 범위를 알린다. 단순 텍스트 추출만으로 그림을 해석하지 않는다.

## 저장

UTF-8 표준 입력 앞부분에 조교가 작성한 학습 지도를 넣는다. 마지막에는 아래 형식으로 각 쪽을 한 줄씩 빠짐없이 작성한다. 페이지별 상태는 개요 확인, 정밀 확인, 판독 보류 중 선택한다.

```text
- 핵심 질문과 학습 목표
- 선수 개념 → 주요 단원별 범위와 추천 순서
- 기본 사실과 가정의 구분
- 원리를 도출하는 과정과 근거 쪽수
- 적용 조건과 한계
@card|1|용어와 검색어|답을 숨긴 질문|핵심 답|구별 기준
@card|2|용어와 검색어|다른 질문|핵심 답|-
1|개요 확인 · 주제와 핵심 용어
2|정밀 확인 · 그림이나 표의 의미와 핵심 근거
```

암기할 사실마다 학습 지도와 첫 쪽 설명 사이에 `@card` 행을 넣는다. 각 필드는 한 줄로 쓰고 구분자 이외에는 세로줄을 쓰지 않는다. 쪽수는 근거가 있는 PDF의 실제 번호다. 구별 기준이 없으면 마지막 필드에 `-`를 쓴다. 카드 한 줄에서 정답이 접힌 질문과 검색용 표의 한 행이 함께 생성된다. 판독 보류 항목이나 근거가 없는 정보로 카드를 채우지 않는다.

PowerShell에서는 본문을 작은따옴표 here-string으로 $index에 담는다.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$index | & $py -X utf8 scripts/pdf.py register $pdf
```

$py는 가상환경의 Python 경로, $pdf는 원본 경로다. macOS와 Linux에서는 같은 내용을 따옴표로 보호한 here-document로 전달한다. lookup과 register는 필요하면 끝에 `--vault "보관함 경로"`를 붙인다. 등록 결과는 보관함의 학습 자료 폴더에 원본 PDF와 같은 이름의 Markdown 한 개다. PDF에 포함된 텍스트는 도구가 자동으로 추가한다. 페이지 링크와 등록 결과를 확인한다.

## 다음 수업

조회 요청이면 먼저 암기 요약표의 검색어를 찾고, 복습이면 셀프 테스트에서 해당 질문을 찾는다. 없으면 학습 지도와 페이지별 인덱스, 해당 쪽의 텍스트 순으로 범위를 넓힌다. 세부 그림을 근거로 질문하거나 설명할 때 view로 해당 원본을 다시 확인한다. 맥락이 끊기면 앞뒤 쪽 또는 참조된 도표로 범위를 넓힌다. 축소판과 확대본은 저장하지 않는다.
