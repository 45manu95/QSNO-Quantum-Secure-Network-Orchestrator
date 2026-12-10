"""Use Suricata EVE alerts as the input for the QSNO lab scenario."""

import json
import shutil
import subprocess
import time
from pathlib import Path


PORT = 4545
SIGNATURE_ID = 1004201
CONTROL = "QSNO-LAB-TELEMETRY"
CHECKPOINT = "QSNO-LAB-CHECKPOINT"
SOURCE = "10.0.0.2"
DESTINATION = "10.0.0.1"
TARGET = "iot"

# A single application datagram confines each test stimulus to the Mininet link.
SEND_DATAGRAM = """
import socket
import sys

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
    sender.sendto(sys.argv[3].encode("ascii"), (sys.argv[1], int(sys.argv[2])))
print("QSNO_LAB_DATAGRAM_SENT")
"""


class EveAlerts:
    """Translate a dedicated, local EVE log into verified QSNO alarm inputs."""

    def __init__(self):
        self.seen = set()

    def accept(self, row):
        if not isinstance(row, dict) or row.get("event_type") != "alert":
            return None
        signature = row.get("alert")
        if (not isinstance(signature, dict) or type(signature.get("signature_id")) is not int
                or signature["signature_id"] != SIGNATURE_ID):
            return None
        if (row.get("src_ip"), row.get("dest_ip"), row.get("dest_port"), row.get("proto")) != (
                SOURCE, DESTINATION, PORT, "UDP"):
            return None
        flow_id, timestamp = row.get("flow_id"), row.get("timestamp")
        if type(flow_id) is not int or not 0 < flow_id < 2**64 or not isinstance(timestamp, str) or not timestamp:
            return None
        if flow_id in self.seen:
            return None
        self.seen.add(flow_id)
        return {
            "event_id": "suricata-{}-{}".format(SIGNATURE_ID, flow_id),
            "engine": "Suricata", "signature_id": SIGNATURE_ID, "flow_id": str(flow_id),
            "source_ip": SOURCE, "destination_ip": DESTINATION, "destination_port": PORT,
            "target_id": TARGET, "engine_timestamp": timestamp, "received_monotonic_ns": time.monotonic_ns(),
        }


class LabSensor:
    def __init__(self, repo, output, interface, stop_owned, stack):
        binary = shutil.which("suricata")
        if binary is None:
            raise RuntimeError("Suricata non è disponibile sulla VM. Installa il sensore prima di questa prova.")
        config = repo / "configs" / "suricata"
        self.directory = output / "suricata"
        self.directory.mkdir(mode=0o700)
        self.log = self.directory / "sensor.log"
        self.eve = self.directory / "eve.json"
        self.interface = interface
        self.adapter = EveAlerts()
        self.offset = 0
        self.version = subprocess.check_output([binary, "-V"], text=True, timeout=5).strip()
        stream = stack.enter_context(self.log.open("xb"))
        self.process = subprocess.Popen(
            [binary, "-c", str(config / "qsno.yaml"), "-S", str(config / "qsno.rules"),
             "--pcap=" + interface, "--runmode=single", "-l", str(self.directory), "-k", "none", "-v"],
            cwd=repo, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
        )
        stack.callback(stop_owned, self.process)
        self.wait(self.is_ready, "avvio del sensore Suricata", timeout=12)

    def is_ready(self):
        return True if "engine started" in self.log.read_text(encoding="utf-8").lower() else None

    def wait(self, read, operation, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("Suricata si è fermato. Controlla " + str(self.log))
            found = read()
            if found is not None:
                return found
            time.sleep(0.05)
        raise TimeoutError("Scadenza in attesa di " + operation)

    def alerts(self):
        if not self.eve.is_file():
            return []
        with self.eve.open("rb") as stream:
            stream.seek(self.offset)
            data = stream.read()
        complete, separator, _ = data.rpartition(b"\n")
        if not separator:
            return []
        self.offset += len(complete) + 1
        return [alert for alert in (self.adapter.accept(json.loads(line)) for line in complete.splitlines()) if alert]

    def trial(self, send):
        send(CONTROL)
        control_ns = time.monotonic_ns()
        time.sleep(0.65)
        if self.alerts():
            raise RuntimeError("Il messaggio di controllo ha prodotto un avviso inatteso.")
        checkpoint_ns = time.monotonic_ns()
        send(CHECKPOINT)
        alerts = self.wait(lambda: self.alerts() or None, "l'avviso Suricata per il segnale di laboratorio", timeout=6)
        alert = alerts[0]
        alert.update(engine_version=self.version, capture_interface=self.interface, control_sent_monotonic_ns=control_ns,
                     control_observation_ms=(checkpoint_ns - control_ns) / 1e6,
                     control_alerts=0, marker_sent_monotonic_ns=checkpoint_ns,
                     marker_to_detection_ms=(alert["received_monotonic_ns"] - checkpoint_ns) / 1e6)
        return alert
