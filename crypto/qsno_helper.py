"""QSNO endpoint control over a private Unix socket."""

import argparse
import ipaddress
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from contextlib import nullcontext
from pathlib import Path

if __package__:
    from .tls_channel import ChannelError, PROFILES, TLSChannel
else:
    from tls_channel import ChannelError, PROFILES, TLSChannel


IDENTIFIER = re.compile(r"[A-Za-z0-9._-]{1,64}")
MAX_LINE = 16384
COMMON = {"schema_version", "message_type", "request_id", "run_id", "target_id", "action"}
POLICY = {"policy_id", "policy_version", "timeout_ms", "reason"}
PROFILES_CONFIGURED = tuple(profile.upper() for profile in PROFILES)


def initial_state(profiles=PROFILES_CONFIGURED):
    return {
        "status": "IDLE",
        "policy_id": None,
        "policy_version": 0,
        "desired_profile": None,
        "observed_profile": None,
        "observed_group": None,
        "certificate_ok": False,
        "application_ack": False,
        "connection_id": None,
        "last_acked_seq": None,
        "supported_profiles": list(profiles),
    }


def build_response(request, state, started, error=None):
    return {
        "schema_version": 1,
        "message_type": "response",
        "request_id": request["request_id"],
        "run_id": request["run_id"],
        "target_id": request["target_id"],
        "action": request["action"],
        "ok": error is None,
        "state": dict(state),
        "error": error,
        "duration_ms": (time.monotonic() - started) * 1000,
    }


def get_status_response(request, state):
    if request["action"] != "get_status":
        raise ValueError("Azione non gestita")
    return build_response(request, state, time.monotonic())


def unique_fields(pairs):
    request = {}
    for key, value in pairs:
        if key in request:
            raise ValueError("Campo JSON duplicato")
        request[key] = value
    return request


def identifier(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def validate_request(request, run_id, target_id):
    if type(request.get("schema_version")) is not int or request["schema_version"] != 1:
        return "unsupported_schema", "Attesa la versione 1."
    if request.get("message_type") != "request":
        return "malformed_request", "Atteso un messaggio di richiesta."
    if request["run_id"] != run_id:
        return "wrong_run", "Identificativo di prova diverso da quello dell'helper."
    if request["target_id"] != target_id:
        return "wrong_target", "Richiesta per un altro dispositivo."

    action = request["action"]
    fields = COMMON if action == "get_status" else COMMON | POLICY
    if action == "set_profile":
        fields = fields | {"required_profile"}
    if action not in ("get_status", "set_profile", "stop") or set(request) != fields:
        return "malformed_request", "Azione sconosciuta o campi inattesi."
    if action == "get_status":
        return None
    if (
        not identifier(request["policy_id"])
        or type(request["policy_version"]) is not int
        or request["policy_version"] < 1
        or type(request["timeout_ms"]) is not int
        or not 100 <= request["timeout_ms"] <= 30000
        or not isinstance(request["reason"], str)
        or not 1 <= len(request["reason"]) <= 256
        or (action == "set_profile" and request["required_profile"] not in PROFILES_CONFIGURED)
    ):
        return "malformed_request", "Campi della policy non validi."
    return None


class Helper:
    def __init__(self, config, events):
        self.config = config
        self.events = events
        self.state = initial_state(config.profiles)
        self.channel = None
        self.sequence = 0
        self.last_ack = None
        self.pending = None
        self.history = OrderedDict()
        self.lock = threading.Lock()
        # A TLS worker accepts one request and returns one reply at a time.
        self.io_lock = threading.Lock()
        self.sending = False
        self.traffic_wakeup = threading.Event()
        self.traffic_done = threading.Event()

    def record(self, event_type, **fields):
        if self.events is None:
            return
        fields.setdefault("monotonic_ns", time.monotonic_ns())
        record = {"event": event_type, "run_id": self.config.run_id,
                  "target_id": self.config.target_id, **fields}
        try:
            self.events.write(json.dumps(record) + "\n")
        except OSError as error:
            print(f"Registro delle misure interrotto: {error}", file=sys.stderr, flush=True)
            self.events = None

    def reject(self, request, started, code, detail):
        return build_response(request, self.state, started,
                              {"code": code, "phase": "validation", "detail": detail})

    def reset_observation(self, status):
        self.state.update(status=status, observed_profile=None, observed_group=None,
                          certificate_ok=False, application_ack=False, connection_id=None)

    def remember(self, request, response):
        self.history[request["request_id"]] = (request, response)
        if len(self.history) > 128:
            self.history.popitem(last=False)
        return response

    def handle(self, request):
        started = time.monotonic()
        if not isinstance(request, dict) or not all(
            identifier(request.get(key)) for key in ("request_id", "run_id", "target_id", "action")
        ):
            return None
        with self.lock:
            if (self.pending is None and not self.sending and self.channel
                    and self.channel.process.poll() is not None):
                self.channel.close()
                self.channel = None
                self.reset_observation("BLOCKED")

            problem = validate_request(request, self.config.run_id, self.config.target_id)
            if problem:
                return self.reject(request, started, *problem)

            request_id = request["request_id"]
            if request_id in self.history:
                previous, response = self.history[request_id]
                if request == previous:
                    return response
                return self.reject(request, started, "request_id_conflict",
                                   "Lo stesso request_id identifica un altro comando.")
            if self.pending and request_id == self.pending["request_id"]:
                if request != self.pending:
                    return self.reject(request, started, "request_id_conflict",
                                       "Lo stesso request_id identifica un comando in corso.")
                return self.reject(request, started, "busy", "Comando identico già in esecuzione.")
            if request["action"] == "get_status":
                return self.remember(request, build_response(request, self.state, started))
            if self.pending:
                return self.reject(request, started, "busy", "Una transizione è in corso.")
            if request["policy_version"] <= self.state["policy_version"]:
                response = self.reject(request, started, "stale_policy", "Versione di policy obsoleta.")
                return self.remember(request, response)

            started = time.monotonic()
            deadline = started + request["timeout_ms"] / 1000
            desired = request.get("required_profile")
            previous = self.channel
            reuse = (previous is not None and desired is not None
                     and self.state["observed_profile"] == desired)
            self.pending = request
            self.state.update(policy_id=request["policy_id"], policy_version=request["policy_version"],
                              desired_profile=desired)
            self.reset_observation("TRANSITION")

        # An obsolete channel may be waiting for an ACK on a link already blocked by SDN.
        if previous is not None and not reuse:
            previous.interrupt()
        if not self.io_lock.acquire(timeout=max(0, deadline - time.monotonic())):
            if previous is not None:
                previous.interrupt()
            self.io_lock.acquire()
        try:
            with self.lock:
                channel = self.channel
                reuse = (reuse and channel is previous and channel.process is not None
                         and channel.process.poll() is None)
            channel, ack, error = self.apply(request, channel, reuse, deadline)
            with self.lock:
                self.channel = channel
                if error is not None:
                    self.reset_observation("BLOCKED" if channel is None else "TRANSITION")
                elif channel is None:
                    self.reset_observation("IDLE")
                    self.last_ack = None
                else:
                    self.record_switch(ack)
                    self.save_ack(ack)
                    self.state.update(status=desired + "_ACTIVE", observed_profile=desired,
                                      observed_group=channel.group, certificate_ok=True,
                                      application_ack=True, connection_id=channel.connection_id)
                self.pending = None
                self.traffic_wakeup.set()
                return self.remember(request, build_response(request, self.state, started, error))
        finally:
            self.io_lock.release()

    def apply(self, request, channel, reuse, deadline):
        desired = request.get("required_profile")
        try:
            if channel is not None and not reuse:
                channel.close()
                channel = None
            if time.monotonic() >= deadline:
                raise ChannelError("timeout", "cleanup", "Scadenza durante la chiusura del canale.")
            if desired is None:
                return None, None, None
            if desired not in self.config.profiles:
                raise ChannelError("unsupported_profile", "configuration", "Profilo non disponibile.")
            if channel is None:
                channel = TLSChannel(desired)
                port = self.config.classic_port if desired == "CLASSIC" else self.config.hybrid_port
                started_ns = time.monotonic_ns()
                channel.open(self.config.tls_worker, self.config.host, port, self.config.ca,
                             self.config.server_name, deadline)
                opened_ns = time.monotonic_ns()
                self.record("channel_opened", monotonic_ns=opened_ns, connection_id=channel.connection_id,
                            profile=desired, observed_group=channel.group, policy_id=request["policy_id"],
                            policy_version=request["policy_version"], channel_open_started_ns=started_ns,
                            open_to_verified_tls_ms=(opened_ns - started_ns) / 1e6)
            ack = self.confirm_message(channel, request, "policy", deadline)
            return channel, ack, None
        except ChannelError as error:
            failure = error.error
        except subprocess.TimeoutExpired as error:
            failure = {"code": "internal_error", "phase": "cleanup", "detail": str(error)}
        except OSError as error:
            failure = {"code": "internal_error", "phase": "internal", "detail": str(error)}

        if channel is not None:
            try:
                channel.close()
            except (OSError, subprocess.TimeoutExpired) as error:
                return channel, None, {"code": "internal_error", "phase": "cleanup", "detail": str(error)}
        return None, None, failure

    def confirm_message(self, channel, policy, source, deadline):
        self.sequence += 1
        sequence = self.sequence
        message = {
            "profile": channel.profile,
            "observed_group": channel.group,
            "connection_id": channel.connection_id,
            "policy_id": policy["policy_id"],
            "policy_version": policy["policy_version"],
            "sequence": sequence,
            "source": source,
        }
        self.record("message_attempt", **message)
        try:
            channel.confirm(self.config.run_id, self.config.target_id, sequence, deadline,
                            self.config.message_bytes)
        except ChannelError as error:
            self.record("ack_failure", **message, error_code=error.error["code"])
            raise
        except OSError:
            self.record("ack_failure", **message, error_code="internal_error")
            raise
        ack = dict(message, monotonic_ns=time.monotonic_ns())
        self.record("ack", **ack)
        return ack

    def save_ack(self, ack):
        self.last_ack = ack
        self.state["last_acked_seq"] = ack["sequence"]

    def record_switch(self, ack):
        previous = self.last_ack
        if previous and previous["profile"] != ack["profile"]:
            self.record("profile_switch", **ack, previous_profile=previous["profile"],
                        previous_connection_id=previous["connection_id"],
                        previous_sequence=previous["sequence"],
                        previous_ack_ns=previous["monotonic_ns"],
                        ack_gap_ms=(ack["monotonic_ns"] - previous["monotonic_ns"]) / 1_000_000)

    def send_periodic(self):
        with self.io_lock:
            with self.lock:
                channel = self.channel
                if (self.pending or channel is None
                        or self.state["status"] != channel.profile + "_ACTIVE"):
                    return
                policy = dict(self.state)
                self.sending = True
            try:
                deadline = time.monotonic() + self.config.ack_timeout_ms / 1000
                ack = self.confirm_message(channel, policy, "periodic", deadline)
            except (ChannelError, OSError):
                try:
                    channel.close()
                except (OSError, subprocess.TimeoutExpired) as error:
                    self.record("channel_cleanup_error", connection_id=channel.connection_id,
                                detail=str(error))
                else:
                    channel = None
                with self.lock:
                    self.channel = channel
                    if self.pending is None:
                        self.reset_observation("BLOCKED" if channel is None else "TRANSITION")
            else:
                with self.lock:
                    self.save_ack(ack)
            finally:
                with self.lock:
                    self.sending = False

    def traffic_loop(self):
        interval = self.config.interval_ms / 1000
        next_message = time.monotonic() + interval
        while not self.traffic_done.is_set():
            if self.traffic_wakeup.wait(max(0, next_message - time.monotonic())):
                self.traffic_wakeup.clear()
                next_message = time.monotonic() + interval
            elif not self.traffic_done.is_set():
                started = time.monotonic()
                self.send_periodic()
                next_message = max(started + interval, time.monotonic())


def reject_constant(value):
    raise ValueError("Numero JSON non finito: " + value)


class ControlRequest(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            deadline = time.monotonic() + 2
            line = bytearray()
            while len(line) <= MAX_LINE and b"\n" not in line:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                self.request.settimeout(remaining)
                chunk = self.request.recv(min(4096, MAX_LINE + 1 - len(line)))
                if not chunk:
                    return
                line.extend(chunk)
            if len(line) > MAX_LINE or line.count(b"\n") != 1 or not line.endswith(b"\n"):
                return
            request = json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields,
                                 parse_constant=reject_constant)
            response = self.server.helper.handle(request)
            if response is not None:
                self.request.settimeout(2)
                self.request.sendall((json.dumps(response) + "\n").encode())
        except (OSError, ValueError, RecursionError):
            return


class ControlServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    pass


def serve(config):
    socket_path = Path(config.socket_path).expanduser().resolve()
    directory = socket_path.parent.stat()
    if directory.st_uid != os.geteuid() or directory.st_mode & 0o077:
        raise ValueError("Il socket richiede una directory privata di proprietà dell'utente.")
    if config.events is None:
        log_context = nullcontext()
    else:
        log_context = Path(config.events).expanduser().open("x", encoding="utf-8", buffering=1)
    with log_context as events:
        serve_control(config, socket_path, events)


def serve_control(config, socket_path, events):
    helper = Helper(config, events)
    server = ControlServer(str(socket_path), ControlRequest, bind_and_activate=False)
    server.helper = helper
    traffic_thread = None
    bound = False
    try:
        server.server_bind()
        bound = True
        socket_path.chmod(0o600)
        helper.record("helper_started", interval_ms=config.interval_ms, ack_timeout_ms=config.ack_timeout_ms,
                      message_bytes=config.message_bytes)
        server.server_activate()
        if config.interval_ms:
            traffic_thread = threading.Thread(target=helper.traffic_loop)
            traffic_thread.start()
        print(f"In ascolto: {socket_path}", flush=True)
        server.serve_forever()
    finally:
        helper.traffic_done.set()
        helper.traffic_wakeup.set()
        server.server_close()
        if traffic_thread is not None:
            traffic_thread.join()
        try:
            if helper.channel is not None:
                helper.channel.close()
        finally:
            if bound:
                socket_path.unlink()


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Porta fuori intervallo.")
    return port


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket_path")
    parser.add_argument("--run-id", default="demo-001")
    parser.add_argument("--target-id", choices=("iot", "drone"), default="iot")
    parser.add_argument("--tls-worker", type=lambda p: Path(p).expanduser().resolve())
    parser.add_argument("--ca", type=lambda p: Path(p).expanduser().resolve())
    parser.add_argument("--host", type=lambda ip: str(ipaddress.IPv4Address(ip)), default="127.0.0.1")
    parser.add_argument("--server-name", default="qsno-server")
    parser.add_argument("--classic-port", type=port_number, default=PROFILES["classic"]["port"])
    parser.add_argument("--hybrid-port", type=port_number, default=PROFILES["hybrid"]["port"])
    parser.add_argument("--profiles", nargs="+", choices=PROFILES_CONFIGURED, default=PROFILES_CONFIGURED)
    parser.add_argument("--interval-ms", type=int, default=500,
                        help="Intervallo del traffico, 0 per prove manuali.")
    parser.add_argument("--ack-timeout-ms", type=int, default=2000,
                        help="Scadenza di una risposta periodica.")
    parser.add_argument("--events", type=Path, help="Nuovo file JSONL per i tempi e gli esiti.")
    parser.add_argument("--message-bytes", type=int, default=0,
                        help="Lunghezza della riga applicativa, 0 per il formato breve.")
    config = parser.parse_args()
    if not identifier(config.run_id) or config.run_id in (".", ".."):
        parser.error("Identificativo di prova non valido.")
    if len(set(config.profiles)) != len(config.profiles):
        parser.error("Profili duplicati.")
    if config.interval_ms != 0 and not 50 <= config.interval_ms <= 60000:
        parser.error("Intervallo atteso fra 50 e 60000 ms, oppure 0 per la modalità manuale.")
    if not 100 <= config.ack_timeout_ms <= 30000:
        parser.error("Scadenza ACK attesa fra 100 e 30000 ms.")
    if config.message_bytes != 0 and not 256 <= config.message_bytes <= 1024:
        parser.error("Lunghezza attesa fra 256 e 1024 byte, oppure 0 per il formato breve.")
    try:
        serve(config)
    except KeyboardInterrupt:
        print("Helper fermato.")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Errore helper: {error}\n")


if __name__ == "__main__":
    main()
