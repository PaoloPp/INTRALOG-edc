# Adattamento INTRALOG

## Ambito e scelte

Questa versione converte il portale e i dataset operativi del prototipo museale a un modello intralogistico. Le categorie e lo schema sono proposti per il prototipo; non è stato possibile verificare i documenti INTRALOG locali perché erano placeholder cloud non scaricati. Nessun contenuto riservato dei documenti è stato copiato nel repository.

Il catalogo contiene 14 dataset sintetici di 10 record ciascuno. Ogni record e il relativo manifest dichiarano esplicitamente la natura sintetica. Le illustrazioni SVG e il wordmark costituiscono una nuova grafica dimostrativa, non il marchio ufficiale del progetto.

## Continuità funzionale

| Funzione originaria | Versione INTRALOG |
| --- | --- |
| Scelta Provider/Consumer | Stessi ruoli e percorsi |
| Identità sperimentali | Otto combinazioni logiche, con nomi logistici |
| Catalogo e offerte | Stesse Management API e protocollo DSP |
| `(R1 AND R2) OR R3` | Stessa espressione, attestazioni logistiche |
| Negoziazione e accordo | Stesso workflow e controllo identità/asset |
| Trasferimento | Stesso `HttpData-PULL` e Data Plane condiviso |
| Integrità | Stessi sei controlli, inclusi SHA-256 e dimensione |
| Galleria e dettaglio opera | Esploratore e dettaglio record; `/opera/` resta alias di compatibilità |
| Revoca e ripubblicazione | Stesse conferme, archiviazione e controlli dello stato EDC |
| Pipeline di ricerca storica | Conservata separatamente in `pipeline/legacy_museum/` |

La nuova pipeline valida e importa record JSON intralogistici conservando misure, unità e campi aggiuntivi. Il progetto non acquisisce automaticamente dati WMS/MES/IoT e non controlla attuatori o robot.

## Installazione e migrazione

Usare una nuova installazione Compose `intralog-edc`. I nomi dei container, i client OAuth del Data Plane, gli asset, i percorsi pubblici e gli operand delle policy sono stati aggiornati insieme. Le chiavi locali vengono generate da `prepare`.

Le credenziali, gli archivi delle offerte, gli accordi e le evidenze della versione museale non sono migrati né cancellati. Non copiarli nella nuova istanza: fanno riferimento ad asset e policy differenti. Eseguire bootstrap nella nuova istanza dopo l'avvio, quindi discovery, negoziazione e trasferimento con i nuovi ID.

Per sostituire un dataset sintetico, arrestare i workflow interessati e seguire `pipeline/README.md`. I dati reali non devono essere aggiunti a Git; controllare lo staging prima di pubblicare. L'import aggiorna manifest e hash: non riscrivere vecchie ricevute o evidenze per farle coincidere con nuovi dati.

## Limiti preservati

Il portale è locale, ha stato Consumer condiviso nel processo e un solo Consumer runtime. Non è una piattaforma multiutente. IAM/attestazioni sono simulati; le policy non applicano vincoli tecnici dopo la ricezione del file. L'area di caricamento di nuovi dataset nel Provider resta una funzione futura disabilitata, come nella versione originale.
