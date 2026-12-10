# QSNO — Piano di completamento per l'esame di gennaio 2027

**Autori:** Manuel Ganino e Roberto Di Bella  
**Piano iniziale:** 13 novembre 2026. **Revisione operativa:** 4 dicembre 2026.

**Consegna interna completa:** domenica 10 gennaio 2027  
**Disponibilità concordata:** 8 ore a settimana per persona  
**Traguardi:** tre scenari funzionanti su Mininet entro il 13 dicembre, interfaccia 3D con prova libera entro il 20 dicembre, relazione e materiali d'esame nelle settimane successive.

## 0. Stato verificato al 4 dicembre

Una copia unica di prova con rete, logica e crittografia ha superato 22 test automatici e i tre scenari completi su Mininet. I casi verificati sono il cambio all'ibrido dell'IoT dopo un allarme, il ritorno al classico del drone dopo due campioni di batteria bassa e il blocco dell'IoT con il servizio ibrido spento. La copia di prova è disponibile nel laboratorio e deve ancora entrare nel ramo condiviso `develop`. [Rapporti della copia integrata](../crypto/results/scenarios-vm-2026-12-04/verification.json).

| Evidenza disponibile | Responsabile | Riferimento GitHub |
|---|---|---|
| Topologia, quote CPU, profili nominale e degradato, regola selettiva per client | Roberto (A) | [SDN a `e8a2dd3`](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/tree/e8a2dd3fc7c5baa3e1c084a068064e592761f706) |
| Policy, eventi e telemetria, chiamante dell'helper, prove SDN sulla VM e timestamp di ricezione dell'allarme | Roberto (A) | [Logica a `5dbb7ad`](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/tree/5dbb7adeeac24df06e5075ff841814b5fec8b67f) |
| OpenSSL 3.5.9, sonda TLS verificata sui due gruppi, 12/12 controlli nella topologia, liboqs 0.16.0 con 30 esecuzioni per algoritmo, contratto v1 ed esempi | Manuel (B) | [Crittografia a `9d031b1`](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/tree/9d031b1a55d3ae35fa9700eb28c6d30f415907b6) |

La versione unica è su GitHub in una pull request verso `develop`. GitHub Actions ha eseguito i 22 test automatici e collaudato i quattro percorsi nel browser dopo aver estratto il pacchetto su Windows, macOS e Linux. Il pacchetto offline include la pagina 3D, i tre replay, i rapporti e la policy Python. Restano la revisione congiunta e la prova sui computer della presentazione. [Pull request #1](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/pull/1) · [Avvio e uso della demo](../demo/README.md).

La nota del 23 novembre conserva le verifiche del 18 novembre. Il primo aggiornamento al docente è previsto il 7 dicembre, con i successivi il 21 dicembre e il 4 gennaio. La bozza del 7 dicembre chiede conferma del perimetro del prototipo. [Nota del 23 novembre](REPORT_01_2026-11-23.md) · [Bozza per il docente](REPORT_2026-12-07.md).

### Avanzamento al 4 dicembre

| Fase | Stato e criterio di completamento |
|---|---|
| Laboratorio e misure iniziali | Completata. VM, TLS, liboqs, prime misure e 12 controlli Mininet sui componenti. |
| Rete, policy e contratto | Completata per la prima demo. Roberto ha pubblicato motore decisionale, chiamante e timestamp di ricezione dell'allarme. Il formato dei messaggi è stato usato da entrambe le parti. |
| Helper persistente e collaudo locale | Completata. Con codice reale dei due componenti, l'IoT passa all'ibrido e il drone resta sulla stessa connessione. I log distinguono i due ACK. |
| Demo integrata su Mininet, entro il 13 dicembre | Allarme, batteria e guasto superati dalla stessa revisione di prova. La pull request riunisce i componenti e conserva i report originali. Restano la revisione condivisa e la ripetizione dalla versione integrata su `develop`. |
| Campagna comparativa, entro il 20 dicembre | Tre blocchi bilanciati, per 360 prove e 30 ripetizioni per condizione. Dati grezzi, tabelle e grafici nella pull request. [Dati e metodo](RISULTATI_CAMPAGNA_MININET.md). |
| Interfaccia 3D e prova libera, entro il 20 dicembre | Tre replay e prova libera verificati da GitHub dallo ZIP estratto su Windows, macOS e Linux. Restano la prova sui computer che verranno usati all'esame e quella sullo schermo da presentazione. [Guida della demo](../demo/README.md). |
| Relazione e grafici, entro il 27 dicembre | Tre figure rigenerabili e bozza sperimentale con flusso della decisione e ipotesi di fiducia. Da integrare con il contributo di Roberto su policy e architettura e da rileggere insieme. [Risultati e metodo](RISULTATI_CAMPAGNA_MININET.md). |
| Slide e demo registrata, entro il 3 gennaio | Da preparare sulla versione candidata. |
| Verifica e consegna, 10 gennaio | Prove orali, correzioni e revisione finale condivisa. |

Il 4 dicembre il collaudo sulla VM ha verificato insieme il blocco reale sullo switch e la ripresa sull'ibrido. Legge `event_received_monotonic_ns` dalla revisione di Roberto e lo abbina al primo ACK ibrido della stessa prova, dispositivo e policy. Il report distingue il tempo di reazione dall'intervallo fra le risposte. Per l'aggiornamento del 7 dicembre presentare i due avvii nominali e il caso di guasto come collaudo funzionale. [Prima prova](../crypto/results/transition-vm-2026-12-04/report.json) · [Ripetizione](../crypto/results/robustness-vm-2026-12-04/transition/report.json) · [Servizio ibrido spento](../crypto/results/robustness-vm-2026-12-04/hybrid-unavailable/report.json).

Il pilota e i tre blocchi comparativi usano una finestra di 20 secondi per prova, evento al decimo secondo e messaggi da 1.024 byte con intervallo previsto di 500 ms. I tempi delle transizioni adattive sono stati ricalcolati dai log e riepilogati per dispositivo e profilo di rete con mediana e quartili. Per il 7 dicembre la campagna affianca il collaudo funzionale dei tre scenari. [Configurazione e archivi](../crypto/README.md#pilota-e-campagna-comparativa).

La bozza dell'aggiornamento del 7 dicembre riporta contributi, collaudi e risultati della campagna completa. È pronta per la rilettura congiunta prima dell'invio. [Bozza per il docente](REPORT_2026-12-07.md).

## 1. Risultato da consegnare

Un prototipo riproducibile su VM Linux che gestisce due client emulati, IoT e drone, collegati a un server tramite uno switch SDN. QSNO seleziona un profilo di scambio chiavi TLS in base a requisiti di sicurezza, capacità dichiarate, condizioni della rete e batteria simulata. Un evento di rischio simulato impone il profilo ibrido; il controller impedisce di continuare a usare il servizio classico quando non è più consentito. Gli endpoint aprono una nuova connessione e QSNO verifica l'esito prima di dichiarare completata la transizione.

La consegna comprende codice, ambiente riproducibile, configurazioni, test essenziali, dati grezzi, grafici, relazione, slide e demo. Per rispondere alla richiesta del docente, la demo include tre scenari completi verificati su Mininet. A questi si aggiunge una prova libera in cui il docente cambia i parametri. L'interfaccia nel browser visualizza la topologia in 3D e spiega decisioni ed esiti in italiano. Si consegna anche una copia riproducibile senza collegamento alla VM e una registrazione di riserva. Il calendario assume TLS 1.3 come integrazione principale e un evento IDS simulato. Chiedere al primo contatto utile con il docente se IPsec e IDS reale possano rientrare negli sviluppi futuri, se il perimetro è ancora aperto.

### Ambito obbligatorio

1. Topologia Mininet con server, drone, IoT, uno switch OVS e controller remoto.
2. Profili di rete e CPU documentati; batteria come variabile simulata, senza attribuirle misure energetiche reali.
3. Due profili TLS 1.3: scambio classico X25519 e ibrido X25519MLKEM768.
4. Autenticazione del server verificata tramite CA di laboratorio; algoritmo di firma e cifratura dei dati mantenuti uguali fra i due profili.
5. Agent o helper sugli endpoint che eseguono la riconnessione richiesta dal QSNO.
6. Motore di policy deterministico, con requisiti minimi, controllo delle capacità e gestione degli errori.
7. Evento IDS simulato, documentato come tale; nessuna pretesa di rilevare un computer o un attacco quantistico.
8. Enforcement SDN: il servizio classico è bloccato per il client soggetto a policy ibrida obbligatoria.
9. Benchmark separati con liboqs per ML-KEM-768, ML-DSA-44 e Falcon-512, se disponibili nella release fissata; per Falcon dichiarare esattamente l'implementazione, senza equipararla automaticamente a uno standard FN-DSA finale.
10. Confronto sperimentale fra policy classica fissa, ibrida fissa e adattiva, con misure e limiti espliciti.
11. Tre scenari d'esame con stato iniziale, evento, decisione, verifica dell'esito e ripristino. Una quarta prova permette al docente di variare i parametri.
12. Interfaccia web locale con topologia 3D animata, gestione della riproduzione, spiegazioni semplici, dettagli verificabili e vista alternativa. [Specifica](INTERFACCIA_E_SCENARI_QSNO.md).

### Estensioni, soltanto dopo il completamento dell'ambito obbligatorio

- Collegamento di un IDS reale a QSNO al posto del generatore di eventi.
- Firme ML-DSA nell'autenticazione TLS, se lo stack scelto le supporta e il percorso certificati è verificato.
- Transizione con una seconda connessione preparata in anticipo per ridurre l'interruzione.
- Avvio dalla grafica di prove Mininet parametrizzate e rifiniture della presentazione, come lettura vocale e animazioni aggiuntive.
- IPsec/IKEv2, altri algoritmi e misure su hardware ARM reale: sviluppi successivi, non impegni per il 10 gennaio.

Le primitive, il combinatore ibrido e TLS sono forniti dallo stack di laboratorio. Le ore di sviluppo servono a integrare e verificare QSNO, i risultati e la demo. Dal 21 dicembre si dà priorità a correzioni, relazione, prova su proiettore e materiali d'esame.

## 2. Budget di tempo

Le 8 ore settimanali sono disponibilità complessiva, comprensiva di coordinamento, studio, sviluppo, test e scrittura. Per le settimane festive il carico pianificato viene ridotto. Le ore di esecuzione automatica degli esperimenti non sono tutte ore di lavoro umano, ma richiedono una finestra sulla VM.

| Periodo residuo | Ore disponibili del team | Lavoro pianificato | Riserva |
|---|---:|---:|---:|
| 30 novembre–6 dicembre | 16 h | 14 h | 2 h |
| 7–13 dicembre | 16 h | 14 h | 2 h |
| 14–20 dicembre | 16 h | 14 h | 2 h |
| 21–27 dicembre | 8 h | 6 h | 2 h |
| 28 dicembre–3 gennaio | 8 h | 6 h | 2 h |
| 4–10 gennaio | 16 h | 12 h | 4 h |
| **Totale dal 30 novembre** | **80 h** | **66 h** | **14 h** |

Dal 7 dicembre il budget residuo pianificato è di **52 ore di lavoro in due**, con **12 ore di riserva**. Nelle due settimane festive si stimano 4 ore disponibili e 3 ore programmate a testa per settimana. Studio per l'esame, coordinamento, report e prove orali rientrano in queste ore. La stima del budget decorre dalle settimane indicate e le attività concluse restano nel consuntivo del 4 dicembre.

## 3. Divisione del lavoro e collaborazione

Roberto è A, responsabile di rete e orchestratore. Manuel è B, responsabile dell'helper e del traffico TLS.

| Area | Responsabile A — rete e controllo | Responsabile B — crittografia ed esperimenti |
|---|---|---|
| Ambiente | Mininet, OVS, controller, accesso alla VM | OpenSSL, liboqs, build e dipendenze |
| Prototipo | Topologia, motore QSNO, regole OpenFlow | Servizi TLS, helper client, verifica del gruppo negoziato |
| Misure | Driver di scenario, eventi, tempi della decisione e verifica SDN | Apertura del canale, risposte applicative, interruzione, controllo dei dati e grafici |
| Interfaccia e scenari | Scenario batteria, significato degli stati, verifica di policy e regole, ripristino | Formato degli eventi per la demo, 3D, spiegazioni, controlli per il docente e prova offline |
| Relazione | Architettura, policy, minacce e limiti SDN | Primitive, metodologia, risultati e grafici |
| Consegna | Avvio, reset, sceneggiatura della demo | Riproducibilità dello stack, dati, registrazione |

Ogni componente ha un responsabile, ma l'altro studente lo deve saper avviare e spiegare. A ogni milestone si scambiano la conduzione della demo.

**Ritmo ordinario per persona:** circa 30 minuti di coordinamento, due sessioni da 2 ore di lavoro autonomo, circa 2 ore di integrazione/verifica e circa 1,5 ore di documentazione o riserva. Nelle settimane festive: circa 4 ore a testa disponibili, 3 pianificate.

**Git e VM condivisa.** Usare directory distinte per le sessioni di lavoro. Entro il 13 dicembre integrare i tre rami su `develop` dopo la revisione e provare i casi dalla stessa copia. Per l'integrazione usare i file sorgente Python e le regole di esclusione della cache già verificate nella copia di prova. Conservare commit e configurazione di ogni blocco sperimentale. Per eventuali blocchi aggiuntivi, confrontare con il primo blocco dopo aver verificato equivalenza di codice eseguito e configurazione. Concordare una finestra esclusiva sulla VM per misure, avvio e ripristino. La revisione di consegna passa da `develop` a `main` dopo le prove finali.

**Issue:** ogni attività deve indicare responsabile, risultato atteso, verifica, stima e dipendenze. Nessuna PR deve limitarsi a «compila»: allegare il controllo funzionale rilevante e aggiornare la documentazione quando cambia l'uso.

## 4. Architettura da implementare

```mermaid
flowchart LR
    E[Evento IDS simulato] --> Q[QSNO e policy]
    T[Telemetria e batteria simulata] --> Q
    Q --> C[Controller SDN]
    C --> S[OVS OpenFlow 1.3]
    Q --> A[Helper endpoint]
    I[Client IoT] --- S
    D[Client drone] --- S
    S --- H[Server TLS: classico e ibrido]
    A -. riconnessione .-> I
    A -. riconnessione .-> D
    A -. esito e gruppo negoziato .-> Q
```

### Rete di laboratorio

| Nodo | IP proposto | Ruolo |
|---|---|---|
| `h_server` | `10.0.0.1` | Due servizi TLS con profili rigorosamente separati |
| `h_iot` | `10.0.0.2` | Client con quota CPU ridotta e batteria simulata bassa |
| `h_drone` | `10.0.0.3` | Client con quota CPU maggiore; canale degradabile |
| `s1` | Non necessario al traffico applicativo | Switch OVS, OpenFlow 1.3 |
| Controller e QSNO | Processi della VM | Piano di controllo e orchestrazione |

Il servizio classico ascolta per esempio su `4433`, quello ibrido su `4434`. Sono due listener sullo stesso server, con certificato e cifratura dei dati invariati. Questo evita di dover riavviare un servizio condiviso o riscrivere dinamicamente l'intero server per applicare una policy a un solo client. La porta non prova quale crittografia sia stata negoziata: la verifica deve provenire anche dallo stack TLS.

Il controller applica ACL per client e servizio. Le regole di blocco devono prevalere sulle regole di forwarding, comprese quelle già installate: adottare una tabella ACL prima della tabella di inoltro, oppure priorità esplicite con verifica dei flussi. ARP e traffico di ritorno necessario devono funzionare. Non sono richiesti NAT, modifica del ClientHello o decifratura sullo switch.

Tailscale e SSH servono all'amministrazione e non sono parte del percorso dei pacchetti dell'esperimento. Per il PoC il canale di gestione può usare comunicazione locale con permessi restrittivi e interfacce limitate al laboratorio. Una soluzione semplice è usare socket Unix per QSNO/helper; l'interfaccia del controller deve essere accessibile soltanto al processo di gestione autorizzato. Il modello di minaccia considera attendibili VM, amministratori e processi di controllo; compromissione root, falsificazione dell'identità del nodo e sicurezza di una distribuzione remota sono fuori ambito.

### Stack del laboratorio

- Ubuntu 20.04.1 LTS effettivamente verificata sulla VM condivisa, con 2 CPU virtuali e circa 4 GiB di RAM. La precedente indicazione 22.04 derivava dal recap iniziale; l'ambiente operativo è stato accertato il 18 novembre.
- Mininet, OVS e OpenFlow 1.3 con un test esplicito del controller remoto.
- Ryu nell'ambiente già collaudato con Mininet e Open vSwitch. Registrare le versioni effettive nell'avvio delle prove.
- OpenSSL 3.5.9 installato e verificato separatamente dall'OpenSSL di sistema.
- liboqs 0.16.0, con versione, opzioni di build e algoritmi registrati nei metadati delle prove.
- `oqs-provider` soltanto se serve per gli algoritmi effettivamente sperimentati. OpenSSL 3.5 fornisce ML-KEM/ML-DSA nativi: i risultati TLS nativi e i microbenchmark liboqs devono essere etichettati come implementazioni diverse.
- Python per orchestrazione, helper, raccolta e analisi, con dipendenze fissate.

La sonda attuale rimane uno strumento di verifica. Per il traffico persistente, nella prima sessione Manuel prova un client/server applicativo sullo stack già installato. Il criterio di scelta è poter scambiare più messaggi sulla stessa connessione, imporre i due profili, osservare il gruppo effettivo, verificare il server e limitare le attese. Un piccolo client/server in C collegato a OpenSSL 3.5.9 è una soluzione concreta se l'interfaccia di prova non consente queste verifiche. La funzione `SSL_get0_group_name` legge il gruppo della sessione stabilita. [Documentazione OpenSSL 3.5](https://docs.openssl.org/3.5/man3/SSL_get0_group_name/).

## 5. Policy, stati e interfacce

### Due profili crittografici

| Campo | `CLASSIC` | `HYBRID` |
|---|---|---|
| Protocollo | TLS 1.3 | TLS 1.3 |
| Gruppo | X25519 | X25519MLKEM768 |
| Cifratura dei dati | Stessa AEAD, per esempio AES-256-GCM | Identica al profilo classico |
| Autenticazione | Certificato e firma classici verificati | Identici al profilo classico |
| Servizio proposto | `h_server:4433` | `h_server:4434` |

Un profilo ibrido di scambio chiavi non rende automaticamente post-quantistica l'autenticazione. ML-DSA e Falcon sono inizialmente studiati in benchmark separati. Una variazione delle firme TLS costituirebbe un ulteriore esperimento, non una variabile da cambiare insieme al KEM.

### Input minimi

Per ogni client/flusso: identificativo, peer, profili supportati, requisito minimo, stato di rischio, batteria simulata, profilo di rete, profilo attivo e identificativo dell'ultima policy applicata. Le condizioni imposte dagli script di rete sono note e dichiarate; i valori raccolti con probe o contatori vengono marcati separatamente come misurati.

Non è necessario stimare automaticamente la capacità hardware. La lista delle capacità è configurata e validata all'avvio. La batteria è una variabile di scenario; non diminuisce secondo una legge energetica presentata come sperimentalmente verificata.

### Regole ordinate per priorità

1. Requisito minimo ibrido oppure rischio alto: richiedere `HYBRID`.
2. Profilo richiesto non supportato da uno dei peer: bloccare il flusso e registrare il motivo; niente fallback silenzioso.
3. Rischio basso, classico esplicitamente consentito e batteria bassa o rete vincolata: consentire la scelta `CLASSIC` secondo soglie documentate.
4. Negli altri casi compatibili: preferire `HYBRID`.
5. L'allarme alto resta attivo fino a un reset esplicito; un messaggio di rischio basso non causa da solo un downgrade.

La logica pubblicata usa una soglia di batteria strettamente sotto il 30%. Per i cambi ordinari guidati dalla telemetria richiede un secondo campione coerente e più recente dopo una finestra predefinita di 10 secondi. Per la campagna salvare sia la condizione dichiarata alla policy sia quella configurata in Mininet.

### Stati minimi

L'helper espone `IDLE`, `CLASSIC_ACTIVE`, `HYBRID_ACTIVE`, `TRANSITION` e `BLOCKED`. QSNO conserva separatamente `desired_profile`, profilo osservato ed esito di verifica SDN. Usa `UNKNOWN` quando manca conferma dell'esito.

### Sequenza di transizione verso il profilo obbligatorio

1. Validare evento, target e capacità; generare una versione della policy.
2. Registrare decisione e profilo richiesto con un orologio monotono.
3. Chiedere al controller di bloccare la porta classica per quel client. Usare `RULE_VERIFIED` dalle statistiche dello switch e verificare separatamente il blocco sul traffico. Il servizio ibrido è già disponibile.
4. Fermare l'uso della vecchia connessione e chiedere al helper di aprirne una nuova con il profilo richiesto.
5. Verificare certificato, gruppo negoziato e ricezione di una risposta applicativa.
6. Registrare `HYBRID_ACTIVE` soltanto dopo tali verifiche.
7. Su fallimento confermato con traffico fermo, registrare `BLOCKED`. Su risposta assente o incoerente, interrogare l'helper e mantenere `UNKNOWN` finché manca conferma. In entrambi i casi preservare il blocco SDN richiesto. Il ripristino del classico richiede una decisione esplicita che lo consenta.

La prima versione accetta un'interruzione breve e la misura. Non promette una rinegoziazione TLS 1.3 sulla stessa connessione. `KeyUpdate` non viene usato per simulare un cambio di KEM.

### Contratto fra i componenti

Il [contratto QSNO ↔ helper v1](CONTRATTO_QSNO_HELPER_V1.md), rivisto il 20 novembre con [esempi JSON](../contracts/qsno-helper-v1.examples.json), è la base comune per `get_status`, `set_profile` e `stop` su socket Unix. Nella prima riunione allineare esiti, permessi e percorsi dei socket. Il lettore di Roberto accetta eventi JSONL con `event_id`, `target_id`, `severity`, `source` e `timestamp`. Un evento `telemetry` aggiunge `battery_pct` e `network`. Le capacità dei peer sono configurate all'avvio del lettore.

Manuel definisce anche il formato applicativo dei messaggi tra helper e server. La risposta del server deve corrispondere a prova, client, connessione e sequenza attesa. Questo formato serve per misurare il traffico e resta distinto dal JSON di controllo tra QSNO e helper.

## 6. Calendario operativo e criteri di completamento

### Fino al 6 dicembre — stato del prototipo e report

L'helper mantiene la connessione, i tre collaudi congiunti sono riusciti e la campagna ha raccolto 360 prove. Entro il 6 dicembre rileggere insieme la bozza da inviare il 7 e verificare la pull request che riunisce progetto, risultati e demo. [Bozza per il docente](REPORT_2026-12-07.md) · [Pull request #1](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/pull/1).

### 7–13 dicembre — integrazione e tre scenari verificati

**Roberto (7 h).** 2 h per integrare rete e logica su `develop` e verificare l'avvio di Ryu. 2 h per ripetere e rivedere i tre casi dalla copia comune, compreso lo sblocco del drone. 2 h per il contributo di architettura e policy. 1 h per revisione congiunta e report.

**Manuel (7 h).** 2 h per integrare helper e TLS e ripetere i casi dalla copia comune. 2 h per verificare che la build comune mostri la stessa sequenza dei log. 3 h per ripetere su quella copia i casi della prova libera e controllare avvio e ripristino.

**Verifica del 13 dicembre.** I tre casi avviano Mininet da uno stato pulito, verificano l'esito con lo switch e l'helper e lasciano un rapporto leggibile. Il caso batteria mostra il primo campione in attesa, il secondo coerente dopo almeno 10 secondi e il primo ACK classico sulla nuova connessione. Nel browser si può riprodurre almeno il cambio riuscito, con dati coerenti con il rapporto.

Per integrare la pull request scegliere l'opzione di merge che conserva la cronologia dei branch. Il comando di collaudo dalla copia integrata verifica che le revisioni di rete e logica usate come riferimento siano nella cronologia di `develop`. [Avvio dalla copia integrata](../crypto/README.md#avvio-dalla-copia-integrata).

### 14–20 dicembre — interfaccia 3D e prova libera

**Roberto (7 h).** 3 h per ripetere e produrre evidenze uniformi per i tre casi. 2 h per verificare che la prova libera chiami la policy esistente e risponda correttamente a soglia, allarme, reset e capacità. 2 h per spiegare architettura, stati e verifica delle regole nella relazione e nella demo.

**Manuel (7 h).** 3 h per collaudo di presentazione, leggibilità sul proiettore e correzioni dell'interfaccia. 2 h per verificare il servizio Python, la vista alternativa e il pacchetto da provare offline. 2 h per confronto con i rapporti, revisione con Roberto e aggiornamento del 21 dicembre.

**Verifica del 20 dicembre.** I tre scenari si riproducono nel browser e la prova libera mostra due decisioni diverse cambiando solo l'allarme o la batteria. Le schermate mostrano l'origine dei risultati. La campagna da 360 prove fornisce i dati per la relazione. [Compiti e criteri dell'interfaccia](INTERFACCIA_E_SCENARI_QSNO.md#5-compiti-tempi-e-criteri-di-accettazione).

### 21–27 dicembre — analisi e relazione, 3 h a testa

**Roberto.** 2 h per modello di minaccia, architettura, policy e osservazioni SDN. 1 h per rivedere le spiegazioni della grafica e provare il pacchetto offline su Windows.

**Manuel.** 2 h per rifinire la parte crittografica, la metodologia, i limiti e il confronto con BB84. 1 h per la leggibilità del 3D, la vista alternativa e i controlli sul Mac.

**Verifica del 27 dicembre.** Bozza completa della relazione con collegamenti a codice, dati e grafici rigenerabili. Ogni risultato riporta scenario, metrica, unità e denominatore. Entrambi riescono a leggere i tre replay e a usare la prova libera senza connessione alla VM.

### 28 dicembre–3 gennaio — riproducibilità e materiali d'esame, 3 h a testa

**Roberto.** 2 h per istruzioni di avvio e ripristino, con prova da una copia pulita. 1 h per provare l'esposizione dei tre scenari con Manuel.

**Manuel.** 2 h per slide e registrazione con Roberto. 1 h per preparare l'interfaccia offline con dati e dipendenze già disponibili.

**Prova di chiusura, 3 gennaio.** Revisione candidata identificata. Relazione riletta, slide in bozza, dati archiviati e demo fatta partire da chi non ha scritto lo script. Inviare l'aggiornamento previsto per il 4 gennaio.

### 4–10 gennaio — consegna e prova orale, 6 h a testa

**Insieme (6 h a testa).** 2 h per due prove orali, con ruoli scambiati e prova libera condotta dall'altro. 2 h per correggere problemi riscontrati e verificare il pacchetto offline su schermo esterno. 2 h per revisione finale, esportazione di relazione e slide e consegna della demo e dei dati.

**Prova di chiusura, 10 gennaio.** Versione finale su `main` tramite il flusso concordato con revisione dei due studenti, tag di consegna, README verificato, relazione, slide, grafici rigenerabili e demo registrata.

### Come studia Manuel mentre sviluppa

Per ogni passaggio tenere tre note brevi: cosa entra nel codice, quale decisione o verifica esegue, quale riga di log la dimostra. In ogni settimana ordinaria dedicare circa un'ora, già nel budget, alla teoria legata al codice di quella settimana.

| Settimana | Domanda da saper spiegare con i vostri dati |
|---|---|
| 30 novembre | Che cosa fanno X25519, ML-KEM, ECDSA e AES-GCM nell'esperimento? Dove vediamo ciascuno nel risultato di OpenSSL? |
| 7 dicembre | Perché il gruppo si verifica durante l'apertura di una nuova connessione? Come dimostri che il server ha risposto proprio sul nuovo canale? |
| 14 dicembre | Che cosa prova `RULE_VERIFIED`? Che differenza c'è fra `BLOCKED`, `UNKNOWN` e `HYBRID_ACTIVE`? |
| 21 dicembre | Qual è la differenza fra il tempo di una primitiva liboqs, il tempo della sonda e il tempo di ripresa del servizio? |
| 28 dicembre–10 gennaio | In che cosa la crittografia post-quantistica del progetto differisce da BB84? Quali conclusioni sostengono i grafici e con quali limiti? |


## 7. Esperimenti: cosa dimostrare e come

I tre scenari d'esame verificano comportamenti distini che la demo rende visibili. La campagna comparativa misura le tre strategie nelle stesse condizioni su più ripetizioni. I risultati della campagna alimentano grafici e relazione. [Scenari d'esame e interfaccia](INTERFACCIA_E_SCENARI_QSNO.md).

### Domande di ricerca

1. QSNO applica realmente il profilo richiesto e impedisce di proseguire sul classico quando vietato?
2. Quanto tempo passa dall'evento alla prima risposta applicativa sul profilo richiesto?
3. Come cambiano costo di apertura del canale, traffico e disponibilità del servizio al variare di CPU e rete?
4. Quali costi e limiti presenta la policy adattiva rispetto alle due policy fisse?

Non è necessario dimostrare che l'adattamento sia sempre più veloce. Un risultato negativo è valido se il confronto è controllato e spiegato.

### Parametri iniziali degli scenari

| Parametro | Condizione nominale | Condizione degradata |
|---|---|---|
| Link client–switch | 10 Mbit/s | 1 Mbit/s |
| Ritardo aggiunto per direzione sul link client | 5 ms | 40 ms |
| Perdita configurata | 0% | 1% |
| MTU | 1500 byte | 1500 byte |

Il link server–switch resta uguale nelle prove. Il ritardo nella tabella non è l'RTT complessivo: va descritto e verificato con un probe. La perdita è applicata secondo la configurazione di Mininet/traffic control, che va conservata. IoT e drone differiscono per quota CPU documentata e batteria di scenario; quote iniziali possibili sono 0,1 e 0,5, da validare con la semantica della versione Mininet e l'hardware della VM. Non attribuire a questi numeri un'equivalenza con un processore ARM specifico. Non imporre limiti RAM estremi per imitare microcontrollori che questo ambiente non emula.

### Campagna principale

- Tre policy: classica fissa, ibrida fissa, adattiva.
- Due profili client: IoT e drone.
- Due condizioni di rete: nominale e degradata.
- La campagna completa copre **12 combinazioni, 30 ripetizioni ciascuna e 360 prove**. Il riepilogo documenta tentativi, esiti, checksum e revisione del software per tutti e tre i blocchi. [Risultati per condizione](../crypto/results/campaign-360-vm-2026-12-04/by_condition.csv).
- Eseguire le prove in serie con ordine mescolato e seed salvato per ogni blocco. Usare una finestra esclusiva sulla VM e uno stato iniziale controllato a ogni prova.
- Usare lo stesso carico in tutte le strategie. Il blocco verificato usa messaggi applicativi e ACK da 1.024 byte, intervallo di invio previsto di 500 ms e finestra di 20 secondi con evento al secondo 10. Se la connessione iniziale fallisce, registrare il fallimento della prova.
- Aprire una nuova connessione all'inizio di ciascuna prova e dopo un cambio di profilo. Usare handshake completi, senza resumption o 0-RTT nel confronto principale.

La strategia classica fissa è un riferimento di laboratorio. Continua sul classico dopo l'evento e risulta non conforme al requisito ibrido. L'ibrida fissa parte già conforme e registra «nessun cambio». Per l'adattiva impostare rischio iniziale basso, minimo `CLASSIC` e batteria simulata al 25% in entrambi i client. Questo rende il classico inizialmente ammesso e selezionato secondo la policy attuale, anche su rete nominale. Lo stesso evento alto impone poi l'ibrido in tutte le celle adattive. Salvare eventuali casi senza transizione come tali, con metrica di transizione non applicabile. I casi di telemetria con soglia e stabilizzazione appartengono alle prove funzionali.

### Microbenchmark crittografici

- ML-KEM-768: key generation, encapsulation e decapsulation.
- ML-DSA-44 e Falcon-512: key generation, firma e verifica.
- Registrare livello di sicurezza dichiarato, dimensioni, implementazione, opzioni di build, istruzioni CPU e numero di iterazioni.
- Riutilizzare la serie liboqs già verificata del 18 novembre, 30 esecuzioni per algoritmo. Documentare configurazione e numerosità dai file originali. [Risultati delle primitive](../crypto/results/verified-2026-11-18/README.md).
- Separare questi risultati da quelli TLS/OpenSSL. Non sommare direttamente tempi provenienti da implementazioni diverse per predire un handshake.

### Metriche e definizioni

| Metrica | Definizione da usare |
|---|---|
| Apertura del canale | Tempo fra richiesta di connessione e TLS pronto; se include avvio del processo/TCP, dichiararlo nel nome e nel report |
| Handshake TLS puro | Riportarlo solo se gli istanti di inizio/fine TLS sono effettivamente strumentati, non come sinonimo del tempo totale di comando |
| Tempo di decisione | Da ricezione dell'evento valido a policy decisa |
| Tempo fino alla verifica SDN | Da ricezione dell'evento fino a `RULE_VERIFIED` tramite statistiche dei flussi. Indicare separatamente il controllo di raggiungibilità |
| Tempo di reazione completo | Da ricezione dell'evento alla prima risposta applicativa valida sul nuovo canale ibrido |
| Intervallo fra risposte | Dall'ultimo ACK classico al primo ACK ibrido sullo stesso client. Confrontare con la cadenza normale e indicare a parte le sequenze inviate senza conferma |
| Traffico | Byte/pacchetti del flusso nella finestra definita, ricavati da pcap o contatori con filtro e livello di conteggio dichiarati |
| CPU e RAM | CPU user/system e picco RSS del processo pertinente; distinguere helper, applicazione e controller |
| Esito | Successo, timeout, certificato rifiutato, profilo incompatibile, gruppo inatteso o blocco previsto |
| Conformità | Profilo osservato soddisfa il requisito corrente; eventuale finestra prima dell'enforcement misurata esplicitamente |

Usare lo stesso riferimento monotono sulla VM e verificarne la coerenza nei processi coinvolti prima della campagna. Salvare nei log gli istanti dell'evento, della decisione, della verifica SDN e degli ACK. Correlare con `run_id`, `target_id`, `policy_version` e `connection_id`; registrare anche sequenze, profili richiesto e osservato, commit, versioni, condizioni ed esiti. Calcolare le latenze sulle prove valide e riportare anche esiti e timeout con il totale dei tentativi per ciascuna condizione. Conservare i log pilota del 23–24 novembre come serie separate.

Produrre tre figure principali con mediane, intervalli interquartili e numerosità dove applicabili. Mostrare apertura del canale per profilo e rete, tempi di reazione e intervallo fra ACK, e conformità ed esiti delle tre strategie. Aggiungere byte scambiati come quarta figura quando il livello di conteggio e il filtro sono validati. CPU/RAM e firme possono stare in tabelle aggiuntive. Riportare unità, condizioni e numero di tentativi.

## 8. Verifiche essenziali

1. Controller remoto connesso e regole OpenFlow effettivamente applicate.
2. Handshake dei due profili con certificato verificato; certificato non attendibile rifiutato.
3. Nessun profilo classico negoziato quando viene richiesto esclusivamente l'ibrido.
4. Il blocco del classico vale anche per flussi già aperti e non interrompe il client non interessato.
5. Evento alto: decisione, enforcement e riconnessione producono un esito verificato.
6. Peer senza supporto ibrido: blocco esplicito, non fallback classico.
7. Handshake fallito o helper indisponibile: stato coerente, timeout limitato e assenza di successi falsi.
8. Evento duplicato, policy obsoleta o target inesistente: verificare il rifiuto senza una seconda riconnessione. Provare anche risposta di controllo persa e recupero con `get_status`.
9. Variazione di batteria/rete in un contesto che permette il classico: decisione coerente con la matrice, senza oscillazioni continue.
10. Un semplice evento basso non rimuove un allarme alto; reset esplicito e documentato.
11. Avvio, stop e reset eliminano soltanto processi e stato del test identificati; non disturbano le sessioni del collega.
12. Un secondo studente riproduce la demo seguendo il README, senza istruzioni a voce aggiuntive.

| Verifiche | Dove si trovano le evidenze |
|---|---|
| 1–5. Apertura TLS, blocco selettivo e risposta dopo il cambio | [12 controlli Mininet sui componenti](../crypto/results/verified-2026-11-18/mininet-tls-report.json) · [Tre scenari integrati](../crypto/results/scenarios-vm-2026-12-04/verification.json) · [Controlli del certificato](../crypto/README.md#servizi-tls-e-interfaccia-per-qsno) |
| 6–8. Capacità, guasti e recupero dei comandi | [Test di policy](../tests/test_policy_events.py) · [Test sulle risposte dell'helper](../tests/test_helper_result.py) · [Collaudo TLS e socket Unix sul Mac](../crypto/README.md#prima-fase-del-cambio-di-profilo) |
| 9–10. Telemetria e reset dell'allarme | [Test di telemetria](../tests/test_telemetry.py) · [Collaudi della prova libera](../demo/README.md#collaudo-su-github) |
| 11. Pulizia delle risorse di rete | [Verifica della campagna Mininet](../crypto/results/campaign-360-vm-2026-12-04/analysis.json) |
| 12. Riproduzione da parte di un secondo studente | L'avvio automatico da un nuovo ZIP è stato verificato sui tre sistemi da GitHub. Resta la prova autonoma di Roberto e Manuel sui computer di presentazione. |

## 9. Rischi e decisioni di recupero

| Segnale | Decisione |
|---|---|
| Entro la prima sessione manca una modalità per mantenere TLS aperto e leggere il gruppo | Passare a un client/server minimo collegato a OpenSSL 3.5.9 e collaudare su loopback prima di Mininet |
| Helper incompleto al 6 dicembre | Mostrare al docente la parte reale riuscita e i passaggi ancora aperti. Usare la riserva per il cambio IoT con ACK verificato |
| Uno scenario Mininet è instabile al 13 dicembre | Dare precedenza a sequenza, timeout, verifica dell'ACK e ripristino. Sviluppare l'interfaccia usando i rapporti già validi, quindi aggiungere il replay del terzo scenario dopo il collaudo |
| Interruzione durante una campagna futura | Conservare i riepiloghi e i log, verificare gli esiti completi e ripetere dall'inizio eventuali prove interrotte. Documentare il recupero nei metadati |
| 3D lento o indisponibile sul portatile o sul proiettore | Usare la vista alternativa con la stessa sequenza e gli stessi dati. Provare la copia offline su entrambi i computer prima della registrazione |
| Interfaccia in ritardo | Chiudere prima i tre replay, la lettura delle decisioni e la prova libera locale. Concentrare le rifiniture 3D sulla leggibilità in aula |
| Primo risultato non mostra un vantaggio prestazionale di QSNO | Verificare la metodologia e presentare il trade-off osservato; non modificare i dati o scegliere solo scenari favorevoli |
| Problema hardware/VM a gennaio | Ripartire da snapshot noto e materiali offline; usare registrazione e risultati già esportati per la presentazione |

Se il docente richiede IPsec o un IDS reale, concordare subito quali attività sostituire e ricalcolare tempi e responsabilità.

## 10. Struttura proposta del repository

```text
README.md
configs/           # host, link, profili TLS, policy e scenari
topology/          # topologia Mininet
controller/        # applicazione Ryu/OS-Ken e enforcement
orchestrator/      # policy, eventi e chiamante dell'helper
contracts/         # esempi dei messaggi di controllo
crypto/            # sonda, benchmark, helper e traffico TLS
scripts/           # setup, avvio, reset, esperimenti, analisi
demo/              # interfaccia web, servizio locale e registrazioni per gli scenari
tests/             # policy e verifiche integrate essenziali
results/           # dati grezzi leggeri e grafici esportati
docs/              # architettura, piano, metodologia, demo
```

Non versionare build, ambienti Python, chiavi private, key log TLS o grandi pcap. Generare certificati di laboratorio con uno script. Conservare i pcap e il video in un pacchetto locale o archivio accessibile concordato, indicato nella guida di consegna; mantenere nel repository i risultati necessari a rigenerare i grafici. Se si usano snapshot, conservare separatamente le istruzioni di installazione: uno snapshot funzionante non dimostra da solo la riproducibilità.

## 11. Relazione, slide e demo

### Relazione: struttura proposta, circa 12–18 pagine più appendici

1. Problema e domanda di ricerca.
2. Background essenziale: SDN, TLS 1.3, KEM, firme, approccio ibrido.
3. Modello di minaccia e requisiti minimi.
4. Architettura e separazione fra controllo dei flussi e controllo degli endpoint.
5. Policy, stati, transizioni e gestione dei fallimenti.
6. Ambiente e metodologia: versioni, VM, scenari, ripetizioni, metriche.
7. Risultati comparativi e microbenchmark.
8. Discussione: vantaggi, costi, risultati negativi, limiti dell'emulazione.
9. Conclusioni e sviluppi futuri, distinguendo chiaramente ciò che è implementato.
10. Riferimenti e appendice con comandi/manifest delle prove.

Correggere nell'analisi preventiva almeno: semplificazione su AES-128/Grover; confusione fra MAC e SLH-DSA; sovrapposizione fra segmentazione TCP e frammentazione IP; overhead ibrido dato per sempre doppio; percentuali prestazionali derivate solo dai round; equivalenza implicita fra Falcon disponibile e FN-DSA finale. Presentare CPU/banda/batteria come dimensioni distinte.

### Slide: circa 10–12, da adattare al tempo comunicato dal docente

Problema, obiettivo e ambito; architettura; policy; transizione; ambiente; metodologia; due/tre risultati principali; gestione di un errore; limiti; contributi personali e sviluppi futuri. Evitare di riempire le slide di codice o liste di tutti gli algoritmi conosciuti.

### Demo di circa 7–9 minuti, adattabile al tempo d'esame

1. **Orientamento, 1 minuto.** Selezionare un nodo nella topologia 3D e mostrare da dove arrivano decisioni e risposte.
2. **Allarme e ripresa, 1–2 minuti.** Avviare il caso IoT, mostrare regola verificata, nuova connessione e primo ACK ibrido. Far vedere che il drone continua.
3. **Batteria e stabilizzazione, 1–2 minuti.** Mostrare sul drone il primo campione in attesa, il secondo coerente e il cambio al classico. In replay avanzare per passaggi, mantenendo visibili i tempi effettivi.
4. **Ibrido indisponibile, 1 minuto.** Mostrare il traffico classico scartato per l'IoT e lo stato finale di blocco.
5. **Prova libera, 2 minuti.** Lasciare al professore i controlli di dispositivo, batteria, rete e allarme. Chiedergli di scegliere un caso e mostrare la spiegazione della decisione.
6. **Risultato sperimentale, 1 minuto.** Aprire il grafico dei tempi di reazione e riportare numerosità e condizioni delle misure.

Preparare la build web locale, i replay, uno snapshot noto della VM e una registrazione breve. Almeno una prova della demo si svolge con la rete del portatile scollegata. Entrambi devono saper spiegare perché servono gli agent, perché si apre una nuova connessione TLS, che cosa rappresentano evento e batteria simulati e come si riconoscono i dati verificati. [Copione e controlli degli scenari](INTERFACCIA_E_SCENARI_QSNO.md).

### Aggiornamenti al docente ogni due settimane

| Data proposta | Evidenze da presentare | Passo successivo |
|---|---|---|
| 23 novembre 2026 | Bozza con 12 controlli TLS/Mininet/SDN e microbenchmark. Invio e riscontro del docente da verificare | Portare evidenze e domande sul perimetro al primo contatto utile |
| 7 dicembre 2026 | Tre scenari verificati su Mininet, 120 prove comparative e prima versione dell'interfaccia con prova libera | Integrare `develop` e ripetere il collaudo da un avvio pulito |
| 21 dicembre 2026 | Stato dei tre scenari e dell'interfaccia, prova libera, numerosità effettiva e grafici | Completare la relazione e verificare il pacchetto offline |
| 4 gennaio 2027 | Relazione, revisione candidata, demo registrata e verifiche su Mac e Windows | Prove orali e correzioni finali |
| 10 gennaio 2027 | Versione finale del progetto, materiali e backup | Preparazione alla data effettiva dell'esame |

Per ciascun report dedicare 30–45 minuti già compresi nel budget. Uno studente prepara la bozza e l'altro verifica commit, prove e risultati.

Formato consigliato: massimo una pagina con obiettivo del periodo, attività concluse e responsabilità, collegamenti ai commit, una prova con il suo risultato, problemi aperti e obiettivo delle due settimane successive. Nella demo aggiornata Suricata genera un avviso osservando un marcatore innocuo sulla rete Mininet. Lo scambio di chiavi TLS è classico o ibrido e l'autenticazione usa ECDSA. I benchmark delle firme, l'eventuale integrazione IPsec e l'autenticazione TLS post-quantistica hanno un perimetro separato.

## 12. Checklist finale del 10 gennaio

- [ ] La topologia parte seguendo il README da uno stato pulito.
- [ ] Entrambi i profili TLS sono verificati, compresi certificato e gruppo negoziato.
- [ ] La policy cambia realmente il comportamento degli endpoint e l'accesso ai servizi.
- [ ] Capacità mancanti e fallimenti producono blocchi coerenti, senza downgrade silenzioso.
- [ ] Le misure distinguono setup del canale, decisione, applicazione e interruzione.
- [ ] Dati grezzi, configurazioni e manifest identificano il codice usato.
- [ ] Grafici e tabelle sono rigenerabili dai dati conservati.
- [ ] I tre scenari completi sono ripetibili su Mininet dalla revisione condivisa e rivedibili nell'interfaccia 3D.
- [ ] Il docente può variare i parametri nella prova libera e vedere due decisioni diverse usando la policy QSNO.
- [ ] Il browser indica l'origine dei risultati e la demo funziona offline con vista 3D e alternativa.
- [ ] Le conclusioni non attribuiscono al laboratorio proprietà hardware o energetiche non misurate.
- [ ] Relazione e slide descrivono l'implementazione effettiva.
- [ ] Demo eseguita da entrambi, registrazione pronta e backup disponibile.
- [ ] Codice stabile integrato secondo il flusso del team e versione finale identificata.

## 13. Fonti tecniche di riferimento

Registrare nel report le versioni effettive dello stack e il commit dei componenti.

- [TLS 1.3 — RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html): negoziazione, assenza di rinegoziazione e KeyUpdate.
- [OpenSSL s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/) e [s_server](https://docs.openssl.org/3.5/man1/openssl-s_server/): strumenti per verificare e pilotare i profili.
- [OQS Provider](https://github.com/open-quantum-safe/oqs-provider): compatibilità con OpenSSL e disponibilità degli algoritmi.
- [Configurazione liboqs](https://github.com/open-quantum-safe/liboqs/blob/main/CONFIGURE.md): selezione degli algoritmi e opzioni di build.
- [Repository Ryu](https://github.com/faucetsdn/ryu): stato di manutenzione e alternativa OS-Ken indicata dal progetto.
- [Mininet Overview](https://mininet.org/overview/): architettura e limiti dell'emulazione.
- [NIST PQC](https://csrc.nist.gov/projects/post-quantum-cryptography): stato della standardizzazione.
- [NIST FAQ PQC](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs): precisazioni su AES e minaccia quantistica.
- [SLH-DSA in liboqs](https://openquantumsafe.org/liboqs/algorithms/sig/slh-dsa.html): tipo di primitiva e dimensioni delle firme.
