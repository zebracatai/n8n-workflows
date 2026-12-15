"""Checks every n8n workflow under workflows/ before it can be shared.

    python scripts/validate_workflows.py            # all of workflows/*/
    python scripts/validate_workflows.py workflows/google-sheets-to-drive

Each folder needs workflow.json, metadata.json and README.md. The workflow must import as it is and must not carry
anything private: it ships inactive, with no pinned data, no saved credential and no key in any field. Every call to
the Zebracat API goes to the public API with the Header Auth credential, never to a legacy route, and a node that
downloads from another host sends no credential.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_PREFIX = "https://api.zebracat.ai/api/v1/public/"
# The v1 creators the API marks deprecated; examples use POST /videos instead.
LEGACY_PATHS = [
    "/video/idea",
    "/video/blog",
    "/video/script",
    "/video/audio",
    "/video/agentic",
    "/video/status",
    "/latest_videos",
]
# Strings that only appear in a real credential: an API key, an OAuth token, a Google token.
SECRET_MARKERS = ["sk-live", "sk_live", "zoa_", "zor_", "ya29.", "Bearer "]
METADATA_FIELDS = [
    "name",
    "slug",
    "version",
    "category",
    "input",
    "output",
    "integrations",
    "requires_api_key",
    "automatic_publishing",
    "paid_generation",
    "tested_n8n_versions",
    "last_tested",
    "documentation_url",
    "n8n_template_url",
]
# n8n's sticky note guidelines for templates (docs.n8n.io/contribute/create-templates/sticky-note-guidelines).
OVERVIEW_HEADINGS = ["### How it works", "### Setup"]
OVERVIEW_WORDS = (100, 300)
SECTION_MAX_WORDS = 50
YELLOW = 1
TRIGGERS = {"n8n-nodes-base.manualTrigger", "n8n-nodes-base.scheduleTrigger", "n8n-nodes-base.formTrigger"}
STICKY = "n8n-nodes-base.stickyNote"


def strings(value):
    """Every string anywhere inside a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def check_notes(nodes):
    """One yellow overview note in the top-left corner with the guideline's headings; short section notes."""
    problems = []
    notes = [n for n in nodes if n.get("type") == STICKY]
    overview = [n for n in notes if n["name"] == "Start here"]
    if len(overview) != 1:
        return ["needs exactly one overview note named 'Start here'"]
    note = overview[0]
    content = note["parameters"].get("content", "")
    words = len(content.split())
    if note["parameters"].get("color", YELLOW) != YELLOW:
        problems.append("the overview note must be yellow")
    if not OVERVIEW_WORDS[0] <= words <= OVERVIEW_WORDS[1]:
        problems.append(f"the overview note has {words} words; n8n asks for {OVERVIEW_WORDS[0]} to {OVERVIEW_WORDS[1]}")
    for heading in OVERVIEW_HEADINGS:
        if heading not in content:
            problems.append(f"the overview note has no {heading!r} heading")
    x, y = note["position"]
    if any(n["position"][0] < x or n["position"][1] < y for n in nodes):
        problems.append("the overview note must be the top-left node")
    for other in notes:
        if other is not note and len(other["parameters"].get("content", "").split()) >= SECTION_MAX_WORDS:
            problems.append(f"{other['name']}: a section note must stay under {SECTION_MAX_WORDS} words")
    return problems


def check_workflow(folder):
    problems = []
    for name in ("workflow.json", "metadata.json", "README.md"):
        if not (folder / name).is_file():
            problems.append(f"{name} is missing")
    if problems:
        return problems

    workflow = json.loads((folder / "workflow.json").read_text())
    metadata = json.loads((folder / "metadata.json").read_text())

    for field in METADATA_FIELDS:
        if field not in metadata:
            problems.append(f"metadata.json: {field} is missing")
    if metadata.get("slug") != folder.name:
        problems.append(f"metadata.json: slug {metadata.get('slug')!r} is not the folder name {folder.name!r}")
    if metadata.get("name") and metadata["name"] not in workflow.get("name", ""):
        problems.append("metadata.json: name does not match the workflow's name")

    if workflow.get("active"):
        problems.append("the workflow is active; it must ship inactive")
    if workflow.get("pinData"):
        problems.append("pinData holds execution data; remove it")
    if workflow.get("staticData"):
        problems.append("staticData holds state from a run; remove it")

    nodes = workflow.get("nodes", [])
    names = [n["name"] for n in nodes]
    ids = [n.get("id") for n in nodes]
    for name in {n for n in names if names.count(n) > 1}:
        problems.append(f"node name {name!r} is used twice")
    if len(set(ids)) != len(ids):
        problems.append("two nodes share an id")

    problems.extend(check_notes(nodes))

    by_name = {n["name"]: n for n in nodes}
    inbound = set()
    for source, outputs in workflow.get("connections", {}).items():
        if source not in by_name:
            problems.append(f"a connection starts at {source!r}, which is not a node")
        for output in outputs.get("main", []):
            for target in output or []:
                if target["node"] not in by_name:
                    problems.append(f"{source!r} connects to {target['node']!r}, which is not a node")
                inbound.add(target["node"])

    for node in nodes:
        name, kind, params = node["name"], node.get("type", ""), node.get("parameters", {})
        if "typeVersion" not in node:
            problems.append(f"{name}: typeVersion is missing")
        if node.get("credentials"):
            problems.append(f"{name}: carries a saved credential; the user binds their own on import")
        if kind not in TRIGGERS and kind != STICKY and name not in inbound and not node.get("disabled"):
            problems.append(f"{name}: nothing connects to it")
        for text in strings(params):
            for marker in SECRET_MARKERS:
                if marker in text:
                    problems.append(f"{name}: a parameter contains {marker!r}, which looks like a credential")
        if kind == "n8n-nodes-base.httpRequest":
            url = params.get("url", "").lstrip("=")
            sends_key = params.get("authentication") not in (None, "none")
            if url.startswith(API_PREFIX):
                route = "/" + url[len(API_PREFIX) :]
                for legacy in LEGACY_PATHS:
                    if route == legacy or route.startswith(legacy + "/"):
                        problems.append(f"{name}: calls the legacy route {legacy}; use POST /videos")
                if params.get("genericAuthType") != "httpHeaderAuth" or not sends_key:
                    problems.append(f"{name}: a Zebracat API call must use the Header Auth credential")
            elif "zebracat.ai" in url and not url.startswith(API_PREFIX):
                problems.append(f"{name}: {url} is not the public API ({API_PREFIX})")
            elif sends_key:
                problems.append(f"{name}: sends a credential to {url or 'an unknown host'}")
    return problems


def main(argv):
    folders = [ROOT / arg for arg in argv] or sorted(p for p in (ROOT / "workflows").iterdir() if p.is_dir())
    failed = False
    for folder in folders:
        problems = check_workflow(folder)
        label = folder.relative_to(ROOT)
        if problems:
            failed = True
            for problem in problems:
                print(f"{label}: {problem}")
        else:
            print(f"{label}: ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
