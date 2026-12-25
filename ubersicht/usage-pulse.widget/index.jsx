// Usage Pulse - Übersicht desktop widget
// Every minute: usage.py notes the front app (or "idle") and recounts your
// terminal commands from ~/.zsh_history. Shows Today or the last 7 days.
// No Claude, no special permissions, nothing leaves the Mac.

import { run } from "uebersicht";

// Finds this repo wherever you cloned it: Übersicht reaches the widget through a
// symlink (install.sh makes it), and `cd -P` follows that link back to the real folder.
// Works whether Übersicht runs the command from its widgets folder or from inside the widget.
const FIND_REPO =
  `W=usage-pulse.widget; [ -d "$W" ] || W=.; ` +
  `REPO="$(cd -P "$W/../.." 2>/dev/null && pwd)"`;

export const command =
  `${FIND_REPO}; mkdir -p ~/.usage-pulse; ` +
  `/usr/bin/python3 "$REPO/backend/usage.py" tick >/dev/null 2>~/.usage-pulse/error.log; ` +
  `cat ~/.usage-pulse/report.json`;

export const refreshFrequency = 60 * 1000; // one sample per minute

// Colours = Ubuntu 22.04 and its terminal, the same on all cards.
export const className = `
  /* Fourth card in the row, the same place as the NERD card. Drag the top to move it. */
  top: calc(36vh - 8px);
  left: calc(0.9vw + 3 * (max(20.3vw, 300px) + 1.02vw));
  box-sizing: border-box;
  width: max(20.3vw, 300px);
  height: 400px;
  overflow: hidden;
  border-radius: 4px;
  border: 1px solid #3A3A3A;
  background: #1E1E1E;
  color: #F2F2F2;
  font: 13px/1.4 Ubuntu, "Ubuntu Sans", -apple-system, "Helvetica Neue", Arial, sans-serif;

  [data-pulse-root] { height: 100%; display: flex; flex-direction: column; }

  /* The top looks like the title bar of an Ubuntu window */
  .top { display: flex; align-items: center; gap: 10px; padding: 9px 14px; cursor: grab;
         background: #300A24; border-bottom: 1px solid #3A3A3A; }
  .top:active { cursor: grabbing; }
  .title { color: #F2F2F2; font-weight: 700; font-size: 14px; }
  .label { color: #C5C5C5; font-size: 12px; line-height: 1.4; }
  .logo { width: 16px; height: 16px; border-radius: 3px; vertical-align: -3px; margin-right: 6px; }

  /* The list scrolls. The bottom fades only while there is more below. */
  .list { flex: 1; min-height: 0; overflow-y: auto; overflow-x: hidden; padding: 0 14px;
          overscroll-behavior: contain; scrollbar-width: thin; }
  .list::-webkit-scrollbar { width: 6px; }
  .list::-webkit-scrollbar-track { background: transparent; }
  .list::-webkit-scrollbar-thumb { background: #3A3A3A; border-radius: 3px; }
  .list::-webkit-scrollbar-thumb:hover { background: #888888; }
  .list.more { -webkit-mask-image: linear-gradient(to bottom, #000 calc(100% - 18px), transparent); }

  .foot { margin-top: auto; padding: 6px 14px 7px; border-top: 1px solid #3A3A3A; color: #888888; font-size: 11px;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .grip { position: absolute; right: 5px; bottom: 5px; width: 9px; height: 9px; cursor: nwse-resize; opacity: 0.5;
          border-right: 2px solid #888888; border-bottom: 2px solid #888888; }
  .grip:hover { opacity: 1; }

  .top .label { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .big { font: 700 26px/1 "Ubuntu Mono", "JetBrains Mono", Menlo, monospace; word-spacing: -0.3em; color: #E95420; white-space: nowrap; }

  .switch { display: flex; width: max-content; margin: 10px 14px 0; border: 1px solid #3A3A3A; border-radius: 3px; overflow: hidden; }
  .switch span { padding: 2px 12px; font-size: 12px; color: #C5C5C5; background: #2C2C2C; cursor: pointer; }
  .switch span.on { background: #E95420; color: #1A0802; font-weight: 700; }

  .section { margin: 10px 0 4px; color: #FF7E4D; font: 12px/1.4 "Ubuntu Mono", "JetBrains Mono", Menlo, monospace; }
  .bar-row { padding: 4px 0; }
  .bar-top { display: flex; gap: 6px; font-size: 12px; }
  .bar-name { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .bar-num { color: #888888; font-family: "Ubuntu Mono", "JetBrains Mono", Menlo, monospace; white-space: nowrap; }
  .bar-num b { color: #F2F2F2; font-weight: 400; }
  .track { height: 4px; margin-top: 3px; background: #3A3A3A; overflow: hidden; }
  .fill { height: 100%; background: #E95420; }
  .fill.git { background: #D58AE8; }
  .pills { display: flex; flex-wrap: wrap; gap: 4px; margin: 6px 0 4px; }
  .pill { padding: 0 6px; font: 11px/17px "Ubuntu Mono", "JetBrains Mono", Menlo, monospace; color: #D58AE8; border: 1px solid #3A3A3A; border-radius: 3px; }
  .note { padding: 4px 0; color: #888888; font-size: 11px; }
`;

// ---------- Today / Week switch ----------
// Übersicht keeps a small "state" for the widget. The command's output goes into it,
// and so does the view you clicked; changing the state redraws the card.

const VIEW_KEY = "usage-pulse-view";

function savedView() {
  try {
    return localStorage.getItem(VIEW_KEY) === "week" ? "week" : "today";
  } catch (e) {
    return "today";
  }
}

export const initialState = { output: "", view: savedView() };

// Übersicht gives us `dispatch` in init(); we keep it for the switch.
let savedDispatch = null;
export const init = (dispatch) => {
  savedDispatch = dispatch;
};

export const updateState = (event, previous) => {
  if (event.type === "SET_VIEW") {
    try {
      localStorage.setItem(VIEW_KEY, event.view);
    } catch (e) {}
    return { ...previous, view: event.view };
  }
  if (event.error) {
    return { ...previous, error: String(event.error) };
  }
  return { ...previous, output: event.output };
};

// ---------- small helpers ----------

function hm(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return m + "m";
  return m === 0 ? h + "h" : h + "h " + m + "m";
}

function Bar({ name, right, percent, kind }) {
  return (
    <div className="bar-row">
      <div className="bar-top">
        <span className="bar-name">{name}</span>
        <span className="bar-num">{right}</span>
      </div>
      <div className="track"><div className={"fill " + (kind || "")} style={{ width: Math.min(100, percent) + "%" }} /></div>
    </div>
  );
}

// ---------- dragging (same as the other two cards, own saved spot) ----------

const POSITION_KEY = "usage-pulse-position";
const SIZE_KEY = POSITION_KEY + "-size";

function loadPosition() {
  try {
    return JSON.parse(localStorage.getItem(POSITION_KEY));
  } catch (e) {
    return null;
  }
}

function savePosition(left, top) {
  try {
    localStorage.setItem(POSITION_KEY, JSON.stringify({ left: left, top: top }));
  } catch (e) {}
}

function widgetBox(element) {
  const root = element.closest("[data-pulse-root]");
  return root ? root.parentElement : null;
}

function loadSize() {
  try {
    return JSON.parse(localStorage.getItem(SIZE_KEY));
  } catch (e) {
    return null;
  }
}

// Runs every time the card is drawn: put it back at its saved spot and size
function placeAtSavedSpot(rootElement) {
  if (!rootElement) return;
  const box = rootElement.parentElement;
  if (!box) return;
  const saved = loadPosition();
  if (saved) {
    box.style.left = saved.left + "px";
    box.style.top = saved.top + "px";
  }
  const size = loadSize();
  if (size) {
    box.style.width = size.width + "px";
    box.style.height = size.height + "px";
  }
}

// The card you move or resize comes to the front (newer touch = higher layer)
function bringToFront(box) {
  box.style.zIndex = String(Math.floor(Date.now() / 1000) % 1000000);
}

function startDrag(event) {
  const box = widgetBox(event.currentTarget);
  if (!box) return;
  event.preventDefault();
  bringToFront(box);
  const start = box.getBoundingClientRect();
  const mouseX = event.clientX;
  const mouseY = event.clientY;

  function move(e) {
    box.style.left = start.left + (e.clientX - mouseX) + "px";
    box.style.top = start.top + (e.clientY - mouseY) + "px";
  }

  function drop() {
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", drop);
    const end = box.getBoundingClientRect();
    savePosition(Math.round(end.left), Math.round(end.top));
  }

  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", drop);
}

function resetPosition(event) {
  try {
    localStorage.removeItem(POSITION_KEY);
    localStorage.removeItem(SIZE_KEY);
  } catch (e) {}
  const box = widgetBox(event.currentTarget);
  if (box) {
    box.style.left = "";
    box.style.top = "";
    box.style.width = "";
    box.style.height = "";
  }
}

// ---------- scrolling ----------
// Adds the bottom fade only when there are more rows below what you can see.
function updateFade(list) {
  if (!list) return;
  const more = list.scrollTop + list.clientHeight < list.scrollHeight - 2;
  list.classList.toggle("more", more);
}

// ---------- resizing: drag the grip in the bottom-right corner ----------
// A bigger card just shows more rows (the list fills whatever height it gets).

const MIN_WIDTH = 240;
const MIN_HEIGHT = 180;

function startResize(event) {
  const box = widgetBox(event.currentTarget);
  if (!box) return;
  event.preventDefault();
  event.stopPropagation();          // don't also start a drag-to-move
  bringToFront(box);

  const start = box.getBoundingClientRect();
  const mouseX = event.clientX;
  const mouseY = event.clientY;

  function move(e) {
    const width = Math.max(MIN_WIDTH, start.width + (e.clientX - mouseX));
    const height = Math.max(MIN_HEIGHT, start.height + (e.clientY - mouseY));
    box.style.width = width + "px";
    box.style.height = height + "px";
    updateFade(box.querySelector(".list"));
  }

  function drop() {
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", drop);
    const end = box.getBoundingClientRect();
    try {
      localStorage.setItem(SIZE_KEY, JSON.stringify({ width: Math.round(end.width), height: Math.round(end.height) }));
    } catch (e) {}
  }

  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", drop);
}

// ---------- what gets drawn ----------

export const render = (state, dispatch) => {
  let report = null;
  try {
    report = JSON.parse(state.output);
  } catch (e) {
    return (
      <div data-pulse-root ref={placeAtSavedSpot}>
        <div className="top" onMouseDown={startDrag} onDoubleClick={resetPosition}>
          <div className="title"><img className="logo" src="usage-pulse.widget/icon.png" alt="" onError={(e) => (e.currentTarget.style.display = "none")} />Usage Pulse</div>
        </div>
        <div className="foot">Taking the first sample… (errors go to ~/.usage-pulse/error.log)</div>
      </div>
    );
  }

  const view = state.view === "week" ? "week" : "today";
  const period = report[view];
  const apps = period.apps;
  const cmds = period.commands;

  function choose(event, next) {
    event.stopPropagation();          // a click on the switch is not a drag
    const send = dispatch || savedDispatch;
    if (send) send({ type: "SET_VIEW", view: next });
  }

  return (
    <div data-pulse-root ref={placeAtSavedSpot}>
      <div className="grip" onMouseDown={startResize} title="Drag to resize" />
      <div className="top" onMouseDown={startDrag} onDoubleClick={resetPosition}
           title="Drag to move · double-click to reset">
        <div className="big">{hm(apps.awake_min)}</div>
        <div className="label">
          <div className="title"><img className="logo" src="usage-pulse.widget/icon.png" alt="" onError={(e) => (e.currentTarget.style.display = "none")} />Usage Pulse</div>
          {view === "today" ? "awake today" : "awake · 7 days"} · idle {hm(apps.idle_min)}
        </div>
      </div>

      <div className="switch">
        <span className={view === "today" ? "on" : ""} onMouseDown={(e) => choose(e, "today")}>Today</span>
        <span className={view === "week" ? "on" : ""} onMouseDown={(e) => choose(e, "week")}>7 days</span>
      </div>

      <div className="list" ref={updateFade} onScroll={(e) => updateFade(e.currentTarget)}>
        <div className="section">APPS · % OF AWAKE TIME</div>
        {apps.apps.length === 0 && <div className="note">No samples yet: it counts one minute at a time.</div>}
        {apps.apps.map((a) => (
          <Bar key={a.name} name={a.name} percent={a.percent}
               right={<span><b>{a.percent}%</b> · {hm(a.minutes)}</span>} />
        ))}
        {apps.other_apps > 0 && <div className="note">+{apps.other_apps} other apps</div>}
        {apps.undetected_min > 0 && (
          <div className="note">{hm(apps.undetected_min)} where the front app was not detected · see ~/.usage-pulse/debug.log</div>
        )}

        <div className="section">TERMINAL · {cmds.total} COMMANDS</div>
        {!cmds.timed && <div className="note">History has no timestamps, so this is all-time. Add “setopt EXTENDED_HISTORY” to ~/.zshrc.</div>}
        {cmds.tools.map((t) => (
          <Bar key={t.name} name={t.name} percent={t.percent} kind={t.name === "git" || t.name === "gh" ? "git" : ""}
               right={<span><b>{t.percent}%</b> · {t.count}</span>} />
        ))}
        {cmds.git.length > 0 && (
          <div className="pills">
            {cmds.git.map((g) => <span className="pill" key={g.name}>git {g.name} · {g.count}</span>)}
          </div>
        )}
      </div>

      <div className="foot">
        git {cmds.git_total} · gh {cmds.gh_total} · updated {new Date(report.generated_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
      </div>
    </div>
  );
};
