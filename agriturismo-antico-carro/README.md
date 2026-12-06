# Agriturismo L'Antico Carro — sito web

Sito statico (HTML/CSS, quasi zero JS) per l'Agriturismo L'Antico Carro, Barritteri di Seminara (RC).

- `site/` — il sito pubblicato (pagine, immagini WebP, sitemap, robots, llms.txt)
- `tools/` — script che generano il sito (`python3 tools/build.py` rigenera `site/`)
- `foto-scelte/` — foto selezionate e ottimizzate in alta risoluzione (1600 px)
- `Dockerfile` + `Caddyfile` — deploy su Railway (contesto = radice del repo; Caddy serve `site/` sulla porta `$PORT`)

Contatti solo via WhatsApp e telefono: nessun form online.

Ogni modifica: aggiorna `tools/pages.py` o `site/style.css`, lancia `python3 tools/build.py`, commit e push su `main` → Railway ripubblica in automatico.
