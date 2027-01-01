import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

import n8n_e2e


@pytest.fixture
def trigger():
    """A server that answers the statuses in `answers` in turn, the last one again and again."""
    answers, asked = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(answers.pop(0) if len(answers) > 1 else answers[0])
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield SimpleNamespace(port=server.server_port, answers=answers, asked=asked)
    server.shutdown()
    server.server_close()


@pytest.fixture
def docker(monkeypatch):
    """Every docker command the script runs, without running it."""
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(n8n_e2e.subprocess, "run", run)
    monkeypatch.setattr(n8n_e2e.time, "sleep", lambda seconds: None)
    return commands


def test_a_run_waits_until_n8n_has_registered_the_trigger(tmp_path, docker, trigger):
    trigger.answers += [404, 404, 200]
    n8n = n8n_e2e.N8n("n8n", tmp_path, {})
    n8n.port = trigger.port
    assert n8n.execute() == (True, "")
    assert len(trigger.asked) == 3


def test_a_trigger_that_is_never_registered_or_fails_is_reported(docker, trigger):
    url = f"http://127.0.0.1:{trigger.port}/webhook/x"
    trigger.answers += [404]
    with pytest.raises(urllib.error.HTTPError, match="404"):
        n8n_e2e.open_trigger(url, timeout=5, register_within=0)
    trigger.answers[:] = [500]
    trigger.asked.clear()
    with pytest.raises(urllib.error.HTTPError, match="500"):
        n8n_e2e.open_trigger(url, timeout=5)
    assert len(trigger.asked) == 1  # a run that failed is not started again


def test_two_servers_share_no_port(tmp_path, docker):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        n8n_e2e.N8n("n8n", tmp_path / name, {}).docker("start")
    ports = [part for command in docker for part in command if part.startswith("N8N_") and "PORT=" in part]
    assert len({part.partition("=")[2] for part in ports}) == 4


def test_a_server_that_does_not_start_is_removed(tmp_path, docker, monkeypatch):
    clock = iter(range(0, 100_000, 100))
    monkeypatch.setattr(n8n_e2e.time, "time", lambda: next(clock))
    n8n = n8n_e2e.N8n("n8n", tmp_path, {})
    with pytest.raises(SystemExit, match="n8n did not start"):
        n8n.__enter__()
    assert docker[-1] == ["docker", "rm", "-f", n8n.name]
