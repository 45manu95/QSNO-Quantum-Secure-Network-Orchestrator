import "./style.css";
import {
  clients, formatMs, formatSeconds, newNetwork, nodes, observe, playbackPositions,
  profileName, recordedTime, scenarios, stepsFor,
} from "./replay";
import type { Client, ClientState, NodeId, ReplayEvent, Scenario } from "./replay";
import { flatPositions, linkTone, NetworkScene } from "./network-scene";
import { installPreview } from "./preview";
import { installLive } from "./live";
import type { LiveRun } from "./live";
import { installIncident } from "./incident";

function get<T extends HTMLElement = HTMLElement>(id: string) {
  const element = document.getElementById(id);
  if (!element) throw new Error("Elemento mancante: " + id);
  return element as T;
}

function text(id: string, value: string) {
  get(id).textContent = value;
}

function make<K extends keyof HTMLElementTagNameMap>(tag: K, className = "", content = "") {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = content;
  return element;
}

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const canvasHost = get("canvas-host");
const flatMap = get("flat-map");
const stage = get("stage");
const position = get<HTMLInputElement>("position");
const play = get<HTMLButtonElement>("play");
const previous = get<HTMLButtonElement>("previous");
const next = get<HTMLButtonElement>("next");
const view3d = get<HTMLButtonElement>("view-3d");
const view2d = get<HTMLButtonElement>("view-2d");
const resetCamera = get<HTMLButtonElement>("reset-camera");
const followCamera = get<HTMLButtonElement>("follow-camera");
const speed = get<HTMLSelectElement>("speed");
const download = get<HTMLAnchorElement>("download");
const nodeIds = Object.keys(nodes) as NodeId[];

const nodeLabels = {} as Record<NodeId, HTMLButtonElement>;
for (const id of nodeIds) {
  const button = make("button", "node-label");
  button.type = "button";
  button.append(make("i", "node-dot"), make("span", "", nodes[id].label));
  button.addEventListener("click", () => selectNode(id));
  get("node-labels").append(button);
  nodeLabels[id] = button;
}

const flatLinks = [
  { from: "iot", to: "switch", tone: "inactive" },
  { from: "drone", to: "switch", tone: "inactive" },
  { from: "switch", to: "server", tone: "trunk" },
  { from: "qsno", to: "ryu", tone: "control" },
  { from: "ryu", to: "switch", tone: "control" },
  { from: "tap", to: "ids", tone: "alert" },
  { from: "ids", to: "qsno", tone: "alert" },
] as const;
const flatLines = flatLinks.map(link => {
  const line = make("div", "flat-line");
  line.dataset.tone = link.tone;
  flatMap.append(line);
  return line;
});

function layoutFlatMap() {
  if (flatMap.hidden) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  flatLinks.forEach(({ from, to }, index) => {
    const [x0, y0] = from === "tap" ? [31.3, 52.2] : flatPositions[from];
    const [x1, y1] = flatPositions[to];
    const dx = (x1 - x0) * width / 100;
    const dy = (y1 - y0) * height / 100;
    const line = flatLines[index];
    line.style.left = x0 + "%";
    line.style.top = y0 + "%";
    line.style.width = Math.hypot(dx, dy) + "px";
    line.style.transform = "rotate(" + Math.atan2(dy, dx) + "rad)";
  });
  for (const id of nodeIds) {
    const [x, y] = flatPositions[id];
    nodeLabels[id].style.left = x + "%";
    nodeLabels[id].style.top = y + "%";
  }
}

new ResizeObserver(layoutFlatMap).observe(stage);
let scene: NetworkScene | undefined;
let using3d = false;
let webglAvailable = true;
let mode: "recording" | "preview" | "live" = "recording";
let following = false;
try {
  scene = new NetworkScene(canvasHost, nodeLabels, () => {
    webglAvailable = false;
    setView(false);
  });
} catch {
  webglAvailable = false;
}

function setView(wants3d: boolean) {
  using3d = wants3d && webglAvailable;
  scene?.setVisible(using3d);
  canvasHost.hidden = !using3d;
  flatMap.hidden = using3d;
  view3d.disabled = !webglAvailable;
  view3d.setAttribute("aria-pressed", String(using3d));
  view2d.setAttribute("aria-pressed", String(!using3d));
  resetCamera.hidden = !using3d;
  followCamera.hidden = !using3d || reducedMotion.matches;
  drawViewNote();
  layoutFlatMap();
}

function drawViewNote() {
  const label = using3d ? "Trascina per ruotare · Scorri per avvicinarti"
    : webglAvailable ? "Schema dei collegamenti" : "WebGL indisponibile · Schema dei collegamenti";
  text("view-note", mode === "preview" ? "Vista simulata · " + label : label);
}

function updateMotionPreference() {
  scene?.setReduced(reducedMotion.matches);
  if (reducedMotion.matches) setView(false);
}
setView(!reducedMotion.matches && window.innerWidth >= 540);
updateMotionPreference();
reducedMotion.addEventListener("change", updateMotionPreference);
view3d.addEventListener("click", () => setView(true));
view2d.addEventListener("click", () => setView(false));
function followEvents(value: boolean) {
  following = value && !reducedMotion.matches;
  followCamera.setAttribute("aria-pressed", String(following));
}
scene?.onManualCamera(() => followEvents(false));
followCamera.addEventListener("click", () => {
  followEvents(!following);
  if (following) scene?.focus(["iot", "drone", "switch", "server"], 1.03);
});
resetCamera.addEventListener("click", () => {
  followEvents(false);
  scene?.reset();
});

function showSensor(visible: boolean) {
  nodeLabels.ids.hidden = !visible;
  get("ids-legend").hidden = !visible;
  for (const line of flatLines.slice(-2)) line.hidden = !visible;
  scene?.setSensor(visible);
}

function focusEvent(event: ReplayEvent) {
  if (!following) return;
  switch (event.kind) {
    case "ids_alert":
      scene?.focus(["ids", event.target_id, "switch"], 1.14);
      break;
    case "input":
      scene?.focus(event.source === "suricata" ? ["ids", "qsno", event.target_id] : ["qsno", event.target_id], 1.13);
      break;
    case "rule_verified":
      scene?.focus(["ryu", "switch", event.target_id], 1.14);
      break;
    default:
      scene?.focus([event.target_id, "switch", "server"], 1.09);
  }
}

const clientCards = {} as Record<Client, { card: HTMLElement; state: HTMLElement; details: HTMLElement }>;
for (const client of clients) {
  const card = make("div", "client-card");
  const top = make("div", "client-heading");
  const state = make("strong", "client-status");
  const details = make("p", "client-data");
  top.append(make("span", "", nodes[client].label), state);
  card.append(top, details);
  get("client-states").append(card);
  clientCards[client] = { card, state, details };
}

function status(client: ClientState) {
  if (client.phase === "blocked") return "Bloccato";
  if (client.phase === "waiting") return "In collegamento";
  if (client.phase === "active" && client.profile) return profileName[client.profile];
  return "In avvio";
}

let scenario: Scenario;
let network: Record<Client, ClientState>;
let steps: ReturnType<typeof stepsFor>;
let positions: number[];
let stepButtons: HTMLButtonElement[] = [];
let currentStep = 0;
let selected: NodeId = "iot";
let cursor = 0;
let elapsed = 0;
let playing = false;
let animation = 0;
let previousFrame = 0;

function scenarioButton(item: Pick<Scenario, "title" | "subtitle" | "symbol" | "accent">, activate: () => void) {
  const button = make("button", "scenario-button");
  button.type = "button";
  button.dataset.accent = item.accent;
  const icon = make("span", "scenario-icon", item.symbol);
  icon.setAttribute("aria-hidden", "true");
  const copy = make("span", "scenario-copy");
  copy.append(make("strong", "", item.title), make("span", "", item.subtitle));
  button.append(icon, copy);
  button.addEventListener("click", activate);
  get("scenarios").append(button);
  return button;
}

const scenarioButtons = scenarios.map((item, index) => {
  const button = scenarioButton(item, () => loadScenario(index));
  button.dataset.scenario = item.replay.scenario;
  return button;
});

const previewButton = scenarioButton({
  title: "Prova libera", subtitle: "Scegli i parametri", symbol: "◈", accent: "violet",
}, () => {
  stop();
  scene?.clearPulses();
  setMode("preview");
  text("network-info", "Parametri modificabili");
  preview.reset();
});

const preview = installPreview((target, result) => {
  network = newNetwork(scenario);
  selected = target;
  if (result) {
    network[target].profile = result.desired_profile;
    network[target].phase = result.outcome === "profile_allowed" ? "active" : "blocked";
  }
  drawNetwork();
  text("preview-node", nodes[selected].label + " · " + nodes[selected].description);
});

const liveButton = scenarioButton({
  title: "Mininet in diretta", subtitle: "Esegui una prova sulla VM", symbol: "⌖", accent: "cyan",
}, () => {
  stop();
  preview.cancel();
  scene?.clearPulses();
  setMode("live");
  followEvents(true);
  scene?.reset();
  network = newNetwork(scenarios[0]);
  text("network-info", "Rete del laboratorio");
  selectNode("iot");
  live.open();
});

let liveRunId: string | null = null;
const liveSeen = new Set<string>();
const incident = installIncident((run, frame, reviewing, animate) => {
  const until = reviewing && frame ? frame.event.elapsed_ms : Infinity;
  renderLive(run, until, reviewing);
  if (frame && animate) {
    if (following) scene?.focus(frame.focus, frame.zoom);
    if (reviewing) {
      scene?.clearPulses();
      scene?.indicate(frame.event);
    }
  }
});
const live = installLive(run => {
  if (run) incident.update(run);
});

function renderLive(run: LiveRun, until: number, reviewing: boolean) {
  const example = scenarios.find(item => item.replay.scenario === run.scenario) ?? scenarios[0];
  if (liveRunId !== run.id) {
    liveRunId = run.id;
    liveSeen.clear();
    scene?.clearPulses();
    selected = example.target;
  }
  showSensor(run.scenario === "ids-alert");
  text("origin-label", reviewing ? "Registrazione della prova" : "Mininet in diretta");
  network = newNetwork(example);
  for (const event of run.events) {
    const identity = event.target_id + ":" + event.kind + ":" + event.elapsed_ms;
    const newEvent = !liveSeen.has(identity);
    liveSeen.add(identity);
    if (event.elapsed_ms > until) continue;
    observe(network[event.target_id], event);
    if (!reviewing && run.status === "running" && newEvent) scene?.indicate(event);
  }
  text("network-info", (run.profile === "nominal" ? "Rete nominale" : "Rete degradata") + " · 2 client");
  selectNode(selected);
}

function setMode(nextMode: typeof mode) {
  mode = nextMode;
  incident.close();
  if (mode !== "live") live.close();
  showSensor(false);
  const recording = mode === "recording";
  previewButton.setAttribute("aria-pressed", String(mode === "preview"));
  liveButton.setAttribute("aria-pressed", String(mode === "live"));
  scenarioButtons.forEach(button => button.setAttribute("aria-pressed", "false"));
  get("recording-inspector").hidden = !recording;
  get("recording-evidence").hidden = !recording;
  get("playback").hidden = !recording;
  get("simulation").hidden = mode !== "preview";
  get("live-panel").hidden = mode !== "live";
  get("workspace").classList.toggle("free-mode", !recording);
  get("origin").classList.toggle("simulation-origin", mode === "preview");
  text("origin-label", mode === "live" ? "Mininet in diretta" : mode === "preview" ? "Simulazione della policy"
    : scenario.replay.origin === "mininet_recording" ? "Registrazione Mininet" : "Registrazione locale · SDN simulato");
  drawViewNote();
}

function loadScenario(index: number) {
  stop();
  preview.cancel();
  scenario = scenarios[index];
  setMode("recording");
  steps = stepsFor(scenario);
  positions = playbackPositions(steps);
  scenarioButtons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
  const profile = scenario.replay.network_profile;
  const networkLabel = profile === null ? "Collegamento locale" : profile === "nominal" ? "Rete nominale" : "Rete degradata";
  text("network-info", networkLabel + " · 2 client");
  position.max = String(Math.ceil(positions.at(-1) ?? 0));
  download.href = scenario.report;
  download.download = "qsno-" + scenario.replay.scenario + "-report.json";
  const list = get("steps");
  stepButtons = steps.map((step, i) => {
    const button = make("button", "step-button", step.label);
    button.type = "button";
    button.title = formatSeconds(step.at);
    button.addEventListener("click", () => goTo(i));
    return button;
  });
  list.replaceChildren(...stepButtons.map(button => {
    const item = make("li");
    item.append(button);
    return item;
  }));
  selected = scenario.target;
  goTo(0);
}

function selectNode(id: NodeId) {
  selected = id;
  if (mode !== "recording") {
    drawNetwork();
    const client = selected === "iot" || selected === "drone" ? network[selected] : null;
    const observed = mode === "live" && client
      ? " · " + status(client) + (client.group ? " · Ultimo gruppo osservato " + client.group : "") : "";
    text(mode === "live" ? "live-node" : "preview-node",
         nodes[selected].label + " · " + nodes[selected].description + observed);
  } else {
    drawStatus();
  }
}

function drawNetwork() {
  scene?.setState(network, selected);
  for (const id of nodeIds) {
    nodeLabels[id].setAttribute("aria-pressed", String(id === selected));
    nodeLabels[id].classList.toggle("step-focus", mode === "recording" && id === steps[currentStep].focus);
  }
  for (const [index, id] of clients.entries()) {
    const tone = linkTone(network[id]);
    nodeLabels[id].dataset.tone = tone;
    flatLines[index].dataset.tone = tone;
    flatLines[index].dataset.blockClassic = String(network[id].ruleBlocksClassic);
  }
}

function drawStatus() {
  drawNetwork();
  for (const id of clients) {
    const client = network[id];
    const { card, state, details } = clientCards[id];
    card.dataset.tone = linkTone(client);
    state.textContent = status(client);
    const facts = [];
    if (client.pending) facts.push("In attesa di conferma");
    if (client.battery !== null) facts.push("Batteria " + client.battery + "%");
    if (client.ruleBlocksClassic) facts.push("Classico bloccato");
    if (client.sequence !== null) facts.push("ACK " + client.sequence);
    details.textContent = facts.join(" · ") || "In attesa della prima risposta";
  }
  const node = nodes[selected];
  text("node-title", node.label);
  text("node-role", node.role);
  text("node-description", node.description);
}

function drawStep() {
  const step = steps[currentStep];
  text("step-category", step.category);
  text("observation-title", step.title);
  text("observation-text", step.description);
  text("observation-proof", step.proof);
  previous.disabled = currentStep === 0;
  next.disabled = currentStep === steps.length - 1;
  stepButtons.forEach((button, i) => {
    if (i === currentStep) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  const ev = step.event;
  const fields: [string, string][] = [["Prova", scenario.replay.run_id]];
  if (scenario.replay.project_commit) fields.push(["Revisione", scenario.replay.project_commit.slice(0, 8)]);
  fields.push(["Istante del passaggio", formatMs(step.at)]);
  if (ev && "policy_version" in ev) fields.push(["Versione della policy", String(ev.policy_version)]);
  if (ev && "group" in ev) fields.push(["Gruppo TLS", ev.group]);
  if (ev?.kind === "ack") fields.push(["Risposta applicativa", "ACK " + ev.sequence]);
  get("evidence-fields").replaceChildren(...fields.map(([label, value]) => {
    const field = make("div");
    field.append(make("dt", "", label), make("dd", "", value));
    return field;
  }));
}

function advanceTo(time: number, animate: boolean) {
  let changed = false;
  while (cursor < scenario.replay.events.length && scenario.replay.events[cursor].elapsed_ms <= time) {
    const event = scenario.replay.events[cursor++];
    observe(network[event.target_id], event);
    if (animate) scene?.indicate(event);
    changed = true;
  }
  return changed;
}

function goTo(index: number) {
  const step = Math.max(0, Math.min(index, steps.length - 1));
  seek(positions[step]);
  const event = steps[step].event;
  if (event) {
    scene?.indicate(event);
    focusEvent(event);
  }
}

function seek(to: number) {
  stop();
  scene?.clearPulses();
  elapsed = Math.min(to, positions.at(-1) ?? 0);
  currentStep = 0;
  cursor = 0;
  network = newNetwork(scenario);
  updateClock();
  drawStatus();
  drawStep();
}

function updateClock(animate = false) {
  const before = currentStep;
  while (currentStep + 1 < steps.length && positions[currentStep + 1] <= elapsed) currentStep++;
  const time = recordedTime(steps, positions, elapsed, currentStep);
  const changed = advanceTo(time, animate);
  if (animate && (changed || currentStep !== before)) drawStatus();
  if (animate && currentStep !== before) {
    drawStep();
    const event = steps[currentStep].event;
    if (event) focusEvent(event);
  }
  text("clock", formatSeconds(time));
  position.value = String(Math.round(elapsed));
  position.style.setProperty("--progress", Math.min(100, 100 * elapsed / Math.max(1, Number(position.max))) + "%");
  position.setAttribute("aria-valuetext", formatSeconds(time) + " dal primo evento");
}

function stop() {
  cancelAnimationFrame(animation);
  playing = false;
  play.textContent = "Riproduci";
}

function frame(now: number) {
  const end = positions.at(-1) ?? 0;
  elapsed = Math.min(end, elapsed + Math.min(now - previousFrame, 80) * Number(speed.value));
  previousFrame = now;
  updateClock(true);
  if (elapsed < end) animation = requestAnimationFrame(frame);
  else stop();
}

play.addEventListener("click", () => {
  if (playing) {
    stop();
    return;
  }
  if (elapsed >= (positions.at(-1) ?? 0)) goTo(0);
  playing = true;
  play.textContent = "Pausa";
  previousFrame = performance.now();
  animation = requestAnimationFrame(frame);
});
previous.addEventListener("click", () => goTo(currentStep - 1));
next.addEventListener("click", () => goTo(currentStep + 1));
get("restart").addEventListener("click", () => goTo(0));
position.addEventListener("input", () => seek(Number(position.value)));

loadScenario(0);
