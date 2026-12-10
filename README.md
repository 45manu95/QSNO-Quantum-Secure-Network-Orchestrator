# QSNO — Quantum Secure Network Orchestrator

Progetto del corso di Network Security di Manuel Ganino e Roberto Di Bella. L'obiettivo è realizzare un orchestratore SDN che adatti i profili crittografici alle capacità dei dispositivi, alla rete e a eventi di rischio simulati. Consegna interna: **10 gennaio 2027**.

## Stato del prototipo — 10 dicembre 2026

Il prototipo è stato collaudato sulla VM con Mininet, Open vSwitch e Ryu. La console in diretta include cinque scenari: allarme sul sensore, batteria del drone, servizio ibrido spento, guasto con ripristino e avviso Suricata. La copia offline contiene le tre registrazioni iniziali e la prova libera dei parametri. La campagna comparativa ha dato l'esito previsto in **360 prove su 360**, con 30 ripetizioni per condizione. [Scenari e collaudi](docs/INTERFACCIA_E_SCENARI_QSNO.md) · [Risultati delle 360 prove](crypto/results/campaign-360-vm-2026-12-04/analysis.json).

- [Codice crittografico e istruzioni](crypto/README.md).
- [Avvio e collaudo dalla copia integrata](crypto/README.md#avvio-dalla-copia-integrata).
- [Contratto QSNO ↔ helper v1](docs/CONTRATTO_QSNO_HELPER_V1.md) e [messaggi di esempio](contracts/qsno-helper-v1.examples.json).
- [Risultati originali verificati del 18 novembre](crypto/results/verified-2026-11-18/README.md): 90 esecuzioni di benchmark, 270 misure e report Mininet.
- [Valutazione sperimentale, con metodo, grafici e dati](docs/RISULTATI_CAMPAGNA_MININET.md).
- [Quadro iniziale del progetto e divisione del lavoro](docs/QUADRO_PROGETTO_E_REPORT.md).
- [Piano fino all'esame](docs/PIANO_PROGETTO_GENNAIO_2027.md).
- [Avvio e uso della demo interattiva 3D](demo/README.md).
- [Scenari, prova libera e progettazione dell'interfaccia 3D](docs/INTERFACCIA_E_SCENARI_QSNO.md).
- [Bozza di aggiornamento al docente, 7 dicembre](docs/REPORT_2026-12-07.md).

Il ramo di sviluppo della parte crittografica è `feature/crypto-integration` e quello della rete è `feature/sdn-infrastructure`. GitHub Actions collauda il pacchetto offline su Windows, macOS e Linux. Per integrare la pull request su `develop`, scegliere **Create a merge commit** dopo la revisione. Il collaudo Mininet richiede che le revisioni di rete e logica usate come riferimento rimangano nella cronologia Git. [Pull request #1 e collaudi](https://github.com/45manu95/QSNO-Quantum-Secure-Network-Orchestrator/pull/1).

Il prototipo TLS usa X25519 e X25519MLKEM768 con autenticazione ECDSA. ML-DSA e Falcon sono valutati in benchmark separati. Suricata osserva il traffico Mininet e segnala un marcatore innocuo tramite una regola di laboratorio. IPsec e autenticazione TLS post-quantistica restano estensioni.

## 🌿 Struttura dei Branch del Progetto

Per lavorare in parallelo senza creare conflitti, utilizziamo un sistema di branching strutturato. Ecco come sono organizzati i branch del nostro repository:

| Nome Branch | Scopo del Branch | Regola d'Oro per il Team |
|---|---|---|
| **`main`** | Conterrà solo il codice stabile e funzionante, ovvero la versione del "prodotto finito" da presentare all'esame. | **Intoccabile.** Nessuno ci scrive direttamente; si aggiorna solo tramite merge di codice testato e sicuro. |
| **`develop`** | Il branch di integrazione dove uniremo il nostro lavoro. | Qui uniamo i nostri lavori individuali per testare che tutto il progetto funzioni insieme. |
| **`feature/sdn-infrastructure`** | Il branch dedicato all'impostazione di Mininet e del controller Ryu. *(Assegnato a chi fa la rete)* | Isolato finché la rete non sta in piedi; poi si fa l'unione (merge) su `develop`. |
| **`feature/qsno-logic`** | Il branch dedicato alla logica decisionale che valuterà batteria, rete e minacce. | Da unire a `develop` solo quando l'algoritmo non presenta errori. |
| **`feature/crypto-integration`** | Servizi TLS, gestione dei collegamenti, benchmark liboqs e raccolta dei risultati. *(Assegnato a chi fa la crittografia)* | Da unire a `develop` dopo revisione e prove di integrazione. |

---

## 🚀 Istruzioni per il Team: Come utilizzare i branch

Una volta che i branch sono stati pubblicati, segui questi passi per lavorarci sul tuo PC:

1. **Aggiorna la lista dei branch dal server GitHub:**
   ```bash
   git fetch origin
   ```
   *(Sostituisci `origin` con `QSNO` se hai chiamato così il tuo remote).*

2. **Spostati sul branch su cui devi lavorare** (ad esempio, quello della crittografia):
   ```bash
   git checkout feature/crypto-integration
   ```

3. **Lavora al codice, poi salva le tue modifiche:**
   ```bash
   git add .
   git commit -m "Aggiunta descrizione delle modifiche"
   ```

4. **Invia le modifiche al server in modo che tutti possano vederle:**
   ```bash
   git push
   ```

> **Nota:** Non fare mai il push diretto su `main`. Quando una feature è pronta, uniscila prima su `develop` per testarla con il lavoro degli altri!
