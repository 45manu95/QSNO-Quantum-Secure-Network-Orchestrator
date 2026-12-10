# Demo interattiva QSNO

La demo nel browser presenta tre prove registrate su Mininet e una prova libera che usa il motore della policy Python. Nel replay, la sequenza è guidata dai log. Nella prova libera il professore può scegliere i parametri e leggere la decisione prevista.

## Preparare la demo

Dalla radice del progetto, installare le dipendenze fissate nel file di lock e costruire la pagina.

```bash
npm --prefix demo ci
npm --prefix demo run build
```

La build include grafica, replay e rapporti originali. Serve un browser con WebGL 2 per la vista 3D. La modalità **Schema** mantiene controlli, dettagli e spiegazioni.

## Aprire la demo completa

Dalla radice della copia integrata del repository, avviare il servizio locale.

```bash
python3 -B demo/serve.py
```

Aprire l'indirizzo stampato dal server, normalmente `http://127.0.0.1:4174/`. Se rete e crittografia sono ancora in copie separate, indicare la copia Git della logica con `--logic-repo PERCORSO`. La pagina e la prova libera funzionano in locale dopo la build, senza collegamento alla VM.

## Avviare Mininet dal browser

Sulla VM, dalla copia integrata del repository, compilare la demo e avviare Ryu con `bash scripts/start_controller.sh`. In un secondo terminale, dalla stessa copia Git, avviare la console come utente del laboratorio.

```bash
python3 -B demo/serve.py --live-lab "$HOME/qsno-crypto"
```

Il laboratorio deve avere OpenSSL 3.5.9 e i certificati nelle cartelle indicate nella guida crittografica. Il collaudo usa gli stessi permessi Mininet già predisposti sulla VM e richiede che lo switch di prova sia libero. La console gira sull'indirizzo locale della VM. Dal portatile collegarsi tramite un tunnel SSH verso `127.0.0.1:4174` sulla VM e aprire `http://127.0.0.1:4174/`. [Preparazione della VM e del collaudo](../crypto/README.md#avvio-dalla-copia-integrata).

Aprire **Mininet in diretta**, scegliere lo scenario e premere **Avvia prova Mininet**. Per l'allarme e il guasto si può scegliere rete nominale o degradata. La prova della batteria parte in rete nominale, dove il drone inizia sull'ibrido. La topologia si aggiorna dai log degli helper e dalle regole osservate sullo switch. Il tempo mostrato parte con il processo di collaudo sulla VM. Il rapporto finale contiene il tempo dall'allarme alla prima risposta e può essere scaricato dalla pagina. I risultati restano in `results/web-mininet` dentro la cartella del laboratorio.

### Usare l'avviso di Suricata

Con Suricata installato sulla VM, selezionare **Avviso Suricata**. La prova avvia un sensore passivo sull'interfaccia Mininet del collegamento del sensore IoT. Carica la configurazione e la singola regola del laboratorio dal repository. La prova invia prima un datagramma innocuo di controllo e verifica l'assenza di un avviso nella finestra osservata. Un secondo datagramma contiene un marcatore di laboratorio che fa scattare la regola `1004201`. Il programma legge l'avviso EVE di Suricata e lo passa alla policy per l'IoT. Il blocco del classico e la verifica della risposta ibrida seguono lo stesso percorso degli altri scenari. [Regola di laboratorio](../configs/suricata/qsno.rules) · [Formato degli avvisi EVE](https://docs.suricata.io/en/latest/output/eve/eve-json-format.html).

La sequenza distingue l'avviso del sensore, la ricezione da parte di QSNO e la risposta verificata. Il rapporto registra ID della regola, flusso, interfaccia e versione di Suricata, oltre agli intervalli dal marcatore all'avviso e dall'avviso al primo ACK ibrido. La prova valuta la catena di risposta a un indicatore noto. Il modello di rischio quantistico resta la motivazione per la scelta del profilo TLS.

### Provare il guasto e il ripristino

Selezionare **Guasto e ripristino dell’ibrido** e scegliere rete nominale o degradata. Il programma avvia la prova con il servizio ibrido spento e invia un allarme di prova per il sensore. Lo switch blocca il classico per il sensore. L’helper conferma che il servizio ibrido è irraggiungibile e il drone continua a comunicare. Il programma avvia quindi il servizio ibrido e segnala a QSNO che il server è tornato in ascolto.

QSNO conserva l’allarme, rilegge la regola sullo switch e ritenta l’ibrido con una nuova versione della policy. La pagina mostra **Ripristino confermato** al primo ACK applicativo valido sulla nuova connessione `X25519MLKEM768`. Il rapporto confronta i contatori di scarto prima e dopo la ripresa, registra le risposte del drone sulla stessa connessione e misura il tempo fra il ritorno in ascolto e l’ACK usando l’orologio monotono della VM. Per questa prova bastano le dipendenze del collaudo Mininet già installate.

### Seguire l'incidente sulla mappa

Per una prova di allarme, **Percorso dell’incidente** mostra i passaggi osservati. La traccia rosa collega il punto di osservazione, Suricata e QSNO quando il run usa l'IDS. La barriera rossa sul canale classico rimane visibile quando si apre il canale ibrido. La risposta del drone viene mostrata come continuità solo se appartiene alla connessione osservata prima dell'allarme.

Selezionare un passaggio per rivedere lo stato della rete in quell'istante. **Rivedi la sequenza** presenta le fasi a un ritmo leggibile e conserva i tempi misurati sui pulsanti. **Torna agli eventi correnti** torna all'ultimo stato ricevuto dalla VM. **Segui gli eventi** sposta la camera 3D verso la fase selezionata. Trascinare la mappa restituisce il controllo manuale. La vista **Schema** mantiene il percorso e i dettagli con movimento ridotto.

## Preparare la copia offline per l'esame

Dalla copia integrata, subito dopo aver costruito la pagina, esportare un nuovo archivio.

```bash
python3 -B demo/package_offline.py --output demo/release/QSNO-Demo-Offline.zip
```

L'archivio include la pagina compilata, i rapporti dei tre scenari e i moduli originali della policy. Una volta estratto, aprire `Avvia-su-Mac.command` oppure `Avvia-su-Windows.cmd`. Serve Python 3.8 o successivo. Il comando di avvio sceglie una porta locale e apre il browser. La cartella `release/` è riservata ai file esportati.

## Usarla durante l'esame

- **Allarme sul sensore.** Selezionare **Allarme**, **Blocco classico** e **Prima risposta** per seguire il passaggio a `X25519MLKEM768`. **Continuità** mostra una risposta successiva del drone sulla stessa connessione.
- **Batteria del drone.** Aprire **In attesa** per vedere il drone che rimane ibrido dopo il primo campione. **Secondo campione** riporta l'intervallo osservato e **Prima risposta** mostra il canale classico verificato.
- **Ibrido indisponibile.** Aprire **Sensore bloccato**. Il drone continua a comunicare. In **Dettagli della prova** si può scaricare il rapporto originale.
- **Prova libera.** Con rete nominale, batteria al 25% e classico ammesso, provare rischio basso e poi allarme alto. Dopo aver modificato un parametro, premere **Prova i parametri** per ottenere il nuovo esito. Selezionare di nuovo rischio basso per vedere che l'allarme resta attivo. **Azzera allarme** lo rimuove per il dispositivo selezionato. **Ricomincia** ripristina i parametri e cancella gli allarmi della prova libera.

**Registrazione Mininet** indica eventi osservati sulla VM. L'orologio mostra gli istanti dei log, mentre il ritmo della riproduzione rende visibili i passaggi ravvicinati. **Simulazione della policy** indica il profilo richiesto e l'esito previsto in base ai parametri dichiarati. Il comportamento nel tempo, inclusa l'attesa della seconda lettura di batteria, è visibile nel replay registrato.

## Collaudo su GitHub

Il controllo della pull request verso `develop` esegue i test Python, compila il browser e apre il pacchetto estratto su Windows, macOS e Linux. Chromium verifica i tre replay, i controlli 3D e 2D, il rapporto scaricabile e gli esiti della prova libera. Il pacchetto riuscito è disponibile tra gli artefatti del relativo controllo GitHub Actions.

Le prove di rete con TLS, Ryu e Open vSwitch si eseguono sulla VM Mininet. Il test automatico del browser usa eventi prestabiliti per verificare avvio, aggiornamento dello stato e rapporto nella console in diretta. Su Linux GitHub Actions usa anche Suricata per verificare la regola su una cattura offline di due datagrammi di laboratorio. GitHub Actions rigenera i tre replay e le tabelle della campagna dai log originali, poi li confronta con i file pubblicati. [Specifica e criteri di verifica](../docs/INTERFACCIA_E_SCENARI_QSNO.md) · [Dati e metodo](../docs/RISULTATI_CAMPAGNA_MININET.md).
