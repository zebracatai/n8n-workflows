import copy
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SHEETS = ROOT / "workflows" / "google-sheets-to-drive"
SHIPPED = sorted(path for path in (ROOT / "workflows").iterdir() if path.is_dir())

spec = importlib.util.spec_from_file_location("validate_workflows", ROOT / "scripts" / "validate_workflows.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)


def node_named(workflow, name):
    return next(n for n in workflow["nodes"] if n["name"] == name)


def with_credential(w):
    node_named(w, "Plan the video")["credentials"] = {"httpHeaderAuth": {"id": "7", "name": "Zebracat"}}


def with_key_in_header(w):
    node_named(w, "Plan the video")["parameters"]["headerParameters"]["parameters"].append(
        {"name": "X-API-KEY", "value": "sk-live-0123456789"}
    )


def with_legacy_route(w):
    node_named(w, "Plan the video")["parameters"]["url"] = "=https://api.zebracat.ai/api/v1/public/video/idea"


def with_key_sent_to_download_host(w):
    node_named(w, "Download the video")["parameters"].update(
        authentication="genericCredentialType", genericAuthType="httpHeaderAuth"
    )


def with_duplicate_name(w):
    node_named(w, "Result: failed")["name"] = "Result: done"


def with_dangling_connection(w):
    w["connections"]["Settings"]["main"][0].append({"node": "Removed node", "type": "main", "index": 0})


def with_long_section_note(w):
    note = next(n for n in w["nodes"] if n["type"] == "n8n-nodes-base.stickyNote" and n["name"] != "Start here")
    note["parameters"]["content"] += " word" * 60


def without_setup_heading(w):
    node_named(w, "Start here")["parameters"]["content"] = node_named(w, "Start here")["parameters"]["content"].replace(
        "### Setup", "Setup"
    )


def with_node_left_of_overview(w):
    node_named(w, "Settings")["position"] = [-5000, 0]


BREAKS = {
    "active": (lambda w: w.update(active=True), "must ship inactive"),
    "pinned data": (lambda w: w.update(pinData={"Read the sheet": [{"json": {"ID": "001"}}]}), "pinData"),
    "saved credential": (with_credential, "saved credential"),
    "key in a field": (with_key_in_header, "looks like a credential"),
    "legacy route": (with_legacy_route, "legacy route /video/idea"),
    "key to another host": (with_key_sent_to_download_host, "sends a credential"),
    "duplicate name": (with_duplicate_name, "is used twice"),
    "dangling connection": (with_dangling_connection, "which is not a node"),
    "long section note": (with_long_section_note, "under 50 words"),
    "no setup heading": (without_setup_heading, "'### Setup'"),
    "overview not top-left": (with_node_left_of_overview, "top-left"),
}


@pytest.mark.parametrize("folder", SHIPPED, ids=lambda path: path.name)
def test_the_shipped_workflows_pass(folder):
    assert validate.check_workflow(folder) == []


@pytest.mark.parametrize("folder", SHIPPED, ids=lambda path: path.name)
def test_the_shipped_workflows_spend_and_post_nothing_until_changed(folder):
    workflow = json.loads((folder / "workflow.json").read_text())
    metadata = json.loads((folder / "metadata.json").read_text())
    settings = {
        field["name"]: field["value"]
        for field in node_named(workflow, "Settings")["parameters"]["assignments"]["assignments"]
    }
    schedules = [n for n in workflow["nodes"] if n["type"] == "n8n-nodes-base.scheduleTrigger"]
    assert settings["maxUsd"] == 0
    assert settings.get("allowPublishing", False) is False
    assert settings.get("youtubePrivacy", "private") == "private"
    assert all(n.get("disabled") for n in schedules)
    assert metadata["automatic_publishing"] is False
    # A published form can start paid videos, so it ships asking for a username and password.
    forms = [n for n in workflow["nodes"] if n["type"] == "n8n-nodes-base.formTrigger"]
    assert all(n["parameters"].get("authentication") == "basicAuth" for n in forms)


@pytest.mark.parametrize("label", BREAKS)
def test_a_broken_workflow_fails(tmp_path, label):
    change, expected = BREAKS[label]
    folder = tmp_path / SHEETS.name
    shutil.copytree(SHEETS, folder)
    workflow = copy.deepcopy(json.loads((SHEETS / "workflow.json").read_text()))
    change(workflow)
    (folder / "workflow.json").write_text(json.dumps(workflow))
    problems = validate.check_workflow(folder)
    assert any(expected in p for p in problems), problems


def test_a_missing_readme_fails(tmp_path):
    folder = tmp_path / SHEETS.name
    shutil.copytree(SHEETS, folder)
    (folder / "README.md").unlink()
    assert validate.check_workflow(folder) == ["README.md is missing"]
