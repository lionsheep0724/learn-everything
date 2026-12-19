# 환경 설정과 검증

모든 명령은 설치된 이 스킬의 루트에서 실행한다. 현재 프로젝트와 스킬 폴더를 구분한다. 설치 직후라면 새로 설치한 폴더의 SKILL.md와 이 문서를 직접 읽어 같은 요청 안에서 설정을 마친다.

## 1. 필요한 기능 확인

- OS와 셸, 실제 실행 가능한 Python 버전, 옵시디언 보관함 후보, 현재 대화의 시각화·영상 도구를 확인한다. 도구가 없거나 설치 권한이 제한되어도 대화식 학습은 계속한다.
- 전체 설정 또는 PDF 학습 요청이면 아래 전용 환경과 PDF 도구까지 준비한다. 텍스트 저장과 복습에는 Python 표준 라이브러리로 충분하다. 질문만 하는 수업에 패키지를 설치하지 않는다.
- Windows에서는 전용 환경의 Python, `py -3`, `python`을, macOS·Linux에서는 전용 환경의 Python과 `python3`을 확인한다. 실제로 실행하여 `-c "import sys; print(sys.executable, sys.version); assert sys.version_info >= (3, 10)"`을 통과한 경로를 사용한다.
- Python이 필요한데 호환 버전이 없으면 사용할 수 있는 공식 배포판이나 OS 패키지 관리자로 사용자 범위 설치를 진행한다. 설치 권한이 필요한 경우에만 환경의 승인 절차를 따른다. 시스템 기본 Python을 교체하지 않는다. 설치가 막히면 실패한 단계와 가능한 기능을 알린다.

## 2. PDF 의존성 준비

CODEX_HOME이 지정되면 그 아래, 아니면 사용자 홈의 `.codex` 아래 `venvs/learn-everything`을 사용한다. 이미 존재하면 먼저 아래 검증을 실행한다. 버전이 requirements.txt 범위 안이고 검증을 통과하면 네트워크나 설치 명령 없이 재사용한다. 손상된 환경이나 관련 없는 기존 폴더를 삭제하지 않는다. 필요한 경우 새 경로를 선택하고 사용한 경로를 알려 준다.

아래 예시에서 기본 Python은 1단계에서 확인한 명령으로 바꾼다. 환경이 없을 때만 venv를 만들고, 패키지가 없거나 버전 범위를 벗어날 때만 해당 가상환경의 pip로 requirements.txt를 설치한다. 전역 설치, 강제 재설치, 일괄 업그레이드는 피한다.

Windows PowerShell

```powershell
$base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$venv = Join-Path $base 'venvs/learn-everything'
$py = Join-Path $venv 'Scripts/python.exe'
if (-not (Test-Path -LiteralPath $venv)) { python -m venv $venv }
& $py -m pip install -r requirements.txt
```

macOS와 Linux

```sh
venv="${CODEX_HOME:-$HOME/.codex}/venvs/learn-everything"
py="$venv/bin/python"
if [ ! -e "$venv" ]; then python3 -m venv "$venv"; fi
"$py" -m pip install -r requirements.txt
```

검증과 이후 자료 처리에는 같은 실행 파일을 사용한다. 아래 python 자리에 PowerShell은 `& $py`, POSIX 셸은 `"$py"`를 넣는다.

```text
python -m pip check
python -c "import pypdfium2, PIL.Image; from importlib.metadata import version; print(version('pypdfium2'), version('Pillow'))"
python -X utf8 scripts/pdf.py --help
```

출력된 버전을 requirements.txt와 대조한다. 사용자가 제공한 PDF가 있으면 info와 view로 한 쪽을 렌더링하고 결과를 확인한다. 파일이 없으면 패키지 로딩까지 확인했다고 구분한다. 패키지 누락만으로 OCR이나 음성 인식 도구를 추가하지 않는다.

## 3. 옵시디언과 대화 화면

- 자료 보관을 요청했거나 연동을 준비할 때 다음 읽기 전용 명령으로 경로를 확인한다. 저장 동의와 별개로 테스트 노트를 실제 보관함에 만들지 않는다.

```text
python -B -X utf8 -c "import sys; sys.path.insert(0, 'scripts'); from notes import vault_root; print(vault_root())"
python -B -X utf8 scripts/material.py --help
python -B -X utf8 scripts/notes.py --help
```

- 사용자가 지정한 경로가 있으면 `vault_root()` 대신 `vault_root(sys.argv[1])`을 호출하고 경로를 인자로 전달한다. 이후 같은 경로를 --vault로 전달한다. 지정이 없으면 LEARN_EVERYTHING_VAULT, 데스크톱 앱에 등록된 단일 보관함 순으로 찾는다. 여러 개면 저장 전 대상만 묻는다. 없으면 연동을 보류한다. 실제 저장 요청 때 파일을 다시 읽어 확인한다.
- 현재 호스트가 제공한 대화 내 시각화 지침과 전용 경로, 영상 분석 기능을 확인한다. 스킬 목록만으로 동작을 보장하지 않는다. 사용자의 화면, 대화 모드, 기본 설정은 그대로 둔다.
- 설정 요청에는 준비된 기능, 미확인 또는 사용할 수 없는 기능과 이유만 간단히 알려 준다. 수업 요청이면 필요한 제약만 알리고 수업을 이어간다.
