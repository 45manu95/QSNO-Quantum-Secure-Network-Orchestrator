# La demo offline di QSNO

1. Estrai la cartella **QSNO-Demo**. Sul computer serve Python 3.8 o successivo.
2. Apri **Avvia-su-Mac.command** su macOS o **Avvia-su-Windows.cmd** su Windows. La pagina si apre nel browser. Puoi aprire anche l’indirizzo che vedi nella finestra di avvio.
3. Lascia aperta quella finestra durante la demo. Quando hai finito, premi **Ctrl+C** lì dentro.

Nel browser trovi tre prove registrate sulla VM. Da **Dettagli della prova** puoi scaricare i loro rapporti. Apri **Prova libera** per cambiare batteria, rete, dispositivo o allarme e vedere quale profilo sceglierebbe QSNO. Con **Schema** puoi seguire le stesse prove in 2D.

La demo usa un servizio sul tuo computer. Grafica, rapporti e policy sono inclusi nella cartella estratta. `manifest.json` riporta la revisione del progetto e le impronte dei file. La cartella `licenses` contiene le licenze dei componenti utilizzati nel browser.

Puoi avviare la stessa demo da terminale, dalla cartella estratta, con `python3 -B demo/serve.py --port 0 --open-browser` su macOS oppure `py -3 -B demo\serve.py --port 0 --open-browser` su Windows.
