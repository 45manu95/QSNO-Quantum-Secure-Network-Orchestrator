import transition from "../replays/transition.json";
import batteryDrop from "../replays/battery-drop.json";
import unavailable from "../replays/hybrid-unavailable.json";
import transitionReport from "../../crypto/results/scenarios-vm-2026-12-04/transition/report.json?url";
import batteryReport from "../../crypto/results/scenarios-vm-2026-12-04/battery-drop/report.json?url";
import unavailableReport from "../../crypto/results/scenarios-vm-2026-12-04/hybrid-unavailable/report.json?url";

export type Client = "iot" | "drone";
export type Profile = "CLASSIC" | "HYBRID";
export type NodeId = Client | "switch" | "server" | "qsno" | "ryu" | "ids";

type PolicyFields = { policy_id: string | null; policy_version: number };
type ChannelFields = PolicyFields & { profile: Profile; group: string; connection_id: string };
export type ReplayEvent = { elapsed_ms: number; target_id: Client } & (
  | { kind: "input"; event_id: string; severity: "low" | "high" | "telemetry" | "service_ready"; battery_pct: number | null; source?: string }
  | { kind: "service_ready"; profile: "HYBRID" }
  | { kind: "ids_alert"; engine: string; signature_id: number; event_id: string; marker_to_detection_ms: number }
  | ({ kind: "decision"; desired_profile: Profile; reason: string; event_status: string } & PolicyFields)
  | ({ kind: "rule_verified"; action: "block" | "unblock" } & Partial<PolicyFields>)
  | ({ kind: "channel_opened" } & ChannelFields)
  | ({ kind: "ack"; sequence: number; first_on_connection: boolean } & ChannelFields)
  | ({ kind: "state_observed"; state: "BLOCKED"; desired_profile: Profile } & PolicyFields)
);

type Replay = {
  origin: "mininet_recording" | "loopback_recording";
  scenario: string;
  run_id: string;
  project_commit: string | null;
  network_profile: "nominal" | "degraded" | null;
  parameters: { initial_battery_pct?: number; stability_seconds?: number };
  events: ReplayEvent[];
};

export type Scenario = {
  title: string;
  subtitle: string;
  description: string;
  target: Client;
  symbol: string;
  accent: string;
  replay: Replay;
  report: string;
};

export const scenarios: Scenario[] = [
  {
    title: "Allarme sul sensore", subtitle: "Dal classico all’ibrido",
    description: "Sensore e drone partono con una connessione classica. L’allarme riguarda il sensore.",
    target: "iot", symbol: "⌁", accent: "cyan", replay: transition as Replay, report: transitionReport,
  },
  {
    title: "Batteria del drone", subtitle: "Ritorno al classico",
    description: "Il drone parte con una connessione ibrida. Il sensore comunica sul proprio canale classico.",
    target: "drone", symbol: "▣", accent: "gold", replay: batteryDrop as Replay, report: batteryReport,
  },
  {
    title: "Ibrido indisponibile", subtitle: "Blocco in caso di guasto",
    description: "Sensore e drone sono collegati sul classico. Il servizio ibrido del server è spento.",
    target: "iot", symbol: "⌑", accent: "rose", replay: unavailable as Replay, report: unavailableReport,
  },
];

export const nodes: Record<NodeId, { label: string; role: string; description: string }> = {
  iot: { label: "Sensore IoT", role: "Client", description: "Invia messaggi numerati. Il suo helper apre il collegamento richiesto da QSNO e attende la risposta del server." },
  drone: { label: "Drone", role: "Client", description: "Comunica con il server con una policy propria. Nello scenario batteria riceve due letture simulate." },
  switch: { label: "Switch", role: "Open vSwitch", description: "Inoltra i messaggi e applica il blocco del servizio classico al solo client indicato dalla regola." },
  server: { label: "Server", role: "TLS 1.3", description: "Espone un servizio classico e un servizio ibrido. Conferma con un ACK ogni messaggio valido." },
  qsno: { label: "QSNO", role: "Policy", description: "Legge allarmi e telemetria, sceglie un profilo e chiede a switch e client di applicarlo." },
  ryu: { label: "Ryu", role: "Controller SDN", description: "Installa e rimuove le regole sullo switch. QSNO ne controlla l'esito prima di chiedere il cambio al client." },
  ids: { label: "Suricata", role: "Sensore passivo", description: "Osserva il collegamento IoT e segnala il marcatore di laboratorio a QSNO." },
};

export const clients = ["iot", "drone"] as const;
export const profileName = { CLASSIC: "Classico", HYBRID: "Ibrido" };
const milliseconds = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 });
const seconds = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
export const formatMs = (ms: number) => milliseconds.format(ms) + " ms";
export const formatSeconds = (ms: number) => seconds.format(ms / 1000) + " s";

export type ClientState = {
  phase: "idle" | "waiting" | "active" | "blocked";
  desired: Profile | null;
  profile: Profile | null;
  group: string | null;
  sequence: number | null;
  connection: string | null;
  awaiting: ChannelFields | null;
  battery: number | null;
  ruleBlocksClassic: boolean;
  pending: boolean;
};

export function newNetwork(scenario: Scenario): Record<Client, ClientState> {
  const idle: ClientState = {
    phase: "idle", desired: null, profile: null, group: null, sequence: null,
    connection: null, awaiting: null, battery: null, ruleBlocksClassic: false, pending: false,
  };
  return {
    iot: { ...idle },
    drone: { ...idle, battery: scenario.replay.parameters.initial_battery_pct ?? null },
  };
}

export function observe(state: ClientState, event: ReplayEvent) {
  switch (event.kind) {
    case "input":
      if (event.battery_pct !== null) state.battery = event.battery_pct;
      break;
    case "decision":
      state.pending = event.event_status === "PENDING";
      if (!state.pending) {
        state.desired = event.desired_profile;
        if (state.profile !== state.desired) state.phase = "waiting";
      }
      break;
    case "rule_verified":
      state.ruleBlocksClassic = event.action === "block";
      if (state.ruleBlocksClassic && state.profile === "CLASSIC" && state.phase === "active") state.phase = "waiting";
      break;
    case "channel_opened":
      state.phase = "waiting";
      state.awaiting = event;
      break;
    case "ack":
      if (state.phase === "blocked" || (state.awaiting &&
        (state.awaiting.connection_id !== event.connection_id || state.awaiting.profile !== event.profile
         || state.awaiting.group !== event.group || state.awaiting.policy_id !== event.policy_id
         || state.awaiting.policy_version !== event.policy_version))) break;
      state.awaiting = null;
      state.sequence = event.sequence;
      state.group = event.group;
      state.profile = event.profile;
      state.connection = event.connection_id;
      if (event.profile === state.desired && (event.profile === "HYBRID" || !state.ruleBlocksClassic)) state.phase = "active";
      break;
    case "state_observed":
      state.phase = "blocked";
      state.awaiting = null;
      break;
  }
}

export type Step = {
  at: number;
  label: string;
  category: string;
  title: string;
  description: string;
  proof: string;
  focus: NodeId;
  event?: ReplayEvent;
};

export function stepsFor(scenario: Scenario): Step[] {
  const events = scenario.replay.events;
  const firstAcks = clients.map(target => events.find(event => event.target_id === target && event.kind === "ack"));
  const start = Math.max(...firstAcks.map(event => event?.elapsed_ms ?? 0));
  const following = events.filter(event => event.target_id === scenario.target && event.elapsed_ms > start);
  const inputs = following.filter(event => event.kind === "input");
  const telemetry = following.filter(event => event.kind === "input" && event.severity === "telemetry");
  const steps: Step[] = [{
    at: start, label: "Connessioni iniziali", category: "Avvio",
    title: "Entrambi i client comunicano",
    description: scenario.description,
    proof: "I log riportano una prima risposta valida dal server per entrambi i client.",
    focus: scenario.target,
  }];
  for (const event of following) {
    const shared = { at: event.elapsed_ms, event, focus: scenario.target };
    if (event.kind === "input" && event.severity === "high") {
      steps.push({ ...shared, label: "Allarme", category: "Evento simulato", title: "Arriva un allarme per il sensore",
        description: "QSNO riceve un evento di rischio alto. Il drone continua con la propria policy.",
        proof: "Il log indica il momento in cui QSNO ha ricevuto l’allarme.", focus: "qsno" });
    } else if (event.kind === "input" && event.severity === "telemetry") {
      const firstSample = event === telemetry[0];
      steps.push({ ...shared, label: firstSample ? "Primo campione" : "Secondo campione", category: "Batteria simulata",
        title: firstSample ? "La batteria dichiarata scende al " + event.battery_pct + "%" : "La batteria bassa è confermata",
        description: firstSample ? "Il primo campione segnala batteria bassa. QSNO verifica che la condizione duri nel tempo."
          : "È arrivato un secondo campione coerente. Con rischio basso, la policy permette il passaggio al classico.",
        proof: firstSample ? "Il valore proviene dalla telemetria simulata del drone."
          : "I due campioni distano " + formatSeconds(event.elapsed_ms - telemetry[0].elapsed_ms) + " nel log." });
    } else if (event.kind === "decision" && event.event_status === "PENDING") {
      steps.push({ ...shared, label: "In attesa", category: "Decisione in attesa", title: "Il drone resta sull’ibrido",
        description: "QSNO aspetta una seconda lettura coerente prima di cambiare il collegamento.",
        proof: "La policy è in stato PENDING. La finestra prevista è di " + scenario.replay.parameters.stability_seconds + " secondi.", focus: "qsno" });
    } else if (event.kind === "decision" && event.desired_profile === "HYBRID") {
      steps.push({ ...shared, label: "Decisione", category: "Policy", title: "QSNO richiede l’ibrido",
        description: "Per un allarme alto la policy richiede lo scambio chiavi ibrido per il sensore.",
        proof: "La decisione è registrata con versione di policy " + event.policy_version + ".", focus: "qsno" });
    } else if (event.kind === "rule_verified") {
      const blocks = event.action === "block";
      steps.push({ ...shared, label: blocks ? "Blocco classico" : "Sblocco", category: "Controllo sullo switch",
        title: blocks ? "Il classico è bloccato per il sensore" : "Il classico è di nuovo accessibile al drone",
        description: blocks ? "Ryu applica il blocco al flusso classico del solo sensore."
          : "Ryu rimuove la regola che bloccava il servizio classico per il drone.",
        proof: "Le statistiche dello switch confermano la regola attesa.", focus: "switch" });
    } else if (event.kind === "channel_opened") {
      steps.push({ ...shared, label: "Canale TLS", category: "Nuova connessione", title: "Il client apre il canale " + profileName[event.profile].toLowerCase(),
        description: "L’helper ha verificato il gruppo TLS e attende la prima risposta del server.",
        proof: "Il gruppo osservato è " + event.group + "." });
    } else if (event.kind === "ack" && event.first_on_connection) {
      const trigger = inputs.filter(input => input.elapsed_ms <= event.elapsed_ms).at(-1);
      const delay = trigger ? " Dopo " + formatMs(event.elapsed_ms - trigger.elapsed_ms)
        + (trigger.severity === "high" ? " dall’allarme." : " dal secondo campione.") : "";
      steps.push({ ...shared, label: "Prima risposta", category: "Risposta verificata", title: "Il server conferma il primo messaggio",
        description: "Il traffico applicativo riprende sulla nuova connessione " + profileName[event.profile].toLowerCase() + ".",
        proof: "ACK " + event.sequence + " su " + event.group + "." + delay });
    } else if (event.kind === "state_observed") {
      steps.push({ ...shared, label: "Sensore bloccato", category: "Esito di guasto", title: "Il sensore resta bloccato",
        description: "Il servizio ibrido è spento. Il classico resta bloccato per il sensore e il drone continua a comunicare.",
        proof: "Lo stato dell’helper è BLOCKED. La regola di blocco era stata confermata dallo switch." });
    }
  }
  const other = scenario.target === "iot" ? "drone" : "iot";
  const otherAcks = events.filter((event): event is Extract<ReplayEvent, { kind: "ack" }> =>
    event.kind === "ack" && event.target_id === other);
  const first = otherAcks[0];
  const receivedLater = otherAcks.at(-1);
  if (first && receivedLater && receivedLater.connection_id === first.connection_id
      && receivedLater.elapsed_ms > steps[steps.length - 1].at) {
    steps.push({ at: receivedLater.elapsed_ms, label: "Continuità", category: "Verifica dell’altro client",
      title: nodes[other].label + " resta connesso",
      description: "L’altro client ha continuato a ricevere risposte sulla propria connessione.",
      proof: "Gli ACK " + first.sequence + " e " + receivedLater.sequence + " hanno lo stesso identificativo di connessione.",
      focus: other, event: receivedLater });
  }
  return steps;
}

export function playbackPositions(steps: Step[]): number[] {
  return steps.reduce<number[]>((positions, step, index) => {
    positions.push(index === 0 ? 0 : positions[index - 1] + Math.max(1300, Math.min(3800, step.at - steps[index - 1].at)));
    return positions;
  }, []);
}

export function recordedTime(steps: Step[], positions: number[], now: number, index: number) {
  if (index >= steps.length - 1) return steps[index].at;
  const progress = (now - positions[index]) / (positions[index + 1] - positions[index]);
  return steps[index].at + progress * (steps[index + 1].at - steps[index].at);
}
