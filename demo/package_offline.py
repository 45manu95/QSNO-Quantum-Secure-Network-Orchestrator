#!/usr/bin/env python3
"""Package the built QSNO demo and its Python policy for offline use."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"
POLICY_FILES = (
    "orchestrator/policy.py",
    "orchestrator/helper_result.py",
    "contracts/qsno-helper-v1.examples.json",
)
PORTABLE_FILES = ("README.md", "Avvia-su-Mac.command", "Avvia-su-Windows.cmd")
BUNDLED_NOTICES = {"licenses/three.txt": "node_modules/three/LICENSE",
                   "licenses/vite.txt": "node_modules/vite/LICENSE.md"}


def build_archive(output):
    dist = DEMO / "dist"
    if not (dist / "index.html").is_file():
        raise ValueError("Prima esegui npm --prefix demo run build.")
    if not all((ROOT / name).is_file() for name in POLICY_FILES):
        raise ValueError("Per creare il pacchetto usa la copia integrata con la policy.")

    sources = {"LICENSE": ROOT / "LICENSE", "demo/serve.py": DEMO / "serve.py"}
    sources.update({name: ROOT / name for name in POLICY_FILES})
    sources.update({name: DEMO / "portable" / name for name in PORTABLE_FILES})
    sources.update({name: DEMO / source for name, source in BUNDLED_NOTICES.items()})
    sources.update({path.relative_to(ROOT).as_posix(): path for path in dist.rglob("*") if path.is_file()})
    files = {name: path.read_bytes() for name, path in sources.items()}
    windows = "Avvia-su-Windows.cmd"
    files[windows] = files[windows].replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=10).strip()
    manifest = {"schema_version": 1, "project_commit": revision, "requires": "Python >=3.8",
                "sha256": {name: hashlib.sha256(files[name]).hexdigest() for name in sorted(files)}}
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")

    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo("QSNO-Demo/" + name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith(".command") else 0o100644) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Percorso del nuovo archivio ZIP.")
    args = parser.parse_args()
    try:
        manifest = build_archive(args.output)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, "Pacchetto non creato. {}\n".format(error))
    print("Demo QSNO {} · {}".format(manifest["project_commit"][:8], args.output))


if __name__ == "__main__":
    main()
