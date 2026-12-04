# Valutazione sperimentale di QSNO su Mininet

Manuel Ganino e Roberto Di Bella · Network Security

Campagna di misure raccolta il 4 dicembre 2026

## Domanda sperimentale

Quando un allarme impone il profilo ibrido, QSNO riesce a cambiare il collegamento e riprendere la comunicazione? Misuriamo il tempo necessario al cambio e confrontiamo l'esito con quello di due strategie che tengono fisso il profilo iniziale.

## Dall'allarme alla risposta del server

1. QSNO riceve un evento di rischio per un dispositivo. L'allarme alto impone il profilo ibrido e la decisione ha un identificativo e una versione.
2. Ryu installa sullo switch una regola che scarta il traffico TCP del dispositivo verso il servizio classico. QSNO controlla le statistiche OpenFlow per verificare la regola.
3. Tramite un socket Unix nella VM, QSNO chiede all'helper del dispositivo di cambiare profilo. L'helper chiude il precedente collegamento e ne apre uno nuovo verso il servizio ibrido.
4. L'helper controlla certificato, nome del server e gruppo TLS. Quando il server conferma il messaggio numerato sulla nuova connessione, l'helper consegna a QSNO l'evidenza del cambio. Se il collegamento ibrido fallisce dopo la verifica della regola, il blocco del servizio classico resta attivo.

Nel laboratorio assumiamo affidabili gli amministratori della VM, il controller, l'autorità di certificazione di prova e i componenti che generano eventi e telemetria. Il filtro dello switch si basa sugli indirizzi dei nodi assegnati nella topologia e sulle porte dei servizi. Il certificato TLS autentica il server per il client, mentre gruppo negoziato e ACK sono osservati dall'helper. Gli esperimenti verificano l'applicazione della policy dopo un allarme fornito dall'ambiente di test. [Architettura e policy di Roberto](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/blob/5dbb7adeeac24df06e5075ff841814b5fec8b67f/docs/architettura_policy_pilota.md).

## Metodo

Il laboratorio usa Mininet, Open vSwitch, Ryu e OpenSSL 3.5.9 su una VM Linux x86_64. Un server è collegato a un sensore IoT e un drone emulati. Ogni prova della campagna usa un client alla volta come sorgente del traffico. I due profili sono TLS 1.3 con scambio chiavi classico `X25519` e ibrido `X25519MLKEM768`. Entrambi usano autenticazione del server ECDSA e verificano il certificato e il nome del server. I benchmark liboqs di ML-KEM, ML-DSA e Falcon misurano operazioni isolate sulla stessa piattaforma di laboratorio. [Configurazione e dati dei microbenchmark](../crypto/results/verified-2026-11-18/README.md).

Abbiamo eseguito tre blocchi bilanciati, ciascuno con 10 ripetizioni per combinazione di strategia, client e rete. In totale sono 360 prove, 30 per ciascuna delle 12 combinazioni. Le tre strategie sono classico fisso, ibrido fisso e QSNO adattivo. Il profilo di rete nominale o degradato è applicato da Mininet. Nelle prove adattive, il rischio iniziale è basso e la batteria dichiarata vale il 25% per entrambi i client, così la policy seleziona il classico all'avvio. Ogni finestra dura 20 secondi dal primo ACK valido e l'allarme alto è programmato al decimo secondo. I messaggi e le risposte applicative sono di 1.024 byte ciascuno, con intervallo di invio previsto di 500 ms e un messaggio in attesa di risposta alla volta. Le prove sono eseguite in serie nell'ordine determinato dai seed `2026120401`, `2026120402` e `2026120403`. Il pilota con una sola ripetizione per combinazione è conservato a parte. [Configurazione, revisioni e riproduzione](../crypto/README.md#pilota-e-campagna-comparativa).

Sui link client–switch in entrambe le direzioni, il profilo nominale configura 10 Mbit/s, 5 ms di ritardo aggiunto e perdita dello 0%. Il profilo degradato configura 1 Mbit/s, 40 ms e perdita dell'1%. La topologia configura i due client con quote CPU diverse (`cpu=0.1` per l'IoT e `cpu=0.5` per il drone). Il link del server è uguale in tutte le prove. [Topologia alla revisione usata](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/blob/e8a2dd3fc7c5baa3e1c084a068064e592761f706/topology/qsno_topology.py).

L'ACK è la conferma applicativa che il server ha ricevuto il messaggio. Prima di dichiarare attiva la nuova connessione, l'helper verifica il gruppo TLS e attende un ACK associato a quella connessione. Per calcolare il tempo di reazione associamo la riga dell'allarme al primo ACK ibrido tramite `run_id`, `target_id`, `policy_id` e `policy_version`. Verifichiamo il nuovo `connection_id` e l'esito `RULE_VERIFIED`, registrato dopo il controllo delle regole via Ryu. Entrambi gli istanti provengono dall'orologio monotono della stessa VM. La differenza fra gli istanti in nanosecondi, divisa per 1.000.000, dà i millisecondi.

## Risultati

### Apertura del collegamento

![Distribuzione dei tempi di apertura TLS iniziale con strategie fisse, per client e rete](../crypto/results/campaign-360-vm-2026-12-04/figures/apertura-tls.png)

L'apertura include l'avvio del processo client, TCP e la verifica TLS. Nelle strategie fisse, le mediane di apertura sulla rete nominale sono 50,3 ms per l'IoT classico e 67,5 ms per l'IoT ibrido. Per il drone sono 48,5 e 49,6 ms. Le quattro mediane aumentano sulla rete degradata, dove sono comprese tra 336,8 e 355,5 ms. Il confronto riguarda l'apertura completa nel laboratorio emulato e include la variabilità della VM e della rete.

### Reazione all'allarme e intervallo fra risposte

![Tempi dei 120 passaggi adattivi, con durata dall’allarme al primo ACK ibrido e intervallo fra i due ACK](../crypto/results/campaign-360-vm-2026-12-04/figures/cambio-ibrido.png)

| Client | Rete | Reazione mediana (ms) | Reazione, Q1–Q3 (ms) | Intervallo mediano fra ACK (ms) |
|---|---|---:|---:|---:|
| IoT | Nominale | 92,7 | 61,3–148,1 | 450,5 |
| IoT | Degradata | 498,2 | 401,0–631,9 | 712,6 |
| Drone | Nominale | 76,2 | 60,4–149,2 | 385,6 |
| Drone | Degradata | 419,1 | 389,1–608,0 | 721,0 |

Ogni riga riassume 30 transizioni. La mediana descrive il centro delle osservazioni. Q1 e Q3 delimitano il 50% centrale. L'intervallo fra ACK parte dall'ultimo ACK classico, che può precedere o seguire l'allarme, e comprende l'effetto della cadenza dei messaggi. Con rete degradata crescono entrambe le mediane per entrambi i client.

### Esiti e applicazione del requisito

![Esito previsto osservato in tutte le 360 prove e ultimo ACK ibrido in 240 prove](../crypto/results/campaign-360-vm-2026-12-04/figures/esiti-strategie.png)

Le 360 prove hanno dato l'esito atteso. In 120/120 prove classiche fisse il client ha mantenuto il classico, lasciando insoddisfatto il requisito ibrido. In 120/120 prove ibride fisse il client era già sull'ibrido e ha mantenuto il collegamento. In 120/120 prove adattive QSNO ha verificato la regola SDN e il client ha ricevuto una risposta sulla nuova connessione ibrida.

In otto prove adattive è arrivato un ACK classico tra la ricezione dell'allarme e la verifica della regola. In un'altra prova, il drone ha registrato l'ACK classico 0,438 ms dopo la verifica. Il relativo tentativo di invio era iniziato 5,574 ms prima dell'allarme. Nei log applicativi delle 120 prove adattive ci sono zero nuovi tentativi di invio classici registrati dopo la verifica, entro la finestra di misura. Per quella prova il log basta a ordinare gli eventi applicativi e la verifica, mentre l'istante di transito del pacchetto sullo switch richiederebbe una misura a livello di rete. [Blocco 2, prova `006-adaptive-drone-nominal`](../crypto/results/campaign-360-vm-2026-12-04/block-02.tar.gz).

Nei collaudi funzionali separati il drone ha continuato a comunicare durante il cambio dell'IoT. Con il servizio ibrido spento, l'IoT è rimasto `BLOCKED` e i tentativi classici sono stati scartati dallo switch. [Cambio con drone attivo](../crypto/results/robustness-vm-2026-12-04/transition/report.json) · [Servizio ibrido indisponibile](../crypto/results/robustness-vm-2026-12-04/hybrid-unavailable/report.json).

## Limiti e riproducibilità

Le misure sono descrittive per una VM, 30 ripetizioni per condizione e un allarme simulato. Il profilo degradato modifica congiuntamente banda, ritardo e perdita. Per attribuire un effetto a un singolo parametro servirebbero prove che lo variano separatamente. La batteria è un input della policy. La campagna usa un carico applicativo fissato e misura apertura della connessione, tempo di risposta e conformità al profilo. Le sequenze senza ACK entro la finestra includono possibili invii ancora in attesa alla chiusura della prova.

I dati grezzi salvano l'ordine delle prove, i rapporti e gli eventi del client. Lo script di analisi verifica gruppi, ACK, abbinamento allarme–risposta e tempi. I grafici usano le prove riuscite per cui la metrica è applicabile. I denominatori contano tutte le prove previste dalla matrice, inclusi eventuali esiti negativi. [Blocco 1](../crypto/results/block-120-vm-2026-12-04/raw.tar.gz) · [Blocco 2](../crypto/results/campaign-360-vm-2026-12-04/block-02.tar.gz) · [Blocco 3](../crypto/results/campaign-360-vm-2026-12-04/block-03.tar.gz) · [Misure per prova](../crypto/results/campaign-360-vm-2026-12-04/trials.csv) · [Riepilogo per condizione](../crypto/results/campaign-360-vm-2026-12-04/by_condition.csv).

Durante l'ultimo blocco si è interrotta la sessione SSH. Per la prova 103 il rapporto aveva già registrato l'esito completo, confermato dagli eventi del client. La prova 104 si era interrotta prima del rapporto ed è stata ripetuta dall'inizio. Il riepilogo anteriore alla ripresa e il dettaglio del recupero sono conservati nel terzo archivio. [Revisioni, checksum e nota di recupero](../crypto/results/campaign-360-vm-2026-12-04/analysis.json).
