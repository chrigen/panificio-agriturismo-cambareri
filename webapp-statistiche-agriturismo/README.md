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

## Versioni e aggiornamento forzato
- Il numero di versione è in `app/VERSION` (es. 1.3.0): **va aumentato a ogni modifica**. La build è il commit di Railway (`RAILWAY_GIT_COMMIT_SHA`).
- La versione è mostrata in fondo alla pagina **Oggi** (home), in **Altro** e nella pagina di accesso.
- `index.html`, `login.html` e `sw.js` sono serviti senza cache, con gli indirizzi di CSS e JS che contengono la versione.
- L'app chiede `/api/version` all'apertura, ogni minuto e quando torna in primo piano: se la versione è cambiata svuota le cache e si ricarica da sola.
- Il service worker non tiene niente in cache: serve solo a rendere l'app installabile.

## Grafica
Coordinata con il sito dell'agriturismo: logo (`agriturismo-antico-carro/site/img/logo-antico-carro.png`), fascia beige #e6dcc6,
fondo #fcfaf5, inchiostro #2f2d2a, oro del logo #d6a33a / #8c6414, titoli in Marcellus e testo in Figtree (font ospitati qui).
Grafici: periodo scelto oro scuro #a8740f, seconda serie blu #2370cd, anno prima #cfc5b3 (coppia verificata per daltonismo).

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
