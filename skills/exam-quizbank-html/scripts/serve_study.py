#!/usr/bin/env python3
"""이 컴퓨터에서 문제은행을 열고 완료한 풀이를 .study에 저장한다."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from secrets import compare_digest, token_hex

from study_history import fingerprint, prepare, save_history


def open_study_server(workspace, html_path, port):
    html = html_path.read_text(encoding="utf-8")
    if '<script id="bank" type="application/json">' not in html or "study-session" not in html:
        raise ValueError("자동 저장을 지원하는 문제은행 HTML을 생성해 주세요.")
    token = token_hex(24)
    workspace_id = fingerprint(str(workspace.resolve()))
    tag = f'<meta name="study-session" content="{token}" data-workspace="{workspace_id}">'
    page = html.replace("</head>", tag + "\n</head>", 1).encode("utf-8")

    class StudyHandler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def local_host(self):
            return f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if self.headers.get("Host") != self.local_host():
                self.send_error(403)
            elif self.path != "/":
                self.send_error(404)
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame-Options", "DENY")
                self.end_headers()
                self.wfile.write(page)

        def do_POST(self):
            if self.path != "/attempts":
                self.send_error(404)
                return
            origin = f"http://{self.local_host()}"
            if (self.headers.get("Host") != self.local_host()
                    or self.headers.get("Origin") != origin
                    or not compare_digest(self.headers.get("X-Study-Token", "").encode(), token.encode())):
                self.send_error(403)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_error(415)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024 * 1024:
                    self.send_error(413)
                    return
                report = json.loads(self.rfile.read(size))
                prepared = prepare(report)
                save_history(workspace, prepared)
            except (ValueError, RecursionError):
                self.send_error(400)
                return
            except OSError as exc:
                self.log_error("풀이 저장 실패 (%s)", exc)
                self.send_error(500)
                return
            self.send_response(204)
            self.end_headers()

    return ThreadingHTTPServer(("127.0.0.1", port), StudyHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="학습 작업 폴더")
    parser.add_argument("html", type=Path, help="문제은행 HTML 경로")
    parser.add_argument("--port", type=int, default=8765, help="로컬 포트 (0이면 자동 선택)")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("학습 작업 폴더가 있어야 합니다.")
    if not 0 <= args.port <= 65535:
        parser.error("포트는 0부터 65535까지 지정할 수 있습니다.")
    try:
        with open_study_server(args.workspace, args.html, args.port) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as exc:
        parser.exit(1, f"문제은행을 열 수 없습니다 ({exc}).\n")


if __name__ == "__main__":
    main()
