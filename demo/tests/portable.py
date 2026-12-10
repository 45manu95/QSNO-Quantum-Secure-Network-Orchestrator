"""Verify the ZIP contents and launch the extracted demo for the browser test."""

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
MAC = "Avvia-su-Mac.command"
WINDOWS = "Avvia-su-Windows.cmd"


def extract_package(archive, directory):
    with ZipFile(archive) as source:
        manifest = json.loads(source.read("QSNO-Demo/manifest.json"))
        hashes = manifest["sha256"]
        expected = {"QSNO-Demo/" + name for name in (*hashes, "manifest.json")}
        if set(source.namelist()) != expected:
            raise RuntimeError("Il contenuto dello ZIP non corrisponde al manifest.")
        for name, digest in hashes.items():
            if hashlib.sha256(source.read("QSNO-Demo/" + name)).hexdigest() != digest:
                raise RuntimeError("File diverso dal manifest: " + name)
        if not (source.getinfo("QSNO-Demo/" + MAC).external_attr >> 16) & 0o111:
            raise RuntimeError("L'avviatore Mac nello ZIP non risulta eseguibile.")
        source.extractall(directory)
    return directory / "QSNO-Demo"


def launcher(package):
    if sys.platform == "win32":
        return ["cmd.exe", "/d", "/c", WINDOWS]
    if sys.platform == "darwin":
        path = package / MAC
        path.chmod(0o755)
        return [str(path)]
    return [sys.executable, "-B", "demo/serve.py", "--port", "0"]


def stop(process):
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/pid", str(process.pid), "/t", "/f"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=10)


def verify(archive):
    with tempfile.TemporaryDirectory(prefix="QSNO prova offline ") as temp:
        work = Path(temp)
        package = extract_package(archive, work)
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
        env["BROWSER"] = "cmd.exe /c echo %s" if sys.platform == "win32" else "true %s"
        log_path = work / "server.log"
        with log_path.open("w+", encoding="utf-8") as log, ThreadPoolExecutor(max_workers=1) as startup:
            process = subprocess.Popen(launcher(package), cwd=package, env=env, encoding="utf-8", stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=log, start_new_session=os.name != "nt")
            try:
                line = startup.submit(process.stdout.readline).result(timeout=30).strip()
                address = re.fullmatch(r"Demo QSNO disponibile su (http://127\.0\.0\.1:[0-9]+/)", line)
                if not address:
                    raise RuntimeError("Avvio del servizio locale non confermato. " + line)
                subprocess.run(["node", str(ROOT / "demo/tests/browser.cjs")],
                               env={**os.environ, "QSNO_DEMO_URL": address.group(1).rstrip("/")},
                               cwd=work, check=True, timeout=90)
            except Exception:
                log.seek(0)
                print(log.read(), file=sys.stderr)
                raise
            finally:
                stop(process)
        print("Pacchetto offline verificato da una cartella separata.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve())
