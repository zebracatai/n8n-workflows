"""Runs an n8n workflow from workflows/ in a throwaway n8n container against tests/stub_api.py, and checks what it asked
the API to do. Needs Docker; it is not part of CI.

    python tests/n8n_e2e.py rss-to-video [--image docker.n8n.io/n8nio/n8n:3.5.8]
    python tests/n8n_e2e.py prompt-to-youtube-short

The copy that runs differs from the shipped file in these ways only:
- the API host is the stub on localhost, and the Zebracat nodes send the stub key as a plain X-API-KEY header (the
  n8n CLI cannot import a stored credential into a fresh instance);
- for the RSS workflow, a Webhook trigger starts the run, because Data Tables only work in a running n8n server
  (`n8n start`), not in `n8n execute`. The Shorts workflow is started through its own form, page by page, the way a
  browser does it;
- the Shorts form's Basic Auth is turned off, for the same reason;
- Settings points at the stub's feed and polls every second;
- maxUsd is set per scenario.
Each scenario starts a fresh n8n server with an empty database and removes the container at the end.
"""

import argparse
import copy
import json
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from stub_api import serve  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.zebracat.ai/api/v1/public"
WORKFLOW_ID = "zebracatE2eTest1"
HOOK = "zebracat-e2e"


def variant(slug, base, settings, webhook=True):
    workflow = json.loads((ROOT / "workflows" / slug / "workflow.json").read_text())
    workflow = copy.deepcopy(workflow)
    workflow["id"] = WORKFLOW_ID
    for node in workflow["nodes"]:
        params = node["parameters"]
        if node["type"] == "n8n-nodes-base.httpRequest" and params.get("url", "").startswith("=" + API):
            params["url"] = "=" + base + "/api/v1/public" + params["url"][len("=" + API) :]
            params["authentication"] = "none"
            params.pop("genericAuthType", None)
            headers = params.setdefault("headerParameters", {"parameters": []})["parameters"]
            headers.append({"name": "X-API-KEY", "value": "sk-test"})
            params["sendHeaders"] = True
        if node["type"] == "n8n-nodes-base.formTrigger":
            params["authentication"] = "none"
        if node["name"] == "Settings":
            for field in params["assignments"]["assignments"]:
                if field["name"] in settings:
                    field["value"] = settings[field["name"]]
    if not webhook:
        return workflow
    workflow["nodes"].append(
        {
            "parameters": {
                "httpMethod": "GET",
                "path": HOOK,
                "responseMode": "lastNode",
                "responseData": "noData",
                "options": {},
            },
            "id": str(uuid.uuid4()),
            "name": "Test webhook",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "position": [-700, 700],
            "webhookId": str(uuid.uuid4()),
        }
    )
    workflow["connections"]["Test webhook"] = {"main": [[{"node": "Settings", "type": "main", "index": 0}]]}
    return workflow


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def open_trigger(url, timeout, register_within=60):
    """Opens a trigger's URL. n8n reports itself healthy before it has registered the triggers, and answers 404 until
    then without starting a run, so a 404 is asked again."""
    deadline = time.time() + register_within
    while True:
        try:
            return urllib.request.urlopen(url, timeout=timeout)
        except urllib.error.HTTPError as error:
            if error.code != 404 or time.time() >= deadline:
                raise
            error.close()
            time.sleep(1)


class N8n:
    """A throwaway n8n server in Docker, used as a context manager so the container is always removed."""

    def __init__(self, image, work, workflow):
        self.image, self.work, self.workflow = image, work, workflow
        self.port, self.broker_port = free_port(), free_port()
        self.name = f"zebracat-e2e-{uuid.uuid4().hex[:8]}"
        (work / "data").mkdir()
        (work / "data").chmod(0o777)

    def docker(self, *args, detach=False):
        command = [
            "docker",
            "run",
            "--network",
            "host",
            "-e",
            "N8N_DIAGNOSTICS_ENABLED=false",
            "-e",
            f"N8N_PORT={self.port}",
            "-e",
            f"N8N_RUNNERS_BROKER_PORT={self.broker_port}",
            "-v",
            f"{self.work / 'data'}:/home/node/.n8n",
            "-v",
            f"{self.work}:/w:ro",
            "--entrypoint",
            "n8n",
        ]
        command[2:2] = ["-d", "--name", self.name] if detach else ["--rm"]
        done = subprocess.run([*command, self.image, *args], capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"n8n {args[0]} failed:\n{(done.stdout + done.stderr)[-2000:]}")

    def __enter__(self):
        (self.work / "workflow.json").write_text(json.dumps(self.workflow))
        self.docker("import:workflow", "--input=/w/workflow.json")
        self.docker("publish:workflow", f"--id={WORKFLOW_ID}")
        self.docker("start", detach=True)
        deadline = time.time() + 180
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/healthz", timeout=5) as answer:
                    if answer.status == 200:
                        time.sleep(3)
                        return self
            except (urllib.error.URLError, ConnectionError, OSError):
                time.sleep(2)
        logs = self.logs()
        self.__exit__()  # Python skips it when __enter__ raises
        raise SystemExit("n8n did not start: " + logs)

    def __exit__(self, *exc):
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)

    def logs(self):
        done = subprocess.run(["docker", "logs", "--tail", "40", self.name], capture_output=True, text=True)
        return done.stdout + done.stderr

    def rows(self, key="item_key"):
        """The rows of every Data Table in this instance, keyed by `key`, read straight from n8n's database."""
        db = sqlite3.connect(self.work / "data" / "database.sqlite")
        db.row_factory = sqlite3.Row
        tables = [
            name
            for (name,) in db.execute("select name from sqlite_master where type = 'table'")
            if name.startswith("data_table_user_")
        ]
        found = {}
        for table in tables:
            for row in db.execute(f'select * from "{table}"'):
                found[row[key]] = dict(row)
        db.close()
        return found

    def execute(self):
        """One run of the workflow; (finished without an error, detail)."""
        try:
            with open_trigger(f"http://127.0.0.1:{self.port}/webhook/{HOOK}", timeout=600) as answer:
                return answer.status == 200, ""
        except urllib.error.HTTPError as error:
            return False, f"HTTP {error.code}: {error.read()[:400]!r} | {self.logs()[-1200:]}"


def count(state, method, suffix):
    return sum(1 for c in state.calls if c["method"] == method and c["path"].endswith(suffix))


def rss_scenarios(image):
    results = []

    def check(label, ok, detail=""):
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + label + (f"  ({detail})" if detail else ""), flush=True)

    def plans_and_generates(state):
        return count(state, "POST", "/api/v1/public/videos"), count(state, "POST", "/generate")

    def tally(state):
        plans, generates = plans_and_generates(state)
        return f"plans {plans}, generates {generates}"

    # 1. The default maxUsd 0: the newest article is planned and priced as a sample, nothing is generated.
    server, state = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    settings = {"feedUrl": base + "/feed.xml", "pollSeconds": 1}
    with tempfile.TemporaryDirectory() as tmp, N8n(image, Path(tmp), variant("rss-to-video", base, settings)) as n8n:
        ok, detail = n8n.execute()
        check("maxUsd 0: the run finishes", ok, detail)
        check(
            "maxUsd 0: one plan (the newest article), no Generate",
            plans_and_generates(state) == (1, 0),
            tally(state),
        )
        check("maxUsd 0: the price was read", count(state, "GET", "/quote") == 1)
        statuses = sorted(row["status"] for row in n8n.rows().values())
        check(
            "maxUsd 0: the older article is skipped, the newest waits for review",
            statuses == ["needs_review", "skipped"],
            str(statuses),
        )
        ok, detail = n8n.execute()
        check(
            "maxUsd 0, run 2: nothing new is planned or generated",
            ok and plans_and_generates(state) == (1, 0),
            detail or tally(state),
        )
    server.shutdown()

    # 2. The doc's acceptance test with a budget: run twice, add an article, run again.
    server, state = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    settings = {"feedUrl": base + "/feed.xml", "pollSeconds": 1, "maxUsd": 2}
    with tempfile.TemporaryDirectory() as tmp, N8n(image, Path(tmp), variant("rss-to-video", base, settings)) as n8n:
        ok, detail = n8n.execute()
        check("run 1 finishes", ok, detail)
        check(
            "run 1: one plan and one Generate, for the newest article only",
            plans_and_generates(state) == (1, 1),
            tally(state),
        )
        check(
            "run 1: the plan was made from the article link",
            any(
                c["body"]
                and c["body"].get("input_kind") == "url"
                and c["body"].get("brief") == "https://blog.example.com/marketing-mistakes"
                for c in state.calls
                if c["method"] == "POST"
            ),
        )
        ok, detail = n8n.execute()
        check(
            "run 2 (same feed): no new plan, no new Generate",
            ok and plans_and_generates(state) == (1, 1),
            detail or tally(state),
        )
        state.feed.append(
            ("How solar panels work", "https://blog.example.com/solar?utm_source=rss", "Fri, 12 Dec 2026 09:00:00 GMT")
        )
        ok, detail = n8n.execute()
        check(
            "run 3 (one new article): exactly one more plan and one more Generate",
            ok and plans_and_generates(state) == (2, 2),
            detail or tally(state),
        )
        ok, detail = n8n.execute()
        check(
            "run 4: nothing to do",
            ok and plans_and_generates(state) == (2, 2),
            detail or tally(state),
        )
        rows = n8n.rows()
        done = [row for row in rows.values() if row["status"] == "done"]
        check(
            "both generated articles are saved as done with their video link",
            len(done) == 2 and all(row["video_url"] and row["task_id"] for row in done),
            str({key.split("|")[1]: row["status"] for key, row in rows.items()}),
        )
        check("no video file was downloaded (the RSS workflow keeps the link)", count(state, "GET", "/video.mp4") == 0)
    server.shutdown()
    return all(results)


def multipart(values):
    """A multipart/form-data body, the way the n8n form page posts it: one part per field, named field-<index>."""
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in values.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n')
    parts.append(f"--{boundary}--\r\n")
    return "".join(parts).encode(), f"multipart/form-data; boundary={boundary}"


class FormRun:
    """One person filling in the Shorts form: the first page, then each page the run shows, then the last page."""

    def __init__(self, port):
        self.base, self.waiting = f"http://127.0.0.1:{port}", None

    @staticmethod
    def _token(page):
        _, found, rest = page.partition("const authToken = '")
        return rest.partition("'")[0] if found else ""

    def _post(self, url, values, page):
        body, kind = multipart(values)
        request = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": kind})
        token = self._token(page)
        if token:
            request.add_header("x-auth-token", token)
        with urllib.request.urlopen(request, timeout=60) as answer:
            return answer.read().decode()

    def _get(self, url):
        with urllib.request.urlopen(url, timeout=60) as answer:
            return answer.read().decode()

    def _status_url(self):
        head, _, query = self.waiting.partition("?")
        return f"{head}/n8n-execution-status?{query}"

    def start(self, values):
        with open_trigger(self.base + "/form/zebracat-youtube-short", timeout=60) as answer:
            page = answer.read().decode()
        answer = json.loads(self._post(self.base + "/form/zebracat-youtube-short", values, page))
        self.waiting = answer["formWaitingUrl"].replace("http://localhost:", "http://127.0.0.1:")
        return self.next_page()

    def next_page(self, timeout=120):
        """Waits until the run shows another page or finishes; returns (kind, html) with kind 'page' or 'end'."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            status = self._get(self._status_url()).strip()
            if status == "form-waiting":
                # A completion page also waits for the browser to fetch it; only a page that asks something has a form.
                page = self._get(self.waiting)
                return ("page" if "id='n8n-form'" in page else "end"), page
            if status == "success":
                return "end", self._get(self.waiting)
            if status in ("error", "crashed", "canceled", "null"):
                return status, ""
            time.sleep(1)
        return "timeout", ""

    def submit(self, values, page):
        self._post(self.waiting, values, page)
        return self.next_page()


def shorts_scenarios(image):
    results = []

    def check(label, ok, detail=""):
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + label + (f"  ({detail})" if detail else ""), flush=True)

    def generates(state):
        return count(state, "POST", "/generate")

    first_page = {
        "field-0": "Three facts about octopuses",
        "field-1": "english",
        "field-2": "30",
        "field-3": "AI video",
    }
    voice_page = {"field-0": "Ava (United Kingdom, female)", "field-1": "Natural (Realistic)"}

    def price_page(run):
        """Fills in the first two pages; returns the page that follows them."""
        kind, page = run.start(first_page)
        if kind != "page" or "Voice" not in page:
            return "no voice page", page
        return run.submit(voice_page, page)

    # 1. The default maxUsd 0: the plan is priced and the form ends with the price; nothing is generated.
    server, state = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    with (
        tempfile.TemporaryDirectory() as tmp,
        N8n(image, Path(tmp), variant("prompt-to-youtube-short", base, {"pollSeconds": 1}, webhook=False)) as n8n,
    ):
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        check(
            "maxUsd 0: the form ends with the price and a note, without an approval page",
            kind == "end" and "Not generated" in page and "set maxUsd" in page,
            kind,
        )
        check(
            "maxUsd 0: one plan, no Generate",
            (count(state, "POST", "/api/v1/public/videos"), generates(state)) == (1, 0),
        )
        plan = next(c["body"] for c in state.calls if c["method"] == "POST" and c["path"].endswith("/videos"))
        check(
            "the plan asks for a faceless vertical Short with the picked voice, style and footage",
            plan["options"].get("audio_mode") == "narration"
            and plan["options"].get("aspect") == "vertical"
            and plan.get("voice_id") == "zc_gv_ava"
            and plan.get("style_id") == 283
            and plan["options"].get("media_type") == "ai_video"
            and plan.get("auto_generate") is False,
            json.dumps(plan),
        )
        check(
            "maxUsd 0: the request is saved as needs_review",
            [row["status"] for row in n8n.rows("request_id").values()] == ["needs_review"],
        )
    server.shutdown()

    # 2. A budget, publishing off: declining the price spends nothing; approving it ends on a playable preview.
    server, state = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    settings = {"pollSeconds": 1, "maxUsd": 2}
    with (
        tempfile.TemporaryDirectory() as tmp,
        N8n(image, Path(tmp), variant("prompt-to-youtube-short", base, settings, webhook=False)) as n8n,
    ):
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        check(
            "the price page shows the exact price before anything is spent",
            kind == "page" and "$1.50" in page and "Generate it" in page,
            kind,
        )
        kind, page = run.submit({"field-1": json.dumps(["Do not generate"])}, page)
        check(
            "declining the price: no Generate, and the form says nothing was spent",
            kind == "end" and generates(state) == 0 and "nothing was generated or spent" in page,
            kind,
        )
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        kind, page = run.submit({"field-1": json.dumps(["Generate it"])}, page)
        check("approving the price: exactly one Generate", generates(state) == 1, f"generates {generates(state)}")
        check(
            "the last page plays the finished Short and says it is a draft",
            kind == "end" and "<video" in page and "/files/video.mp4" in page and "Nothing was posted" in page,
            kind,
        )
        statuses = sorted(row["status"] for row in n8n.rows("request_id").values())
        check("the requests are saved as declined and draft", statuses == ["declined", "draft"], str(statuses))
    server.shutdown()

    # 3. Publishing on: the post page shows channel, privacy, time and zone; only an explicit yes posts, once.
    server, state = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    settings = {"pollSeconds": 1, "maxUsd": 2, "allowPublishing": True}
    with (
        tempfile.TemporaryDirectory() as tmp,
        N8n(image, Path(tmp), variant("prompt-to-youtube-short", base, settings, webhook=False)) as n8n,
    ):
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        kind, page = run.submit({"field-1": json.dumps(["Generate it"])}, page)
        check(
            "the post page shows the video, channel, privacy, time and time zone",
            kind == "page"
            and "<video" in page
            and "Example Channel" in page
            and "private" in page
            and "Time:" in page
            and "Publish to Example Channel as private" in page,
            kind,
        )
        kind, page = run.submit(
            {
                "field-1": "Octopuses",
                "field-2": "Three facts about octopuses",
                "field-3": json.dumps(["Keep it as a draft"]),
            },
            page,
        )
        check(
            "declining the post: nothing is posted and the Short stays a draft",
            kind == "end" and not state.posts and "Saved as a draft" in page,
            kind,
        )
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        kind, page = run.submit({"field-1": json.dumps(["Generate it"])}, page)
        kind, page = run.submit(
            {
                "field-1": "Octopuses",
                "field-2": "Three facts about octopuses #shorts",
                "field-3": json.dumps(["Publish to Example Channel as private"]),
            },
            page,
        )
        post = state.posts[0] if state.posts else {}
        check(
            "approving the post: one private YouTube post with the title and caption from the page",
            len(state.posts) == 1
            and post.get("platforms") == ["youtube"]
            and post.get("title") == "Octopuses"
            and post.get("caption") == "Three facts about octopuses #shorts"
            and post.get("platform_options") == {"youtube": {"privacy_status": "private"}}
            and "schedule_time" not in post,
            json.dumps(post),
        )
        check("the last page says it was sent", kind == "end" and "Sent to YouTube" in page, kind)
        rows = list(n8n.rows("request_id").values())
        sent = [row for row in rows if row["status"] == "post_sent"]
        check(
            "the post is recorded with its scheduling ID, post ID and URL",
            len(sent) == 1
            and sent[0]["scheduling_id"] == "901"
            and sent[0]["post_id"] == "yt-901"
            and sent[0]["post_url"].endswith("yt-901"),
            str(rows),
        )
        state.youtube_connected = False
        run = FormRun(n8n.port)
        kind, page = price_page(run)
        kind, page = run.submit({"field-1": json.dumps(["Generate it"])}, page)
        check(
            "no YouTube connected: no post page, the Short stays a draft",
            kind == "end" and len(state.posts) == 1 and "No YouTube channel is connected" in page,
            kind,
        )
    server.shutdown()
    return all(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("slug", choices=["rss-to-video", "prompt-to-youtube-short"])
    parser.add_argument("--image", default="docker.n8n.io/n8nio/n8n:3.5.8")
    args = parser.parse_args()
    scenarios = {"rss-to-video": rss_scenarios, "prompt-to-youtube-short": shorts_scenarios}[args.slug]
    return 0 if scenarios(args.image) else 1


if __name__ == "__main__":
    sys.exit(main())
