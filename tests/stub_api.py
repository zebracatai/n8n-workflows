"""A local stand-in for the Zebracat public API, so every example runs in CI without a key or a charge.

It answers the calls the quickstarts and the n8n workflows make, with bodies shaped like the real API's (see
tests/fixtures), and counts each call so a test can prove that Generate was or was not requested. Like the real API, a
repeated Idempotency-Key on POST /videos answers the first task again. GET /feed.xml serves a small RSS feed for the
RSS workflow; POST /__feed adds an article to it. The voice, style and scheduling calls answer what the YouTube Shorts
workflow reads; a post is recorded and never sent anywhere.

    python tests/stub_api.py --port 8765 [--usd 1.50] [--balance 20.0]
"""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

FIXTURES = Path(__file__).parent / "fixtures"
PREFIX = "/api/v1/public"
TASK_ID = "6f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f"
FEED_ITEMS = [
    ("Three morning habits", "https://blog.example.com/morning-habits", "Mon, 08 Dec 2026 09:00:00 GMT"),
    ("Five marketing mistakes", "https://blog.example.com/marketing-mistakes", "Wed, 10 Dec 2026 09:00:00 GMT"),
]
VOICES = [
    {"voice_id": "zc_gv_miles", "name": "Miles", "language": "english", "accent": "United States", "gender": "male"},
    {"voice_id": "zc_gv_ava", "name": "Ava", "language": "english", "accent": "United Kingdom", "gender": "female"},
]
STYLES = {"Animation": [{"id": 263, "name": "Ghibli Studio"}], "Realistic": [{"id": 283, "name": "Natural"}]}
# The smallest bytes a player recognises as MP4: an ftyp box. The examples check for it after the download.
MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


def fixture(name):
    return json.loads((FIXTURES / name).read_text())


class StubState:
    def __init__(self, usd, credits, balance):
        self.usd = usd
        self.credits = credits
        self.balance = balance
        self.tasks = {}  # task_id -> {"phase", "reads"}
        self.keys = {}  # Idempotency-Key -> task_id
        self.feed = list(FEED_ITEMS)
        self.calls = []
        self.youtube_connected = True
        self.posts = []
        self.lock = threading.Lock()

    @property
    def phase(self):
        """The first task's phase; the quickstart tests make one task."""
        return self.tasks.get(TASK_ID, {}).get("phase")

    def new_task(self, key):
        with self.lock:
            if key and key in self.keys:
                return self.keys[key], True
            task_id = TASK_ID if not self.tasks else f"{len(self.tasks):032x}"
            self.tasks[task_id] = {"phase": "planning", "reads": 0}
            if key:
                self.keys[key] = task_id
            return task_id, False

    def quote(self, basis):
        q = fixture("quote.json")
        q.update(
            usd=self.usd,
            credits=self.credits,
            basis=basis,
            available=self.balance,
            sufficient=self.usd is not None and float(self.usd) <= self.balance,
        )
        return q


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body=None, headers=None):
            raw = b"" if body is None else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(raw)

        def _body(self):
            length = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(length) or b"{}") if length else {}

        def _authorised(self):
            if self.headers.get("X-API-KEY", "").startswith("sk-"):
                return True
            self._send(401, fixture("error_401.json"))
            return False

        def _record(self, method, path, body=None):
            with state.lock:
                state.calls.append({"method": method, "path": path, "body": body})

        def _task(self, task_id):
            phase = state.tasks[task_id]["phase"]
            view = fixture("task_view.json")
            view.update(task_id=task_id, phase=phase)
            if phase == "planning":
                view.update(status="processing", poll_after_s=1)
            elif phase == "plan_ready":
                view.update(status="pending", poll_after_s=None)
            elif phase == "generating":
                view.update(status="processing", poll_after_s=1)
            elif phase == "completed":
                host = self.headers.get("Host")
                view.update(status="completed", poll_after_s=None, video_url=f"http://{host}/files/video.mp4")
            return view

        def _advance(self, task_id):
            # Each read moves a running video one step on, so a wait loop ends after one more poll.
            with state.lock:
                task = state.tasks[task_id]
                task["reads"] += 1
                if task["phase"] == "planning" and task["reads"] >= 2:
                    task["phase"] = "plan_ready"
                elif task["phase"] == "generating" and task["reads"] >= 2:
                    task["phase"] = "completed"

        def _video_route(self, path):
            """(task_id, sub-path) for /videos/{task_id}[/sub] of a known task, else (None, None)."""
            head = f"{PREFIX}/videos/"
            if not path.startswith(head):
                return None, None
            task_id, _, sub = path[len(head) :].partition("/")
            return (task_id, sub) if task_id in state.tasks else (None, None)

        def _feed(self):
            items = "".join(
                f"<item><title>{title}</title><link>{link}</link><guid>{link}</guid><pubDate>{date}</pubDate></item>"
                for title, link, date in state.feed
            )
            raw = (
                '<?xml version="1.0"?><rss version="2.0"><channel><title>Example blog</title>'
                f"<link>https://blog.example.com</link><description>Test feed</description>{items}</channel></rss>"
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/rss+xml")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/__calls":
                return self._send(200, state.calls)
            if path == "/feed.xml":
                return self._feed()
            if path == "/files/video.mp4":
                self._record("GET", path)
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(MP4_BYTES)))
                self.end_headers()
                self.wfile.write(MP4_BYTES)
                return None
            self._record("GET", path)
            if not self._authorised():
                return None
            if path == f"{PREFIX}/voices":
                return self._send(200, {"voices": VOICES, "total": len(VOICES), "next_cursor": None})
            if path == f"{PREFIX}/visual_styles":
                return self._send(200, STYLES)
            if path == f"{PREFIX}/scheduling/connected":
                youtube = {
                    "connected": state.youtube_connected,
                    "needs_reauth": False,
                    "needs_reconnect": False,
                    "is_valid": True,
                    "details": {"username": "Example Channel"} if state.youtube_connected else {},
                }
                return self._send(
                    200,
                    {
                        "success": True,
                        "connected_platforms": ["youtube"] if state.youtube_connected else [],
                        "platforms": {"youtube": youtube},
                    },
                )
            if path == f"{PREFIX}/account":
                account = fixture("account.json")
                account["api_dollar_balance"] = str(state.balance)
                return self._send(200, account)
            task_id, sub = self._video_route(path)
            if task_id and sub == "":
                self._advance(task_id)
                return self._send(200, self._task(task_id))
            if task_id and sub == "plan":
                return self._send(200, {**fixture("plan.json"), "task_id": task_id})
            if task_id and sub == "quote":
                return self._send(200, state.quote("plan"))
            if task_id and sub == "download":
                if state.tasks[task_id]["phase"] != "completed":
                    return self._send(409, fixture("error_409.json"))
                host = self.headers.get("Host")
                return self._send(
                    302, {"url": f"http://{host}/files/video.mp4"}, {"Location": f"http://{host}/files/video.mp4"}
                )
            return self._send(404, fixture("error_404.json"))

        def do_POST(self):
            path = urlsplit(self.path).path
            body = self._body()
            self._record("POST", path, body)
            if path == "/__feed":
                state.feed.append((body["title"], body["link"], body["date"]))
                return self._send(200, {"items": len(state.feed)})
            if not self._authorised():
                return None
            if path == f"{PREFIX}/videos":
                if body.get("dry_run"):
                    dry = fixture("dry_run.json")
                    dry["quote"] = state.quote("estimate")
                    return self._send(200, dry)
                task_id, replay = state.new_task(self.headers.get("Idempotency-Key"))
                answer = {**self._task(task_id), "status": "pending"}
                if replay:
                    answer["idempotent"] = True
                return self._send(202, answer)
            if path == f"{PREFIX}/scheduling/posts":
                if not body.get("caption"):
                    return self._send(400, {"success": False, "errors": {"caption": ["This field is required."]}})
                with state.lock:
                    state.posts.append(body)
                    scheduling_id = 900 + len(state.posts)
                result = {
                    "platform": "youtube",
                    "success": True,
                    "post_id": f"yt-{scheduling_id}",
                    "url": f"https://youtube.com/shorts/yt-{scheduling_id}",
                    "error": None,
                }
                return self._send(
                    200,
                    {
                        "success": True,
                        "scheduling_id": scheduling_id,
                        "results": [result],
                        "success_count": 1,
                        "failure_count": 0,
                        "message": "Posted",
                    },
                )
            task_id, sub = self._video_route(path)
            if task_id and sub == "generate":
                if body.get("dry_run"):
                    dry = fixture("dry_run.json")
                    dry["quote"] = state.quote("plan")
                    return self._send(200, dry)
                if not state.quote("plan")["sufficient"]:
                    return self._send(402, fixture("error_402.json"))
                with state.lock:
                    task = state.tasks[task_id]
                    if task["phase"] == "plan_ready":
                        task["phase"], task["reads"] = "generating", 0
                return self._send(202, self._task(task_id))
            return self._send(404, fixture("error_404.json"))

    return Handler


def serve(port=0, usd="1.50", credits=150, balance=20.0):
    """Start the stub on a background thread; returns (server, state). port=0 picks a free port."""
    state = StubState(usd, credits, balance)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--usd", default="1.50")
    parser.add_argument("--credits", type=float, default=150)
    parser.add_argument("--balance", type=float, default=20.0)
    args = parser.parse_args()
    srv, _ = serve(args.port, args.usd, args.credits, args.balance)
    print(f"Stub Zebracat API on http://127.0.0.1:{srv.server_address[1]}")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
