# Avvio della rete QSNO

| Obiettivo | Procedura |
|---|---|
| Avviare la rete interattiva e verificare una regola | Seguire questa guida |
| Provare la telemetria del drone e ripristinare la rete | [Avvio, stop e ripristino](guida_avvio_stop_ripristino.md) |
| Osservare la transizione TLS fino alla risposta applicativa | [Demo in diretta](../demo/README.md#avviare-mininet-dal-browser) oppure [prova integrata da terminale](../crypto/README.md#avvio-dalla-copia-integrata) |

Eseguire una sola prova alla volta sulla VM condivisa. La demo e la prova integrata creano la propria rete. Prima di avviarle chiudere la sessione interattiva con la procedura di arresto descritta qui.

## Ambiente verificato

- Ubuntu 20.04, Python 3.8.10
- Mininet 2.3.0, Open vSwitch 2.13.1
- Ryu 4.34 in un ambiente virtuale separato
- VM: 2 CPU, circa 4 GiB RAM, disco virtuale 30 GiB

Le dipendenze Python sono registrate in [ryu-py38.txt](../requirements/ryu-py38.txt).

## Preparazione dell'ambiente Ryu

Solo per preparare un nuovo ambiente sulla VM, con `python3-venv` installato, eseguire dalla radice del repository quanto segue. Le versioni riportate corrispondono all’ambiente di laboratorio. La reinstallazione completa da zero resta da verificare.

```bash
python3 -m venv ~/venvs/qsno-ryu
source ~/venvs/qsno-ryu/bin/activate
python -m pip install "pip==23.3.2" "setuptools==57.5.0" "wheel==0.38.4"
python -m pip install --no-build-isolation -r requirements/ryu-py38.txt
python -m pip check
```

## Avvio sulla VM

Con l'ambiente Ryu già pronto, aprire tre terminali nella radice della stessa copia Git sulla VM.

**Terminale 1 — controller.** Lasciare Ryu in esecuzione.

```bash
bash scripts/start_controller.sh
```

Lo script usa `~/venvs/qsno-ryu/bin/ryu-manager` e carica `simple_switch_13` per l'inoltro e `ofctl_rest` per leggere e modificare le regole. Ryu ascolta su `127.0.0.1:6653` per OpenFlow e su `127.0.0.1:8080` per l'API REST.

**Terminale 2 — rete nominale.**

```bash
bash scripts/start_network.sh nominal
```

Lo script controlla la presenza di Mininet, la raggiungibilità TCP della porta 6653 e la disponibilità di Open vSwitch. Se segnala che `s1` esiste già, verificare chi sta usando la rete prima di avviare un'altra sessione.

## Verificare rete e controller

Al prompt `mininet>` del terminale 2 eseguire:

```text
net
pingall
sh ovs-vsctl show
sh ovs-ofctl -O OpenFlow13 dump-flows s1
```

Con il profilo nominale ci si aspetta di vedere `h_server`, `h_iot` e `h_drone` collegati a `s1` e 6 risposte su 6. Per la connessione a `tcp:127.0.0.1:6653`, Open vSwitch deve riportare `is_connected: true`. Dopo il ping, la tabella contiene la regola di priorità 0 verso il controller e le regole di inoltro apprese.

**Terminale 3 — API dell'orchestratore.** Verificare che Ryu veda lo switch.

```bash
curl --noproxy '*' --max-time 5 -fsS http://127.0.0.1:8080/stats/switches
```

Il risultato atteso è `[1]`, dove `1` identifica lo switch. Se compare `[]`, controllare la connessione OpenFlow nel terminale 2 e ripetere la richiesta. Se la connessione HTTP viene rifiutata, controllare il processo Ryu nel terminale 1.

## Verifica delle regole e risultati JSON

Il client legge `/stats/flow/1` dopo ogni modifica. Ryu deve restituire la lista di regole dello switch 1. Ogni riga deve avere un `cookie` intero senza segno a 64 bit. Un cookie assente, testuale o fuori intervallo rende incerta la verifica, anche durante lo sblocco.

Per il blocco controlla cookie, tabella, priorità, match,
azioni vuote e timeout della regola pari a zero.
Per lo sblocco controlla l'assenza del cookie riservato al client.

### Utilizzo

Con la propria sessione Mininet attiva, eseguire nel terzo terminale. Il primo comando blocca il TCP dell’IoT verso `10.0.0.1:4433`. Il secondo rimuove la regola di prova.

```bash
python3 controller/sdn_client.py block iot --json
python3 controller/sdn_client.py unblock iot --json
```

Target supportati: iot e drone.

| Campo JSON | Interpretazione |
|---|---|
| `status=RULE_VERIFIED` | Le statistiche confermano lo stato richiesto della regola. |
| `status=ERROR`, `rule_state=UNKNOWN` | La richiesta o la verifica è fallita. Controllare lo switch prima di dedurre lo stato della regola. |
| `traffic_verified=false` | Per confermare l'effetto sul traffico serve una prova applicativa. |
| `request_and_verification_ms` | Tempo misurato con orologio monotono dalla richiesta HTTP alla verifica tramite statistiche. |

La funzione set_classic_block restituisce un dizionario in caso
di successo e solleva un'eccezione in caso di errore.
La CLI restituisce 0 per successo, 1 per errore operativo
e 2 per argomenti non validi.

### Test superati il 17 novembre 2026

- Presenza e rimozione della regola IoT verificate automaticamente.
- Blocco drone: drone in timeout, IoT ancora operativo.
- Sblocco drone: HTTP 200 ripristinato.
- Blocchi simultanei: entrambi i client in timeout.
- Sblocco del solo IoT: IoT operativo, drone ancora bloccato.
- Switch scollegato con Ryu attivo: HTTP 404 e uscita 1.
- Output JSON di blocco e sblocco verificato.
- Ryu spento: JSON ERROR/UNKNOWN e uscita 1.

Restano distinte la lettura delle regole, la conferma OpenFlow
tramite barrier e la verifica del traffico applicativo.

Per verificare le decisioni automatiche sul drone, partire da una nuova sessione seguendo la [guida al ripristino](guida_avvio_stop_ripristino.md).

## Arresto

Digitare `exit` al prompt `mininet>` del terminale 2. Se la prova è terminata, premere `Ctrl+C` nel terminale 1 per arrestare Ryu. Per cambiare soltanto il profilo di rete, lasciare Ryu attivo e riavviare Mininet come indicato sotto.

## Profili di rete

Per passare al profilo degradato, dopo `exit` avviare nel terminale 2:

```bash
bash scripts/start_network.sh degraded
```

Il profilo predefinito è `nominal`.

| Parametro client–switch, per direzione | nominal | degraded |
|---|---:|---:|
| Banda | 10 Mbit/s | 1 Mbit/s |
| Ritardo aggiunto | 5 ms | 40 ms |
| Perdita configurata | 0% | 1% |

Il profilo si applica ai collegamenti di IoT e drone tramite TCLink.
Il collegamento server–switch rimane senza shaping aggiuntivo.

### Verifiche preliminari del 17 novembre 2026

- Nominale: RTT minimo IoT 10,189 ms; drone 10,371 ms.
- Degradato: RTT minimo IoT 80,485 ms; drone 82,162 ms.
- Configurazione tc verificata sul collegamento IoT.
- Throughput TCP IoT → server, misurato dal ricevitore:
  - nominale: 8,28 Mbit/s, 32,3 MiB in 32,7 secondi;
  - degradato: 955 kbit/s, 2,62 MiB in 23,1 secondi.
- Nessuna connessione TCP residua dopo la prova nominale.

Una sola prova di throughput per profilo: non costituisce
un benchmark statistico. La perdita configurata non è stata
stimata sperimentalmente con un campione sufficiente.

Nella prova preliminare la durata richiesta al client era 20 secondi e il ricevitore ha concluso più tardi. I risultati della campagna successiva sono nel [rapporto Mininet](RISULTATI_CAMPAGNA_MININET.md).

## Quote CPU dei client

IoT e drone utilizzano CPULimitedHost con scheduler CFS.
Il server non ha una quota CPU aggiuntiva configurata.

La versione installata di Mininet calcola:
quota = periodo × frazione CPU × numero di CPU della VM.

Con 2 CPU e periodo di 100000 microsecondi:
- IoT: cpu=0.1, quota=20000 microsecondi;
- drone: cpu=0.5, quota=100000 microsecondi.

Questi valori equivalgono rispettivamente al 20% e al 100%
di una CPU. Sono limiti aggregati, non riserve né assegnazioni
a core specifici. Cambiando il numero di CPU della VM,
le quote vanno rivalutate.

Le quote restano uguali nei profili nominal e degraded.

### Verifica del 17 novembre 2026

Appartenenza ai cgroup e valori quota/periodo verificati.

Carico sequenziale di circa 5 secondi per client:
- IoT: 5,003 s trascorsi, 1,006 s CPU, utilizzo 20,1%;
- drone: 5,000 s trascorsi, 4,986 s CPU, utilizzo 99,7%.

Contatori cumulativi osservati dopo la prova:
- IoT: nr_throttled=48, throttled_time=3983711990 ns;
- drone: nr_throttled=2, throttled_time=5532964 ns.

Le quote non rappresentano uno specifico dispositivo ARM
e non consentono di dedurre il consumo della batteria.
