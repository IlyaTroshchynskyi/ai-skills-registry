import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "mr-map-review"
PROJECT_URL = "https://gitlab.example.com/shop/orders"
MERGE_REQUEST = 7
TASK = 12
SECRET = "do-not-show-me"

FAKE_GLAB = f"""#!{sys.executable}
import json, os, sys
endpoint = sys.argv[-1]
with open(os.environ["GLAB_CALLS"], "a") as calls:
    calls.write(" ".join(sys.argv[1:]) + "\\n")
answers = json.load(open(os.environ["GLAB_ANSWERS"]))
if endpoint not in answers:
    print('{{"message":"404 Not found"}}')
    sys.exit("glab: 404 Not found (HTTP 404)")
print(json.dumps(answers[endpoint]))
"""


def run_git(folder: Path, *arguments: str) -> str:
    command = ["git", "-C", str(folder), "-c", "user.name=Dev", "-c", "user.email=dev@example.com",
               "-c", "commit.gpgsign=false", *arguments]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def write_files(folder: Path, files: dict[str, str | bytes]) -> None:
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())


def commit_all(folder: Path, message: str) -> str:
    run_git(folder, "add", "--all", "--force")
    run_git(folder, "commit", "--quiet", "--message", message)
    return run_git(folder, "rev-parse", "HEAD")


OLD_FILES = {
    "src/service.ts": "export function refund(order) {\n  sendLetter(order, \"📨📨\", true);\n}\n",
    "src/routes.ts": "".join(f"route {number}\n" for number in range(1, 81)),
    "src/old-name.ts": "".join(f"line {number}\n" for number in range(40)),
    "docs/gone.md": "Old rules\n",
    "app/[id]/page.tsx": "brackets old\n",
    "app/i/page.tsx": "decoy old\n",
    "package-lock.json": '{"version": 1}\n',
    ".env": "TOKEN=old\n",
    "logo.png": b"\x89PNG\x00\x01",
}
NEW_FILES = {
    "src/service.ts": "export function refund(order) {\n  if (order.notifiedAt) return;\n"
                      "  sendLetter(order, \"📨📨\", true);\n}\n",
    "src/new-name.ts": "".join(f"line {number}\n" for number in range(40)) + "one more\n",
    "src/big.ts": "".join(f"const row{number} = '</script><b>$& $1';\n" for number in range(300)),
    "app/[id]/page.tsx": "brackets new\n",
    "app/i/page.tsx": "decoy new\n",
    "docs/план работ.md": "Новые правила\n",
    "package-lock.json": '{"version": 2}\n',
    ".env": f"TOKEN={SECRET}\n",
    "logo.png": b"\x89PNG\x00\x02",
}
CHANGED_PATHS = [*NEW_FILES, "docs/gone.md"]


@dataclass
class Workspace:
    folder: Path
    base: str
    head: str
    answers: dict[str, object] = field(default_factory=dict)

    @property
    def project(self) -> Path:
        return self.folder / "project"

    @property
    def home(self) -> Path:
        return self.folder / "home"

    @property
    def pages(self) -> Path:
        return self.home / "walkthroughs"

    @property
    def calls(self) -> list[str]:
        return (self.folder / "calls.txt").read_text().splitlines()

    def run_script(self, name: str, *arguments: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        (self.folder / "answers.json").write_text(json.dumps(self.answers))
        environment = os.environ | {
            "HOME": str(self.home),
            "PATH": f"{self.folder / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "GLAB_ANSWERS": str(self.folder / "answers.json"),
            "GLAB_CALLS": str(self.folder / "calls.txt"),
        }
        command = [sys.executable, "-I", str(SKILL_DIR / "scripts" / name), *arguments]
        return subprocess.run(command, cwd=cwd or self.project, env=environment, capture_output=True, text=True,
                              timeout=60)

    def collect(self, target: str = str(MERGE_REQUEST)) -> Path:
        finished = self.run_script("collect_change.py", target)
        assert finished.returncode == 0, finished.stderr
        return Path(finished.stdout.split("Folder: ")[1].splitlines()[0])

    def build(self, folder: Path, code_map: dict) -> subprocess.CompletedProcess[str]:
        (folder / "source" / "map.json").write_text(json.dumps(code_map))
        return self.run_script("build_page.py", str(folder))


def build_workspace(folder: Path) -> Workspace:
    author, server = folder / "author", folder / "server.git"
    for path in (author, folder / "home", folder / "bin"):
        path.mkdir()
    glab = folder / "bin" / "glab"
    glab.write_text(FAKE_GLAB)
    glab.chmod(0o755)
    run_git(author, "init", "--quiet", "--initial-branch=master")
    write_files(author, OLD_FILES)
    base = commit_all(author, "First version")
    run_git(folder, "clone", "--quiet", "--bare", str(author), str(server))
    run_git(server, "config", "uploadpack.allowAnySHA1InWant", "true")
    run_git(folder, "clone", "--quiet", str(server), str(folder / "project"))
    for name in ("src/old-name.ts", "docs/gone.md"):
        (author / name).unlink()
    write_files(author, NEW_FILES)
    head = commit_all(author, "Send one letter\n\nThe letter went out twice.")
    run_git(author, "push", "--quiet", str(server), f"HEAD:refs/merge-requests/{MERGE_REQUEST}/head")
    answers = {
        "projects/:id": {"path_with_namespace": "shop/orders", "web_url": PROJECT_URL},
        f"projects/:id/merge_requests/{MERGE_REQUEST}": {
            "iid": MERGE_REQUEST, "title": "Send one letter", "state": "opened",
            "web_url": f"{PROJECT_URL}/-/merge_requests/{MERGE_REQUEST}",
            "description": f"Related to #{TASK}\n\nSame idea as #99.",
            "diff_refs": {"base_sha": base, "head_sha": head, "start_sha": base},
        },
        f"projects/:id/issues/{TASK}": {
            "iid": TASK, "title": "Two letters for one refund", "state": "opened",
            "web_url": f"{PROJECT_URL}/-/issues/{TASK}", "description": "Send one letter and log the repeat.",
        },
        f"projects/:id/repository/commits/{head}": {"id": head},
        f"projects/:id/repository/commits/{head[:8]}": {"id": head},
        f"projects/:id/repository/commits/{head}/merge_requests": [{"iid": MERGE_REQUEST, "state": "opened"}],
        f"projects/:id/repository/commits/{base}/merge_requests": [],
    }
    return Workspace(folder, base, head, answers)


def build_code_map() -> dict:
    others = [path for path in CHANGED_PATHS if path not in ("src/service.ts", "src/big.ts", "docs/gone.md")]
    return {
        "title": "one letter for `one` refund with `**options`",
        "layers": [
            {"name": "Entry", "blocks": [
                {"id": "routes", "path": "src/routes.ts", "lines": "2-3", "sub": "Takes orders", "role": "Calls it."},
            ]},
            {"name": "Refunds", "blocks": [
                {"id": "service", "path": "src/service.ts", "sub": "Decides", "role": "Was sent **twice**."},
                {"id": "big", "path": "src/big.ts", "sub": "Rows", "role": "Holds rows."},
            ]},
            {"name": "Other", "blocks": [
                {"id": "gone", "path": "docs/gone.md", "sub": "Old rules", "role": "Not needed any more."},
                {"id": "rest", "label": "The rest", "paths": others, "sub": "Small edits", "role": "Small edits."},
            ]},
        ],
        "edges": [
            {"from": "routes", "to": "service", "label": "refund", "detail": "Passes the order."},
            {"from": "service", "to": "big", "label": "rows", "detail": "Reads the rows."},
            {"from": "rest", "to": "routes", "label": "checks", "detail": "Goes past the middle layer."},
            {"from": "routes", "to": "gone", "label": "rules", "detail": "Goes past the middle layer."},
        ],
        "mismatches": [{"text": "The repeat is not logged.", "path": "src/service.ts", "line": 2}],
        "steps": [
            {"title": "Idea",
             "text": "Takes `**kwargs` and `**options`, **one `letter` only**.", "blocks": ["service", "routes"]},
            {"title": "Rows", "text": "Rows.", "blocks": ["big"]},
            {"title": "Docs", "text": "Rules.", "blocks": ["gone"]},
            {"title": "The rest", "text": "Small edits.", "blocks": ["rest", "service"]},
        ],
    }


def read_changes(folder: Path) -> dict:
    return json.loads((folder / "source" / "changes.json").read_text())


def read_page_data(folder: Path) -> dict:
    page = (folder / "index.html").read_text()
    return json.loads(page.split('id="page-data">')[1].split("</script>")[0])
