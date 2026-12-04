# Prove crittografiche QSNO

## Ambiente verificato sulla VM

- Ubuntu 20.04.1 LTS, x86_64, kernel 5.4.0-42-generic.
- 2 CPU virtuali e circa 4 GiB di RAM.
- OpenSSL 3.5.9 in `/home/mininet/qsno-crypto/openssl-3.5.9`.
- OpenSSL compilato con `-DOPENSSL_USE_IPV6=0`: la VM non rende disponibile IPv6. La suite di test e il controllo successivo dell'installazione sono riusciti.
- TLS 1.3 verificato con X25519 e X25519MLKEM768, certificato del server controllato e AEAD TLS_AES_256_GCM_SHA384 in entrambi i casi.
- Le firme del certificato e dell'handshake TLS restano ECDSA: la prova riguarda la transizione dello scambio chiavi.
- liboqs 0.16.0, commit `5a1a854b0dc9f2141bdc771c555ee60c37950183`, compilazione Release, shared, distribuzione x86_64 e funzioni simmetriche interne (`OQS_USE_OPENSSL=OFF`).
- Selezione minima: ML-KEM-768, ML-DSA-44 e Falcon-512.

Queste informazioni derivano dagli output della VM condivisi in chat il 18 novembre 2026. Le misure seguenti sono pilota, una singola esecuzione di circa un secondo per operazione. I tre test di correttezza liboqs sono stati eseguiti dallo script prima della serie ripetuta completata, riportata più avanti.

| Algoritmo | Generazione chiavi, us | Encapsulation / firma, us | Decapsulation / verifica, us |
|---|---:|---:|---:|
| ML-KEM-768 | 16.181 | 15.578 | 16.637 |
| ML-DSA-44 | 27.453 | 76.433 | 25.844 |
| Falcon-512 | 6821.673 | 296.833 | 51.586 |

Le colonne riportano operazioni diverse per KEM e firme; non costituiscono una classifica comune di sicurezza o velocità. I tempi sono quelli della VM x86_64 con le accelerazioni disponibili, non di un sensore o drone reale.

ML-DSA-44 riporta firme di 2420 byte. Falcon-512 riporta una lunghezza massima di 752 byte e 654 byte per l'ultima firma generata in quella prova: 654 non è la media delle dimensioni delle firme.

## Serie ripetuta

`benchmark_primitives.py` usa soltanto Python 3.8 o successivo, senza pacchetti aggiuntivi. Va eseguito sulla VM con la compilazione liboqs già presente. Non avvia Mininet, non modifica installazioni e non copia chiavi private.

Esempio, dopo avere copiato lo script nella cartella di lavoro della VM:

```bash
python3 /home/mininet/qsno-crypto/benchmark_primitives.py --output /home/mininet/qsno-crypto/results/liboqs-series-01
```

La cartella di output deve essere nuova; lo script non sostituisce risultati preesistenti. Per una seconda campagna scegliere un nome diverso.

Il programma:

1. Controlla versione del codice e impostazioni della compilazione.
2. Esegue e salva i test funzionali dei tre algoritmi; si ferma se uno fallisce.
3. Ripete ogni benchmark 30 volte, per circa un secondo per operazione, con ordine mescolato e seed registrato.
4. Conserva 90 output grezzi e produce 270 righe di misure, oltre a un riepilogo di 9 righe.
5. Registra configurazione, commit, eventuali modifiche ai file sorgente tracciati ed esito della campagna.

Eseguire la serie quando il collega non sta compilando o misurando sulla stessa VM; la durata attesa è dell'ordine di cinque minuti, con possibili variazioni.

File prodotti:

- `checks/`: output dei tre test funzionali.
- `raw/`: output completi dei benchmark, comprese dimensioni e informazioni sulla CPU.
- `metadata.json` e `CMakeCache.txt`: provenienza e configurazione effettiva.
- `measurements.csv`: un record per operazione e per esecuzione.
- `summary.csv` e `summary.txt`: mediana, Q1 e Q3 delle medie ottenute nelle esecuzioni.

Il riepilogo descrive la variabilità fra le medie delle esecuzioni, non i percentili dei tempi delle singole operazioni. La deviazione standard all'interno di ogni esecuzione rimane nel CSV. La dimensione dell'ultima firma Falcon, quando riportata, rimane una singola osservazione, non una media.

Un errore o timeout ferma la campagna e viene salvato nei metadati. I log già prodotti vengono conservati e non viene pubblicato un riepilogo incompleto come se fosse valido. Lo script legge la configurazione dalla cache CMake: la presenza della scritta `OQS_LIBJADE_BUILD` nell'intestazione dei benchmark 0.16.0 non prova, da sola, che l'opzione sia attiva.

### Prima serie completata: 18 novembre 2026

L'archivio originale della VM è stato ricevuto sul Mac il 19 novembre e controllato: tutti i 90 output grezzi corrispondono alle 270 righe delle misure; le 9 righe di riepilogo sono state ricalcolate e coincidono con quelle archiviate. Il [riepilogo originale](results/verified-2026-11-18/liboqs-summary.csv), le [misure](results/verified-2026-11-18/liboqs-measurements.csv) e i [metadati](results/verified-2026-11-18/liboqs-metadata.json) sono consultabili direttamente. Il precedente `results/primitives_vm_summary_2026-11-18.csv` conserva la trascrizione arrotondata condivisa in chat.

| Algoritmo | Operazione | Mediana delle medie, us | Q1, us | Q3, us |
|---|---|---:|---:|---:|
| ML-KEM-768 | keygen | 16.068 | 16.006 | 16.158 |
| ML-KEM-768 | encaps | 15.388 | 15.333 | 15.452 |
| ML-KEM-768 | decaps | 16.495 | 16.458 | 16.522 |
| ML-DSA-44 | keypair | 27.856 | 27.689 | 28.116 |
| ML-DSA-44 | sign | 76.068 | 75.349 | 76.507 |
| ML-DSA-44 | verify | 25.996 | 25.952 | 26.117 |
| Falcon-512 | keypair | 6982.045 | 6894.490 | 7122.486 |
| Falcon-512 | sign | 295.060 | 294.312 | 295.667 |
| Falcon-512 | verify | 51.462 | 51.379 | 51.547 |

In questa VM Falcon impiega circa 3,88 volte il tempo di ML-DSA per firmare, a fronte di firme più piccole. Queste mediane non determinano da sole la scelta del profilo TLS, la durata dell'handshake o il consumo energetico. La vicinanza di Q1 e Q3 descrive la stabilità delle medie fra esecuzioni; non dimostra che le singole operazioni abbiano sempre la stessa latenza.

## Prima prova con una connessione che resta aperta

`tls_stream_demo.c` contiene un piccolo client e server per `127.0.0.1`. Il client stabilisce TLS, verifica la CA, il nome del server e il gruppo negoziato, poi scambia tre messaggi numerati e tre conferme sullo stesso canale. `SSL_connect` avviene una volta prima del ciclo. `SSL_write` e `SSL_read` usano lo stesso oggetto TLS fino alla fine della prova. [API OpenSSL per leggere il gruppo](https://docs.openssl.org/3.5/man3/SSL_get0_group_name/).

Dal repository, per compilare sul Mac con OpenSSL da Homebrew:

```bash
openssl_dir="$(brew --prefix openssl@3)"
cc -std=c11 -Wall -Wextra -pthread -I"$openssl_dir/include" crypto/tls_stream_demo.c \
  -L"$openssl_dir/lib" "-Wl,-rpath,$openssl_dir/lib" -lssl -lcrypto \
  -o /tmp/qsno-tls-stream-demo
```

Sulla VM sostituire la prima riga con `openssl_dir="$HOME/qsno-crypto/openssl-3.5.9"`. Per eseguire la prova occorrono CA, certificato e chiave del server di laboratorio. Sulla VM sono in `~/qsno-crypto/tls-lab`. Dalla cartella che li contiene, avviare il server in un terminale e attendere `READY 127.0.0.1:5444`.

```bash
/tmp/qsno-tls-stream-demo server X25519MLKEM768 5444 server.crt server.key
```

Nel secondo terminale, dalla stessa cartella:

```bash
/tmp/qsno-tls-stream-demo client X25519MLKEM768 5444 ca.crt qsno-server
```

Il client stampa una riga `HANDSHAKE`, conferma la verifica del certificato, stampa tre righe `MSG → ACK` e termina con codice 0. Il server termina dopo lo scambio. Per la prova classica, riavviare il server e ripetere con `X25519` su entrambi. Per la prova negativa, riavviare il server e passare `nome-errato` come nome al client. Si attende un errore TLS prima delle righe `MSG → ACK`.

Verifica sul Mac il 28 novembre 2026 con OpenSSL 3.6.3 e certificati temporanei: tre ACK su un solo canale per ciascun profilo. Il client ha rifiutato CA errata, nome errato e gruppi incompatibili prima di inviare i messaggi.

## Prima fase del cambio di profilo

`qsno_helper.py` accetta `get_status`, `set_profile` e `stop` sul socket Unix. Il cambio sostituisce la connessione precedente. `tls_channel.py` gestisce un processo OpenSSL associato al nuovo canale e lo mantiene aperto dopo la prima risposta. Se una nuova policy richiede il profilo già attivo, l'helper chiede una nuova conferma sulla stessa connessione.

Per dichiarare `CLASSIC_ACTIVE` o `HYBRID_ACTIVE` verifica il certificato e il nome del server, il gruppo negoziato e la risposta al messaggio numerato. La risposta applicativa riporta prova, dispositivo, connessione e sequenza. Quest'ultima continua a crescere a ogni cambio di canale. Se il tentativo fallisce, l'helper chiude il proprio canale e restituisce `BLOCKED`, senza ripiego automatico sul classico. `stop` chiude il canale e mantiene disponibile il socket di controllo. Una richiesta identica ritrasmessa recupera l'esito già registrato.

### Ripetere la prova sul Mac

Compilare come sopra e usare una CA e un certificato di laboratorio. Nei primi due terminali, dalla cartella con `server.crt` e `server.key`, avviare i due servizi. L'indirizzo esplicito limita la prova al Mac.

```bash
/tmp/qsno-tls-stream-demo serve X25519 127.0.0.1 55447 server.crt server.key
/tmp/qsno-tls-stream-demo serve X25519MLKEM768 127.0.0.1 55448 server.crt server.key
```

In un terzo terminale, dalla radice del repository, avviare l'helper. Qui il certificato autofirmato dell'esercizio è l'ancora di fiducia e riporta il nome `qsno-prova`.

```bash
socket_dir="$(mktemp -d /tmp/qsno-control.XXXXXX)"
python3 crypto/qsno_helper.py "$socket_dir/iot.sock" \
  --run-id demo-001 --target-id iot --tls-worker /tmp/qsno-tls-stream-demo \
  --ca "$HOME/qsno_tls_prova/server.crt" --server-name qsno-prova \
  --classic-port 55447 --hybrid-port 55448 --events "$socket_dir/iot-events.jsonl"
```

Da un altro terminale inviare `set_profile` con `required_profile=CLASSIC` e versione 1, poi `HYBRID` e versione 2. Gli [esempi del contratto](../contracts/qsno-helper-v1.examples.json) mostrano il formato. Usare identificativi nuovi per i comandi e lo stesso `run_id` dell'helper. In caso di successo `last_acked_seq` aumenta e il passaggio a un gruppo diverso cambia `connection_id`.

### Integrazione con la VM

Usare OpenSSL 3.5.9, i certificati già preparati nella VM, i listener su `10.0.0.1:4433` e `:4434` nel namespace del server e un helper in ciascun namespace client. Per ciascuna prova, il chiamante di Roberto usa `/run/qsno/<run_id>/<target_id>.sock`. Preparare la directory della prova con permessi `0700` e usare lo stesso `run_id` per l'helper e il lettore degli eventi.

Verifica del 3 dicembre sul Mac con OpenSSL 3.6.3: avvio classico, cambio reale a ibrido interpretato dal chiamante di Roberto sul socket locale, conferma sullo stesso canale, due client simultanei, stop selettivo, richiesta duplicata, versione obsoleta, recupero dopo perdita della risposta, errore di certificato, capacità mancante e scadenza dell'handshake.

### Traffico periodico e misura della pausa

Dopo il primo ACK valido, l'helper continua a inviare messaggi numerati sullo stesso canale. L'intervallo predefinito è 500 ms e si può cambiare con `--interval-ms`. Con `--interval-ms 0` rimane la prova manuale. L'helper ha al massimo un messaggio in attesa di risposta. Se una nuova policy richiede un altro profilo o ferma il traffico, il canale vecchio viene interrotto anche se sta aspettando un ACK. Un messaggio senza conferma lascia un salto nella sequenza degli ACK.

`--events` crea un file JSONL per ogni helper. Usare un nome nuovo per ogni prova. I campi includono `run_id`, `target_id`, `policy_id`, `policy_version`, `connection_id` e `monotonic_ns` quando applicabili. Le righe da seguire sono:

- `message_attempt` e `ack_failure` per gli invii iniziati e le risposte mancanti o rifiutate.
- `ack` per una risposta applicativa verificata. `source=policy` identifica la conferma di un comando, `source=periodic` una risposta di routine.
- `profile_switch` per il passaggio fra due profili con ACK. `ack_gap_ms` viene dalla differenza fra `monotonic_ns` del primo ACK sul nuovo canale e `previous_ack_ns` dell'ultimo ACK precedente. Una richiesta per lo stesso profilo genera una nuova conferma senza una riga di cambio.

L'intervallo fra ACK include la cadenza del traffico, il cambio di canale e l'attesa della risposta. Confrontarlo con gli intervalli fra ACK quando il profilo resta stabile. La misura distinta «allarme → primo ACK ibrido» parte da `event_received_monotonic_ns` nell'allarme elaborato da QSNO. Il runner lo abbina al primo ACK ibrido con `source=policy` e gli stessi `run_id`, `target_id`, `policy_id` e `policy_version`. I tempi vengono da `time.monotonic_ns()` sulla stessa macchina durante la stessa prova. La differenza fra i tempi divisa per 1.000.000 dà i millisecondi.

La prova sul Mac ha verificato la sequenza crescente durante il cambio dell'IoT, l'uso continuato dello stesso canale da parte del drone, il calcolo dell'intervallo dai due ACK e l'interruzione di un ACK classico rimasto in attesa.

### Prova unica con allarme e switch

`check_qsno_transition.py` automatizza il percorso completo. Entrambi i client partono sul classico. Dopo almeno tre ACK dell'IoT e del drone, il lettore di Roberto riceve un allarme alto per l'IoT. Il programma controlla che il primo ACK ibrido appartenga alla policy dell'allarme e che il drone continui sulla propria connessione classica. In modalità Mininet, un nuovo tentativo TCP dell'IoT sulla porta 4433 deve andare in timeout e il contatore dei pacchetti scartati dalla regola dell'IoT deve aumentare.

#### Avvio dalla copia integrata

La copia Git comune deve includere le revisioni di logica e rete descritte sotto. Dalla radice della stessa copia sulla VM, eseguire le verifiche di policy, elaborazione eventi, risposte dell'helper e regole SDN, poi avviare Ryu in primo piano.

```bash
python3 -B -m unittest discover -s tests -v
bash scripts/start_controller.sh
```

In un secondo terminale, dalla stessa radice, eseguire la demo. Mininet avvia la rete per questa prova. Il comando usa OpenSSL e i certificati già preparati nella VM.

```bash
lab="$HOME/qsno-crypto"
repo="$(pwd -P)"
sudo python3 -B crypto/check_qsno_transition.py --mode mininet \
  --project-repo "$repo" --openssl-dir "$lab/openssl-3.5.9" \
  --ca "$lab/tls-lab/ca.crt" --cert "$lab/tls-lab/server.crt" --key "$lab/tls-lab/server.key" \
  --output "$lab/results/qsno-demo-$(date -u +%Y%m%dT%H%M%SZ)"
```

L'esito atteso è `complete (ryu_openflow)`. Il rapporto registra in `project_commit` la revisione effettiva usata per rete, logica e crittografia. Per provare il guasto, ripetere con `--scenario hybrid-unavailable` e un nuovo percorso di output. La rete di prova viene chiusa dal runner. Alla fine fermare il proprio Ryu con Ctrl+C nel primo terminale.

Per lo scenario batteria, ripetere lo stesso comando con `--scenario battery-drop --profile nominal` e un nuovo percorso di output. Il drone parte sull'ibrido con batteria dichiarata all'80%. Il primo campione al 25% resta `PENDING` e il drone riceve ancora risposte sull'ibrido. Al secondo campione, dopo almeno 10 secondi, QSNO verifica lo sblocco del classico e il drone riceve un nuovo ACK con gruppo `X25519`. L'IoT resta sulla stessa connessione. Il rapporto salva l'intervallo tra i campioni e il tempo dal secondo campione al primo ACK classico.

Lo scenario è riuscito prima sul Mac con TLS reale e SDN simulato, poi su Mininet con Ryu e lo switch effettivo. Nella prova su VM, i due campioni sono arrivati a 10.021,403 ms di distanza. Il drone ha ricevuto il primo ACK classico 71,284 ms dopo la conferma e l'IoT ha mantenuto la stessa connessione. [Prova su Mininet](results/scenarios-vm-2026-12-04/battery-drop/report.json) · [Collaudo locale](results/battery-mac-2026-12-04/report.json).

Il 4 dicembre, la revisione di prova `1ecaa50fc82761cf582fcb4a984ab4b26fee12cc` ha superato i 22 test automatici e i due collaudi su Mininet. Nel cambio riuscito il primo ACK ibrido è arrivato dopo 170,384 ms dalla ricezione dell'allarme. Nel caso di guasto l'IoT è rimasto `BLOCKED` e il contatore dei pacchetti scartati è salito da 3 a 8. Il drone ha continuato sulla stessa connessione in entrambe le prove. Dopo il collaudo sono stati verificati rimozione dello switch e delle sue interfacce, chiusura del controller e rimozione dei socket di controllo. [Riepilogo](results/integration-vm-2026-12-04/verification.json) · [Cambio riuscito](results/integration-vm-2026-12-04/transition/report.json) · [Guasto](results/integration-vm-2026-12-04/hybrid-unavailable/report.json).

La revisione di prova `eb40d6290fb681dc29ff426c3349cd2bca03ecbd` ha poi superato i 22 test e tutti e tre gli scenari in serie. Al termine sono state verificate le risorse della prova e la chiusura del controller. [Riepilogo dei tre scenari](results/scenarios-vm-2026-12-04/verification.json).

#### Riproduzione dei collaudi con copie separate

Le prove precedenti usano la revisione della logica `5dbb7adeeac24df06e5075ff841814b5fec8b67f` e quella di rete `e8a2dd3fc7c5baa3e1c084a068064e592761f706`. Sulla VM tenere Ryu già avviato con il controller di progetto e lasciare libera la rete Mininet. Dalla copia della cartella `crypto` sulla VM:

```bash
lab="$HOME/qsno-crypto"
sudo python3 -B check_qsno_transition.py --mode mininet \
  --logic-repo "$HOME/qsno-logica" --network-repo "$lab/network-check" \
  --openssl-dir "$lab/openssl-3.5.9" --ca "$lab/tls-lab/ca.crt" \
  --cert "$lab/tls-lab/server.crt" --key "$lab/tls-lab/server.key" \
  --output "$lab/results/qsno-transition-$(date -u +%Y%m%dT%H%M%SZ)"
```

Indicare i percorsi effettivi delle due copie Git se diversi. La prova avvia i propri processi e la propria rete, poi rimuove la regola e le risorse che ha creato. `report.json` contiene le decisioni, gli ACK prima e dopo, le evidenze sullo switch, le revisioni e gli hash dei sorgenti impiegati. Usare `event_to_first_hybrid_ack_ms` come tempo di reazione e `ack_gap_ms` per l'intervallo percepito dal client. Il campo `injection_to_ack_ms` resta disponibile per confrontare i collaudi precedenti e parte dall'istante di consegna dell'evento al lettore.

Con `--mode loopback` si usano TLS e chiamante di Roberto reali sul Mac e una risposta SDN simulata. In questa modalità il report riporta `sdn=simulated`. Su macOS il runner richiede Python 3.10 o successivo, così l'helper e il lettore usano lo stesso riferimento con `time.monotonic_ns()`. [Documentazione Python](https://docs.python.org/3/library/time.html#time.monotonic).

Il 4 dicembre 2026 la prova `switch-nym8x8se` è riuscita sulla VM con profilo nominale, Ryu/OpenFlow e OpenSSL 3.5.9. L'IoT è passato dall'ACK 3 classico all'ACK 4 ibrido. Il drone ha proseguito dall'ACK 3 all'ACK 9 sulla stessa connessione classica. Il tentativo TCP classico dell'IoT è scaduto e il contatore della regola è passato da 6 a 9. Il tempo dall'allarme al primo ACK ibrido è stato 88,215 ms, mentre l'intervallo fra gli ACK è stato 387,037 ms. Sono misure di una singola esecuzione su rete nominale. [Rapporto della VM](results/transition-vm-2026-12-04/report.json) · [Log IoT](results/transition-vm-2026-12-04/iot-events.jsonl) · [Log drone](results/transition-vm-2026-12-04/drone-events.jsonl).

Per ripetere il caso di guasto, aggiungere `--scenario hybrid-unavailable` allo stesso comando e scegliere una nuova cartella con `--output`. Il servizio ibrido resta spento. Il collaudo richiede che l'helper confermi `connection_failed` e poi `BLOCKED`, che lo switch continui a scartare i tentativi classici dell'IoT e che il drone riceva altri ACK sulla sua connessione classica. Il tempo fino all'ACK ibrido è `null` perché la risposta non arriva.

Il 4 dicembre sono riusciti anche la ripetizione del cambio nominale e il caso con servizio ibrido spento. Nella ripetizione l'IoT ha ricevuto il primo ACK ibrido dopo 58,167 ms. Nel caso di guasto il contatore dei pacchetti scartati è salito da 3 a 8 mentre il drone ha continuato dall'ACK 3 al 7. Dopo entrambe le prove sono state verificate la rimozione dello switch, la chiusura del controller e la rimozione dei socket di controllo. [Rapporto della ripetizione](results/robustness-vm-2026-12-04/transition/report.json) · [Rapporto del caso di guasto](results/robustness-vm-2026-12-04/hybrid-unavailable/report.json).

### Pilota e campagna comparativa

Per eseguire il pilota, usare il comando Mininet della sezione precedente con una nuova cartella di output e aggiungere `--matrix --repeats 1 --seed 20261204`. Il programma esegue in serie 12 condizioni, date da tre strategie, due client e due profili di rete. Una prova usa il solo client selezionato come sorgente di traffico. Con `--repeats 10` si pianifica il primo blocco di 120 prove. `summary.json` conserva ordine, seed, esiti e percorsi dei singoli rapporti. Una modalità singola usa `--strategy`, `--target` e `--profile`.

| Strategia | Profilo iniziale | Comportamento all'allarme alto |
|---|---|---|
| `fixed-classic` | Classico | Mantiene il classico. La comunicazione continua e il requisito ibrido resta insoddisfatto. |
| `fixed-hybrid` | Ibrido | Mantiene il canale ibrido già verificato. |
| `adaptive` | Classico | La policy di Roberto applica il blocco del classico e richiede una nuova connessione ibrida. |

Il primo ACK valido avvia la finestra di 20 secondi. L'allarme entra nel lettore al decimo secondo. I messaggi e gli ACK sono righe applicative da 1.024 byte ciascuna, comprensive degli identificativi e del carattere di fine riga. L'helper tenta un messaggio ogni 500 ms e attende la risposta in corso prima di inviarne un altro. I byte applicativi descrivono il carico assegnato. Per misurare il traffico di rete comprensivo di TLS, TCP e ritrasmissioni serviranno contatori o catture validati separatamente.

Il report riporta apertura del canale, ACK prima e dopo l'allarme, profilo osservato dopo l'allarme ed eventuali invii privi di conferma entro la finestra. Il tempo di apertura parte prima dell'avvio del processo TLS e include TCP e verifica di TLS. I tempi di cambio compaiono solo quando si osserva un nuovo canale ibrido. Nel caso classico fisso una prova può riuscire secondo la strategia e risultare non conforme al requisito ibrido. I log di ciascuna prova restano disponibili per ricostruire gli intervalli e gli esiti.

Il pilota del 4 dicembre ha completato 12 prove su Mininet con Ryu e OpenSSL 3.5.9. Nelle quattro prove adattive, il primo ACK ibrido è arrivato tra 73,738 e 129,974 ms su rete nominale, e tra 430,629 e 514,410 ms su rete degradata. Ogni combinazione ha una sola osservazione. Il classico fisso ha proseguito sul classico in quattro condizioni su quattro. L'ibrido fisso ha mantenuto la stessa connessione ibrida in quattro condizioni su quattro. [Misure del pilota](results/pilot-vm-2026-12-04/summary.csv) · [Ordine e seed](results/pilot-vm-2026-12-04/summary.json) · [Rapporti e log originali](results/pilot-vm-2026-12-04/raw.tar.gz).

Il primo blocco bilanciato del 4 dicembre ha completato **120 prove su 120** con l'esito previsto, dieci per combinazione, sulla stessa revisione del pilota e con seed `2026120401`. Il profilo osservato nell'ultimo ACK della finestra era ibrido in 40/40 prove adattive e 40/40 prove ibride fisse. In 40/40 prove classiche fisse il profilo era ancora classico. In cinque prove adattive è arrivato un ACK classico tra la ricezione dell'allarme e la conferma della regola SDN. Dopo quella conferma, i log delle prove adattive mostrano solo ACK ibridi.

| Dispositivo | Rete | Prove adattive | Reazione mediana (ms) | Dal primo al terzo quartile (ms) | Intervallo mediano fra ultimo ACK classico e primo ibrido (ms) |
|---|---|---:|---:|---:|---:|
| IoT | Nominale | 10 | 247,2 | 101,2–413,3 | 463,8 |
| IoT | Degradata | 10 | 507,8 | 480,5–673,3 | 813,1 |
| Drone | Nominale | 10 | 183,2 | 135,3–195,6 | 434,6 |
| Drone | Degradata | 10 | 419,1 | 409,8–583,6 | 670,5 |

Il tempo di reazione va dalla ricezione dell'allarme al primo ACK sulla nuova connessione ibrida. L'intervallo tra gli ACK include anche il tempo trascorso dall'ultimo messaggio classico confermato. I risultati si riferiscono a client emulati, un allarme simulato e il carico applicativo di questa campagna. [Riepilogo per condizione](results/block-120-vm-2026-12-04/by_condition.csv) · [Dati per prova](results/block-120-vm-2026-12-04/trials.csv) · [Rapporti e log originali](results/block-120-vm-2026-12-04/raw.tar.gz) · [Revisioni e verifica di ripristino](results/block-120-vm-2026-12-04/analysis.json).

`analyze_qsno_campaign.py` ricontrolla i conteggi, i profili, il legame tra allarme e ACK e i tempi direttamente dall'archivio. Usare `python3 crypto/analyze_qsno_campaign.py <archivio> --output <cartella-nuova>` dalla radice di QSNO. Produce `trials.csv` con una riga per tentativo e `by_condition.csv` con tentativi, esiti, conformità, numerosità, mediane e quartili per condizione. Le prove fallite restano nel conteggio. Le mediane usano i tempi dei casi riusciti e applicabili. Per una sola misura i quartili restano vuoti.

`plot_qsno_campaign.py` usa Matplotlib per generare tre figure PNG a partire dallo stesso archivio. Per rigenerarle dalla radice di QSNO, usare un ambiente Python con `matplotlib` installato. Le figure del primo blocco sono state verificate con Matplotlib 3.11.2.

```bash
python3 crypto/plot_qsno_campaign.py \
  crypto/results/block-120-vm-2026-12-04/raw.tar.gz \
  --output /tmp/qsno-figure
```

Le figure salvate e la loro interpretazione sono nella [sezione sperimentale della relazione](../docs/RISULTATI_CAMPAGNA_MININET.md).

## Servizi TLS e interfaccia per QSNO

Il [contratto QSNO ↔ helper v1](../docs/CONTRATTO_QSNO_HELPER_V1.md) definisce lettura dello stato, cambio di profilo e stop. Il servizio di controllo e il cambio manuale di profilo sono verificati sul Mac come descritto sopra. Il comando indipendente `probe` qui sotto misura una singola richiesta HTTP che termina con la chiusura del canale.

La revisione della proposta del 20 novembre precisa scadenza del comando, ritrasmissioni e appartenenza degli ACK, e aggiunge gli esempi `hybrid_ack_timeout` e `lost_response_retry`. I nuovi campi opzionali `error.phase`/`error.attempt` distinguono le prove del tentativo fallito dallo stato del collegamento attuale; i validatori che rifiutano campi sconosciuti devono essere aggiornati. Tutti i valori dei nuovi esempi sono simulati.

`qsno_tls.py` usa soltanto Python 3.8+ e il binario OpenSSL installato. Riusa i certificati già generati in `/home/mininet/qsno-crypto/tls-lab`; non li modifica. È una base per verificare i profili da un orchestratore. Ogni comando `probe` apre una nuova connessione e invia una richiesta HTTP al servizio di prova OpenSSL.

Avvio del servizio classico, nel primo terminale SSH:

```bash
python3 /home/mininet/qsno-crypto/qsno_tls.py serve --profile classic
```

Verifica dal secondo terminale SSH:

```bash
python3 /home/mininet/qsno-crypto/qsno_tls.py probe --profile classic
```

Per l'ibrido usare `--profile hybrid` in entrambi i comandi. Le porte predefinite sono 4433 per il classico e 4434 per l'ibrido. Il servizio rimane in primo piano fino a Ctrl+C. Per tenere attivi entrambi i servizi occorre avviarli in due processi/terminali distinti.

Il comando `probe` stampa soltanto un oggetto JSON sullo standard output. Restituisce codice 0 esclusivamente quando: OpenSSL termina senza errori, il certificato è verificato, il protocollo è TLS 1.3, il gruppo osservato corrisponde al profilo richiesto, la cipher suite è TLS_AES_256_GCM_SHA384 e arriva una risposta HTTP 200. Un errore restituisce codice 1 con `ok: false` e un motivo; parametri CLI non validi restituiscono codice 2. I log e il risultato sono conservati sotto `/home/mininet/qsno-crypto/results/tls-probes`.

Campi principali per il collega A:

- `request_id`: identificativo da associare alla richiesta/policy.
- `profile_requested`, `group_requested`, `group_observed`: richiesta e risultato osservato.
- `certificate_verified`, `application_response_ok`, `ok`: verifiche eseguite e successo complessivo.
- `openssl_returncode`, `error_code`, `error_detail`: esito del processo e motivo dell'errore.
- `probe_elapsed_ms`: durata complessiva della prova, inclusi avvio processo, TCP, TLS, richiesta/risposta HTTP e chiusura. Non è una misura del solo handshake.

Esempio di esecuzione da un client Mininet, dopo che A ha predisposto indirizzi e connettività:

```bash
python3 /home/mininet/qsno-crypto/qsno_tls.py probe --profile hybrid --host 10.0.0.1 --request-id policy-001 --openssl /home/mininet/qsno-crypto/openssl-3.5.9/bin/openssl --ca /home/mininet/qsno-crypto/tls-lab/ca.crt --log-dir /home/mininet/qsno-crypto/results/tls-probes
```

Il server deve ascoltare su un indirizzo raggiungibile, usando `serve --profile hybrid --bind 10.0.0.1` sul nodo server e specificando anche i percorsi assoluti tramite `--openssl`, `--cert` e `--key`. I percorsi espliciti servono quando Mininet esegue i programmi come root con una home diversa. Il certificato viene verificato rispetto al nome `qsno-server`, indipendentemente dall'indirizzo di connessione. L'indirizzo `10.0.0.1` è quello della topologia pubblicata da A; i collegamenti TLS da IoT e drone in questa topologia sono stati verificati il 18 novembre 2026.

Prove negative con il server ibrido attivo:

```bash
python3 /home/mininet/qsno-crypto/qsno_tls.py probe --profile classic --port 4434
python3 /home/mininet/qsno-crypto/qsno_tls.py probe --profile hybrid --server-name nome-sbagliato
```

Sono attesi rispettivamente `handshake_failed` e `certificate_verify_failed`, con `ok: false` e codice di uscita 1. Un `connection_failed` indicherebbe invece un servizio non raggiungibile e non dimostrerebbe il rifiuto del gruppo o del certificato.

Questo strumento non modifica regole OpenFlow, non applica policy globali, non migra una connessione persistente e non dichiara protetto un flusso soltanto perché è stata inviata una richiesta. Enforcement SDN e gestione della transizione rimangono attività di integrazione del QSNO. Le firme di autenticazione TLS restano classiche.

### Verifica del componente

Il 18 novembre 2026 lo strumento è stato verificato localmente con OpenSSL 3.6.3 mediante connessioni TCP/TLS reali: profilo classico e ibrido, verifica del certificato e risposta HTTP. Sono stati verificati anche rifiuto del gruppo incompatibile, nome del server errato, CA non attendibile, servizio assente e timeout. Controlli sul risultato escludono successi con gruppo inatteso, verifica non confermata o risposta HTTP non valida.

Il 18 novembre 2026 l'utente ha confermato anche sulla VM Ubuntu con OpenSSL 3.5.9 il superamento dei quattro controlli del componente: collegamento classico, collegamento ibrido, rifiuto del gruppo incompatibile e rifiuto del nome del server errato. È poi riuscita anche la prima integrazione in Mininet, descritta nella sezione seguente.

## Primo controllo integrato Mininet

`check_mininet_tls.py` riusa senza modificarli la topologia e il client SDN del collega A, alla revisione `e8a2dd3fc7c5baa3e1c084a068064e592761f706` del branch `feature/sdn-infrastructure`. Il controllo va eseguito sulla VM Ubuntu con `sudo python3`, con il controller Ryu già avviato e nessun'altra rete Mininet attiva.

Lo script rifiuta l'avvio se esiste già `s1` o se il controller gestisce già switch. Questa verifica non è un lock con gli script del collega: concordare una finestra esclusiva sulla VM prima di avviare la prova. Non esegue `mn -c`, non ferma il controller e termina soltanto i propri processi e la rete che ha creato. Un errore conserva il report e attiva la pulizia delle risorse della prova.

La copia della rete va preparata in una directory distinta dal lavoro del collega:

```bash
git clone --single-branch --branch feature/sdn-infrastructure https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator.git /home/mininet/qsno-crypto/network-check
git -C /home/mininet/qsno-crypto/network-check checkout --detach e8a2dd3fc7c5baa3e1c084a068064e592761f706
```

Avviare il controller in un terminale SSH:

```bash
bash /home/mininet/qsno-crypto/network-check/scripts/start_controller.sh
```

In un secondo terminale SSH, con i due script crittografici copiati nella cartella di lavoro:

```bash
sudo python3 /home/mininet/qsno-crypto/check_mininet_tls.py --network-repo /home/mininet/qsno-crypto/network-check --output /home/mininet/qsno-crypto/results/mininet-tls-01
```

Il controller è quello già preparato da A in `/home/mininet/venvs/qsno-ryu`. Non avviare anche `start_network.sh`: il controllo crea e arresta autonomamente la propria rete. La cartella dei risultati deve essere nuova; per una prova successiva scegliere un altro nome.

Sono previsti 12 controlli:

1. TLS classico dall'IoT.
2. TLS ibrido dall'IoT.
3. TLS classico dal drone.
4. TLS ibrido dal drone.
5. Rifiuto del classico sul servizio ibrido.
6. Rifiuto del nome del server errato.
7. Regola di blocco IoT osservata nelle statistiche dello switch.
8. Traffico classico dell'IoT in timeout dopo il blocco.
9. TLS ibrido dell'IoT ancora operativo.
10. TLS classico del drone ancora operativo.
11. Rimozione del blocco IoT osservata nelle statistiche.
12. TLS classico dell'IoT ripristinato.

Il 18 novembre 2026 la prova sulla VM ha restituito tutti i 12 esiti `PASS`, il riepilogo `COMPLETATO: 12/12 controlli superati` e codice di uscita 0. È stato usato il profilo nominale predefinito. Il [report completo importato dalla VM](results/verified-2026-11-18/mininet-tls-report.json), controllato il 19 novembre, conferma i 12 esiti e l'assenza di errori nella pulizia finale. I log originali sono conservati nell'archivio dei risultati.

`report.json` conserva gli esiti; `probe-logs/` conserva i risultati TLS dettagliati e i log dei server sono separati per profilo. Lo script passa percorsi assoluti a OpenSSL e ai certificati perché i processi Mininet sono eseguiti come root e possono avere una home diversa da `/home/mininet`.

Questa è una verifica funzionale con nuove connessioni, non una campagna di prestazioni o una migrazione di un flusso persistente. Gli esiti delle regole e quelli del traffico rimangono registrati separatamente; non si attribuisce alla lettura delle statistiche una conferma OpenFlow barrier.

Prima della consegna dello script sono stati controllati il rifiuto di una rete già presente, la sequenza delle 12 verifiche con componenti simulati, la pulizia dopo errori e il ripristino dopo un blocco parzialmente applicato. La successiva esecuzione reale sulla VM ha confermato il funzionamento integrato di TLS, della topologia e del blocco selettivo.

## Conservazione del punto verificato

La serie di primitive e la prima prova Mininet vanno conservate con i loro output originali. Dalla sessione SSH della VM, creare un archivio selezionando soltanto le due cartelle dei risultati:

```bash
mkdir -p /home/mininet/qsno-crypto/exports
sudo tar -C /home/mininet/qsno-crypto/results -czf - liboqs-series-01 mininet-tls-01 > /home/mininet/qsno-crypto/exports/qsno-verifiche-2026-11-18.tar.gz
sha256sum /home/mininet/qsno-crypto/exports/qsno-verifiche-2026-11-18.tar.gz
```

La redirezione finale viene eseguita dall'utente SSH, così l'archivio rimane leggibile da `mininet` anche quando i log Mininet sono di proprietà di root. L'archivio include solo le due directory indicate sotto `results`: i certificati e le chiavi della directory `tls-lab` non vengono inclusi. Se la serie di primitive è stata salvata con un nome diverso, utilizzare quel nome al posto di `liboqs-series-01`.

Il file è stato copiato sul Mac tramite SCP il 19 novembre. Il controllo locale ha letto l'intero archivio e verificato coerenza dei risultati e assenza di file di chiavi private. La [nota sui risultati](results/verified-2026-11-18/README.md) descrive i controlli e riporta il checksum locale; non è stato fornito un checksum della VM da confrontare.

Il punto verificato comprende installazione OpenSSL, primitive liboqs, serie di misure ripetute, collegamenti TLS e blocco SDN selettivo. Codice e risultati sono raccolti sul branch crittografico. La prossima attività della parte crittografica è il client con traffico continuativo e riconnessione; insieme al collega va definita l'interfaccia con la policy automatica del QSNO.

## Riferimenti

- [Release liboqs 0.16.0](https://github.com/open-quantum-safe/liboqs/releases/tag/0.16.0).
- [Configurazione minima](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/CONFIGURE.md).
- [Benchmark KEM](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/tests/speed_kem.c) e [benchmark firme](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/tests/speed_sig.c).
- [Intestazione del report](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/tests/system_info.c#L270) e [valore generato per Libjade](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/src/oqsconfig.h.cmake#L498).
- [OpenSSL s_server](https://docs.openssl.org/3.5/man1/openssl-s_server/) e [s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/): profili, gruppi e verifica dei certificati.
