# easyfatt-sync-agriturismo

Copia automatica dell'archivio Easyfatt dell'agriturismo (**B.eft** su Google Drive) in un database Postgres, per la webapp.

## Come funziona
- Ogni `POLL_SECONDS` (default 300) chiede a Drive md5 e data di modifica di B.eft. Se non è cambiato non scarica nulla.
- Se è cambiato lo scarica, controlla che sia arrivato intero (md5, dimensione multipla della pagina) e lo apre con Firebird embedded: ODS 11 → Firebird 2.5, ODS 12 → Firebird 3, riconosciuto dall'intestazione del file.
- Copia **tutte** le tabelle nello schema `easyfatt` (nomi in minuscolo); tipi e chiavi primarie in `easyfatt._columns`. Il caricamento avviene in `easyfatt_new` e poi gli schemi vengono scambiati in una transazione: chi legge vede sempre una copia completa.
- Drive per desktop può caricare B.eft mentre Easyfatt ci scrive: una copia che non si apre o non si legge tutta viene scartata, resta l'ultima buona e la stessa copia non viene riscaricata finché il file non cambia.
- Storico in `sync_meta.runs`.

## Variabili (servizio Railway)
| Variabile | |
|---|---|
| `DATABASE_URL` | riferimento a Postgres |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | chiave JSON di `easyfatt-sync-agriturismo@easyfatt-sync-agriturismo.iam.gserviceaccount.com` (la imposta Christian, mai nel repo né in chat) |
| `DRIVE_FILE_ID` | `1Py5tJIzsy7tZXTF_O424rGuN0WQ5bHjS` (B.eft) |
| `POLL_SECONDS` | facoltativa, default 300 |
| `FB_CHARSET` | facoltativa, default UTF8 |

B.eft è condiviso con l'account di servizio come Visualizzatore: il servizio non può modificarlo.

## Deploy
Railway, progetto **easyfatt-sync-agriturismo**. Dockerfile `easyfatt-sync-agriturismo/Dockerfile` con contesto alla radice del repo (come il sito).
