# 👻 Ghostty Theme Selector

[Ghostty](https://ghostty.org) 테마를 로컬 웹페이지에서 한눈에 미리보고, 클릭 한 번으로 config에 적용하는 도구입니다.

Ghostty에 내장된 400여 개 테마를 매번 이름만 보고 골라 적용해보는 게 귀찮아서 만들었습니다.
각 테마마다 실제 터미널처럼 생긴 미리보기 카드에 **16색 ANSI 팔레트 전체 + 배경/전경/커서/선택 영역 색**을 모두 표시합니다.

![screenshot](screenshot.png)

## 기능

- 🎨 Ghostty 내장 테마 + 사용자 커스텀 테마(`~/.config/ghostty/themes`) 전부 자동 탐색
- 🖥️ 테마별 터미널 미리보기 — ANSI 16색 팔레트, 배경/전경, 커서(깜빡임), 선택 영역까지 전부 표시
- 🔍 이름 검색 (`/` 키로 검색창 포커스) + 다크/라이트 필터
- ⭐ 현재 적용된 테마 하이라이트, 뱃지 클릭으로 해당 카드로 스크롤
- ✅ "적용" 버튼 클릭 → `~/.config/ghostty/config`의 `theme` 라인을 자동 교체
- 🛟 적용 전 기존 config를 `config.bak`으로 자동 백업

## 사용법

```bash
python3 app.py
```

실행하면 `http://127.0.0.1:8765`가 브라우저에서 자동으로 열립니다.
마음에 드는 테마의 **적용** 버튼을 누른 뒤, Ghostty에서 <kbd>⌘</kbd><kbd>⇧</kbd><kbd>,</kbd> (설정 리로드)를 누르면 즉시 반영됩니다.

### 옵션

```bash
python3 app.py --port 9000       # 포트 변경 (기본: 8765)
python3 app.py --no-open         # 브라우저 자동 오픈 끄기
python3 app.py --config PATH     # 적용 대상 config 경로 지정 (기본: ~/.config/ghostty/config)
```

## 요구사항

- macOS (Linux는 `/usr/share/ghostty/themes` 경로도 탐색하므로 대체로 동작합니다)
- Ghostty 설치
- Python 3.7+ — **외부 의존성 없음**, 표준 라이브러리만 사용

## 동작 방식

- `app.py`가 아래 경로에서 테마 파일을 읽어 파싱합니다 (같은 이름이면 앞쪽이 우선):
  1. `~/.config/ghostty/themes` (사용자 커스텀)
  2. `/Applications/Ghostty.app/Contents/Resources/ghostty/themes` (macOS 내장)
  3. `/usr/share/ghostty/themes` (Linux 내장)
- "적용"을 누르면 config의 기존 `theme = ...` 라인을 새 값으로 교체하고, 없으면 맨 끝에 추가합니다. 나머지 설정은 건드리지 않습니다.
- 서버는 `127.0.0.1`에만 바인딩되며, 실제 존재하는 테마 이름만 적용을 허용합니다.
