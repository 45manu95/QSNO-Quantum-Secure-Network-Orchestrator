const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { chromium } = require("playwright");

const origin = process.env.QSNO_DEMO_URL;
assert(origin, "L’indirizzo della demo estratta è richiesto.");
const executablePath = process.env.QSNO_CHROMIUM_PATH;

async function main() {
  const browser = await chromium.launch({
    ...(executablePath ? { executablePath } : { channel: "chromium" }),
    headless: true,
    args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
  });
  try {
    const errors = [];
    const external = [];
    const page = await browser.newPage({ viewport: { width: 1440, height: 930 }, acceptDownloads: true });
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/*", route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    await page.goto(origin);
    await page.locator("#canvas-host canvas").waitFor();
    assert.equal(await page.locator("#view-3d").getAttribute("aria-pressed"), "true");
    const surface = await page.locator("#canvas-host canvas").evaluate(canvas => {
      const rect = canvas.getBoundingClientRect();
      return { w: rect.width, h: rect.height, webgl: Boolean(canvas.getContext("webgl2")) };
    });
    assert(surface.w > 650 && surface.h > 300 && surface.webgl);
    const client = name => page.locator(".client-card").filter({ hasText: name });
    const state = name => client(name).locator(".client-status").innerText();
    const step = name => page.getByRole("button", { name, exact: true }).click();
    const clock = () => page.locator("#clock").innerText();
    assert.equal(await state("Sensore IoT"), "Classico");
    await page.waitForTimeout(250);
    const iotLabel = page.locator(".node-label").filter({ hasText: "Sensore IoT" });
    const original = await iotLabel.boundingBox();
    const area = await page.locator("#canvas-host canvas").boundingBox();
    await page.mouse.move(area.x + area.width * 0.53, area.y + area.height * 0.45);
    await page.mouse.down();
    await page.mouse.move(area.x + area.width * 0.64, area.y + area.height * 0.50, { steps: 10 });
    await page.mouse.up();
    await page.waitForFunction(x => {
      const label = document.querySelector('.node-label[data-tone="classic"]');
      return Math.abs(label.getBoundingClientRect().x - x) > 10;
    }, original.x);
    await step("Ripristina vista");
    await page.waitForFunction(x => {
      const label = document.querySelector('.node-label[data-tone="classic"]');
      return Math.abs(label.getBoundingClientRect().x - x) < 3;
    }, original.x);

    await step("Allarme");
    assert.match(await page.locator("#observation-title").innerText(), /allarme per il sensore/i);
    await step("Segui gli eventi");
    await step("Blocco classico");
    await page.waitForFunction(x => {
      const label = [...document.querySelectorAll(".node-label")].find(node => node.textContent === "Sensore IoT");
      return Math.abs(label.getBoundingClientRect().x - x) > 10;
    }, original.x);
    await step("Ripristina vista");
    assert.equal(await page.locator("#follow-camera").getAttribute("aria-pressed"), "false");
    await step("Canale TLS");
    assert.equal(await state("Sensore IoT"), "In collegamento");
    await step("Prima risposta");
    assert.equal(await state("Sensore IoT"), "Ibrido");
    assert.equal(await state("Drone"), "Classico");
    await page.getByText("Dettagli della prova", { exact: true }).click();
    assert.match(await page.locator("#evidence-fields").innerText(), /X25519MLKEM768/);
    const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: /Scarica il rapporto/ }).click()]);
    assert.equal(JSON.parse(await readFile(await download.path(), "utf8")).scenario, "transition");

    await page.getByRole("button", { name: /Batteria del drone/ }).click();
    assert.equal(await state("Drone"), "Ibrido");
    assert.match(await client("Drone").innerText(), /Batteria 80%/);
    await step("In attesa");
    assert.match(await client("Drone").innerText(), /In attesa di conferma.*Batteria 25%/);
    assert.equal(await state("Drone"), "Ibrido");
    await step("Secondo campione");
    assert.match(await page.locator("#observation-proof").innerText(), /10,021 s/);
    await step("Prima risposta");
    assert.equal(await state("Drone"), "Classico");
    assert.equal(await state("Sensore IoT"), "Classico");
    await step("Ricomincia");
    const start = await clock();
    await page.locator("#speed").selectOption("2");
    await step("Riproduci");
    await page.waitForTimeout(480);
    assert.notEqual(await clock(), start);
    await step("Pausa");
    const paused = await clock();
    await page.waitForTimeout(300);
    assert.equal(await clock(), paused);
    await page.locator("#position").focus();
    await page.keyboard.press("End");
    assert.equal(await state("Drone"), "Classico");
    assert.match(await page.locator("#observation-title").innerText(), /Sensore IoT resta connesso/i);

    await page.getByRole("button", { name: /Ibrido indisponibile/ }).click();
    await step("Sensore bloccato");
    assert.equal(await state("Sensore IoT"), "Bloccato");
    assert.equal(await state("Drone"), "Classico");
    await page.locator(".node-label").filter({ hasText: "Switch" }).click();
    assert.equal(await page.locator("#node-title").innerText(), "Switch");
    await step("Schema");
    assert.equal(await page.locator("#flat-map").isVisible(), true);
    assert.equal(await state("Sensore IoT"), "Bloccato");
    await step("3D");
    assert.equal(await page.locator("#canvas-host canvas").isVisible(), true);

    await page.getByRole("button", { name: /Prova libera/ }).click();
    assert.equal(await page.locator("#origin-label").innerText(), "Simulazione della policy");
    assert.equal(await page.locator("#playback").isVisible(), false);
    async function submit(expected) {
      const request = page.waitForResponse(response => response.url().endsWith("/api/policy"));
      await step("Prova i parametri");
      assert.equal((await request).status(), 200);
      await page.waitForFunction(value => document.querySelector("#prediction-title").textContent === value, expected);
    }
    await submit("Classico richiesto");
    await page.locator("#preview-event").selectOption("high");
    await submit("Ibrido richiesto");
    assert.equal(await page.locator("#preview-alarm").innerText(), "Allarme attivo");
    await page.locator("#preview-event").selectOption("low");
    await submit("Ibrido richiesto");
    await page.getByText("Capacità e disponibilità del servizio", { exact: true }).click();
    await page.locator("#preview-service").uncheck();
    assert.equal(await page.locator("#prediction-title").innerText(), "Esito previsto");
    assert.equal(await page.locator("#preview-alarm").innerText(), "Allarme attivo");
    await submit("Connessione bloccata");
    assert.match(await page.locator("#prediction-reason").innerText(), /servizio ibrido è spento/);
    await page.locator("#preview-service").check();
    await page.locator("#preview-capability").uncheck();
    await submit("Connessione bloccata");
    assert.match(await page.locator("#prediction-reason").innerText(), /dispositivo non supporta/);
    const resetResponse = page.waitForResponse(response => response.url().endsWith("/api/policy"));
    await step("Azzera allarme");
    assert.equal((await resetResponse).status(), 200);
    await page.waitForFunction(() => document.querySelector("#prediction-title").textContent === "Classico richiesto");
    assert.equal(await page.locator("#preview-alarm").innerText(), "Allarme assente");
    await page.locator("#preview-capability").check();
    await page.locator("#preview-target").selectOption("drone");
    function battery(value) {
      return page.locator("#preview-battery").evaluate((input, n) => {
        input.value = String(n);
        input.dispatchEvent(new Event("input", { bubbles: true }));
      }, value);
    }
    await battery(30);
    await submit("Ibrido richiesto");
    await battery(29);
    assert.equal(await page.locator("#prediction-title").innerText(), "Esito previsto");
    await submit("Classico richiesto");
    await page.locator("#preview-minimum").selectOption("HYBRID");
    await submit("Ibrido richiesto");
    await step("Ricomincia");
    assert.equal(await page.locator("#prediction-title").innerText(), "Esito previsto");
    assert.equal(await page.locator("#preview-target").inputValue(), "iot");
    assert.equal(await page.locator("#preview-battery").inputValue(), "25");
    await page.getByRole("button", { name: /Allarme sul sensore/ }).click();
    assert.equal(await page.locator("#origin-label").innerText(), "Registrazione Mininet");
    assert.equal(await page.locator("#playback").isVisible(), true);

    await page.getByRole("button", { name: /Mininet in diretta/ }).click();
    await page.getByRole("status").filter({ hasText: "Console disponibile sulla VM" }).waitFor();
    assert.equal(await page.locator("#live-form").isVisible(), false);
    await page.getByRole("button", { name: /Allarme sul sensore/ }).click();
    assert.deepEqual(errors, []);
    assert.deepEqual(external, []);

    // Exercise the browser's live controls with controlled observations.
    const live = await browser.newPage({ reducedMotion: "reduce" });
    const id = "0123456789abcdef";
    const alertId = "suricata-1004201-10";
    const initialIoT = { kind: "ack", target_id: "iot", elapsed_ms: 10, group: "X25519", profile: "CLASSIC",
      sequence: 1, connection_id: "iot-classic", first_on_connection: true, policy_id: "iot-start", policy_version: 1 };
    const initialDrone = { ...initialIoT, target_id: "drone", elapsed_ms: 15, connection_id: "drone-classic" };
    const opened = { kind: "channel_opened", target_id: "iot", elapsed_ms: 120, group: "X25519MLKEM768",
      profile: "HYBRID", connection_id: "iot-hybrid", policy_id: alertId, policy_version: 2 };
    let active = null;
    await live.route("**/api/live", route => route.fulfill({ json: { available: true, run: active } }));
    await live.route("**/api/live/run", route => {
      assert.deepEqual(route.request().postDataJSON(), { scenario: "ids-alert", profile: "degraded" });
      active = { id, scenario: "ids-alert", profile: "degraded", status: "running", report: false, error: null,
        events: [
          { kind: "decision", target_id: "iot", elapsed_ms: 3, desired_profile: "CLASSIC", event_status: "PROCESSED" },
          { kind: "decision", target_id: "drone", elapsed_ms: 5, desired_profile: "CLASSIC", event_status: "PROCESSED" },
          initialIoT, initialDrone,
          { kind: "ids_alert", target_id: "iot", elapsed_ms: 65, engine: "Suricata", signature_id: 1004201, event_id: alertId },
          { kind: "input", target_id: "iot", elapsed_ms: 67, severity: "high", source: "suricata", event_id: alertId },
          { kind: "decision", target_id: "iot", elapsed_ms: 90, desired_profile: "HYBRID",
            reason: "high_risk", event_status: "PROCESSED" },
          { kind: "rule_verified", target_id: "iot", elapsed_ms: 100, action: "block" }, opened,
          { ...opened, kind: "ack", elapsed_ms: 130, sequence: 3, first_on_connection: true, connection_id: "unrelated" },
        ] };
      return route.fulfill({ status: 202, json: { id } });
    });
    await live.goto(origin);
    await live.getByRole("button", { name: /Mininet in diretta/ }).click();
    await live.locator("#live-scenario").selectOption("battery-drop");
    assert.equal(await live.locator("#live-profile").isDisabled(), true);
    await live.locator("#live-scenario").selectOption("ids-alert");
    await live.locator("#live-profile").selectOption("degraded");
    await live.getByRole("button", { name: "Avvia prova Mininet" }).click();
    await live.getByText("Sensore IoT · Blocco del classico verificato").waitFor();
    assert.equal(await live.getByText("Suricata · Regola 1004201 · Segnale di laboratorio osservato").isVisible(), true);
    assert.equal(await live.getByText("Sensore IoT · QSNO riceve l’allarme da Suricata").isVisible(), true);
    assert.equal(await live.locator("#live-start").isDisabled(), true);
    assert.equal(await live.getByRole("button", { name: "Suricata", exact: true }).isVisible(), true);
    assert.equal(await live.locator("#follow-camera").isVisible(), false);
    assert.equal(await live.locator('#incident-steps button[data-frame="response"]').count(), 0);
    active = { ...active, status: "complete", report: true, events: [
      ...active.events,
      { ...opened, kind: "ack", elapsed_ms: 140, sequence: 4, first_on_connection: true },
      { ...initialDrone, elapsed_ms: 160, sequence: 5, first_on_connection: false, connection_id: "different-drone" },
      { ...initialDrone, elapsed_ms: 180, sequence: 6, first_on_connection: false },
    ] };
    await live.getByText("Prova verificata", { exact: true }).waitFor();
    assert.match(await live.locator("#live-node").innerText(), /X25519MLKEM768/);
    const reportLink = live.getByRole("link", { name: "Scarica il nuovo rapporto" });
    assert.equal(await reportLink.getAttribute("href"), "/api/live/report/" + id);
    assert.deepEqual(await live.locator("#incident-steps button").evaluateAll(buttons => buttons.map(button => button.dataset.frame)),
      ["baseline", "detection", "alarm", "rule", "opening", "response", "continuity"]);
    assert.match(await live.locator("#incident-detail").innerText(), /ACK 6/);
    await live.locator('#incident-steps button[data-frame="response"]').click();
    assert.match(await live.locator("#incident-detail").innerText(), /messaggio 4.*73 ms/);
    assert.equal(await live.locator("#origin-label").innerText(), "Registrazione della prova");
    assert.equal(await live.locator('#flat-map .flat-line[data-block-classic="true"][data-tone="hybrid"]').count(), 1);
    await live.locator('#incident-steps button[data-frame="baseline"]').click();
    assert.match(await live.locator("#live-node").innerText(), /Ultimo gruppo osservato X25519$/);
    await live.getByRole("button", { name: "Rivedi la sequenza", exact: true }).click();
    await live.locator('#incident-steps button[data-frame="detection"][aria-current="step"]').waitFor();
    await live.locator("#incident-play").click();
    assert.equal(await live.locator("#incident-play").innerText(), "Rivedi la sequenza");
    await live.getByRole("button", { name: "Torna agli eventi correnti" }).click();
    assert.equal(await live.locator("#origin-label").innerText(), "Mininet in diretta");
    assert.match(await live.locator("#live-node").innerText(), /X25519MLKEM768/);

    const recoveryId = "0123456789abcdea";
    const recovering = { ...opened, elapsed_ms: 510, policy_id: "iot-hybrid-restored", policy_version: 3 };
    await live.unroute("**/api/live/run");
    await live.route("**/api/live/run", route => {
      assert.deepEqual(route.request().postDataJSON(), { scenario: "hybrid-recovery", profile: "degraded" });
      active = { ...active, id: recoveryId, scenario: "hybrid-recovery", status: "running", report: false,
        events: [
          ...active.events.filter(event => event.elapsed_ms < 120 && event.kind !== "ids_alert"),
          { kind: "state_observed", target_id: "iot", elapsed_ms: 123, state: "BLOCKED", desired_profile: "HYBRID",
            policy_id: alertId, policy_version: 2 },
          { kind: "service_ready", target_id: "iot", elapsed_ms: 500, profile: "HYBRID" },
        ] };
      return route.fulfill({ status: 202, json: { id: recoveryId } });
    });
    await live.locator("#live-scenario").selectOption("hybrid-recovery");
    await live.locator("#live-start").click();
    await live.getByRole("button", { name: /Servizio ibrido in ascolto/ }).waitFor();
    assert.match(await live.locator("#live-node").innerText(), /· Bloccato/);
    assert.equal(await live.locator('#incident-steps button[data-frame="response"]').count(), 0);

    active = { ...active, events: [
      ...active.events,
      { kind: "input", target_id: "iot", elapsed_ms: 502, severity: "service_ready",
        event_id: recovering.policy_id, battery_pct: null },
      { ...recovering, kind: "decision", elapsed_ms: 503, desired_profile: "HYBRID", event_status: "PROCESSED" },
      recovering,
      { ...recovering, kind: "ack", elapsed_ms: 515, sequence: 5, policy_version: 2, first_on_connection: true },
    ] };
    await live.getByRole("button", { name: /Canale ibrido aperto/ }).waitFor();
    assert.match(await live.locator("#live-node").innerText(), /· In collegamento/);
    assert.equal(await live.locator('#incident-steps button[data-frame="response"]').count(), 0);

    active = { ...active, status: "complete", report: true, events: [
      ...active.events,
      { ...recovering, kind: "ack", elapsed_ms: 520, sequence: 6, first_on_connection: true },
      { ...initialDrone, elapsed_ms: 530, sequence: 7, first_on_connection: false },
    ] };
    await live.getByRole("button", { name: /Ripristino confermato/ }).waitFor();
    assert.deepEqual(await live.locator("#incident-steps button").evaluateAll(buttons => buttons.map(button => button.dataset.frame)),
      ["baseline", "alarm", "rule", "blocked", "ready", "retry", "opening", "response", "continuity"]);
    assert.match(await live.locator("#live-node").innerText(), /X25519MLKEM768/);
    assert.equal(await live.locator('#flat-map .flat-line[data-block-classic="true"][data-tone="hybrid"]').count(), 1);
    assert.equal(await reportLink.getAttribute("href"), "/api/live/report/" + recoveryId);

    const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
    await mobile.goto(origin);
    assert.equal(await mobile.locator("#flat-map").isVisible(), true);
    await mobile.getByRole("button", { name: /Batteria del drone/ }).click();
    await mobile.getByRole("button", { name: "In attesa", exact: true }).click();
    assert.match(await mobile.locator("#observation-title").innerText(), /resta sull’ibrido/);
    assert(await mobile.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));

    const fallback = await browser.newPage();
    await fallback.addInitScript(() => {
      const originalContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
        return kind === "webgl2" ? null : originalContext.call(this, kind, ...args);
      };
    });
    await fallback.goto(origin);
    assert.equal(await fallback.locator("#flat-map").isVisible(), true);
    assert.equal(await fallback.locator("#view-3d").isDisabled(), true);
    await fallback.getByRole("button", { name: "Prima risposta", exact: true }).click();
    assert.match(await fallback.locator("#observation-title").innerText(), /conferma il primo messaggio/);
    console.log("Replay, 3D, prova libera e controlli della console Mininet verificati in Chrome senza traffico verso Internet.");
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
