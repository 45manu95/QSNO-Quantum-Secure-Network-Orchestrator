# QSNO — Quantum Secure Network Orchestrator

Siamo Manuel Ganino e Roberto Di Bella. Abbiamo sviluppato QSNO per il corso di Network Security per capire se una rete può cambiare il profilo TLS di un dispositivo quando cambia il rischio, e quanto tempo serve per tornare a comunicare.

Nel laboratorio usiamo Mininet, Open vSwitch e Ryu. Il sensore IoT e il drone si collegano allo stesso server. Quando arriva un allarme per il sensore, lo switch blocca il suo collegamento classico e l’helper apre un nuovo canale ibrido. Consideriamo completato il cambio quando il sensore riceve la prima risposta del server sulla nuova connessione.

## Come vedere la demo

Il modo più rapido è aprire la **demo offline**. Serve Python 3.8 o successivo.

1. Accedi a GitHub e apri [Actions → Collaudo QSNO](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/actions/workflows/qsno.yml).
2. Apri un collaudo riuscito di `main` e, in **Artifacts**, scarica `qsno-offline-macos-latest` oppure `qsno-offline-windows-latest`. Per la versione con gli stessi file già collaudati su `develop`, usa il [collaudo del 10 dicembre](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/actions/runs/48647300504).
3. Estrai anche lo ZIP interno, `QSNO-Demo-Offline.zip`, e apri `Avvia-su-Mac.command` o `Avvia-su-Windows.cmd`. La demo si apre nel browser e la finestra di avvio resta aperta durante l’uso.

Puoi rivedere tre prove registrate su Mininet e usare **Prova libera** per cambiare dispositivo, batteria, rete e livello di rischio. La pagina mostra il risultato previsto dalla policy. Per lanciare una nuova prova sulla VM, segui la sezione [Mininet in diretta](demo/README.md#avviare-mininet-dal-browser).

### Avviare la demo dal codice

Con Node.js 24 e Python 3.8 o successivo puoi partire da una copia pulita del ramo stabile.

~~~bash
git clone --branch main https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator.git
cd QSNO-Quantum-Secure-Network-Orchestrator
npm --prefix demo ci
npm --prefix demo run build
python3 -B demo/serve.py --open-browser
~~~

Su Windows esegui l’ultima riga con `py -3 -B demo/serve.py --open-browser`. La finestra del terminale indica l’indirizzo della demo, normalmente `http://127.0.0.1:4174/`. [Guida completa della demo](demo/README.md)

## Che cosa abbiamo verificato

- **360 prove comparative.** Abbiamo confrontato il classico fisso, l’ibrido fisso e QSNO adattivo. In tutte le 120 prove adattive è arrivata una risposta sulla nuova connessione ibrida. [Metodo, grafici e dati](docs/RISULTATI_CAMPAGNA_MININET.md)
- **Cinque scenari in diretta.** Abbiamo completato nove prove tra allarme sul sensore, batteria bassa del drone, servizio ibrido spento, guasto con ripristino e avviso Suricata. Per quest’ultimo usiamo un segnale innocuo riconosciuto da una regola di laboratorio. [Esiti del collaudo](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/pull/1)
- **Crittografia.** I profili TLS 1.3 usano X25519 e X25519MLKEM768. Il certificato del server usa ECDSA. Abbiamo misurato ML-DSA e Falcon in benchmark separati. [Impostazioni e verifiche TLS](crypto/README.md) · [Misure liboqs](crypto/results/verified-2026-11-18/README.md)

La batteria è un valore dichiarato alla policy. Le prove misurano il comportamento della rete emulata e i tempi di cambio. Per stimare il consumo energetico servono misure su dispositivi fisici.

## Come lavoriamo sul repository

`main` è la versione stabile e `develop` è il ramo di integrazione. I cambiamenti passano dalle pull request. Usiamo **Create a merge commit** per integrare il progetto, così il collaudo Mininet può ritrovare nella cronologia le revisioni di rete e logica che verifica all’avvio. [Contratto fra QSNO e helper](docs/CONTRATTO_QSNO_HELPER_V1.md) · [Piano fino all’esame](docs/PIANO_PROGETTO_GENNAIO_2027.md)
