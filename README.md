# INTRALOG Data Space — Eclipse EDC

Prototipo locale per lo scambio controllato di informazioni intralogistiche tra un **Provider** e un **Consumer**, basato su Eclipse Dataspace Components. Il portale è in italiano.

Pubblicazione e discovery del catalogo, negoziazione delle condizioni d'accesso, trasferimento `HttpData-PULL`, verifica di integrità e gestione delle offerte seguono il workflow EDC del progetto originario. L'interfaccia presenta dati di magazzino, flotta e flussi materiali, con illustrazioni SVG locali.

> **Dati e modello dimostrativi.** I 14 dataset inclusi contengono 140 record sintetici, esplicitamente marcati `synthetic: true`. Non rappresentano impianti o partner reali. Schema, categorie, attestazioni e grafica sono una proposta per il prototipo INTRALOG, non requisiti o branding ufficialmente approvati.

## Avvio rapido

Requisiti: Docker con Compose attivo, JDK 21, Python 3.10 o successivo e OpenSSL. Il progetto scarica le dipendenze Gradle e le immagini Docker al primo avvio; Node.js è incluso nell'immagine del servizio auth.

```bash
git clone https://github.com/PaoloPp/INTRALOG-edc.git
cd INTRALOG-edc
python3 scripts/manage.py prepare
python3 scripts/manage.py start
python3 scripts/manage.py bootstrap
python3 ui_portale/server.py
```

Aprire **http://127.0.0.1:45300**. Il checkout può avere qualsiasi nome; il progetto Compose è `intralog-edc`. Su macOS `Avvia_INTRALOG_Data_Space.command` apre il solo portale, dopo la preparazione dell'infrastruttura.

`prepare` verifica i dataset e genera credenziali locali casuali; non le mostra né le versiona. La password amministrativa del Provider va configurata separatamente seguendo la [guida operativa](docs/GUIDA_OPERATIVA.md#prima-configurazione-della-password-provider).

## Funzionalità

- **Home:** scelta Provider o Consumer.
- **Provider:** autenticazione locale, stato delle risorse, catalogo dei dataset posseduti, policy/contratti, cronologia di negoziazioni e trasferimenti, revoca e ripubblicazione delle offerte con conferma.
- **Consumer:** selezione di una delle otto identità di prova, discovery, selezione dell'offerta, negoziazione, trasferimento e sei controlli di verifica.
- **Esploratore dei record:** elenco e dettaglio dei dati logistici, incluse misure, unità, origini/destinazioni, qualità e provenienza. Il Consumer lo apre soltanto dopo un trasferimento verificato; il Provider autenticato consulta le proprie sorgenti.

Le schermate leggono gli esiti reali di EDC. Una discovery riuscita non autorizza il trasferimento e lo stato `STARTED` non dimostra la consegna. La revoca di un'offerta impedisce nuove richieste basate sulla relativa Contract Definition; non cancella accordi o file già ricevuti.

## Dataset e modello informativo

| Asset ID | Contenuto |
| --- | --- |
| `intralog-missioni-agv` | Missioni e ordini di trasporto AGV |
| `intralog-telemetria-amr` | Posizione, velocità e carica AMR |
| `intralog-unita-carico` | Pallet, contenitori e carichi |
| `intralog-giacenze` | Scorte, riserve e soglie |
| `intralog-ubicazioni` | Posti di stoccaggio e capacità |
| `intralog-movimenti-materiali` | Prelievi, depositi e movimentazioni |
| `intralog-ordini-produzione` | Fabbisogni e avanzamento produzione |
| `intralog-rifornimenti-linea` | Richieste e consegne alla linea |
| `intralog-stato-risorse` | Disponibilità di mezzi e stazioni |
| `intralog-manutenzione` | Interventi e salute delle risorse |
| `intralog-anomalie-sicurezza` | Eventi e segnalazioni operative |
| `intralog-consumi-energetici` | Misure energetiche |
| `intralog-kpi-operativi` | Prestazioni del flusso materiali |
| `intralog-topologia-percorsi` | Collegamenti e percorsi interni |

I file in `data/intralog/` sono liste JSON. Ogni record ha 16 campi comuni: `record_id`, `title`, `category`, `description`, `site_id`, `area_id`, `resource_id`, `status`, `observed_at`, `source_system`, `measurements`, `origin`, `destination`, `related_record_ids`, `data_quality`, `synthetic`. Le misure mantengono valori e unità espliciti; i timestamp includono il fuso orario. Campi aggiuntivi sono ammessi.

- [Schema JSON](config/intralog-record.schema.json).
- `config/edc-assets.json`: nomi, descrizioni, conteggi, dimensioni e hash SHA-256.
- `config/edc-assets.properties`: mapping usato dal Data Plane.
- [Pipeline INTRALOG](pipeline/README.md): validazione e importazione esplicita di dati reali, senza fallback sintetico.

Non sostituire file attivi mentre sono in corso negoziazioni/trasferimenti. Un cambio di contenuto richiede l'aggiornamento coerente del manifest e il riavvio/aggiornamento dei componenti interessati; le vecchie evidenze restano associate ai vecchi hash.

## Policy del prototipo

La regola rimane **`(R1 AND R2) OR R3`**:

- **R1:** operatore logistico italiano accreditato con attestazione attiva.
- **R2:** progetto intralogistico autorizzato, riferito al Consumer e al dataset richiesto.
- **R3:** mandato attivo di supervisione intralogistica dello stabilimento, riferito al Consumer e al dataset richiesto.

Il Provider verifica soggetto, emittente, validità temporale, stato, revoca e `asset_scope` per R2/R3. Le attestazioni in `config/attestazioni.json` sono simulate, valide dal 1 gennaio 2026 al 31 dicembre 2027 inclusi; non sono credenziali verificabili reali o regole approvate del progetto.

## Architettura

![Componenti INTRALOG](docs/componenti.svg)

`compose.yaml` definisce Provider e Consumer Control Plane, un Data Plane Java condiviso e il servizio locale OAuth2/JWT. Il container `tools` esegue configurazione e collaudi temporanei. Il portale Python ascolta solo su loopback e mantiene le chiavi Management sul server.

Il Data Plane condiviso e le identità simulate sono semplificazioni per ricerca locale. Il prototipo non è una federazione tra organizzazioni indipendenti né un servizio pronto per l'esposizione pubblica. Gli asset sono snapshot JSON: questa conversione non introduce connettori live WMS/MES, streaming o controllo dei robot.

## Verifica e gestione

```bash
python3 -m unittest discover -s tests -v
python3 scripts/manage.py status
# Collaudo reale, dopo avvio e bootstrap:
docker compose --profile tools run --rm --no-deps tools python scripts/collaudo.py --asset intralog-missioni-agv --trasferisci
python3 scripts/manage.py stop
```

La [guida operativa](docs/GUIDA_OPERATIVA.md) descrive identità, comandi e gestione delle offerte. [Adattamento e migrazione](docs/ADATTAMENTO_INTRALOG.md) spiega le scelte, le differenze di dominio e l'isolamento dall'installazione originale.

## Provenienza

Adattamento del progetto [Rijksmuseum EDC](https://github.com/chiiaracortese/rijksmuseum-edc). La pipeline storica museale è conservata in `pipeline/legacy_museum/` come materiale di provenienza, separata dal workflow INTRALOG. Le intestazioni e licenze preesistenti restano nei sorgenti. Le nuove illustrazioni SVG sono incluse e non richiedono servizi esterni; dettagli in [PROVENIENZA.txt](ui_portale/PROVENIENZA.txt). Nessuna modifica alle licenze originarie è implicita in questa conversione.
