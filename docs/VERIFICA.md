# Verifica dell'adattamento

Verifiche eseguite il 30 novembre 2026 sul checkout di questa modifica.

| Controllo | Esito |
| --- | --- |
| Suite Python `tests/` | 66 test superati |
| Registro policy Java | 4 test superati: combinazioni R1/R2/R3, scope, emittente, soggetto, revoca e scadenze |
| Provider e Consumer | Build `shadowJar` completate con JDK 21 |
| Data Plane | Build `installDist` completata con JDK 21 |
| Pipeline storica preservata | 48 test offline e 10 test di validazione superati |
| Dataset INTRALOG | Tutti i 14 file validati; conteggi, byte e SHA-256 coerenti |
| Portale HTTP | Home e SVG serviti; login/logout, record Provider, blocco Consumer non verificato e invalidazione su cambio identità testati |
| JavaScript, launcher, Compose | Controlli sintattici/configurazione superati |

I test HTTP del portale usano credenziali di test in memoria e stub per il runtime EDC. Non dimostrano un trasferimento live.

## Limiti della verifica

Il Docker Engine locale non ha avviato i nuovi container: sono rimasti nello stato `Created`, senza errore applicativo. Anche un controllo indipendente con l'immagine ufficiale `node:22-alpine`, senza mount e senza codice INTRALOG, si è fermato nello stesso stato. I container e la rete di prova sono stati rimossi; i container preesistenti non sono stati modificati. **Discovery, negoziazione e trasferimento EDC reali devono quindi essere verificati su un Docker funzionante.**

Il browser integrato ha restituito timeout CDP e l'accesso alle finestre native ha restituito `cgWindowNotFound`. La verifica visiva completa nel browser non è stata conclusa. Struttura SVG, collegamenti, ID/handler, escaping HTML e rendering dei campi sono stati verificati automaticamente; l'endpoint locale ha restituito HTTP 200.

Dopo aver avviato Docker, seguire README e guida operativa. Provare almeno un trasferimento consentito con `logistics_operator_01`, un rifiuto con `research_partner_01`, l'accesso alternativo R3 con `facility_supervisor_01`, e il ciclo revoca/ripubblicazione dal Provider. La conclusione positiva richiede `TRANSFER_VERIFIED` e sei controlli su sei.
