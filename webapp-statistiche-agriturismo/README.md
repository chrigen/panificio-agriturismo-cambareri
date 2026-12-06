# webapp-statistiche-agriturismo

Webapp per il telefono (installabile, barra delle icone in basso) con le statistiche dell'Agriturismo L'Antico Carro,
calcolate sui dati di Easyfatt che `easyfatt-sync-agriturismo` copia in Postgres ogni 5 minuti. **Solo lettura**: ogni
query gira in una transazione READ ONLY e l'archivio di Easyfatt non viene mai toccato.

## Pagine
- **Oggi**: incasso della giornata (con freccia ‹ › per gli altri giorni), confronto con lo stesso giorno della settimana scorsa,
  con la media dello stesso giorno nelle ultime 8 settimane e con un anno fa; coperti, conti, scontrino medio, spesa per coperto,
  pranzo/cena, mese e anno in corso vs anno prima, conti per ora, più venduti, pagamenti, elenco conti con dettaglio.
- **Andamento** (periodo a scelta): indicatori con confronto anno prima, grafico giorno/settimana/mese con l'anno prima,
  media per giorno della settimana, mappa giorno × ora, pranzo/cena, tavoli/asporto/eventi, pagamenti, giornate migliori.
- **Menù**: categorie, piatti (per incasso, quantità, in crescita, in calo), matrice del menù (stelle, cavalli da tiro,
  enigmi, da ripensare), articoli del touch mai venduti nel periodo.
- **Costi**: fatture fornitori (tipo U, note di credito V) vs incassi netti, ultimi 12 mesi, fornitori, fatture da pagare.
- **Altro**: ricerca conti, eventi ("Z - ..."), camere, conti da saldare, stato dell'aggiornamento, definizioni.

Definizioni in `app/queries.py` (giornata di servizio fino alle 5, pranzo < 17, coperti stimati da COPERTO e menù a persona).

## Variabili (Railway)
| Variabile | |
|---|---|
| `DATABASE_URL` | riferimento al Postgres del progetto easyfatt-sync-agriturismo |
| `APP_PASSWORD` | password di accesso (la imposta Christian, mai in chat o nel repo) |
| `SECRET_KEY` | facoltativa, firma dei cookie (altrimenti derivata dalla password: cambiando la password si esce da tutti i telefoni) |
| `PREVIEW_TOKEN` | accesso di servizio per i controlli di Claude (header `x-preview-token`); valore mai scritto in chat o documenti |

## Deploy
Railway, progetto **easyfatt-sync-agriturismo**, servizio **webapp-statistiche**: Dockerfile
`webapp-statistiche-agriturismo/Dockerfile` con contesto alla radice del repo, watch `webapp-statistiche-agriturismo/**`.
Ogni push su `main` che tocca la cartella pubblica la nuova versione.
