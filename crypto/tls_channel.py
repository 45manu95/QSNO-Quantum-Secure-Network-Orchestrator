"""Own a persistent OpenSSL worker and verify its application responses."""

import os
import select
import subprocess
import time
import uuid

if __package__:
    from .qsno_tls import CIPHERSUITE, PROFILES
else:
    from qsno_tls import CIPHERSUITE, PROFILES


MAX_LINE = 1024


class ChannelError(Exception):
    def __init__(self, code, phase, detail):
        super().__init__(detail)
        self.error = {"code": code, "phase": phase, "detail": detail}


class TLSChannel:
    def __init__(self, profile):
        self.profile = profile
        self.connection_id = uuid.uuid4().hex
        self.process = None
        self.buffer = b""
        self.group = None

    def open(self, worker, host, port, ca, server_name, deadline):
        if worker is None or ca is None:
            raise ChannelError("configuration_error", "configuration",
                               "Servono il programma TLS compilato e il certificato della CA.")
        expected = PROFILES[self.profile.lower()]["group"]
        try:
            self.process = subprocess.Popen(
                [str(worker), "worker", expected, host, str(port), str(ca), server_name],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0,
            )
        except OSError as error:
            raise ChannelError("configuration_error", "configuration", str(error)) from error

        if self.read_line(deadline, "tcp_connect") != b"TCP_CONNECTED":
            raise ChannelError("connection_failed", "tcp_connect", "Apertura TCP non confermata.")
        line = self.read_line(deadline, "tls_handshake").split()
        if len(line) != 4 or line[0] != b"READY":
            raise ChannelError("handshake_failed", "tls_handshake", "Apertura TLS non confermata.")
        if line[1] != b"TLSv1.3":
            raise ChannelError("unexpected_tls_version", "tls_verify", "Atteso TLS 1.3.")
        if line[2].lower() != expected.encode().lower():
            raise ChannelError("unexpected_group", "tls_verify", "Gruppo TLS inatteso.")
        if line[3] != CIPHERSUITE.encode():
            raise ChannelError("unexpected_ciphersuite", "tls_verify", "Cipher suite inattesa.")
        self.group = expected

    def read_line(self, deadline, phase):
        remaining = deadline - time.monotonic()
        handle = self.process.stdout
        while b"\n" not in self.buffer:
            if len(self.buffer) == MAX_LINE:
                raise ChannelError("internal_error", phase, "Riga del programma TLS troppo lunga.")
            if remaining <= 0 or not select.select([handle], [], [], remaining)[0]:
                raise ChannelError("timeout", phase, "Scadenza in attesa del programma TLS.")
            part = os.read(handle.fileno(), MAX_LINE - len(self.buffer))
            if not part:
                code = {
                    "tcp_connect": "connection_failed",
                    "tls_handshake": "handshake_failed",
                    "application_ack": "application_ack_failed",
                }[phase]
                raise ChannelError(code, phase, "Il programma TLS si è chiuso o non ha risposto.")
            self.buffer += part
            remaining = deadline - time.monotonic()
        if time.monotonic() >= deadline:
            raise ChannelError("timeout", phase, "Risposta arrivata oltre la scadenza.")
        line, self.buffer = self.buffer.split(b"\n", 1)
        if line.startswith(b"ERROR "):
            code = line[6:].decode("ascii", errors="replace")
            failure_phase = {
                "configuration_error": "configuration",
                "certificate_verify_failed": "tls_verify",
                "unexpected_group": "tls_verify",
                "unexpected_tls_version": "tls_verify",
                "unexpected_ciphersuite": "tls_verify",
            }.get(code, phase)
            raise ChannelError(code, failure_phase, "Verifica fallita nel programma OpenSSL.")
        return line

    def confirm(self, run_id, target_id, sequence, deadline, message_bytes=0):
        token = "{} {} {} {}".format(run_id, target_id, self.connection_id, sequence).encode("ascii")
        if message_bytes:
            token = token.ljust(message_bytes - len(b"MSG \n"), b" ")
        message = b"MSG " + token + b"\n"
        handle = self.process.stdin
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([], [handle], [], remaining)[1]:
            raise ChannelError("timeout", "application_ack", "Scadenza prima dell'invio.")
        try:
            if os.write(handle.fileno(), message) != len(message):
                raise OSError("Invio incompleto")
        except OSError as error:
            raise ChannelError("application_ack_failed", "application_ack", str(error)) from error

        received = self.read_line(deadline, "application_ack")
        if received != b"ACK " + token:
            raise ChannelError("application_ack_failed", "application_ack",
                               "La risposta non corrisponde al messaggio inviato.")

    def interrupt(self):
        """Wake a pending pipe read without closing its file descriptors."""
        process = self.process
        if process is not None and process.poll() is None:
            process.kill()

    def close(self):
        if self.process is None:
            return
        process = self.process
        self.interrupt()
        process.wait(timeout=1)
        process.stdin.close()
        process.stdout.close()
        self.process = None
