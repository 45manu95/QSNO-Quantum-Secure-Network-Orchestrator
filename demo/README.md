# Demo interattiva QSNO

Nel browser puoi rivedere tre prove registrate su Mininet, provare parametri diversi e, se sei collegato alla VM, avviare un nuovo scenario.

## Aprire la demo offline

Accedi a GitHub e scarica il pacchetto del tuo sistema dalla sezione **Artifacts** di un [collaudo riuscito](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/actions/workflows/qsno.yml). Estrai anche `QSNO-Demo-Offline.zip`, che trovi al suo interno, poi apri `Avvia-su-Mac.command` o `Avvia-su-Windows.cmd`. Serve Python 3.8 o successivo. Il comando apre il browser e sceglie una porta libera.

La copia offline contiene le registrazioni, i risultati originali e la **Prova libera**. Puoi usarla senza collegarti alla VM.

## Avviare la demo dal codice

Dalla radice di una copia di `main` o `develop`, usa Node.js 24 e Python 3.8 o successivo.

```bash
npm --prefix demo ci
npm --prefix demo run build
python3 -B demo/serve.py --open-browser
```

Su Windows esegui il comando di avvio con `py -3 -B demo/serve.py --open-browser`. Puoi anche aprire l’indirizzo che compare nel terminale, di solito `http://127.0.0.1:4174/`. La vista 3D richiede WebGL 2. Con **Schema** puoi seguire le stesse prove in 2D.

## Avviare Mininet dal browser

Sulla VM, usa una copia Git pulita e verifica che Mininet non sia già in uso da un’altra prova. Compila la demo con i primi due comandi della sezione precedente e avvia Ryu con `bash scripts/start_controller.sh`. In un secondo terminale, dalla stessa cartella, avvia la console con l’utente del laboratorio.

```bash
python3 -B demo/serve.py --live-lab "$HOME/qsno-crypto"
```

Il laboratorio deve avere OpenSSL 3.5.9 e i certificati indicati nella guida. Dal portatile apri un altro terminale e crea il tunnel SSH. Sostituisci `utente@indirizzo-vm` con l’accesso che usi per collegarti alla VM.

```bash
ssh -N -L 127.0.0.1:4174:127.0.0.1:4174 utente@indirizzo-vm
```

Tieni aperto il tunnel, visita `http://127.0.0.1:4174/` e scegli **Mininet in diretta**. Seleziona lo scenario, la condizione di rete e premi **Avvia prova Mininet**. La prova della batteria usa la rete nominale per far partire il drone sull’ibrido. Gli stati sulla mappa vengono dai log degli helper e dalle regole verificate sullo switch. A fine prova puoi scaricare il rapporto. Una copia resta in `results/web-mininet` nella cartella del laboratorio. [Preparazione della VM](../crypto/README.md#avvio-dalla-copia-integrata)

### Usare l'avviso di Suricata

Con Suricata installato sulla VM, selezionare **Avviso Suricata**. La prova avvia un sensore passivo sull'interfaccia Mininet del collegamento del sensore IoT. Carica la configurazione e la singola regola del laboratorio dal repository. La prova invia prima un datagramma innocuo di controllo e verifica l'assenza di un avviso nella finestra osservata. Un secondo datagramma contiene un marcatore di laboratorio che fa scattare la regola `1004201`. Il programma legge l'avviso EVE di Suricata e lo passa alla policy per l'IoT. Il blocco del classico e la verifica della risposta ibrida seguono lo stesso percorso degli altri scenari. [Regola di laboratorio](../configs/suricata/qsno.rules) · [Formato degli avvisi EVE](https://docs.suricata.io/en/latest/output/eve/eve-json-format.html).

La sequenza distingue l'avviso del sensore, la ricezione da parte di QSNO e la risposta verificata. Il rapporto registra ID della regola, flusso, interfaccia e versione di Suricata, oltre agli intervalli dal marcatore all'avviso e dall'avviso al primo ACK ibrido. La prova valuta la catena di risposta a un indicatore noto. Il modello di rischio quantistico resta la motivazione per la scelta del profilo TLS.

### Provare il guasto e il ripristino

Selezionare **Guasto e ripristino dell’ibrido** e scegliere rete nominale o degradata. Il programma avvia la prova con il servizio ibrido spento e invia un allarme di prova per il sensore. Lo switch blocca il classico per il sensore. L’helper conferma che il servizio ibrido è irraggiungibile e il drone continua a comunicare. Il programma avvia quindi il servizio ibrido e segnala a QSNO che il server è tornato in ascolto.

QSNO conserva l’allarme, rilegge la regola sullo switch e ritenta l’ibrido con una nuova versione della policy. La pagina mostra **Ripristino confermato** al primo ACK applicativo valido sulla nuova connessione `X25519MLKEM768`. Il rapporto confronta i contatori di scarto prima e dopo la ripresa, registra le risposte del drone sulla stessa connessione e misura il tempo fra il ritorno in ascolto e l’ACK usando l’orologio monotono della VM. Per questa prova bastano le dipendenze del collaudo Mininet già installate.

### Seguire l'incidente sulla mappa

Per una prova di allarme, **Percorso dell’incidente** mostra i passaggi osservati. Nella prova con Suricata, la traccia rosa segue l’avviso dal sensore a QSNO. La barriera rossa resta sul canale classico quando si apre l’ibrido. Il passaggio **Drone operativo** mostra una risposta sulla connessione che il drone usava prima dell’allarme.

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

GitHub Actions esegue i controlli per le pull request verso `main` e `develop` e dopo ogni aggiornamento di questi rami. Su Windows, macOS e Linux verifica i test Python, prepara il pacchetto e lo apre in Chromium. Il browser verifica le tre registrazioni, la vista 3D e quella 2D, il download dei rapporti e la prova libera. Puoi scaricare il pacchetto dalla pagina del collaudo.

Le prove di rete con TLS, Ryu e Open vSwitch si eseguono sulla VM Mininet. Il test automatico del browser usa eventi prestabiliti per verificare avvio, aggiornamento dello stato e rapporto nella console in diretta. Su Linux GitHub Actions usa anche Suricata per verificare la regola su una cattura offline di due datagrammi di laboratorio. GitHub Actions rigenera i tre replay e le tabelle della campagna dai log originali, poi li confronta con i file pubblicati. [Specifica e criteri di verifica](../docs/INTERFACCIA_E_SCENARI_QSNO.md) · [Dati e metodo](../docs/RISULTATI_CAMPAGNA_MININET.md).
