# Preparazione dei dataset INTRALOG

La pipeline attiva è `pipeline/intralog.py`, richiede Python 3.10+ e usa soltanto
la libreria standard. Valida e importa dataset JSON destinati ai 14 asset del
registro `config/edc-assets.json`. I dataset inclusi in `data/intralog/` sono
esempi sintetici, dichiarati come tali nei record e nel registro.

Il formato di riferimento è `config/intralog-record.schema.json`: uno schema
proposto per il prototipo, non uno standard approvato del progetto. Ogni file
contiene una lista non vuota di record. Ogni record presenta identificativo,
titolo, categoria, descrizione, sito, area, risorsa, stato, data con fuso orario,
sistema sorgente, misure, origine, destinazione, riferimenti, qualità e il flag
booleano `synthetic`. Sono consentite proprietà aggiuntive e strutture annidate.

Il validatore legge lo schema e supporta esplicitamente i suoi vincoli; rifiuta
nuove parole chiave non implementate. Aggiunge controlli a livello di dataset:
identificativi univoci, stessa categoria, provenienza omogenea e numeri finiti.
Non consente di mescolare record sintetici e operativi nello stesso file.
Le unità, i valori, gli offset temporali e i campi aggiuntivi non vengono
convertiti o eliminati. La validazione strutturale non attesta la veridicità o
l'autorizzazione alla condivisione di un dato operativo.

## Validazione senza modifiche

Dalla radice del progetto:

```sh
python3 pipeline/intralog.py validate data/intralog/intralog_missioni_agv.json --asset intralog-missioni-agv
```

Per file di un sistema esterno, preparare una lista JSON secondo lo schema e
collocarla ad esempio in `imports/`, directory esclusa da Git. Il comando
seguente controlla anche la corrispondenza della categoria con l'asset e mostra
i metadati proposti, senza sostituire alcun file:

```sh
python3 pipeline/intralog.py import imports/missioni.json --asset intralog-missioni-agv --description 'Missioni di trasporto autorizzate per lo scambio'
```

Un asset deve già esistere nel registro. Il comando non crea nuove offerte,
non modifica le policy EDC e non negozia contratti. Una categoria corrisponde
all'ID dell'asset senza il prefisso `intralog-`, ad esempio `missioni-agv`.
Nomi file contenenti percorsi, ID sconosciuti e destinazioni simboliche sono
rifiutati. Il file sorgente non viene modificato.

## Importazione esplicita

Arrestare prima il portale e i servizi EDC e conservare una copia dei dataset e
del registro dell'installazione. Dopo aver verificato l'anteprima, usare:

```sh
python3 pipeline/intralog.py import imports/missioni.json --asset intralog-missioni-agv --description 'Missioni di trasporto autorizzate per lo scambio' --write
python3 scripts/manage.py prepare
```

`--write` sostituisce il dataset locale e aggiorna descrizione, numero di record,
flag `synthetic`, dimensione in byte e SHA-256 nel registro. Il file importato
conserva esattamente i byte del sorgente validato. Specificare una descrizione
coerente con la provenienza; il flag deriva dai record, non dalla descrizione.
Le identità, le policy e lo stato di pubblicazione delle offerte restano gestiti
dal normale workflow del portale. Non rilanciare indiscriminatamente il
bootstrap su un Provider già inizializzato.

I JSON dimostrativi sono tracciati da Git: una loro sostituzione con dati reali
apparirà tra le modifiche locali. Non includere dati operativi in commit o PR;
usare un'installazione separata per i dati reali. `--root /percorso/installazione`
prima del sottocomando consente di selezionare esplicitamente tale installazione.

L'import prepara e sincronizza su disco tutti i file temporanei prima della
sostituzione. Ogni singolo file viene sostituito atomicamente; se la sostituzione
del registro fallisce, il comando ripristina il dataset precedente. Il lock in
`imports/.intralog-import.lock` impedisce import concorrenti eseguiti da questo
strumento. Non protegge da modifiche manuali esterne.

Il filesystem non offre una transazione atomica su due nomi di file: un arresto
forzato o un guasto del sistema tra le sostituzioni può lasciare dataset e
registro non allineati. Mantenere i servizi arrestati durante l'importazione.
Prima del riavvio, `manage.py prepare` deve verificare l'integrità. In caso di
interruzione, confrontare i file con la copia precedente o ripetere l'import
dal sorgente verificato. Rimuovere un lock residuo soltanto dopo aver accertato
che nessun processo di importazione sia ancora attivo.

## Verifica offline

```sh
python3 -m unittest discover -s tests -p 'test_intralog_pipeline.py' -v
```

I test di importazione usano esclusivamente directory temporanee e non
modificano i dataset attivi. Coprono schema, hash, dimensioni, conservazione dei
campi, separazione sintetico/operativo, percorsi, errori di preparazione e rollback.

## Archivio della pipeline museale

`pipeline/legacy_museum/` conserva le fasi originali `01_ingestion`–`09_policy_odrl`,
i test storici e i documenti di riproducibilità provenienti dalla repository
Rijksmuseum. Il codice, le attribuzioni e il file
`04_validazione/LICENSE.txt` sono conservati per provenienza e riproducibilità.
I suoi dataset, vocabolari, prompt, policy e misure scientifiche si riferiscono
al dominio museale. Non fanno parte della pipeline operativa INTRALOG e nessun
comando di avvio deve invocarli.

La struttura interna e la logica dei sorgenti storici sono conservate. Sono
aggiornati soltanto i percorsi di esecuzione documentati e la risoluzione dei
percorsi nei test per tenere conto dello spostamento nell'archivio. Le dipendenze
e i dati storici necessari restano quelli indicati nei README dell'archivio.
I test sintetici storici si eseguono separatamente dalla suite INTRALOG:

```sh
python3 -m pip install -r pipeline/legacy_museum/offline_tests/requirements.txt
python3 -m unittest discover -s pipeline/legacy_museum/offline_tests -v
python3 -m pip install -r pipeline/legacy_museum/04_validazione/requirements.txt
python3 -m unittest discover -s pipeline/legacy_museum/04_validazione/offline_tests -v
```

Non ricopiare gli script museali sopra la pipeline attiva del progetto.
