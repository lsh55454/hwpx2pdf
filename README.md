# hwp-pdf

HWP/HWPX 파일을 PDF로 일괄 변환하는 Python CLI 도구입니다.  
LibreOffice headless를 변환 엔진으로 사용하여 레이아웃을 최대한 보존합니다.

## 요구사항

- Python 3.12+
- LibreOffice 7+

## 설치

```bash
# 1. LibreOffice 설치 (최초 1회)
sudo apt install libreoffice libreoffice-h2orestart  # HWPX 지원 포함

# 2. 가상환경 생성 및 의존성 설치
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. 환경변수 설정 (선택)
cp .env.example .env
# .env 파일을 편집하여 원하는 기본값 지정
```

## 사용법

```bash
source .venv/bin/activate

# 단일 파일 변환
python convert.py report.hwp

# 폴더 전체 일괄 변환 (하위 폴더 포함)
python convert.py ./input

# 출력 폴더 지정
python convert.py ./input -o ./output

# 변환 전 파일 목록 확인 (변환 안 함)
python convert.py ./input --list

# 파일당 타임아웃 변경 (기본 60초)
python convert.py ./input --timeout 120
```

## 옵션

| 옵션 | 설명 | 기본값 |
|------|------|--------|
| `input` | 변환할 파일 또는 폴더 경로 | (필수) |
| `-o`, `--output` | PDF 저장 폴더 | `./output` |
| `--list` | 대상 파일 목록만 출력 (변환 안 함) | - |
| `--timeout` | 파일 1개당 최대 처리 시간(초) | `60` |
| `-j`, `--jobs` | 병렬 처리 워커 수 | `1` |

## 동작 방식

```
input/*.hwp, *.hwpx
       │
       ▼
LibreOffice --headless --convert-to pdf
       │
       ▼
output/*.pdf
```

- 서로 다른 하위 폴더에 동일한 파일명이 있을 경우 `_2`, `_3` 접미사를 붙입니다. 병렬 실행(`-j`) 시에도 Lock으로 보호되어 덮어쓰기가 발생하지 않습니다.
- 변환에 실패한 파일은 모든 작업 완료 후 이유와 함께 출력됩니다.

## 한계

- LibreOffice의 HWP 필터가 완벽하지 않아 일부 복잡한 표·수식·특수 폰트는 깨질 수 있습니다.
- 한컴 전용 폰트가 시스템에 없으면 대체 폰트로 렌더링됩니다.

## 라이선스

이 프로젝트의 코드는 MIT 라이선스입니다.

LibreOffice는 별도 설치가 필요한 외부 도구이며 MPL 2.0 / LGPL v3으로 배포됩니다.  
본 코드는 LibreOffice를 subprocess로 호출할 뿐 링크하지 않으므로, LibreOffice의 라이선스 의무가 이 코드에 전파되지 않습니다.
