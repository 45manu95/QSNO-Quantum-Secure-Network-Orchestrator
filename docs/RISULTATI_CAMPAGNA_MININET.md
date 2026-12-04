# Valutazione sperimentale di QSNO su Mininet

Manuel Ganino e Roberto Di Bella · Network Security

Primo blocco di misure raccolto il 4 dicembre 2026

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

Abbiamo eseguito 10 ripetizioni per ciascuna combinazione di strategia, client e rete, per un totale di 120 prove. Le tre strategie sono classico fisso, ibrido fisso e QSNO adattivo. Il profilo di rete nominale o degradato è applicato da Mininet. Nelle prove adattive, il rischio iniziale è basso e la batteria dichiarata vale il 25% per entrambi i client, così la policy seleziona il classico all'avvio. Ogni finestra dura 20 secondi dal primo ACK valido e l'allarme alto è programmato al decimo secondo. I messaggi e le risposte applicative sono di 1.024 byte ciascuno, con intervallo di invio previsto di 500 ms e un messaggio in attesa di risposta alla volta. I tentativi sono eseguiti in serie e l'ordine è riproducibile con seed `2026120401`. Il pilota con una sola ripetizione per combinazione è conservato a parte. [Configurazione, revisioni e riproduzione](../crypto/README.md#pilota-e-campagna-comparativa).

Sui link client–switch in entrambe le direzioni, il profilo nominale configura 10 Mbit/s, 5 ms di ritardo aggiunto e perdita dello 0%. Il profilo degradato configura 1 Mbit/s, 40 ms e perdita dell'1%. La topologia configura i due client con quote CPU diverse (`cpu=0.1` per l'IoT e `cpu=0.5` per il drone). Il link del server è uguale in tutte le prove. [Topologia alla revisione usata](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/blob/e8a2dd3fc7c5baa3e1c084a068064e592761f706/topology/qsno_topology.py).

L'ACK è la conferma applicativa che il server ha ricevuto il messaggio. Prima di dichiarare attiva la nuova connessione, l'helper verifica il gruppo TLS e attende un ACK associato a quella connessione. Per calcolare il tempo di reazione associamo la riga dell'allarme al primo ACK ibrido tramite `run_id`, `target_id`, `policy_id` e `policy_version`. Verifichiamo il nuovo `connection_id` e l'esito `RULE_VERIFIED`, registrato dopo il controllo delle regole via Ryu. Entrambi gli istanti provengono dall'orologio monotono della stessa VM. La differenza fra gli istanti in nanosecondi, divisa per 1.000.000, dà i millisecondi.

## Risultati

### Apertura del collegamento

![Distribuzione dei tempi di apertura TLS iniziale con strategie fisse, per client e rete](../crypto/results/block-120-vm-2026-12-04/figures/apertura-tls.png)

L'apertura include l'avvio del processo client, TCP e la verifica TLS. Nelle strategie fisse, le mediane di apertura sulla rete nominale sono 121,1 ms per l'IoT classico e 270,0 ms per l'IoT ibrido. Per il drone sono 78,5 e 84,0 ms. Le quattro mediane di apertura aumentano nella rete degradata. La dispersione delle misure è visibile nei punti e nei quartili. Il confronto riguarda l'apertura completa nel laboratorio emulato e include la variabilità della VM e della rete.

### Reazione all'allarme e intervallo fra risposte

![Tempi dei 40 passaggi adattivi, con durata dall’allarme al primo ACK ibrido e intervallo fra i due ACK](../crypto/results/block-120-vm-2026-12-04/figures/cambio-ibrido.png)

| Client | Rete | Reazione mediana (ms) | Reazione, Q1–Q3 (ms) | Intervallo mediano fra ACK (ms) |
|---|---|---:|---:|---:|
| IoT | Nominale | 247,2 | 101,2–413,3 | 463,8 |
| IoT | Degradata | 507,8 | 480,5–673,3 | 813,1 |
| Drone | Nominale | 183,2 | 135,3–195,6 | 434,6 |
| Drone | Degradata | 419,1 | 409,8–583,6 | 670,5 |

Ogni riga riassume 10 transizioni. La mediana descrive il centro delle osservazioni. Q1 e Q3 delimitano il 50% centrale. L'intervallo fra ACK parte dall'ultimo ACK classico, che può precedere o seguire l'allarme, e comprende l'effetto della cadenza dei messaggi. Con rete degradata crescono entrambe le mediane per entrambi i client.

### Esiti e applicazione del requisito

![Esito previsto osservato in tutte le 120 prove e ultimo ACK ibrido in 80 prove](../crypto/results/block-120-vm-2026-12-04/figures/esiti-strategie.png)

Le 120 prove hanno dato l'esito atteso. In 40/40 prove classiche fisse il client ha mantenuto il classico, lasciando insoddisfatto il requisito ibrido. In 40/40 prove ibride fisse il client era già sull'ibrido e ha mantenuto il collegamento. In 40/40 prove adattive QSNO ha applicato la regola per bloccare il classico e il client ha ricevuto una risposta sulla nuova connessione ibrida. In cinque prove adattive è arrivata una risposta classica tra allarme e conferma della regola. Gli ACK osservati dopo la conferma, entro la finestra, erano tutti ibridi.

Nei collaudi funzionali separati il drone ha continuato a comunicare durante il cambio dell'IoT. Con il servizio ibrido spento, l'IoT è rimasto `BLOCKED` e i tentativi classici sono stati scartati dallo switch. [Cambio con drone attivo](../crypto/results/robustness-vm-2026-12-04/transition/report.json) · [Servizio ibrido indisponibile](../crypto/results/robustness-vm-2026-12-04/hybrid-unavailable/report.json).

## Limiti e riproducibilità

Le misure sono descrittive per una VM, 10 ripetizioni per condizione e un allarme simulato. Il profilo degradato modifica congiuntamente banda, ritardo e perdita. Per attribuire un effetto a un singolo parametro servirebbero prove che lo variano separatamente. La batteria è un input della policy. Il carico riportato è applicativo e la campagna non misura energia, utilizzo di memoria o byte sul collegamento comprensivi di TLS e TCP. Le sequenze senza ACK entro la finestra includono possibili invii ancora in attesa alla chiusura della prova.

I dati grezzi salvano l'ordine delle prove, i rapporti e gli eventi del client. Lo script di analisi verifica gruppi, ACK, abbinamento allarme–risposta e tempi. Lo script dei grafici legge lo stesso archivio e ricava le figure dalle prove riuscite per cui la metrica è applicabile. Tutti i tentativi sono inclusi nei denominatori. [Archivio](../crypto/results/block-120-vm-2026-12-04/raw.tar.gz) · [Misure per prova](../crypto/results/block-120-vm-2026-12-04/trials.csv) · [Riepilogo per condizione](../crypto/results/block-120-vm-2026-12-04/by_condition.csv) · [Generazione delle figure](../crypto/README.md#pilota-e-campagna-comparativa).
