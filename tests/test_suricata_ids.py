import contextlib
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from crypto.check_mininet_tls import stop_owned
from crypto.suricata_ids import CHECKPOINT, CONTROL, DESTINATION, PORT, SIGNATURE_ID, SOURCE, EveAlerts, LabSensor


SURICATA = shutil.which("suricata")
CONFIG = Path(__file__).resolve().parents[1] / "configs" / "suricata"


def eve_alert(**fields):
    row = {"timestamp": "2026-12-09T14:00:00.123456+0000", "flow_id": 1086235125444460,
           "event_type": "alert", "src_ip": SOURCE, "dest_ip": DESTINATION, "dest_port": PORT,
           "proto": "UDP", "alert": {"signature_id": SIGNATURE_ID}}
    return dict(row, **fields)


def lab_frame(message, source_port):
    payload = message.encode("ascii")
    udp = struct.pack("!HHHH", source_port, PORT, 8 + len(payload), 0)
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp) + len(payload), 1, 0, 64, 17, 0,
                     socket.inet_aton(SOURCE), socket.inet_aton(DESTINATION))
    ethernet = bytes.fromhex("0000000000010000000000020800")
    return ethernet + ip + udp + payload


class SuricataTests(unittest.TestCase):
    def test_only_the_lab_signature_and_flow_are_accepted(self):
        adapter = EveAlerts()
        for changes in ({"event_type": "flow"}, {"src_ip": "10.0.0.3"}, {"dest_ip": SOURCE},
                        {"dest_port": PORT + 1}, {"proto": "TCP"}, {"alert": {"signature_id": 123}},
                        {"alert": {}}, {"flow_id": True}, {"timestamp": None}):
            with self.subTest(changes=changes):
                self.assertIsNone(adapter.accept(eve_alert(**changes)))
        observation = adapter.accept(eve_alert())
        self.assertEqual(observation["target_id"], "iot")
        self.assertEqual(observation["engine"], "Suricata")
        self.assertEqual(observation["event_id"], f"suricata-{SIGNATURE_ID}-1086235125444460")
        self.assertGreater(observation["received_monotonic_ns"], 0)
        self.assertIsNone(adapter.accept(eve_alert()))

    def test_partial_eve_line_is_read_once_when_it_is_complete(self):
        with tempfile.TemporaryDirectory() as work:
            sensor = LabSensor.__new__(LabSensor)
            sensor.eve = Path(work) / "eve.json"
            sensor.adapter = EveAlerts()
            sensor.offset = 0
            data = json.dumps(eve_alert()).encode()
            sensor.eve.write_bytes(data[:30])
            self.assertEqual(sensor.alerts(), [])
            with sensor.eve.open("ab") as stream:
                stream.write(data[30:] + b"\n" + data + b"\n")
            self.assertEqual(len(sensor.alerts()), 1)
            self.assertEqual(sensor.alerts(), [])

    @unittest.skipUnless(SURICATA, "Suricata richiesto per collaudare la regola sul traffico di laboratorio")
    def test_real_sensor_alerts_on_the_checkpoint_only(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            pcap = root / "lab.pcap"
            with pcap.open("wb") as stream:
                stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
                for offset, (message, port) in enumerate(((CONTROL, 42001), (CHECKPOINT, 42002))):
                    frame = lab_frame(message, port)
                    stream.write(struct.pack("<IIII", 1700000000 + offset, 0, len(frame), len(frame)))
                    stream.write(frame)
            sensor = subprocess.run(
                [SURICATA, "-c", str(CONFIG / "qsno.yaml"), "-S", str(CONFIG / "qsno.rules"),
                 "-r", str(pcap), "--runmode=single", "-l", str(root), "-k", "none"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
            )
            self.assertEqual(sensor.returncode, 0, sensor.stdout)
            rows = [json.loads(line) for line in (root / "eve.json").read_text(encoding="utf-8").splitlines()]
            alerts = [row for row in rows if row["event_type"] == "alert"]
            self.assertEqual([row["src_port"] for row in alerts], [42002])
            self.assertIsNotNone(EveAlerts().accept(alerts[0]))

    @unittest.skipUnless(os.environ.get("QSNO_IDS_LIVE_TEST") == "1", "Richiede la rete Linux isolata del collaudo")
    def test_passive_live_sensor_emits_an_eve_alert(self):
        def send(message):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.bind((SOURCE, 0))
                sender.sendto(message.encode("ascii"), (DESTINATION, PORT))

        with tempfile.TemporaryDirectory() as work, contextlib.ExitStack() as stack:
            sensor = LabSensor(CONFIG.parents[1], Path(work), "lo", stop_owned, stack)
            observation = sensor.trial(send)
            self.assertEqual(observation["control_alerts"], 0)
            self.assertEqual(observation["destination_port"], PORT)
            self.assertGreaterEqual(observation["marker_to_detection_ms"], 0)
