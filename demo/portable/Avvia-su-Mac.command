#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Per aprire la demo serve Python 3.8 o successivo.'
    read -r ignored
    exit 1
fi

python3 -B "demo/serve.py" --port 0 --open-browser
status=$?
if [ "$status" -ne 0 ]; then
    printf '%s\n' 'Premi Invio per chiudere.'
    read -r ignored
fi
exit "$status"
