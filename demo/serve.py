#!/usr/bin/env python3
"""Serve the built QSNO demo and evaluate the policy locally."""

import argparse
import importlib
import json
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "demo" / "dist"
FIELDS = {"target", "event", "battery_pct", "network", "minimum_profile",
          "client_hybrid", "hybrid_service", "alarm_active"}


class DemoServer(ThreadingHTTPServer):
    def server_bind(self):
        TCPServer.server_bind(self)
        # The offline demo binds a literal address and needs no reverse DNS lookup.
        self.server_name, self.server_port = self.server_address[:2]


def evaluate(payload, policy_type):
    if not isinstance(payload, dict) or set(payload) != FIELDS:
        raise ValueError("I parametri della prova libera sono incompleti.")
    if any(type(payload[key]) is not bool for key in ("client_hybrid", "hybrid_service", "alarm_active")):
        raise ValueError("Le opzioni di capacità, servizio e allarme devono essere booleane.")

    policy = policy_type()
    target, event = payload["target"], payload["event"]
    options = dict(minimum_profile=payload["minimum_profile"], battery_pct=payload["battery_pct"],
                   network=payload["network"], server_profiles=("CLASSIC", "HYBRID"),
                   client_profiles=("CLASSIC", "HYBRID") if payload["client_hybrid"] else ("CLASSIC",))
    # Restore the alarm for this client by replaying the same policy event.
    if payload["alarm_active"]:
        policy.decide(target, "high", **options)
    decision = policy.decide(target, event, **options)
    if decision["decision"] == "BLOCK":
        outcome = "unsupported"
    elif decision["desired_profile"] == "HYBRID" and not payload["hybrid_service"]:
        outcome = "service_unavailable"
    else:
        outcome = "profile_allowed"
    return {**decision, "alarm_active": target in policy.active_alarms,
            "outcome": outcome, "origin": "policy_simulation"}


class DemoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, policy_type, **kwargs):
        self.policy_type = policy_type
        super().__init__(*args, **kwargs)

    def list_directory(self, path):
        self.send_error(404)

    def reply(self, body, status=200):
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def do_POST(self):
        if self.path != "/api/policy":
            self.reply({"error": "Percorso sconosciuto."}, 404)
            return
        origin = "http://127.0.0.1:{}".format(self.server.server_port)
        if self.headers.get("Origin") not in (None, origin):
            self.reply({"error": "Apri la demo all’indirizzo locale indicato dal server."}, 403)
            return
        if self.headers.get_content_type() != "application/json":
            self.reply({"error": "I parametri devono essere in formato JSON."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Dimensione della richiesta non valida.")
            payload = json.loads(self.rfile.read(length))
            result = evaluate(payload, self.policy_type)
        except (ValueError, TypeError, RecursionError) as error:
            self.reply({"error": str(error)}, 400)
            return
        self.reply(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4174)
    parser.add_argument("--open-browser", action="store_true", help="Apri la demo nel browser predefinito.")
    parser.add_argument("--logic-repo", type=Path, default=ROOT,
                        help="Copia Git contenente orchestrator/policy.py, se separata.")
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Prepara la demo con npm run build nella cartella demo.")
    logic = args.logic_repo.expanduser().resolve()
    if not (logic / "orchestrator" / "policy.py").is_file():
        parser.error("Policy QSNO assente. Usa la copia integrata oppure indica --logic-repo.")
    sys.path.insert(0, str(logic))
    policy_type = importlib.import_module("orchestrator.policy").AdaptivePolicy
    handler = partial(DemoHandler, directory=str(DIST), policy_type=policy_type)
    with DemoServer(("127.0.0.1", args.port), handler) as server:
        url = "http://127.0.0.1:{}/".format(server.server_port)
        print("Demo QSNO disponibile su " + url, flush=True)
        if args.open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
