# QSNO · Interfaccia 3D e scenari d'esame

**Autori** Manuel Ganino e Roberto Di Bella

**Progettazione** 4 dicembre 2026

**Consegna interna** 10 gennaio 2027

L'interfaccia sarà la parte del software che permette di seguire il lavoro di QSNO dal browser. Il professore potrà aprire tre scenari completi, mettere in pausa la spiegazione, selezionare un dispositivo e vedere perché la connessione cambia o si ferma. Una quarta modalità gli permetterà di scegliere i parametri e osservare la decisione della policy. Il collaudo di riferimento è quello della VM con Mininet, Open vSwitch, Ryu e TLS. [Risultati già verificati](RISULTATI_CAMPAGNA_MININET.md).

La prima versione è disponibile in `demo/`. In Chrome sul Mac sono stati verificati i tre replay, la vista 3D e alternativa, i rapporti scaricabili e la prova libera con la policy Python locale. Per la consegna restano la prova da un checkout comune, il collaudo su Windows e la verifica su uno schermo da presentazione. [Istruzioni e copione breve](../demo/README.md).

## 1. Tre scenari completi

Ogni scenario parte da una configurazione nota, mostra il traffico iniziale, introduce un cambiamento, verifica l'esito e chiude le risorse che ha creato. Tutti e tre hanno superato il collaudo su Mininet dalla stessa revisione di prova, con TLS e switch effettivi. I rapporti sono stati convertiti nel formato che userà il browser. [Riepilogo del collaudo](../crypto/results/scenarios-vm-2026-12-04/verification.json).

| Scenario | Come si avvia e cosa cambia | Cosa deve dimostrare | Stato al 4 dicembre |
|---|---|---|---|
| **Allarme mentre il sensore comunica** | IoT e drone sono sul classico. La rete è nominale e la batteria dichiarata dell'IoT è al 25%. Un allarme alto simulato riguarda l'IoT. | La regola verificata ferma il classico per l'IoT. L'helper apre una nuova connessione con `X25519MLKEM768`. Il server risponde su quella connessione e il drone resta sul proprio canale. | Collaudo superato sulla VM. [Rapporto](../crypto/results/scenarios-vm-2026-12-04/transition/report.json) |
| **La batteria del drone scende** | Il drone parte su ibrido, con rete nominale, rischio basso, batteria dichiarata all'80% e minimo `CLASSIC`. La telemetria dichiara poi il 25%. Un secondo campione coerente arriva dopo almeno 10 secondi. | Al primo campione compare `PENDING` e il drone continua sull'ibrido. Al secondo, con classico ammesso, QSNO verifica lo sblocco per il drone e riceve una risposta su una nuova connessione `X25519`. | Collaudo superato sulla VM. Primo ACK classico dopo 71,284 ms dal secondo campione. [Rapporto](../crypto/results/scenarios-vm-2026-12-04/battery-drop/report.json) |
| **L'ibrido serve, ma il servizio è spento** | Si riparte con IoT e drone sul classico. Il servizio ibrido è spento per tutta la prova. Un allarme alto simulato riguarda l'IoT. | QSNO verifica il blocco del classico sullo switch. L'helper conferma il guasto e l'IoT resta `BLOCKED`, con contatore dei pacchetti scartati in aumento e nessuna conferma ibrida. Il drone continua. | Collaudo superato sulla VM. [Rapporto](../crypto/results/scenarios-vm-2026-12-04/hybrid-unavailable/report.json) |

La modalità **Mininet in diretta** include anche **Guasto e ripristino dell’ibrido**. L’allarme resta attivo quando il servizio torna in ascolto. QSNO verifica la regola esistente e ritenta con una nuova versione della policy. La sequenza mostra il blocco, il ritorno del servizio, il nuovo tentativo e il primo ACK valido. [Guida per avviare la prova](../demo/README.md#provare-il-guasto-e-il-ripristino).

Il 10 dicembre entrambe le esecuzioni dalla console web hanno confermato il ripristino sulla VM. Il drone ha ricevuto risposte prima, durante e dopo il guasto sulla stessa connessione. I contatori Open vSwitch sono aumentati durante entrambi i tentativi classici del sensore, prima e dopo la ripresa.

| Profilo di rete | Dal ritorno in ascolto al primo ACK ibrido | Tentativo classico prima della ripresa | Tentativo classico dopo la ripresa |
|---|---:|---|---|
| [Nominale](../crypto/results/recovery-vm-2026-12-10/nominal/report.json) | 56,060 ms | Pacchetti scartati da 3 a 8 | Da 9 a 12 |
| [Degradato](../crypto/results/recovery-vm-2026-12-10/degraded/report.json) | 382,870 ms | Pacchetti scartati da 2 a 10 | Da 12 a 16 |

Sono due misure funzionali, una per profilo di rete. Il tempo mostrato parte dal ritorno in ascolto e termina con la prima risposta applicativa valida.

Per il secondo scenario la batteria è un valore dichiarato alla policy. La rete resta nominale, così l'effetto osservato riguarda la telemetria della batteria. I log confermano la stessa connessione ibrida durante l'attesa e una nuova connessione classica dopo la conferma.

## 2. Quarto scenario · Prova libera del docente

La scheda **Prova libera** si apre con una configurazione pronta. Il professore può cambiare uno o più parametri, fare una previsione, premere **Prova i parametri** e vedere quale profilo chiede QSNO e perché. **Ricomincia** azzera stato e allarmi della prova per un nuovo confronto. **Azzera allarme** consente un reset esplicito nella stessa prova.

| Controllo | Valori e comportamento |
|---|---|
| Dispositivo | Sensore IoT o drone. |
| Batteria dichiarata | Da 0% a 100%. Sotto il 30% la policy privilegia il classico se i requisiti lo consentono. |
| Condizioni di rete | Nominale o degradata. La schermata mostra se il valore è un input alla policy o un profilo configurato in Mininet per quella prova. |
| Evento | Rischio basso o allarme alto simulato, con comando separato di reset. |
| Requisito minimo | Classico ammesso oppure ibrido obbligatorio. |
| Capacità e servizio | Sezione dettagli per disattivare il supporto ibrido dichiarato dal client o la disponibilità del servizio ibrido. Le due opzioni rappresentano rispettivamente un peer incompatibile e un guasto di connessione. |

Il caso consigliato per l'esame parte con batteria al 25%, rete nominale, classico ammesso e rischio basso. QSNO sceglie il classico. Il professore mantiene la stessa batteria e inserisce un allarme alto. QSNO richiede l'ibrido. Può poi spegnere il servizio ibrido e vedere il blocco previsto, oppure ripetere dalla stessa configurazione iniziale con batteria al 29% e al 30% per verificare la soglia.

Sul portatile la **Prova libera** esegue la policy Python con le condizioni dichiarate dall'utente. Sulla VM, **Mininet in diretta** permette di eseguire le tre prove guidate e il caso **Avviso Suricata**. La topologia e la sequenza seguono gli eventi osservati. La console rende scaricabile il rapporto della nuova prova. Nel caso Suricata il sensore osserva il collegamento del sensore IoT e produce l'avviso per un marcatore innocuo della prova. [Avvio della console](../demo/README.md#avviare-mininet-dal-browser) · [Prova con Suricata](../demo/README.md#usare-lavviso-di-suricata).

Il **Percorso dell’incidente** mostra avviso, allarme ricevuto, regola verificata, apertura TLS e risposta, quando i rispettivi eventi sono presenti nei log. I passaggi usano i tempi della VM e permettono di rivedere lo stato della rete con camera guidata o schema 2D. La riproduzione rallenta la presentazione dei passaggi ravvicinati mantenendo visibili i tempi osservati. [Uso della mappa](../demo/README.md#seguire-lincidente-sulla-mappa).

## 3. Esperienza di chi usa la demo

- **Selettore di scenari.** Quattro schede con una domanda breve, per esempio «Cosa succede se il sensore riceve un allarme?». Il professore può scegliere l'ordine in cui provarle.
- **Topologia 3D.** Sensore, drone, switch, server, QSNO e Ryu appaiono come oggetti selezionabili. Una camera orientabile, con comando **Ripristina vista**, permette di concentrarsi sul dispositivo interessato. I messaggi di controllo animati fra QSNO, Ryu e helper hanno uno stile distinto dai messaggi applicativi fra client e server.
- **Animazione dei passaggi effettivi.** La connessione in uso, la regola verificata, l'apertura del nuovo canale e la risposta del server si accendono nell'ordine degli eventi. Classico e ibrido sono due servizi logici sullo stesso percorso di rete. Il blocco riguarda il client e il servizio indicati. Un simbolo e un'etichetta rendono lo stato leggibile anche senza distinguere i colori.
- **Spiegazione in italiano.** A ogni passaggio risponde a tre domande. «Che cosa è successo?», «Perché QSNO ha scelto così?» e «Quale controllo lo prova?». Una possibile frase è «Lo switch ha confermato il blocco del classico per l'IoT. Ora aspettiamo la prima risposta del server sul canale ibrido». **Dettagli della prova** mostra gruppo TLS, sequenza, tempi e riferimento al rapporto.
- **Sequenza temporale controllabile.** Avvio, pausa, passaggio successivo, ritorno all'inizio e velocità di riproduzione. I millisecondi misurati rimangono quelli dei log, anche quando si rallenta la presentazione.
- **Vista alternativa.** Mappa 2D o lista dei nodi, stato corrente e stessa sequenza testuale. Permette di presentare se il 3D è indisponibile o se si preferisce ridurre il movimento. I controlli si possono usare anche da tastiera.

La spiegazione essenziale è scritta e visibile. Una lettura vocale, evidenziazioni più elaborate e transizioni della camera sono rifiniture possibili dopo la prova sul proiettore.

## 4. Come collegarla al programma esistente

```mermaid
flowchart LR
    M[Mininet con QSNO, Ryu e TLS] --> L[Rapporti e log della prova]
    P[Parametri scelti dal docente] --> Q[Policy QSNO in modalità dimostrativa]
    Q --> E[Eventi per la demo]
    L --> E
    E --> I[Browser con mappa 3D, stati e spiegazioni]
```

1. **Riusare il runner Python.** Sviluppare su `develop` un percorso che avvii i tre scenari guidati e salvi rapporti e log. Per il secondo caso il runner alimenta due campioni reali nel tempo dell'orologio della VM e attende l'ACK del profilo scelto. Prima di collegarlo alla grafica verificare CLI, uscita e ripristino.
2. **Tradurre i log in eventi per la demo.** Un modulo Python legge `report.json` e i log applicativi JSONL già generati. Produce lo stesso schema per ogni scenario, con etichetta dell'origine, identificativo prova, dispositivo, versione di policy, connessione quando presente e sequenza degli eventi. I passaggi includono profilo iniziale, input, decisione, regola verificata, connessione, primo ACK o guasto ed esito del client non coinvolto. Usare un solo riferimento monotono per i tempi misurati. Riportare campi assenti come «dato non disponibile».
3. **Usare un'unica vista per tre origini.** Una prova su VM collegata può mostrare i risultati prodotti dal runner quando sono pronti, con dicitura **Mininet · prova eseguita**. I tre replay salvati usano **Registrazione Mininet**, nome e data della prova. La prova libera locale usa **Simulazione della policy** e invoca il motore Python esistente, mantenendo le regole in un solo punto. La pagina locale legge rapporti preparati nella cartella della demo. L'operatore avvia eventuali prove sulla VM tramite i comandi documentati.
4. **Realizzare la grafica in TypeScript e Three.js.** Una pagina HTML con Three.js per la topologia, CSS per i pannelli e Vite per preparare i file distribuibili. Il browser riceve solo dati convalidati. I file e i modelli geometrici sono inclusi nella distribuzione locale da portare all'esame. [Manuale Three.js](https://threejs.org/manual/pages/creating-a-scene.html) · [Guida alla build di Vite](https://vite.dev/guide/build.html).

Collocare l'app in `demo/`, con grafica, modulo degli eventi, servizio Python locale e tre registrazioni. Il servizio locale riceve dal browser i parametri della prova libera, verifica tipi e valori e restituisce decisione, motivazione ed eventi dimostrativi. Mantenere lo stato di allarme solo per la prova aperta. Il primo collaudo del servizio confronta gli esiti con quelli della policy eseguita direttamente in Python. Avviare il servizio sul portatile e usare il browser sulla stessa macchina.

`demo/build_replay.py` esporta già la sequenza dal rapporto e dai log dei due client. Dalla radice del progetto si può eseguire `python3 -m demo.build_replay CARTELLA_PROVA --output NUOVO_FILE.json`. Il JSON contiene i millisecondi dall'inizio della riproduzione, il dispositivo, il tipo di evento e i relativi dati tecnici. I tre replay esportati hanno origine `mininet_recording` e provengono dalla stessa revisione. L'esportatore supporta anche `loopback_recording` per i collaudi locali con SDN simulato. [Cambio all'ibrido](../demo/replays/transition.json) · [Servizio spento](../demo/replays/hybrid-unavailable.json) · [Caso batteria](../demo/replays/battery-drop.json).

Nella sequenza temporale, «Ibrido attivo» richiede un ACK valido con gruppo e connessione verificati. «Bloccato» richiede l'esito corrispondente. Una risposta assente resta «Esito da confermare». Per la simulazione questi stati sono etichettati come esiti previsti. Un contatore visualizzato proviene dal rapporto e i punti in movimento illustrano i messaggi documentati, con tempi di animazione dedicati alla spiegazione.

## 5. Compiti, tempi e criteri di accettazione

| Entro | Roberto | Manuel | Come si verifica |
|---|---|---|---|
| **13 dicembre** | Rivedere rete e logica nell'integrazione e ripetere almeno un caso da una copia pulita. | Integrare i tre casi già collaudati sulla VM e ripetere le verifiche di riproduzione e di prova libera dalla copia comune. | I tre scenari si avviano da CLI, producono rapporti e ripristinano l'ambiente. I replay mostrano gli stessi esiti dei rapporti. |
| **20 dicembre** | Verificare su VM gli stati iniziali e finali e rivedere le spiegazioni della policy. | Provare la grafica su schermo da presentazione e predisporre la copia offline. | Si può seguire ogni caso e ottenere un esito diverso cambiando i parametri nella prova libera. |
| **27 dicembre** | Rivedere spiegazioni su rete, policy e blocco. | Rifinire UI e relazione, verificare riproduzione locale e leggibilità. | Test su Mac e Windows, con e senza connessione alla VM e con vista a movimento ridotto. |
| **3 gennaio** | Provare avvio e ripristino senza passaggi spiegati a voce. | Completare le slide, la registrazione e la copia offline di app e rapporti. | La demo si esegue seguendo la guida. Entrambi sanno spiegare differenza fra prova su VM, replay e simulazione. |
| **10 gennaio** | Condurre una prova dell'orale e verificare la revisione di consegna. | Condurre una prova scambiando i ruoli e verificare gli artefatti finali. | Tre scenari e prova libera presentabili da entrambi, con rapporto e video di riserva. |

Prima di dichiarare pronta l'interfaccia, confrontare almeno un esito per scenario con il relativo rapporto ed eseguire due configurazioni della prova libera che producono profili diversi. Controllare anche soglia 29/30%, reset dell'allarme, guasto del servizio e riproduzione senza collegamento alla VM. Gli stessi esiti devono essere leggibili nella vista alternativa.
