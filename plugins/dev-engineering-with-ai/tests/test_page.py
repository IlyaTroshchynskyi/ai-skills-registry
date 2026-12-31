"""The finished page in a real Chrome, opened from the disk."""
import html
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import MERGE_REQUEST, Workspace, build_code_map

CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None)
WINDOW_WIDTH = 1600
# Chrome draws no frames while it dumps a page, so timers stand in for them.
PREPARE_PAGE = """<script>
window.pageErrors = [];
window.requestAnimationFrame = (draw) => setTimeout(() => draw(performance.now()), 16);
window.cancelAnimationFrame = clearTimeout;
addEventListener("error", (event) => window.pageErrors.push(event.message));
addEventListener("securitypolicyviolation", (event) => window.pageErrors.push(event.blockedURI));
</script>"""


def probe_page(page: Path, folder: Path) -> dict:
    probed_page = folder / "probed.html"
    probe = Path(__file__).with_name("page_probe.js").read_text()
    text = page.read_text().replace("<title>", f"{PREPARE_PAGE}<title>", 1)
    probed_page.write_text(text.replace("</body>", f"<script>{probe}</script></body>"))
    command = [CHROME, "--headless=new", "--no-first-run", "--disable-background-networking", "--dump-dom",
               f"--window-size={WINDOW_WIDTH},950", "--virtual-time-budget=5000", probed_page.as_uri()]
    for attempt in range(2):
        try:
            answer = subprocess.run([*command, f"--user-data-dir={folder / f'profile-{attempt}'}"],
                                    capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            continue
        return json.loads(html.unescape(answer.stdout.split('<pre id="probe-report">')[1].split("</pre>")[0]))
    raise AssertionError("Chrome did not answer twice")


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_page_works_from_the_disk(workspace: Workspace, tmp_path: Path) -> None:
    folder = workspace.collect()
    workspace.build(folder, build_code_map())

    report = probe_page(folder / "index.html", tmp_path)
    states = report["states"]
    numbers = {name: int(state["number"].split()[1]) for name, state in states.items()}
    widths = {name: state["panelWidth"] for name, state in states.items() if name.startswith("panel")}

    assert report["errors"] == [] and report["requests"] == []
    assert report["lang"] == "en"
    assert report["crossings"] == []
    assert "MR !7: one letter for one refund with **options" in report["header"] and "10 files, +" in report["header"]
    assert "Mismatches with task #12: 1" in report["check"] and "src/service.ts:2" in report["check"]
    assert report["isCheckClosed"]
    assert report["title"] == "MR !7: one letter for one refund with **options"
    assert report["stepText"] == ("Takes <code>**kwargs</code> and <code>**options</code>, "
                                  "<strong>one <code>letter</code> only</strong>.")
    assert list(numbers.values())[:6] == [1, 2, 2, 1, 2, 4] and set(list(numbers.values())[6:]) == {4}
    assert sorted(states["start"]["lit"]) == ["routes", "service"]
    assert "src/service.ts" in states["start"]["card"] and "+  if (order.notifiedAt) return;" in states["start"]["card"]
    assert "hidden lines of the diff: 101" in states["arrowRight"]["card"]
    assert "not changed" in states["blockClick"]["card"] and "Lines 2–3" in states["blockClick"]["card"]
    assert "Passes the order." in states["edgeClick"]["card"]
    assert sorted(states["escape"]["lit"]) == ["rest", "service"]
    assert states["zoomIn"]["view"] != states["start"]["view"] == states["zoomReset"]["view"]
    assert [(theme["theme"], theme["button"], theme["saved"]) for theme in report["themes"]] == [
        ("light", "☾ Dark theme", None), ("dark", "☀ Light theme", "dark"), ("light", "☾ Dark theme", "light")]
    assert report["themes"][0]["background"] == report["themes"][2]["background"] != report["themes"][1]["background"]
    assert report["marks"] == {
        "export": "mark-keyword", "function": "mark-keyword", "refund": "mark-function", "if": "mark-keyword",
        "return": "mark-keyword", "sendLetter": "mark-function", '"📨📨"': "mark-string", "true": "mark-constant"}
    assert len(set(report["markColours"])) == 4 and report["markDisplays"] == ["inline"]
    assert states["start"]["panelWidth"] == 460
    assert widths["panelWider"] == pytest.approx(796, abs=2)
    assert (widths["panelNarrowest"], widths["panelWidest"]) == (320, report["windowWidth"] - 360)
    assert widths["panelReleased"] == widths["panelWidest"]
    assert (widths["panelReset"], widths["panelByKey"], report["savedWidth"]) == (460, 500, "500")


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_page_tells_an_unread_merge_request_from_a_missing_task(workspace: Workspace, tmp_path: Path) -> None:
    del workspace.answers[f"projects/:id/merge_requests/{MERGE_REQUEST}"]
    folder = workspace.collect(workspace.head)
    workspace.build(folder, build_code_map())

    report = probe_page(folder / "index.html", tmp_path)

    assert report["errors"] == []
    assert "Mismatches with the description: 1" in report["check"]
    assert "The merge request of this commit could not be read." in report["check"]
