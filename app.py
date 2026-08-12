#!/usr/bin/env python3
"""Ghostty Theme Selector.

로컬 웹페이지에서 Ghostty 테마들을 터미널 미리보기로 둘러보고,
클릭 한 번으로 Ghostty config에 적용하는 도구.

사용법:
    python3 app.py                # http://127.0.0.1:8765 에서 실행 + 브라우저 자동 오픈
    python3 app.py --port 9000    # 포트 변경
    python3 app.py --no-open      # 브라우저 자동 오픈 끄기
    python3 app.py --config PATH  # 적용 대상 config 파일 경로 지정

의존성 없음 (Python 3 표준 라이브러리만 사용).
"""

import argparse
import json
import re
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# 테마 탐색 경로. 앞쪽이 우선순위가 높다 (같은 이름이면 사용자 테마가 내장 테마를 가린다).
THEME_DIRS = [
    Path.home() / ".config" / "ghostty" / "themes",
    Path("/Applications/Ghostty.app/Contents/Resources/ghostty/themes"),
    Path("/usr/share/ghostty/themes"),
]

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "ghostty" / "config"

COLOR_KEYS = {
    "background",
    "foreground",
    "cursor-color",
    "cursor-text",
    "selection-background",
    "selection-foreground",
}

THEME_LINE_RE = re.compile(r"^\s*theme\s*=(.*)$")


def normalize_color(value: str) -> str:
    """Ghostty 테마의 색상 표기를 CSS에서 쓸 수 있는 형태로 정규화한다."""
    value = value.strip().strip('"').strip("'")
    if re.fullmatch(r"[0-9a-fA-F]{6}", value):
        return "#" + value.lower()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value.lower()
    if re.fullmatch(r"#?[0-9a-fA-F]{3}", value):
        v = value.lstrip("#")
        return "#" + "".join(ch * 2 for ch in v).lower()
    return value


def parse_theme_file(path: Path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    palette = {}
    colors = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if key == "palette":
            idx, sep2, col = value.partition("=")
            if not sep2:
                continue
            try:
                i = int(idx.strip())
            except ValueError:
                continue
            if 0 <= i < 16:
                palette[i] = normalize_color(col)
        elif key in COLOR_KEYS:
            colors[key] = normalize_color(value)

    if not palette and not colors:
        return None
    return {"palette": {str(k): v for k, v in sorted(palette.items())}, **colors}


def load_themes():
    themes = []
    seen = set()
    for d in THEME_DIRS:
        if not d.is_dir():
            continue
        for path in sorted(d.iterdir()):
            if not path.is_file() or path.name.startswith("."):
                continue
            name = path.name
            if name in seen:
                continue
            parsed = parse_theme_file(path)
            if parsed is None:
                continue
            seen.add(name)
            themes.append({"name": name, "source": str(d), **parsed})
    themes.sort(key=lambda t: t["name"].lower())
    return themes


def read_current_theme(config_path: Path):
    """config에서 현재 theme 값을 읽는다. 같은 키가 여러 번 나오면 마지막 값이 이긴다."""
    try:
        text = config_path.read_text(encoding="utf-8")
    except OSError:
        return None
    current = None
    for line in text.splitlines():
        m = THEME_LINE_RE.match(line)
        if m:
            current = m.group(1).strip()
    return current or None


def apply_theme(config_path: Path, name: str):
    """config의 theme 라인을 교체한다. 없으면 끝에 추가. 기존 파일은 .bak으로 백업."""
    if config_path.exists():
        shutil.copy2(config_path, config_path.with_name(config_path.name + ".bak"))
        text = config_path.read_text(encoding="utf-8")
    else:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        text = ""

    lines = text.splitlines()
    new_line = f"theme = {name}"
    out = []
    replaced = False
    for line in lines:
        if THEME_LINE_RE.match(line):
            if not replaced:
                out.append(new_line)
                replaced = True
            # 중복된 theme 라인은 제거 (Ghostty는 마지막 값을 쓰므로 남겨두면 덮어써진다)
            continue
        out.append(line)
    if not replaced:
        if out and out[-1].strip():
            out.append("")
        out.append(new_line)

    config_path.write_text("\n".join(out) + "\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "GhosttyThemeSelector/1.0"
    themes = []
    theme_names = set()
    config_path = DEFAULT_CONFIG_PATH

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                html = (ROOT / "index.html").read_bytes()
            except OSError:
                self._send(500, {"error": "index.html not found"})
                return
            self._send(200, html, "text/html; charset=utf-8")
        elif path == "/api/themes":
            self._send(200, {
                "themes": self.themes,
                "current": read_current_theme(self.config_path),
                "config_path": str(self.config_path),
            })
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/api/apply":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "invalid JSON"})
            return

        name = payload.get("theme")
        # config 파일에 임의 문자열이 주입되지 않도록, 실제 존재하는 테마 이름만 허용한다.
        if not isinstance(name, str) or name not in self.theme_names:
            self._send(400, {"error": f"unknown theme: {name!r}"})
            return

        try:
            apply_theme(self.config_path, name)
        except OSError as e:
            self._send(500, {"error": str(e)})
            return
        self._send(200, {"ok": True, "theme": name, "config_path": str(self.config_path)})

    def log_message(self, fmt, *args):
        pass  # 요청 로그는 조용히


def main():
    ap = argparse.ArgumentParser(description="Ghostty theme selector web UI")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH,
                    help=f"적용 대상 Ghostty config 경로 (기본: {DEFAULT_CONFIG_PATH})")
    ap.add_argument("--no-open", action="store_true", help="브라우저 자동 오픈 끄기")
    args = ap.parse_args()

    Handler.themes = load_themes()
    Handler.theme_names = {t["name"] for t in Handler.themes}
    Handler.config_path = args.config.expanduser()

    if not Handler.themes:
        print("테마를 찾지 못했습니다. Ghostty가 설치되어 있는지 확인하세요.")
        print("탐색 경로:", *[f"  {d}" for d in THEME_DIRS], sep="\n")
        return 1

    url = f"http://127.0.0.1:{args.port}"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"✅ 테마 {len(Handler.themes)}개 로드됨")
    print(f"🎨 Ghostty Theme Selector: {url}")
    print(f"📝 적용 대상 config: {Handler.config_path}")
    print("   (테마 적용 후 Ghostty에서 ⌘⇧, 를 눌러 설정을 리로드하세요. 종료: Ctrl+C)")

    if not args.no_open:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n종료합니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
