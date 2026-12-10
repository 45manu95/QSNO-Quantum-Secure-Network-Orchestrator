import { formatSeconds, nodes, profileName } from "./replay";
import type { ReplayEvent } from "./replay";

export type LiveRun = {
  id: string;
  scenario: string;
  profile: "nominal" | "degraded";
  status: "running" | "complete" | "failed";
  events: ReplayEvent[];
  report: boolean;
  error: string | null;
};

function description(event: ReplayEvent) {
  const name = nodes[event.target_id].label;
  switch (event.kind) {
    case "input":
      if (event.severity === "high") return name + (event.source === "suricata"
        ? " · QSNO riceve l’allarme da Suricata" : " · Allarme di prova");
      if (event.severity === "telemetry") return name + " · Batteria dichiarata al " + event.battery_pct + "%";
      if (event.severity === "service_ready") return name + " · QSNO ritenta con la protezione ibrida";
      return;
    case "service_ready":
      return "Il server torna in ascolto sulla porta del servizio ibrido";
    case "ids_alert":
      return event.engine + " · Regola " + event.signature_id + " · Segnale di laboratorio osservato";
    case "decision":
      return name + (event.event_status === "PENDING" ? " · In attesa di conferma della telemetria"
        : " · QSNO richiede il profilo " + profileName[event.desired_profile].toLowerCase());
    case "rule_verified":
      return name + (event.action === "block" ? " · Blocco del classico verificato" : " · Classico consentito sullo switch");
    case "channel_opened":
      return name + " · Canale " + event.group + " aperto";
    case "ack":
      if (event.first_on_connection) return name + " · Prima risposta valida sul canale " + event.group;
      return;
    case "state_observed":
      return name + " · Blocco confermato dall’helper";
  }
}

export function installLive(draw: (run: LiveRun | null) => void) {
  const panel = document.getElementById("live-panel")!;
  const form = panel.querySelector<HTMLFormElement>("form")!;
  const scenario = panel.querySelector<HTMLSelectElement>("#live-scenario")!;
  const profile = panel.querySelector<HTMLSelectElement>("#live-profile")!;
  const button = panel.querySelector<HTMLButtonElement>("#live-start")!;
  const report = panel.querySelector<HTMLAnchorElement>("#live-report")!;
  const timeline = panel.querySelector<HTMLOListElement>("#live-timeline")!;
  let generation = 0;
  let timer: ReturnType<typeof setTimeout>;
  let submitting = false;
  let previous: LiveRun | null = null;
  let submitError: string | null = null;

  function write(id: string, value: string) {
    const element = document.getElementById(id)!;
    if (element.textContent !== value) element.textContent = value;
  }

  function syncProfiles() {
    const nominalOnly = scenario.value === "battery-drop";
    if (nominalOnly) profile.value = "nominal";
    profile.disabled = scenario.disabled || nominalOnly;
  }

  async function refresh(token: number) {
    try {
      const response = await fetch("/api/live", { cache: "no-store" });
      if (!response.ok) throw new Error();
      const snapshot: { available: boolean; run: LiveRun | null } = await response.json();
      if (token !== generation) return;
      form.hidden = !snapshot.available;
      if (!snapshot.available) {
        write("live-status", "Console disponibile sulla VM");
        write("live-detail", "Qui puoi aprire le registrazioni e la prova libera locale.");
        return;
      }
      const run = snapshot.run;
      const changed = run?.id !== previous?.id || run?.events.length !== previous?.events.length
        || run?.status !== previous?.status;
      if (run && run.id !== previous?.id) {
        scenario.value = run.scenario;
        profile.value = run.profile;
        syncProfiles();
      }
      previous = run;
      button.disabled = submitting || run?.status === "running";
      scenario.disabled = button.disabled;
      syncProfiles();
      write("live-status", run?.status === "running" ? "Prova in corso" : run?.status === "complete"
        ? "Prova verificata" : run?.status === "failed" ? "Prova interrotta" : "Pronto per una nuova prova");
      write("live-detail", submitError ?? run?.error ?? (run ? "Esecuzione " + run.id : "Scegli scenario e rete."));
      report.hidden = !run?.report;
      if (run?.report) report.href = "/api/live/report/" + run.id;
      if (changed) {
        draw(run);
        const rows = (run?.events ?? []).flatMap(event => {
          const label = description(event);
          if (!label) return [];
          const line = document.createElement("li");
          const time = document.createElement("time");
          time.textContent = formatSeconds(event.elapsed_ms);
          const detail = document.createElement("span");
          detail.textContent = label;
          line.append(time, detail);
          return [line];
        });
        timeline.replaceChildren(...rows);
        timeline.scrollTop = timeline.scrollHeight;
      }
    } catch {
      if (token !== generation) return;
      button.disabled = true;
      write("live-status", "Console in attesa di collegamento");
      write("live-detail", "Verifica che il servizio locale della demo sia raggiungibile.");
    }
    if (token === generation) timer = setTimeout(() => void refresh(token), 350);
  }

  scenario.addEventListener("change", syncProfiles);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (submitting) return;
    submitting = button.disabled = true;
    submitError = null;
    try {
      const response = await fetch("/api/live/run", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: scenario.value, profile: profile.value }),
      });
      if (!response.ok) throw new Error((await response.json()).error);
    } catch (error) {
      submitError = error instanceof Error ? error.message : "Impossibile avviare Mininet.";
    } finally {
      submitting = false;
    }
  });

  return {
    open() {
      clearTimeout(timer);
      previous = null;
      form.hidden = true;
      button.disabled = true;
      timeline.replaceChildren();
      report.hidden = true;
      write("live-status", "Attendo la console sulla VM");
      write("live-detail", "");
      void refresh(++generation);
    },
    close() {
      generation++;
      clearTimeout(timer);
    },
  };
}
