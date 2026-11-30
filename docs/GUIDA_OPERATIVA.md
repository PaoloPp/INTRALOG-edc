# Guida operativa — INTRALOG Data Space

Installazione locale dimostrativa. Le otto identità e le attestazioni sono simulate: la discovery non equivale all'autorizzazione. I dataset inclusi sono sintetici e non rappresentano un impianto reale.

## 1. Preparazione

Requisiti: Docker con Compose attivo, JDK 21, Python 3.10+ e OpenSSL. Il checkout può avere qualsiasi nome; il progetto Docker è `intralog-edc`. Non avviare due istanze con lo stesso progetto Compose sul medesimo host.

```bash
git clone https://github.com/PaoloPp/INTRALOG-edc.git
cd INTRALOG-edc
python3 scripts/manage.py prepare
python3 scripts/manage.py start
python3 scripts/manage.py bootstrap
python3 scripts/manage.py status
```

Il bootstrap registra Data Plane, asset, policy e offerte; non avvia negoziazioni. Conserva gli archivi di revoca delle offerte. Le credenziali sono generate localmente ed escluse da Git. Non riutilizzare file di configurazione o archivi della precedente installazione museale: gli identificativi sono cambiati.

## 2. Identità sperimentali e condizioni d'uso

Il Provider valuta la condizione di accesso:

`(R1 AND R2) OR R3`

- **R1:** operatore logistico italiano con attestazione di accreditamento valida.
- **R2:** progetto intralogistico autorizzato, valido per l'identità Consumer e per il dataset richiesto (`asset_scope`).
- **R3:** gestore dello stabilimento con mandato di supervisione intralogistica valido, anche in questo caso nell'ambito dell'asset richiesto.

Per provare le diverse situazioni, il registro `config/attestazioni.json` include identità **simulate**:

| Identità | Requisiti di prova | Esito previsto quando le attestazioni sono valide e lo scope include l'asset |
| --- | --- | --- |
| `logistics_operator_01` | R1 + R2 | Accesso consentito |
| `logistics_operator_02` | Solo R1 | Accesso negato |
| `facility_supervisor_01` | R3 | Accesso consentito |
| `research_partner_01` | Nessuno | Accesso negato |
| `test_r2_only_01` | Solo R2 | Accesso negato |

Il registro comprende altri profili combinati per i test. L'esito concreto viene deciso dal Provider **durante la negoziazione**, tenendo conto anche della validità, dell'emittente e dello `asset_scope` delle attestazioni. Un'identità autorizzata per un asset non è necessariamente autorizzata per gli altri.

### Cambiare identità Consumer da Terminale

Esempio:

```bash
python3 scripts/identita.py logistics_operator_01
```

Lo script controlla che l'identità esista nel registro, aggiorna `edc/consumer/config.properties`, **ricrea il container Consumer** e riapplica la registrazione del Data Plane tramite bootstrap. Non modificare a mano soltanto il nome mostrato nell'interfaccia: l'identità dichiarata deve coincidere con quella del runtime attivo. Il cambio interrompe eventuali flussi in corso; eseguirlo soltanto tra due prove distinte.

## 3. Uso da Terminale: discovery, negoziazione e trasferimento

I comandi seguenti si eseguono dalla **radice del progetto** e usano il container `tools` della stessa installazione. Non richiedono di stampare o copiare le chiavi Management del Consumer.

**A. Visualizzare il catalogo EDC:**

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client catalogo
```

Per esaminare la presenza di una particolare offerta senza avviare la negoziazione:

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client offerta intralog-missioni-agv
```

La comparsa di un asset nel catalogo prova soltanto che l'offerta è stata pubblicata e scoperta. **Non prova che il Consumer possa accedervi.**

**B. Negoziare l'accesso con l'identità Consumer attiva:**

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client negozia intralog-missioni-agv --conferma
```

Leggere `STATO EDC`, `ESITO`, `AGREEMENT` ed `EVIDENZA`. L'esito positivo richiesto è `FINALIZED` / `AUTHORIZED`, con Agreement valido. Se compare `TERMINATED` o `DENIED_BY_POLICY`, **non avviare il trasferimento**: riesaminare i requisiti e l'ambito delle attestazioni. Conservare esattamente il percorso indicato dalla riga `EVIDENZA`.

**C. Trasferire solo con un accordo valido:**

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client trasferisci /project/evidence/workflow/negoziazioni/NOME_FILE_EVIDENZA.json --conferma
```

Sostituire `NOME_FILE_EVIDENZA.json` con **il nome effettivamente restituito** dalla negoziazione. Non creare percorsi arbitrari. Il comando produce un `TRANSFER PROCESS ID` e una nuova riga `EVIDENZA` relativa al trasferimento. Lo stato `STARTED` indica che il processo è stato avviato, **non** che il file è stato ricevuto.

**D. Verificare la ricezione e l'integrità:**

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client verifica /project/evidence/workflow/trasferimenti/NOME_FILE_TRANSFER.json
```

Usare il percorso esatto `EVIDENZA` restituito dal comando precedente. Il risultato richiesto è `TRANSFER_VERIFIED` con `6 / 6` controlli, inclusi accordo, asset, identificativi, dimensioni e SHA-256. Il file ricevuto si trova sotto `data/received/workflow/`; i report sotto `evidence/workflow/`. Non condividere tali file come parte del codice sorgente.

Per vedere tutti i comandi disponibili:

```bash
docker compose --profile tools run --rm --no-deps tools python -m edc_client --help
```

## 4. Uso tramite interfaccia web

Dopo avere avviato i quattro servizi EDC e completato il bootstrap, dalla radice del progetto, in qualsiasi cartella di checkout:

```bash
python3 ui_portale/server.py
```

Aprire `http://127.0.0.1:45300` nel browser locale.

- Dalla schermata iniziale scegliere **Consumer**.
- Selezionare l'identità sperimentale e premere **Applica identità**. L'operazione aggiorna il runtime Consumer, non soltanto l'etichetta visualizzata.
- Premere **Interroga il catalogo EDC**, scegliere il dataset e consultare l'offerta e la descrizione delle condizioni d'accesso.
- Premere **Richiedi negoziazione contrattuale** e verificare lo stato dell'Agreement.
- Soltanto se autorizzati, premere **Richiedi trasferimento**, poi effettuare la **verifica** della ricezione; l’esploratore dei record Consumer è disponibile soltanto dopo un trasferimento verificato.

La schermata **Provider** presenta lo stato degli asset, delle policy, delle offerte e dei processi. Comprende operazioni amministrative di revoca/ripubblicazione delle Contract Definition soggette ai controlli applicativi e alle conferme previste. La revoca impedisce nuove richieste basate sull'offerta ritirata; non cancella retroattivamente file già ricevuti o accordi precedentemente conclusi. Eseguire tali operazioni solo nell'ambiente locale controllato.

## Prima configurazione della password Provider

L'accesso amministrativo **Provider** richiede una password **locale**, definita dall'utente che installa il progetto. Il server legge il file `ui_portale/.provider-readonly-secret` e, su macOS/Linux, lo accetta soltanto se non è leggibile dagli altri utenti. Questo file è escluso da Git tramite `.gitignore`.

Dalla **radice del progetto**, eseguire una sola volta:

```bash
python3 - <<'PY'
from getpass import getpass
from pathlib import Path
import os

secret_file = Path('ui_portale/.provider-readonly-secret')
if secret_file.exists() or secret_file.is_symlink():
    raise SystemExit('Password Provider già configurata: nessuna modifica effettuata.')

password = getpass('Crea una password Provider (almeno 16 caratteri): ')
if len(password) < 16:
    raise SystemExit('La password deve contenere almeno 16 caratteri.')
if password != getpass('Conferma password: '):
    raise SystemExit('Le password non coincidono.')

old_umask = os.umask(0o077)
try:
    with secret_file.open('x', encoding='utf-8') as file:
        file.write(password + '\n')
    secret_file.chmod(0o600)
finally:
    os.umask(old_umask)

print('Password Provider configurata sul computer locale.')
PY
```

Il comando non mostra la password sullo schermo, non sovrascrive una configurazione esistente e non la carica su GitHub. All'avvio di `python3 ui_portale/server.py`, selezionare **Provider** e inserire la password scelta. Anche le operazioni amministrative di conferma possono richiederla nuovamente. Se la password viene persa, la sua sostituzione deve essere eseguita **localmente**, non modificando i file pubblicati; arrestare prima il portale e proteggere la nuova credenziale con gli stessi permessi. Questa autenticazione serve alla dimostrazione locale, **non** a esporre il portale su Internet.

Le illustrazioni SVG locali descrivono il dominio intralogistico. Non sono fotografie delle risorse rappresentate dai record.

## 5. Test, arresto e limiti di riproducibilità

Per eseguire i test del client e dell'architettura senza trasferimenti reali:

```bash
python3 -m unittest discover -s tests -v
```

Per interrompere l'infrastruttura gestita dallo script originale:

```bash
python3 scripts/manage.py stop
```

L'implementazione è **locale e dimostrativa**: l'autenticazione organizzativa è simulata, le condizioni di uso sono applicate in EDC tramite estensioni di policy personalizzate, e un unico Data Plane è condiviso. Non rappresenta un servizio di distribuzione pubblico pronto per Internet.

Per il formato dei record e la sostituzione dei dataset dimostrativi consultare [pipeline/README.md](../pipeline/README.md).
