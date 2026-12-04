# QSNO · Demo offline

1. Estrai l'intera cartella **QSNO-Demo**.
2. Verifica che il computer abbia Python 3.8 o successivo.
3. Apri **Avvia-su-Mac.command** su macOS o **Avvia-su-Windows.cmd** su Windows. La pagina si apre nel browser predefinito. Puoi usare anche l'indirizzo che compare nella finestra di avvio.
4. Lascia aperta la finestra di avvio durante la demo. Premi Ctrl+C in quella finestra per concludere.

Nel browser trovi tre scenari registrati sulla VM Mininet e una **Prova libera**. La prova libera usa la policy QSNO per spiegare in italiano quale profilo viene richiesto quando cambi batteria, rete, dispositivo o allarme. La sezione **Dettagli della prova** dei replay permette di scaricare i rapporti registrati. **Schema** mantiene la riproduzione e i controlli quando la vista 3D è indisponibile.

La demo usa un servizio sul tuo computer. Grafica, rapporti e policy sono inclusi nella cartella estratta. `manifest.json` riporta la revisione del progetto e le impronte dei file. La cartella `licenses` contiene le licenze dei componenti utilizzati nel browser.

Puoi avviare la stessa demo da terminale, dalla cartella estratta, con `python3 -B demo/serve.py --port 0 --open-browser` su macOS oppure `py -3 -B demo\serve.py --port 0 --open-browser` su Windows.
