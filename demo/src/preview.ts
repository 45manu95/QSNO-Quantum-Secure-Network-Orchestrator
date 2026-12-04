import { nodes, profileName } from "./replay";
import type { Client, Profile } from "./replay";

type Event = "low" | "high" | "reset";
export type Prediction = {
  origin: "policy_simulation";
  target_id: Client;
  desired_profile: Profile;
  reason: string;
  alarm_active: boolean;
  outcome: "profile_allowed" | "unsupported" | "service_unavailable";
};

const reasons: Record<string, string> = {
  high_risk: "Un allarme alto è attivo. La policy richiede l’ibrido per questo dispositivo.",
  service_minimum: "Il servizio richiede almeno il profilo ibrido.",
  low_battery: "La batteria dichiarata è sotto soglia e la policy consente il classico.",
  degraded_network: "La rete dichiarata è degradata e la policy consente il classico.",
  default_preference: "Con queste condizioni QSNO preferisce lo scambio chiavi ibrido.",
};

function field<T extends HTMLElement>(id: string) {
  return document.getElementById(id) as T;
}

export function installPreview(showOnMap: (target: Client, result?: Prediction) => void) {
  const form = field<HTMLFormElement>("preview-form");
  const targetInput = field<HTMLSelectElement>("preview-target");
  const network = field<HTMLSelectElement>("preview-network");
  const eventInput = field<HTMLSelectElement>("preview-event");
  const minimum = field<HTMLSelectElement>("preview-minimum");
  const battery = field<HTMLInputElement>("preview-battery");
  const capability = field<HTMLInputElement>("preview-capability");
  const service = field<HTMLInputElement>("preview-service");
  const clearAlarm = field<HTMLButtonElement>("preview-clear-alarm");
  const submit = field<HTMLButtonElement>("preview-submit");
  const title = field("prediction-title");
  const reason = field("prediction-reason");
  const evidence = field("prediction-evidence");
  const alarm = field("preview-alarm");
  const alarms: Record<Client, boolean> = { iot: false, drone: false };
  let pending: AbortController | undefined;

  function target() {
    return targetInput.value as Client;
  }

  function drawAlarm() {
    const active = alarms[target()];
    alarm.textContent = active ? "Allarme attivo" : "Allarme assente";
    alarm.dataset.active = String(active);
    clearAlarm.disabled = !active || Boolean(pending);
  }

  function drawBattery() {
    field("battery-value").textContent = battery.value + "%";
    battery.setAttribute("aria-valuetext", battery.value + "%");
  }

  function tidy() {
    pending?.abort();
    pending = undefined;
    submit.disabled = false;
    drawAlarm();
  }

  function initial() {
    title.textContent = "Esito previsto";
    reason.textContent = "Premi «Prova i parametri» per calcolare la scelta con la policy di QSNO.";
    evidence.textContent = "Modalità didattica. I risultati sono simulati.";
    showOnMap(target());
    drawAlarm();
  }

  function reset() {
    tidy();
    form.reset();
    alarms.iot = alarms.drone = false;
    drawBattery();
    initial();
  }

  async function run(event: Event) {
    tidy();
    const config = {
      target: target(), event, battery_pct: battery.valueAsNumber, network: network.value,
      minimum_profile: minimum.value, client_hybrid: capability.checked, hybrid_service: service.checked,
      alarm_active: alarms[target()],
    };
    const request = new AbortController();
    pending = request;
    submit.disabled = true;
    drawAlarm();
    try {
      const response = await fetch("/api/policy", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(config), signal: request.signal,
      });
      if (!response.headers.get("content-type")?.includes("application/json")) {
        throw new Error("Per la prova libera avvia il servizio Python locale della demo.");
      }
      const result = await response.json() as Prediction & { error?: string };
      if (!response.ok || result.origin !== "policy_simulation") {
        throw new Error(result.error ?? "Il servizio locale non ha restituito una decisione valida.");
      }
      if (pending !== request) return;
      alarms[config.target] = result.alarm_active;
      const wanted = profileName[result.desired_profile];
      if (result.outcome === "unsupported") {
        title.textContent = "Connessione bloccata";
        reason.textContent = reasons[result.reason] + " Il dispositivo non supporta il profilo richiesto.";
      } else if (result.outcome === "service_unavailable") {
        title.textContent = "Connessione bloccata";
        reason.textContent = reasons[result.reason] + " Il servizio ibrido è spento. Il classico rimane bloccato.";
      } else {
        title.textContent = wanted + " richiesto";
        reason.textContent = reasons[result.reason] ?? "La policy ha selezionato il profilo indicato.";
      }
      evidence.textContent = nodes[config.target].label + " · Batteria " + config.battery_pct + "% · Rete "
        + (config.network === "nominal" ? "nominale" : "degradata");
      showOnMap(config.target, result);
    } catch (error) {
      if (pending !== request) return;
      title.textContent = "Esito indisponibile";
      reason.textContent = error instanceof Error ? error.message : "Impossibile raggiungere il servizio locale.";
      evidence.textContent = "";
      showOnMap(config.target);
    } finally {
      if (pending === request) {
        pending = undefined;
        submit.disabled = false;
        drawAlarm();
      }
    }
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    void run(eventInput.value as Event);
  });
  clearAlarm.addEventListener("click", () => {
    eventInput.value = "low";
    void run("reset");
  });
  field("preview-reset").addEventListener("click", reset);
  targetInput.addEventListener("change", () => {
    tidy();
    initial();
  });
  battery.addEventListener("input", drawBattery);
  return { reset, cancel: tidy };
}
