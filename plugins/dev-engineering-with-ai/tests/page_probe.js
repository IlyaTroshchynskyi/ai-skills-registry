(async () => {
  const select = (selector) => document.querySelector(selector);
  const click = (selector) => select(selector).dispatchEvent(new MouseEvent("click", { bubbles: true }));
  const pressKey = (key, target = document, options = {}) => target.dispatchEvent(
    new KeyboardEvent("keydown", { key, bubbles: true, ...options }),
  );
  const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
  const readState = () => ({
    number: select("#step-number").textContent,
    lit: [...document.querySelectorAll(".node-group.selected")].map((node) => node.dataset.id),
    card: select("#card").textContent,
    view: select("#graph-svg").getAttribute("viewBox"),
    panelWidth: Math.round(select("aside").getBoundingClientRect().width),
  });
  const movePointer = (type, clientX) => select("#panel-edge").dispatchEvent(
    new PointerEvent(type, { clientX, button: 0, pointerId: 1, bubbles: true }),
  );
  const listCrossings = () => [...document.querySelectorAll(".edge-group")].flatMap((edge) => {
    const path = edge.querySelector(".edge-path");
    const points = Array.from({ length: 201 }, (_, step) => path.getPointAtLength(path.getTotalLength() * step / 200));
    return [...document.querySelectorAll(".node-group")]
      .filter((node) => ![edge.dataset.from, edge.dataset.to].includes(node.dataset.id))
      .filter((node) => {
        const box = node.querySelector(".node-rect").getBBox();
        return points.some(({ x, y }) => x > box.x && x < box.x + box.width && y > box.y && y < box.y + box.height);
      })
      .map((node) => `${edge.dataset.from} > ${edge.dataset.to} over ${node.dataset.id}`);
  });

  const states = {};
  const report = { states, errors: window.pageErrors };
  try {
    const edge = select("#panel-edge");
    edge.setPointerCapture = () => {};
    states.start = readState();
    const marks = [...document.querySelectorAll("#card pre > span > span[class^=mark-]")];
    report.marks = Object.fromEntries(marks.map((mark) => [mark.textContent, mark.className]));
    report.markColours = marks.map((mark) => getComputedStyle(mark).color);
    report.markDisplays = [...new Set(marks.map((mark) => getComputedStyle(mark).display))];
    report.title = document.title;
    report.stepText = select("#step-text").innerHTML;
    pressKey("ArrowRight");
    states.arrowRight = readState();
    pressKey("ArrowLeft", document, { altKey: true });
    states.altArrowLeft = readState();
    pressKey("ArrowLeft");
    states.arrowLeft = readState();
    click("#next-button");
    states.nextButton = readState();
    click("#step-scale button:last-child");
    states.lastMark = readState();
    pressKey("ArrowRight");
    states.pastTheEnd = readState();
    click(".node-group .node-rect");
    states.blockClick = readState();
    click(".edge-group .edge-hit");
    states.edgeClick = readState();
    pressKey("Escape");
    states.escape = readState();
    click("#zoom-in");
    states.zoomIn = readState();
    click("#zoom-reset");
    await wait(1000);
    states.zoomReset = readState();

    movePointer("pointerdown", window.innerWidth - 460);
    movePointer("pointermove", window.innerWidth - 800);
    states.panelWider = readState();
    movePointer("pointermove", window.innerWidth - 10);
    states.panelNarrowest = readState();
    movePointer("pointermove", 0);
    states.panelWidest = readState();
    movePointer("pointerup", 0);
    movePointer("pointermove", window.innerWidth - 500);
    states.panelReleased = readState();
    edge.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    states.panelReset = readState();
    pressKey("ArrowLeft", edge);
    states.panelByKey = readState();
    report.savedWidth = localStorage.getItem("mr-map-review.panel-width");

    const readTheme = () => ({
      theme: document.documentElement.dataset.theme,
      background: getComputedStyle(select("#card")).backgroundColor,
      button: select("#theme-button").textContent,
      saved: localStorage.getItem("mr-map-review.theme"),
    });
    report.themes = [readTheme()];
    for (let click = 0; click < 2; click += 1) {
      select("#theme-button").click();
      report.themes.push(readTheme());
    }

    select("#task-check summary")?.click();
    report.check = select("#task-check").textContent;
    pressKey("Escape");
    report.isCheckClosed = !select("#task-check details")?.open;
    report.lang = document.documentElement.lang;
    report.header = select("header").textContent;
    report.windowWidth = window.innerWidth;
    report.crossings = listCrossings();
    report.requests = performance.getEntriesByType("resource").map((entry) => entry.name);
  } catch (error) {
    report.errors.push(String(error.stack ?? error));
  }
  const output = document.createElement("pre");
  output.id = "probe-report";
  output.textContent = JSON.stringify(report);
  document.body.append(output);
})();
