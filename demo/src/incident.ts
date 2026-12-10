import { formatMs, formatSeconds, nodes } from "./replay";
import type { NodeId, ReplayEvent } from "./replay";
import type { LiveRun } from "./live";

type Frame = {
  id: string;
  title: string;
  detail: string;
  event: ReplayEvent;
  focus: NodeId[];
  zoom: number;
};

function incidentFrames(events: ReplayEvent[]): Frame[] {
  const high = events.find(event => event.kind === "input" && event.severity === "high");
  const target = high?.target_id ?? "iot";
  const other = target === "iot" ? "drone" : "iot";
  const signal = events.find(event => event.kind === "ids_alert" && event.target_id === target
    && (high?.kind !== "input" || event.event_id === high.event_id));
  const alarmAt = (signal ?? high)?.elapsed_ms ?? Infinity;
  const initial = events.find(event => event.kind === "ack" && event.target_id === target
    && event.profile === "CLASSIC" && event.elapsed_ms < alarmAt);
  const otherInitial = events.find(event => event.kind === "ack" && event.target_id === other
    && event.profile === "CLASSIC" && event.elapsed_ms < alarmAt);
  const frames: Frame[] = [];
  if (initial && otherInitial) {
    frames.push({ id: "baseline", title: "Traffico iniziale", detail: "Sensore e drone ricevono risposte sul classico.",
      event: initial.elapsed_ms >= otherInitial.elapsed_ms ? initial : otherInitial,
      focus: ["iot", "drone", "switch", "server"], zoom: 1.03 });
  }
  if (signal?.kind === "ids_alert") {
    frames.push({ id: "detection", title: "Avviso IDS", event: signal, focus: ["ids", target, "switch"], zoom: 1.14,
      detail: `Suricata osserva il segnale di laboratorio e produce l’avviso della regola ${signal.signature_id}.` });
  }
  if (high?.kind !== "input") return frames;
  frames.push({ id: "alarm", title: "Allarme ricevuto", event: high,
    focus: high.source === "suricata" ? ["ids", "qsno", target] : ["qsno", target], zoom: 1.13,
    detail: `QSNO riceve un allarme per ${nodes[target].label.toLowerCase()} ${high.source === "suricata"
      ? "da Suricata" : "dal programma di collaudo"}.` });
  const rule = events.find(event => event.kind === "rule_verified" && event.action === "block"
    && event.target_id === target && event.elapsed_ms >= high.elapsed_ms);
  if (!rule) return frames;
  frames.push({ id: "rule", title: "Regola verificata", event: rule, focus: ["ryu", "switch", target], zoom: 1.14,
    detail: "La regola osservata sullo switch blocca il traffico classico di quel dispositivo verso il server." });
  const blocked = events.find(event => event.kind === "state_observed" && event.target_id === target
    && event.elapsed_ms >= rule.elapsed_ms);
  if (blocked) {
    frames.push({ id: "blocked", title: "Blocco confermato", event: blocked, focus: [target, "switch"], zoom: 1.15,
      detail: "L’helper conferma che il dispositivo resta bloccato. La regola per il classico è ancora visibile." });
  }
  const ready = blocked && events.find(event => event.kind === "service_ready" && event.target_id === target
    && event.elapsed_ms >= blocked.elapsed_ms);
  if (ready) {
    frames.push({ id: "ready", title: "Servizio ibrido in ascolto", event: ready, focus: ["server", "qsno"], zoom: 1.12,
      detail: "Il server è pronto a ricevere connessioni sulla porta ibrida. Il sensore attende ancora la prima risposta." });
  }
  const retry = ready && events.find(event => event.kind === "input" && event.severity === "service_ready"
    && event.target_id === target && event.elapsed_ms >= ready.elapsed_ms);
  if (retry?.kind === "input") {
    frames.push({ id: "retry", title: "Nuovo tentativo ibrido", event: retry, focus: ["qsno", "switch", target], zoom: 1.12,
      detail: "L’allarme è attivo. QSNO verifica il blocco del classico e richiede una nuova connessione ibrida." });
  }
  const opening = events.find(event => event.kind === "channel_opened" && event.target_id === target
    && event.profile === "HYBRID" && event.group === "X25519MLKEM768"
    && event.elapsed_ms >= (retry ?? rule).elapsed_ms
    && (!blocked || (retry?.kind === "input" && event.policy_id === retry.event_id)));
  const response = opening?.kind === "channel_opened" ? events.find(event => event.kind === "ack"
    && event.target_id === target && event.elapsed_ms >= opening.elapsed_ms && event.profile === "HYBRID"
    && event.group === opening.group && event.connection_id === opening.connection_id
    && event.policy_id === opening.policy_id && event.policy_version === opening.policy_version) : undefined;
  if (opening?.kind === "channel_opened") {
    frames.push({ id: "opening", title: "Canale ibrido aperto", event: opening, focus: [target, "switch", "server"], zoom: 1.09,
      detail: "L’helper apre una nuova connessione e osserva il gruppo " + opening.group + "." });
  }
  if (response?.kind === "ack") {
    const elapsed = formatMs(response.elapsed_ms - (retry ?? high).elapsed_ms);
    frames.push({ id: "response", title: retry ? "Ripristino confermato" : "Risposta ibrida",
      event: response, focus: [target, "switch", "server"], zoom: 1.09,
      detail: `Il server conferma il messaggio ${response.sequence} sulla nuova connessione, ${elapsed} dopo ${retry ? "il nuovo tentativo" : "l’allarme"}.` });
  }
  const outcome = response ?? blocked;
  const continuity = outcome && otherInitial?.kind === "ack" ? events.find(event => event.kind === "ack"
    && event.target_id === other && event.elapsed_ms >= outcome.elapsed_ms
    && event.connection_id === otherInitial.connection_id && event.sequence > otherInitial.sequence) : undefined;
  if (continuity?.kind === "ack") {
    frames.push({ id: "continuity", title: nodes[other].label + " operativo", event: continuity,
      focus: ["iot", "drone", "switch", "server"], zoom: 1.03,
      detail: `${nodes[other].label} riceve l’ACK ${continuity.sequence} sulla connessione che usava prima dell’allarme.` });
  }
  return frames.sort((a, b) => a.event.elapsed_ms - b.event.elapsed_ms);
}

export function installIncident(draw: (run: LiveRun, frame: Frame | undefined, reviewing: boolean, animate: boolean) => void) {
  const panel = document.getElementById("incident")!;
  const steps = document.getElementById("incident-steps")!;
  const play = document.querySelector<HTMLButtonElement>("#incident-play")!;
  const follow = document.querySelector<HTMLButtonElement>("#incident-live")!;
  const detail = document.getElementById("incident-detail")!;
  let latest: LiveRun;
  let frames: Frame[] = [];
  let index: number | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let keys = "";
  let shown: string | undefined;

  function stop() {
    clearTimeout(timer);
    timer = undefined;
    play.textContent = "Rivedi la sequenza";
  }

  function render(animate = false) {
    const active = frames[index ?? frames.length - 1];
    const current = active?.id;
    follow.hidden = index === null;
    play.disabled = latest.status === "running" || frames.length < 2;
    detail.textContent = active?.detail ?? "In attesa dei primi eventi della VM.";
    for (const button of steps.querySelectorAll("button")) {
      if (button.dataset.frame === current) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    }
    draw(latest, active, index !== null, animate || current !== shown);
    shown = current;
  }

  function advance() {
    if (index === null || index + 1 >= frames.length) {
      stop();
      return;
    }
    index++;
    render(true);
    timer = setTimeout(advance, 1250);
  }

  play.addEventListener("click", () => {
    if (timer !== undefined) {
      stop();
      return;
    }
    index = index === null || index + 1 >= frames.length ? 0 : index;
    play.textContent = "Pausa";
    render(true);
    timer = setTimeout(advance, 1250);
  });
  follow.addEventListener("click", () => {
    stop();
    index = null;
    render(true);
  });
  return {
    update(run: LiveRun) {
      if (latest?.id !== run.id) {
        stop();
        index = null;
        shown = undefined;
      }
      latest = run;
      panel.hidden = !["transition", "ids-alert", "hybrid-unavailable", "hybrid-recovery"].includes(run.scenario);
      frames = panel.hidden ? [] : incidentFrames(run.events);
      const signature = frames.map(frame => frame.id).join(":");
      if (signature !== keys) {
        const selected = index === null ? null : steps.querySelector("[aria-current]")?.getAttribute("data-frame");
        if (selected) {
          const found = frames.findIndex(frame => frame.id === selected);
          index = found < 0 ? null : found;
        }
        keys = signature;
        steps.replaceChildren(...frames.map((frame, position) => {
          const button = document.createElement("button");
          button.type = "button";
          button.dataset.frame = frame.id;
          const caption = document.createElement("span");
          caption.textContent = frame.title;
          const time = document.createElement("time");
          time.textContent = formatSeconds(frame.event.elapsed_ms);
          button.append(caption, time);
          button.addEventListener("click", () => {
            stop();
            index = position;
            render(true);
          });
          return button;
        }));
      }
      render();
    },
    close() {
      stop();
      index = null;
      panel.hidden = true;
    },
  };
}
