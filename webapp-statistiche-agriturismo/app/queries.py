"""Query di sola lettura sui dati di Easyfatt copiati in Postgres (schema `easyfatt`).

Definizioni usate in tutta la webapp:
- conto            = documento "Vendita al banco" (tipodoc 'B')
- incasso          = totale documento IVA inclusa (totdoc)
- giorno           = giornata di servizio: i conti chiusi fra mezzanotte e le 5
                     contano per la sera prima
- servizio         = Pranzo se il conto è stampato fra le 5 e le 17, altrimenti Cena (anche i conti mai stampati: regola di Christian)
- coperti (stima)  = per conto, il massimo fra le righe COPERTO e i menù a persona
- canale           = Tavoli / Asporto / Eventi ("Z - ...") / Altri clienti
- costi            = fatture fornitori registrate (tipodoc 'U', note di credito 'V'), imponibile
"""
import datetime as dt
import re

# conti al banco che in realtà sono di ditte (poi fatturate): nome «Z - Ditta …», nota con «ditta»,
# oppure una riga «Operai …» (mezza pensione operai). Escono dalle vendite al banco: contano nelle fatture.
DITTA_COND = r"""(btrim(COALESCE(d.anagr_nome, '')) ~* '^z ?- ?ditta'
       OR (COALESCE(d.note, '') || ' ' || COALESCE(d.noteinterne, '')) ~* '\mditta\M'
       OR EXISTS (SELECT 1 FROM easyfatt.tdocrighe x WHERE x.iddoc = d.iddoc AND x."desc" ~* 'operai'))"""

OFFERTO_COND = "(upper(btrim(COALESCE(d.pagamento, ''))) = 'OFFERTO')"
# tavolo ancora aperto: conto della giornata di servizio corrente, non stampato e senza pagamento
ORA_ROMA = "(now() AT TIME ZONE 'Europe/Rome')"
IN_CORSO = ("(d.dataorastampa IS NULL AND NULLIF(btrim(d.pagamento), '') IS NULL AND d.data = (" + ORA_ROMA
            + " - interval '5 hours')::date)")


def _docs(mode="vendite"):
    """Conti al banco.
    vendite: le vendite vere (senza ditte e senza conti «OFFERTO»)
    offerti: solo i conti offerti (fuori dall'incasso, contati a parte come omaggi/sconti)
    tutti:   tutti i conti (per aprire il dettaglio di qualsiasi conto)"""
    where = {"vendite": " AND NOT " + DITTA_COND + " AND NOT " + OFFERTO_COND,
             "offerti": " AND NOT " + DITTA_COND + " AND " + OFFERTO_COND,
             "tutti": ""}[mode]
    return """
docs AS (
  SELECT d.iddoc, d.num, d.data, d.dataorastampa AS ts,
         COALESCE(d.totdoc, 0)::float8 AS tot,
         COALESCE(d.totnetto, 0)::float8 AS netto,
         CASE WHEN d.dataorastampa IS NOT NULL AND extract(hour FROM d.dataorastampa) < 5
                   AND d.dataorastampa::date = d.data
              THEN d.data - 1 ELSE d.data END AS giorno,
         CASE WHEN """ + IN_CORSO + """ THEN CASE WHEN extract(hour FROM """ + ORA_ROMA + """) BETWEEN 5 AND 16 THEN 'Pranzo' ELSE 'Cena' END
              WHEN d.dataorastampa IS NULL THEN 'Cena'   -- a pranzo il conto si stampa sempre; senza stampa è cena
              WHEN extract(hour FROM d.dataorastampa) >= 5 AND extract(hour FROM d.dataorastampa) < 17 THEN 'Pranzo'
              ELSE 'Cena' END AS servizio,
         btrim(COALESCE(d.anagr_nome, '')) AS cliente,
         CASE WHEN """ + IN_CORSO + """ THEN 'In corso'
              WHEN NULLIF(btrim(d.pagamento), '') IS NULL THEN 'Contanti'   -- senza pagamento = contanti (regola di Christian)
              WHEN d.pagamento ~* 'carta|bancomat|pos' THEN 'Carta'
              ELSE initcap(lower(btrim(d.pagamento))) END AS pagamento,
         CASE WHEN btrim(d.anagr_nome) ILIKE 'tavolo%%' THEN 'Tavoli'
              WHEN btrim(d.anagr_nome) ILIKE 'asporto%%' THEN 'Asporto'
              WHEN btrim(d.anagr_nome) ~* '^z ?-' THEN 'Eventi'
              ELSE 'Altri clienti' END AS canale,
         COALESCE(d.pagam_saldato, 1) AS saldato,
         COALESCE(d.pagam_importodasaldare, 0)::float8 AS dasaldare,
         """ + OFFERTO_COND + """ AS offerto,
         """ + IN_CORSO + """ AS in_corso
  FROM easyfatt.tdoctestate d
  WHERE d.tipodoc = 'B'""" + where + """
)"""


DOCS = _docs()
DOCS_OFFERTI = _docs("offerti")
DOCS_TUTTI = _docs("tutti")

# righe dei conti selezionati in `sel`
RIGHE = """
righe AS (
  SELECT r.iddoc, r.idarticoloscaricato AS idart, s.giorno,
         COALESCE(NULLIF(btrim(r."desc"), ''), a."desc", 'Importo senza descrizione') AS piatto,
         CASE WHEN upper(COALESCE(r."desc", a."desc", '')) LIKE 'COPERT%%' THEN 'Coperto'
              WHEN a.idarticolo IS NULL THEN 'Sconti e importi liberi'
              ELSE COALESCE(CASE WHEN btrim(a.nomecategoria) = upper(btrim(a.nomecategoria)) THEN initcap(lower(btrim(a.nomecategoria))) ELSE btrim(a.nomecategoria) END, 'Senza categoria') END AS categoria,
         COALESCE(r.qta, 0)::float8 AS qta,
         COALESCE(r.importoivatoriga, 0)::float8 AS importo,
         COALESCE(r.importonettoriga, 0)::float8 AS netto_riga
  FROM easyfatt.tdocrighe r
  JOIN sel s ON s.iddoc = r.iddoc
  LEFT JOIN easyfatt.tarticoli a ON a.idarticolo = r.idarticoloscaricato
)"""

COPERTI = """
cop AS (
  SELECT iddoc,
         GREATEST(SUM(qta) FILTER (WHERE upper(piatto) LIKE 'COPERT%%'),
                  SUM(qta) FILTER (WHERE categoria = 'Menù Fisso' AND piatto ~* '^men[uù]')) AS coperti
  FROM righe GROUP BY iddoc
)"""


def sel(cond="giorno BETWEEN %(dal)s AND %(al)s"):
    return f"sel AS (SELECT * FROM docs WHERE {cond})"


def with_(*parts):
    return "WITH " + ",\n".join(parts) + "\n"


def prev_range(dal, al):
    """Periodo di confronto: stesso periodo dell'anno prima.
    Fino a un mese si allinea il giorno della settimana (-364 giorni)."""
    days = (al - dal).days
    if days <= 31:
        return dal - dt.timedelta(days=364), al - dt.timedelta(days=364), "364 days"
    try:
        return dal.replace(year=dal.year - 1), al.replace(year=al.year - 1), "1 year"
    except ValueError:  # 29 febbraio
        return dal - dt.timedelta(days=365), al - dt.timedelta(days=365), "1 year"


def granularity(dal, al):
    days = (al - dal).days + 1
    if days <= 45:
        return "day"
    if days <= 200:
        return "week"
    return "month"


# ---------------------------------------------------------------- query di base

def kpi(db, dal, al):
    sql = with_(DOCS, sel(), RIGHE, COPERTI) + """
    SELECT count(*) AS conti,
           COALESCE(sum(tot), 0) AS incasso,
           COALESCE(sum(netto), 0) AS netto,
           COALESCE(sum(c.coperti), 0) AS coperti,
           count(DISTINCT giorno) AS giorni,
           COALESCE(sum(tot) FILTER (WHERE servizio = 'Pranzo'), 0) AS pranzo,
           COALESCE(sum(tot) FILTER (WHERE servizio = 'Cena'), 0) AS cena,
           COALESCE(sum(tot) FILTER (WHERE servizio = 'n.d.'), 0) AS nd,
           COALESCE(sum(c.coperti) FILTER (WHERE servizio = 'Pranzo'), 0) AS coperti_pranzo,
           COALESCE(sum(c.coperti) FILTER (WHERE servizio = 'Cena'), 0) AS coperti_cena,
           count(*) FILTER (WHERE c.coperti > 0) AS tavoli_cop,
           count(*) FILTER (WHERE in_corso) AS in_corso,
           COALESCE(sum(tot) FILTER (WHERE in_corso), 0) AS in_corso_tot,
           COALESCE(sum(tot) FILTER (WHERE c.coperti > 0), 0) AS incasso_cop,
           (SELECT COALESCE(sum(qta), 0) FROM righe WHERE categoria = 'Pizze') AS pizze
    FROM sel LEFT JOIN cop c USING (iddoc)
    """
    row = db.one(sql, {"dal": dal, "al": al})
    k = dict(row)
    k["scontrino_medio"] = k["incasso"] / k["conti"] if k["conti"] else None
    # media a tavolo e spesa per coperto: solo i conti con coperto (niente asporto, camere senza coperto…)
    k["media_tavolo"] = k["incasso_cop"] / k["tavoli_cop"] if k["tavoli_cop"] else None
    k["per_coperto"] = k["incasso_cop"] / k["coperti"] if k["coperti"] else None
    k["media_giorno"] = k["incasso"] / k["giorni"] if k["giorni"] else None
    return k


def kpi_with_prev(db, dal, al):
    pdal, pal, _ = prev_range(dal, al)
    return {"cur": kpi(db, dal, al), "prev": kpi(db, pdal, pal),
            "prev_dal": pdal.isoformat(), "prev_al": pal.isoformat()}


def series(db, dal, al):
    g = granularity(dal, al)
    pdal, pal, shift = prev_range(dal, al)
    sql = with_(DOCS, sel(), RIGHE, COPERTI) + f"""
    SELECT date_trunc('{g}', giorno)::date AS b, sum(tot) AS incasso, count(*) AS conti,
           COALESCE(sum(c.coperti), 0) AS coperti
    FROM sel LEFT JOIN cop c USING (iddoc) GROUP BY 1 ORDER BY 1
    """
    cur = db.all(sql, {"dal": dal, "al": al})
    sql_prev = with_(DOCS, sel(), RIGHE, COPERTI) + f"""
    SELECT date_trunc('{g}', (giorno + interval '{shift}')::date)::date AS b, sum(tot) AS incasso,
           count(*) AS conti, COALESCE(sum(c.coperti), 0) AS coperti
    FROM sel LEFT JOIN cop c USING (iddoc) GROUP BY 1 ORDER BY 1
    """
    prev = db.all(sql_prev, {"dal": pdal, "al": pal})
    # tutte le date del periodo, anche quelle senza vendite (giorno di chiusura = 0)
    buckets = db.all(
        f"SELECT DISTINCT date_trunc('{g}', d)::date AS b FROM generate_series(%(dal)s::date, %(al)s::date, '1 day') d ORDER BY 1",
        {"dal": dal, "al": al},
    )
    cm = {r["b"]: r for r in cur}
    pm = {r["b"]: r for r in prev}
    out = []
    for r in buckets:
        b = r["b"]
        c, p = cm.get(b, {}), pm.get(b, {})
        out.append({
            "b": b.isoformat(),
            "incasso": c.get("incasso", 0), "conti": c.get("conti", 0), "coperti": c.get("coperti", 0),
            "prev_incasso": p.get("incasso", 0), "prev_conti": p.get("conti", 0), "prev_coperti": p.get("coperti", 0),
        })
    return {"granularity": g, "points": out}


def weekdays(db, dal, al):
    sql = with_(DOCS, sel(), RIGHE, COPERTI) + """
    , g AS (SELECT giorno, sum(tot) AS incasso, COALESCE(sum(c.coperti), 0) AS coperti, count(*) AS conti
            FROM sel LEFT JOIN cop c USING (iddoc) GROUP BY giorno)
    SELECT extract(isodow FROM giorno)::int AS dow, count(*) AS giorni_aperti,
           avg(incasso) AS incasso_medio, avg(coperti) AS coperti_medi, sum(incasso) AS incasso
    FROM g GROUP BY 1 ORDER BY 1
    """
    return db.all(sql, {"dal": dal, "al": al})


def heatmap(db, dal, al):
    sql = with_(DOCS, sel()) + """
    SELECT extract(isodow FROM giorno)::int AS dow, extract(hour FROM ts)::int AS ora,
           count(*) AS conti, sum(tot) AS incasso
    FROM sel WHERE ts IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2
    """
    return db.all(sql, {"dal": dal, "al": al})


# come contare i pagamenti nel riepilogo (regola di Christian): Da saldare → contanti, Bonifico → carta,
# Saldo a fine pernottamento e Pagato → metà contanti e metà carta. Il conto singolo mostra sempre il pagamento vero.
PAGAMENTI_RIPARTITI = {"da saldare": [("Contanti", 1.0)], "bonifico": [("Carta", 1.0)],
                       "saldo a fine pernottamento": [("Contanti", 0.5), ("Carta", 0.5)],
                       "pagato": [("Contanti", 0.5), ("Carta", 0.5)]}


def _ripartisci_pagamenti(rows):
    out = {}
    for r in rows:
        quote = PAGAMENTI_RIPARTITI.get(str(r["k"]).lower(), [(r["k"], 1.0)])
        for i, (k, q) in enumerate(quote):
            o = out.setdefault(k, {"k": k, "conti": 0, "incasso": 0.0, "netto": 0.0})
            o["conti"] += r["conti"] if i == 0 else 0
            o["incasso"] += float(r["incasso"] or 0) * q
            o["netto"] += float(r["netto"] or 0) * q
    return sorted(out.values(), key=lambda x: -x["incasso"])


def breakdown(db, dal, al, field):
    assert field in ("pagamento", "canale", "servizio")
    pdal, pal, _ = prev_range(dal, al)
    sql = with_(DOCS, sel()) + f"SELECT {field} AS k, count(*) AS conti, sum(tot) AS incasso, sum(netto) AS netto FROM sel GROUP BY 1 ORDER BY 3 DESC"
    cur = db.all(sql, {"dal": dal, "al": al})
    prevrows = db.all(sql, {"dal": pdal, "al": pal})
    if field == "pagamento":
        cur, prevrows = _ripartisci_pagamenti(cur), _ripartisci_pagamenti(prevrows)
    prev = {r["k"]: r for r in prevrows}
    for r in cur:
        r["prev_incasso"] = prev.get(r["k"], {}).get("incasso", 0)
    return cur


def top_days(db, dal, al, n=5):
    sql = with_(DOCS, sel(), RIGHE, COPERTI) + """
    SELECT giorno, sum(tot) AS incasso, sum(netto) AS netto, count(*) AS conti, COALESCE(sum(c.coperti), 0) AS coperti
    FROM sel LEFT JOIN cop c USING (iddoc) GROUP BY giorno ORDER BY incasso DESC LIMIT %(n)s
    """
    return db.all(sql, {"dal": dal, "al": al, "n": n})


# ---------------------------------------------------------------- menù

def categorie(db, dal, al):
    pdal, pal, _ = prev_range(dal, al)
    sql = with_(DOCS, sel(), RIGHE) + """
    SELECT categoria AS k, sum(importo) AS incasso, sum(netto_riga) AS netto, sum(qta) AS qta FROM righe GROUP BY 1 ORDER BY 2 DESC
    """
    cur = db.all(sql, {"dal": dal, "al": al})
    prev = {r["k"]: r for r in db.all(sql, {"dal": pdal, "al": pal})}
    for r in cur:
        p = prev.get(r["k"], {})
        r["prev_incasso"] = p.get("incasso", 0)
        r["prev_qta"] = p.get("qta", 0)
    return cur


def piatti(db, dal, al, categoria=None, limit=300):
    pdal, pal, _ = prev_range(dal, al)
    cond = "WHERE categoria = %(cat)s" if categoria else ""
    sql = with_(DOCS, sel(), RIGHE) + f"""
    SELECT piatto AS k, min(categoria) AS categoria, sum(qta) AS qta, sum(importo) AS incasso, sum(netto_riga) AS netto,
           count(DISTINCT iddoc) AS conti,
           CASE WHEN sum(qta) > 0 THEN sum(importo) / sum(qta) END AS prezzo_medio
    FROM righe {cond} GROUP BY piatto ORDER BY incasso DESC NULLS LAST LIMIT %(lim)s
    """
    p = {"dal": dal, "al": al, "cat": categoria, "lim": limit}
    cur = db.all(sql, p)
    prev = {r["k"]: r for r in db.all(sql, {**p, "dal": pdal, "al": pal, "lim": 2000})}
    for r in cur:
        q = prev.get(r["k"], {})
        r["prev_qta"] = q.get("qta", 0)
        r["prev_incasso"] = q.get("incasso", 0)
    return cur


def non_venduti(db, dal, al):
    """Articoli del touch che nel periodo non sono mai stati venduti."""
    sql = with_(DOCS, sel(), RIGHE) + """
    SELECT a."desc" AS piatto, CASE WHEN btrim(a.nomecategoria) = upper(btrim(a.nomecategoria)) THEN initcap(lower(btrim(a.nomecategoria))) ELSE btrim(a.nomecategoria) END AS categoria, a.prezzoivato1::float8 AS prezzo
    FROM easyfatt.tarticoli a
    WHERE COALESCE(a.mostraintouch, 0) = 1
      AND COALESCE(a.prezzoivato1, 0) > 0
      AND NOT EXISTS (SELECT 1 FROM righe r WHERE r.idart = a.idarticolo)
    ORDER BY 2, 1
    """
    return db.all(sql, {"dal": dal, "al": al})


# ---------------------------------------------------------------- costi

FATT = """
fatt AS (
  SELECT d.iddoc, d.data, d.numdoc, d.idanagr, btrim(COALESCE(d.anagr_nome, 'Senza nome')) AS fornitore,
         COALESCE(d.totnetto, 0)::float8 AS netto, COALESCE(d.totdoc, 0)::float8 AS tot,
         d.tipodoc, COALESCE(d.pagam_saldato, 1) AS saldato, COALESCE(d.pagam_importodasaldare, 0)::float8 AS dasaldare,
         d.pagamento
  FROM easyfatt.tdoctestate d WHERE d.tipodoc IN ('U', 'V')
)"""


def costi(db, dal, al):
    pdal, pal, _ = prev_range(dal, al)
    p = {"dal": dal, "al": al}
    tot_sql = with_(FATT) + """
    SELECT COALESCE(sum(netto), 0) AS netto, COALESCE(sum(tot), 0) AS tot, count(*) AS fatture
    FROM fatt WHERE data BETWEEN %(dal)s AND %(al)s"""
    cur = db.one(tot_sql, p)
    prev = db.one(tot_sql, {"dal": pdal, "al": pal})
    fornitori_sql = with_(FATT) + """
    SELECT fornitore AS k, max(idanagr) AS idanagr, sum(tot) AS tot, sum(netto) AS netto, count(*) AS fatture
    FROM fatt WHERE data BETWEEN %(dal)s AND %(al)s GROUP BY 1 ORDER BY 3 DESC"""
    forn = db.all(fornitori_sql, p)
    fprev = {r["k"]: r for r in db.all(fornitori_sql, {"dal": pdal, "al": pal})}
    for r in forn:
        r["prev_netto"] = fprev.get(r["k"], {}).get("netto", 0)
        r["prev_tot"] = fprev.get(r["k"], {}).get("tot", 0)
    # grafico mensile: sempre gli ultimi 12 mesi fino alla fine del periodo scelto
    m_al = al
    m_dal = (al.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
    for _ in range(10):
        m_dal = (m_dal - dt.timedelta(days=1)).replace(day=1)
    mesi = db.all(with_(DOCS, FATT) + """
    , m AS (SELECT generate_series(%(dal)s::date, date_trunc('month', %(al)s::date), '1 month')::date AS mese)
    SELECT m.mese,
           (SELECT COALESCE(sum(netto), 0) FROM docs WHERE giorno >= m.mese AND giorno < m.mese + interval '1 month'
                AND giorno <= %(al)s) AS incassi_netto,
           (SELECT COALESCE(sum(tot), 0) FROM docs WHERE giorno >= m.mese AND giorno < m.mese + interval '1 month'
                AND giorno <= %(al)s) AS incassi_tot,
           (SELECT COALESCE(sum(netto), 0) FROM fatt WHERE data >= m.mese AND data < m.mese + interval '1 month'
                AND data <= %(al)s) AS costi_netto,
           (SELECT COALESCE(sum(tot), 0) FROM fatt WHERE data >= m.mese AND data < m.mese + interval '1 month'
                AND data <= %(al)s) AS costi_tot
    FROM m ORDER BY 1""", {"dal": m_dal, "al": m_al})
    ultime = db.all(with_(FATT) + """
    SELECT iddoc, data, numdoc, idanagr, fornitore, netto, tot, pagamento, saldato, dasaldare
    FROM fatt WHERE data BETWEEN %(dal)s AND %(al)s ORDER BY data DESC, iddoc DESC LIMIT 40""", p)
    da_pagare = db.all(with_(FATT) + """
    SELECT iddoc, data, numdoc, idanagr, fornitore, tot, dasaldare, pagamento
    FROM fatt WHERE saldato = 0 AND dasaldare > 0 AND data BETWEEN %(dal)s AND %(al)s
    ORDER BY data DESC LIMIT 100""", p)
    incassi = db.one(with_(DOCS) + "SELECT COALESCE(sum(netto),0) AS netto, COALESCE(sum(tot),0) AS tot FROM docs WHERE giorno BETWEEN %(dal)s AND %(al)s", p)
    return {"cur": cur, "prev": prev, "incassi_netto": incassi["netto"], "incassi_tot": incassi["tot"], "fornitori": forn,
            "mesi": mesi, "ultime": ultime, "da_pagare": da_pagare}


# ---------------------------------------------------------------- conti e altro

def conti(db, dal, al, q=None, canale=None, limit=200):
    cond = "giorno BETWEEN %(dal)s AND %(al)s"
    if q:
        cond += " AND (cliente ILIKE %(q)s OR num::text = %(qn)s)"
    if canale:
        cond += " AND canale = %(canale)s"
    sql = with_(DOCS, sel(cond), RIGHE, COPERTI) + """
    SELECT iddoc, num, giorno, ts, cliente, canale, servizio, pagamento, tot, netto, c.coperti, saldato, dasaldare, in_corso
    FROM sel LEFT JOIN cop c USING (iddoc) ORDER BY giorno DESC, ts DESC NULLS LAST, iddoc DESC LIMIT %(lim)s
    """
    return db.all(sql, {"dal": dal, "al": al, "q": f"%{q}%" if q else None, "qn": q,
                        "canale": canale, "lim": limit})


def conto(db, iddoc):
    head = db.one(with_(DOCS_TUTTI) + "SELECT * FROM docs WHERE iddoc = %(id)s", {"id": iddoc})
    if not head:
        return None
    righe = db.all("""
    SELECT COALESCE(NULLIF(btrim(r."desc"), ''), a."desc", 'Importo') AS piatto,
           COALESCE(r.qta, 0)::float8 AS qta, COALESCE(r.importoivatoriga, 0)::float8 AS importo,
           COALESCE(r.importonettoriga, 0)::float8 AS netto,
           CASE WHEN btrim(a.nomecategoria) = upper(btrim(a.nomecategoria)) THEN initcap(lower(btrim(a.nomecategoria))) ELSE btrim(a.nomecategoria) END AS categoria
    FROM easyfatt.tdocrighe r LEFT JOIN easyfatt.tarticoli a ON a.idarticolo = r.idarticoloscaricato
    WHERE r.iddoc = %(id)s ORDER BY r.iddocriga""", {"id": iddoc})
    return {"head": head, "righe": righe}


def crediti(db):
    """Conti con pagamento ancora da saldare."""
    return db.all(with_(DOCS) + """
    SELECT iddoc, num, giorno, cliente, pagamento, tot, netto, dasaldare FROM docs
    WHERE saldato = 0 AND dasaldare > 0 ORDER BY giorno DESC LIMIT 200""", {})


def eventi(db, dal, al):
    sql = with_(DOCS, sel("giorno BETWEEN %(dal)s AND %(al)s AND canale = 'Eventi'"), RIGHE, COPERTI) + """
    SELECT iddoc, giorno, cliente, tot, netto, c.coperti, pagamento FROM sel LEFT JOIN cop c USING (iddoc)
    ORDER BY giorno DESC"""
    return db.all(sql, {"dal": dal, "al": al})


def camere(db, dal, al):
    sql = with_(DOCS, sel(), RIGHE) + """
    SELECT date_trunc('month', giorno)::date AS mese, sum(importo) AS incasso, sum(netto_riga) AS netto, sum(qta) AS qta
    FROM righe WHERE categoria = 'Camere' GROUP BY 1 ORDER BY 1"""
    return db.all(sql, {"dal": dal, "al": al})


def meta(db):
    r = db.one("""
    SELECT (SELECT max(finished_at) FROM sync_meta.runs WHERE status = 'ok') AS ultimo_sync,
           (SELECT drive_modified_time FROM sync_meta.runs WHERE status = 'ok' ORDER BY id DESC LIMIT 1) AS versione_archivio,
           (SELECT max(started_at) FROM sync_meta.runs) AS ultimo_controllo,
           (SELECT min(data) FROM easyfatt.tdoctestate WHERE tipodoc = 'B') AS primo_giorno,
           (SELECT max(data) FROM easyfatt.tdoctestate WHERE tipodoc = 'B') AS ultimo_giorno,
           (SELECT az_nome FROM easyfatt.tconfig LIMIT 1) AS azienda
    """, {})
    return r


def ultimo_giorno_con_vendite(db, fino_a):
    r = db.one(with_(DOCS) + "SELECT max(giorno) AS g FROM docs WHERE giorno <= %(d)s", {"d": fino_a})
    return r["g"]


def oggi(db, giorno):
    day = {"dal": giorno, "al": giorno}
    k = kpi(db, giorno, giorno)
    settimana_scorsa = kpi(db, giorno - dt.timedelta(days=7), giorno - dt.timedelta(days=7))
    anno_scorso = kpi(db, giorno - dt.timedelta(days=364), giorno - dt.timedelta(days=364))
    media = db.one(with_(DOCS, sel("giorno BETWEEN %(dal)s AND %(al)s AND extract(isodow FROM giorno) = extract(isodow FROM %(g)s::date)"), RIGHE, COPERTI) + """
    , g AS (SELECT giorno, sum(tot) AS incasso, COALESCE(sum(c.coperti), 0) AS coperti FROM sel LEFT JOIN cop c USING (iddoc) GROUP BY giorno)
    SELECT avg(incasso) AS incasso, avg(coperti) AS coperti, count(*) AS n FROM g""",
                   {"dal": giorno - dt.timedelta(days=56), "al": giorno - dt.timedelta(days=1), "g": giorno})
    orari = db.all(with_(DOCS, sel()) + """
    SELECT extract(hour FROM ts)::int AS ora, count(*) AS conti, sum(tot) AS incasso
    FROM sel WHERE ts IS NOT NULL GROUP BY 1 ORDER BY 1""", day)
    top = piatti(db, giorno, giorno, limit=8)
    lista = conti(db, giorno, giorno, limit=300)
    first = giorno.replace(day=1)
    mtd = kpi(db, first, giorno)
    try:
        pfirst, pgiorno = first.replace(year=first.year - 1), giorno.replace(year=giorno.year - 1)
    except ValueError:
        pfirst, pgiorno = first.replace(year=first.year - 1), giorno.replace(year=giorno.year - 1, day=28)
    mtd_prev = kpi(db, pfirst, pgiorno)
    ystart = giorno.replace(month=1, day=1)
    ytd = kpi(db, ystart, giorno)
    ytd_prev = kpi(db, ystart.replace(year=ystart.year - 1), pgiorno)
    pagamenti = breakdown(db, giorno, giorno, "pagamento")
    return {"giorno": giorno.isoformat(), "kpi": k, "settimana_scorsa": settimana_scorsa,
            "anno_scorso": anno_scorso, "media_stesso_giorno": media, "orari": orari, "top": top,
            "conti": lista, "mtd": mtd, "mtd_prev": mtd_prev, "ytd": ytd, "ytd_prev": ytd_prev, "prev_giorno": pgiorno,
            "pagamenti": pagamenti}


def grafici(db, oggi):
    """Totali per anno e per mese su tutto lo storico, più il confronto 'da inizio anno a oggi'."""
    sql = with_(DOCS, "sel AS (SELECT * FROM docs)", RIGHE, COPERTI) + """
    SELECT extract(year FROM giorno)::int AS anno, extract(month FROM giorno)::int AS mese,
           count(*) AS conti, sum(tot) AS incasso, COALESCE(sum(c.coperti), 0) AS coperti,
           count(*) FILTER (WHERE c.coperti > 0) AS conti_con_coperti, count(DISTINCT giorno) AS giorni,
           COALESCE(sum(c.coperti) FILTER (WHERE to_char(giorno, 'MMDD') <= %(mmdd)s), 0) AS coperti_ytd,
           COALESCE(sum(tot) FILTER (WHERE to_char(giorno, 'MMDD') <= %(mmdd)s), 0) AS incasso_ytd
    FROM sel LEFT JOIN cop c USING (iddoc)
    WHERE giorno <= %(oggi)s
    GROUP BY 1, 2 ORDER BY 1, 2
    """
    mesi = db.all(sql, {"mmdd": oggi.strftime("%m%d"), "oggi": oggi})
    primo = db.one(with_(DOCS) + "SELECT min(giorno) AS g FROM docs", {})["g"]
    anni = {}
    for r in mesi:
        a = anni.setdefault(r["anno"], {"anno": r["anno"], "conti": 0, "incasso": 0, "coperti": 0,
                                         "conti_con_coperti": 0, "giorni": 0, "coperti_ytd": 0, "incasso_ytd": 0})
        for k in ("conti", "incasso", "coperti", "conti_con_coperti", "giorni", "coperti_ytd", "incasso_ytd"):
            a[k] += r[k] or 0
    for a in anni.values():
        a["completo"] = (primo is None or primo <= dt.date(a["anno"], 1, 1)) and a["anno"] < oggi.year
        a["in_corso"] = a["anno"] == oggi.year
    return {"oggi": oggi.isoformat(), "primo_giorno": primo, "anni": sorted(anni.values(), key=lambda x: x["anno"]),
            "mesi": mesi}


# ---------------------------------------------------------------- fatture emesse (serie /A, dal registro SdI)

FE = r"""
fe_all AS (
  SELECT DISTINCT ON (upper(btrim(numdoc)), extract(year FROM datadoc),
                     COALESCE(NULLIF(btrim(codicefiscale), ''), upper(regexp_replace(btrim(COALESCE(nome, '')), '\s+', ' ', 'g'))))
         idagyo, upper(btrim(numdoc)) AS numdoc, datadoc, tipodocfe,
         regexp_replace(btrim(COALESCE(nome, 'Senza nome')), '\s+', ' ', 'g') AS nome,
         NULLIF(btrim(codicefiscale), '') AS piva,
         totnetto::float8 AS netto_sdi, COALESCE(totdovuto, 0)::float8 AS totale,
         stato, descstato, dataorastato
  FROM easyfatt.tagyo
  WHERE acq = 0 AND numdoc ~* '/A$' AND datadoc IS NOT NULL
  ORDER BY upper(btrim(numdoc)), extract(year FROM datadoc),
           COALESCE(NULLIF(btrim(codicefiscale), ''), upper(regexp_replace(btrim(COALESCE(nome, '')), '\s+', ' ', 'g'))),
           (stato = 'SCARTATO'), dataorastato DESC NULLS LAST
),
fe AS (
  SELECT *, COALESCE(piva, upper(nome)) AS cliente_key,
         COALESCE(netto_sdi, round((totale / 1.10)::numeric, 2)::float8) AS imponibile,
         netto_sdi IS NULL AS imponibile_stimato,
         CASE WHEN tipodocfe IN ('TD04', 'TD08') THEN 'Nota di credito' ELSE 'Fattura' END AS tipo
  FROM fe_all WHERE stato IS DISTINCT FROM 'SCARTATO'
)"""


def fatture(db, dal, al):
    pdal, pal, _ = prev_range(dal, al)
    tot_sql = with_(FE) + """
    SELECT count(*) FILTER (WHERE tipo = 'Fattura') AS fatture, count(*) FILTER (WHERE tipo <> 'Fattura') AS note,
           COALESCE(sum(totale), 0) AS totale, COALESCE(sum(imponibile), 0) AS imponibile,
           count(DISTINCT cliente_key) AS clienti, bool_or(imponibile_stimato) AS stimato
    FROM fe WHERE datadoc BETWEEN %(dal)s AND %(al)s"""
    cur = db.one(tot_sql, {"dal": dal, "al": al})
    prev = db.one(tot_sql, {"dal": pdal, "al": pal})
    # grafico: i mesi del periodo scelto
    m_dal = dal.replace(day=1)
    mesi = db.all(with_(FE) + """
    , m AS (SELECT generate_series(%(dal)s::date, date_trunc('month', %(al)s::date), '1 month')::date AS mese)
    SELECT m.mese,
      (SELECT COALESCE(sum(totale), 0) FROM fe WHERE datadoc >= m.mese AND datadoc < m.mese + interval '1 month' AND datadoc <= %(al)s) AS totale,
      (SELECT COALESCE(sum(totale), 0) FROM fe WHERE datadoc >= (m.mese - interval '1 year') AND datadoc < (m.mese - interval '1 year' + interval '1 month')
            AND datadoc <= (%(al)s::date - interval '1 year')) AS prev_totale
    FROM m ORDER BY 1""", {"dal": m_dal, "al": al})
    clienti_sql = with_(FE) + """
    , sel AS (SELECT * FROM fe WHERE datadoc BETWEEN %(dal)s AND %(al)s),
    nomi AS (SELECT DISTINCT ON (cliente_key) cliente_key, nome FROM fe ORDER BY cliente_key, datadoc DESC)
    SELECT s.cliente_key AS key, n.nome AS k, count(*) FILTER (WHERE tipo = 'Fattura') AS fatture,
           sum(totale) AS totale, sum(imponibile) AS imponibile, max(datadoc) AS ultima, min(datadoc) AS prima,
           max(piva) AS piva
    FROM sel s JOIN nomi n USING (cliente_key) GROUP BY 1, 2 ORDER BY totale DESC"""
    clienti = db.all(clienti_sql, {"dal": dal, "al": al})
    pc = {r["key"]: r for r in db.all(clienti_sql, {"dal": pdal, "al": pal})}
    for r in clienti:
        r["prev_totale"] = pc.get(r["key"], {}).get("totale", 0)
    persi = [r for k, r in pc.items() if k not in {c["key"] for c in clienti}]
    persi.sort(key=lambda r: -r["totale"])
    elenco = db.all(with_(FE) + """
    SELECT idagyo, numdoc, datadoc, tipo, nome, cliente_key AS key, totale, imponibile, imponibile_stimato, stato
    FROM fe WHERE datadoc BETWEEN %(dal)s AND %(al)s ORDER BY datadoc DESC, numdoc DESC LIMIT 400""", {"dal": dal, "al": al})
    scartate = db.all(with_(FE) + """
    SELECT numdoc, datadoc, nome, totale, descstato FROM fe_all
    WHERE stato = 'SCARTATO' AND datadoc >= %(da)s ORDER BY datadoc DESC LIMIT 50""", {"da": al - dt.timedelta(days=365)})
    return {"dal": dal, "al": al, "prev_dal": pdal, "prev_al": pal, "cur": cur, "prev": prev, "mesi": mesi,
            "clienti": clienti, "persi": persi[:20], "elenco": elenco, "scartate": scartate}


def fatture_cliente(db, key):
    rows = db.all(with_(FE) + """
    SELECT numdoc, datadoc, tipo, nome, piva, totale, imponibile, imponibile_stimato, stato
    FROM fe WHERE cliente_key = %(k)s ORDER BY datadoc DESC, numdoc DESC""", {"k": key})
    anni = db.all(with_(FE) + """
    SELECT extract(year FROM datadoc)::int AS anno, count(*) AS fatture, sum(totale) AS totale
    FROM fe WHERE cliente_key = %(k)s GROUP BY 1 ORDER BY 1""", {"k": key})
    return {"fatture": rows, "anni": anni}



def fornitore(db, idanagr, nome=None):
    """Storico di un fornitore: fatture registrate in Easyfatt e fatture ricevute dallo SdI."""
    anag = db.one("""SELECT idanagr, btrim(nome) AS nome, NULLIF(btrim(partitaiva), '') AS piva,
                            NULLIF(btrim(codicefiscale), '') AS cf, btrim(citta) AS citta
                     FROM easyfatt.tanagrafica WHERE idanagr = %(id)s""", {"id": idanagr}) if idanagr else None
    registrate = db.all(with_(FATT) + """
    SELECT iddoc, data, numdoc, netto, tot, pagamento, saldato, dasaldare, tipodoc FROM fatt
    WHERE (%(id)s::int IS NOT NULL AND idanagr = %(id)s) OR (%(id)s::int IS NULL AND fornitore = %(nome)s)
    ORDER BY data DESC, iddoc DESC""", {"id": idanagr, "nome": nome})
    keys = [k for k in ((anag or {}).get("piva"), (anag or {}).get("cf")) if k]
    sdi = []
    if keys:
        sdi = db.all("""
        SELECT DISTINCT ON (upper(btrim(numdoc)), datadoc) upper(btrim(numdoc)) AS numdoc, datadoc, tipodocfe,
               totnetto::float8 AS netto, totdovuto::float8 AS tot, dataricezione
        FROM easyfatt.tagyo
        WHERE acq = 1 AND btrim(codicefiscale) = ANY(%(k)s) AND datadoc IS NOT NULL
        ORDER BY upper(btrim(numdoc)), datadoc, dataorastato DESC NULLS LAST""", {"k": keys})
        sdi.sort(key=lambda r: (r["datadoc"], r["numdoc"]), reverse=True)
    reg_keys = {((r["numdoc"] or "").strip().upper(), r["data"]) for r in registrate}
    for r in sdi:
        r["registrata"] = (r["numdoc"], r["datadoc"]) in reg_keys
    anni = {}
    for r in sdi:
        a = anni.setdefault(r["datadoc"].year, {"anno": r["datadoc"].year, "sdi": 0.0, "registrate": 0.0, "n": 0})
        a["sdi"] += r["tot"] or 0
        a["n"] += 1
    for r in registrate:
        a = anni.setdefault(r["data"].year, {"anno": r["data"].year, "sdi": 0.0, "registrate": 0.0, "n": 0})
        a["registrate"] += r["tot"] or 0
    return {"anag": anag, "nome": (anag or {}).get("nome") or nome, "registrate": registrate, "sdi": sdi,
            "anni": sorted(anni.values(), key=lambda x: x["anno"])}



# ---------------------------------------------------------------- fatture ricevute dai fornitori (registro SdI)

FR = r"""
fr AS (
  SELECT DISTINCT ON (upper(btrim(a.numdoc)), a.datadoc, btrim(a.codicefiscale))
         a.idagyo, upper(btrim(a.numdoc)) AS numdoc, a.datadoc, a.tipodocfe,
         regexp_replace(btrim(COALESCE(a.nome, 'Senza nome')), '\s+', ' ', 'g') AS nome,
         NULLIF(btrim(a.codicefiscale), '') AS piva,
         COALESCE(a.totdovuto, 0)::float8 AS totale,
         COALESCE(a.totnetto, u.totnetto)::float8 AS imponibile,
         CASE WHEN a.tipodocfe IN ('TD04', 'TD08') THEN 'Nota di credito' ELSE 'Fattura' END AS tipo
  FROM easyfatt.tagyo a
  LEFT JOIN easyfatt.tdoctestate u
         ON u.tipodoc IN ('U', 'V') AND upper(btrim(u.numdoc)) = upper(btrim(a.numdoc)) AND u.datadoc = a.datadoc
  WHERE a.acq = 1 AND a.datadoc IS NOT NULL
  ORDER BY upper(btrim(a.numdoc)), a.datadoc, btrim(a.codicefiscale), a.dataorastato DESC NULLS LAST
),
frk AS (SELECT *, COALESCE(piva, upper(nome)) AS forn_key FROM fr)"""


def ricevute(db, dal, al):
    p = {"dal": dal, "al": al}
    cur = db.one(with_(FR) + """
    SELECT count(*) AS fatture, COALESCE(sum(totale), 0) AS totale,
           COALESCE(sum(imponibile), 0) AS imponibile, count(*) FILTER (WHERE imponibile IS NULL) AS senza_imponibile,
           count(DISTINCT forn_key) AS fornitori
    FROM frk WHERE datadoc BETWEEN %(dal)s AND %(al)s""", p)
    mesi = db.all(with_(FR) + """
    , m AS (SELECT generate_series(date_trunc('month', %(dal)s::date), date_trunc('month', %(al)s::date), '1 month')::date AS mese)
    SELECT m.mese, (SELECT COALESCE(sum(totale), 0) FROM frk WHERE datadoc >= m.mese AND datadoc < m.mese + interval '1 month'
                    AND datadoc BETWEEN %(dal)s AND %(al)s) AS totale
    FROM m ORDER BY 1""", p)
    fornitori = db.all(with_(FR) + """
    , sel AS (SELECT * FROM frk WHERE datadoc BETWEEN %(dal)s AND %(al)s),
    nomi AS (SELECT DISTINCT ON (forn_key) forn_key, nome FROM frk ORDER BY forn_key, datadoc DESC)
    SELECT s.forn_key AS key, n.nome AS k, max(s.piva) AS piva, count(*) AS fatture, sum(totale) AS totale,
           sum(imponibile) AS imponibile, count(*) FILTER (WHERE imponibile IS NULL) AS senza_imponibile, max(datadoc) AS ultima
    FROM sel s JOIN nomi n USING (forn_key) GROUP BY 1, 2 ORDER BY totale DESC""", p)
    elenco = db.all(with_(FR) + """
    SELECT numdoc, datadoc, tipo, nome, forn_key AS key, totale, imponibile FROM frk
    WHERE datadoc BETWEEN %(dal)s AND %(al)s ORDER BY datadoc DESC, numdoc DESC LIMIT 1000""", p)
    return {"dal": dal, "al": al, "cur": cur, "mesi": mesi, "fornitori": fornitori, "elenco": elenco}


def ricevute_fornitore(db, key):
    rows = db.all(with_(FR) + """
    SELECT numdoc, datadoc, tipo, nome, piva, totale, imponibile FROM frk WHERE forn_key = %(k)s
    ORDER BY datadoc DESC, numdoc DESC""", {"k": key})
    anni = db.all(with_(FR) + """
    SELECT extract(year FROM datadoc)::int AS anno, count(*) AS fatture, sum(totale) AS totale
    FROM frk WHERE forn_key = %(k)s GROUP BY 1 ORDER BY 1""", {"k": key})
    citta = None
    if rows and rows[0]["piva"]:
        r = db.one("SELECT btrim(citta) AS citta FROM easyfatt.tanagrafica WHERE btrim(partitaiva) = %(p)s OR btrim(codicefiscale) = %(p)s LIMIT 1",
                   {"p": rows[0]["piva"]})
        citta = r and r["citta"]
    return {"fatture": rows, "anni": anni, "citta": citta}


def primo_anno(db):
    r = db.one("SELECT LEAST((SELECT min(datadoc) FROM easyfatt.tagyo), (SELECT min(data) FROM easyfatt.tdoctestate)) AS d", {})
    return r["d"].year if r and r["d"] else None


# ---------------------------------------------------------------- vendite al banco (sezione Vendite)

def vendite(db, dal, al):
    p = {"dal": dal, "al": al}
    k = kpi(db, dal, al)
    days = (al - dal).days + 1
    if days == 1:
        g, serie = "hour", db.all(with_(DOCS, sel()) + """
        SELECT extract(hour FROM ts)::int AS b, sum(tot) AS totale, sum(netto) AS netto, count(*) AS conti
        FROM sel WHERE ts IS NOT NULL GROUP BY 1 ORDER BY 1""", p)
    else:
        g = "day" if days <= 62 else ("week" if days <= 190 else "month")
        serie = db.all(with_(DOCS, sel()) + f"""
        , b AS (SELECT DISTINCT date_trunc('{g}', d)::date AS b FROM generate_series(%(dal)s::date, %(al)s::date, '1 day') d)
        SELECT b.b, COALESCE(sum(s.tot), 0) AS totale, COALESCE(sum(s.netto), 0) AS netto, count(s.iddoc) AS conti
        FROM b LEFT JOIN sel s ON date_trunc('{g}', s.giorno)::date = b.b GROUP BY 1 ORDER BY 1""", p)
    prodotti = db.all(with_(DOCS, sel(), RIGHE) + """
    SELECT piatto AS k, min(categoria) AS categoria, sum(qta) AS qta, sum(importo) AS totale, sum(netto_riga) AS netto,
           count(DISTINCT iddoc) AS conti, CASE WHEN sum(qta) > 0 THEN sum(importo) / sum(qta) END AS prezzo_medio
    FROM righe GROUP BY piatto HAVING sum(qta) <> 0 OR sum(importo) <> 0 ORDER BY totale DESC NULLS LAST LIMIT 1500""", p)
    categorie = db.all(with_(DOCS, sel(), RIGHE) + """
    SELECT categoria AS k, sum(qta) AS qta, sum(importo) AS totale, sum(netto_riga) AS netto
    FROM righe GROUP BY 1 ORDER BY 3 DESC""", p)
    elenco = conti(db, dal, al, limit=3000)
    return {"dal": dal, "al": al, "kpi": k, "granularity": g, "serie": serie, "prodotti": prodotti,
            "categorie": categorie, "conti": elenco}


def vendite_prodotto(db, dal, al, nome):
    """Conti del periodo in cui compare un prodotto."""
    return db.all(with_(DOCS, sel(), RIGHE, COPERTI) + """
    , x AS (SELECT iddoc, sum(qta) AS qta, sum(importo) AS importo FROM righe WHERE piatto = %(nome)s GROUP BY iddoc)
    SELECT s.iddoc, s.num, s.giorno, s.ts, s.cliente, s.pagamento, s.tot, s.netto, x.qta, x.importo
    FROM x JOIN sel s USING (iddoc) ORDER BY s.giorno DESC, s.ts DESC NULLS LAST LIMIT 1000""", {**{"dal": dal, "al": al}, "nome": nome})


# ---------------------------------------------------------------- riepilogo IVA (sezione Andamento)

def iva(db, dal, al):
    """IVA del periodo, separata per fonte. Note di credito in negativo.
    - banco: totale meno imponibile dei conti (tipodoc B)
    - fatture emesse /A: totale meno imponibile SdI (per le più vecchie stimato al 10%)
    - fatture ricevute: totale meno imponibile (SdI o registrazione Easyfatt); senza imponibile = non conteggiate
    """
    p = {"dal": dal, "al": al}
    sgn = "CASE WHEN tipo = 'Nota di credito' THEN -1 ELSE 1 END"
    rows = db.all(with_(DOCS, sel(), FE, FR) + f""",
    m AS (SELECT generate_series(date_trunc('month', %(dal)s::date), date_trunc('month', %(al)s::date), '1 month')::date AS mese),
    b AS (SELECT date_trunc('month', giorno)::date AS mese, sum(tot - netto) AS iva, sum(tot) AS tot, count(*) AS n
          FROM sel GROUP BY 1),
    e AS (SELECT date_trunc('month', datadoc)::date AS mese, sum({sgn} * abs(totale - imponibile)) AS iva,
                 sum({sgn} * abs(totale)) AS tot, count(*) AS n, count(*) FILTER (WHERE imponibile_stimato) AS stimate
          FROM fe WHERE datadoc BETWEEN %(dal)s AND %(al)s GROUP BY 1),
    r AS (SELECT date_trunc('month', datadoc)::date AS mese,
                 sum({sgn} * abs(totale - imponibile)) FILTER (WHERE imponibile IS NOT NULL) AS iva,
                 sum({sgn} * abs(totale)) AS tot, count(*) AS n, count(*) FILTER (WHERE imponibile IS NULL) AS senza
          FROM frk WHERE datadoc BETWEEN %(dal)s AND %(al)s GROUP BY 1)
    SELECT m.mese,
           COALESCE(b.iva, 0)::float8 AS banco, COALESCE(b.tot, 0)::float8 AS banco_tot, COALESCE(b.n, 0) AS banco_n,
           COALESCE(e.iva, 0)::float8 AS fatture, COALESCE(e.tot, 0)::float8 AS fatture_tot, COALESCE(e.n, 0) AS fatture_n,
           COALESCE(e.stimate, 0) AS fatture_stimate,
           COALESCE(r.iva, 0)::float8 AS ricevute, COALESCE(r.tot, 0)::float8 AS ricevute_tot, COALESCE(r.n, 0) AS ricevute_n,
           COALESCE(r.senza, 0) AS ricevute_senza
    FROM m LEFT JOIN b USING (mese) LEFT JOIN e USING (mese) LEFT JOIN r USING (mese) ORDER BY m.mese""", p)
    tot = {k: sum(r[k] for r in rows) for k in (rows[0] if rows else {}) if k != "mese"}
    return {"mesi": rows, "tot": tot}



# ---------------------------------------------------------------- da dove arriva l'incasso

RIST_CAT = {"primi", "secondi di carne", "secondi di pesce", "menù fisso", "menu fisso"}
FESTIVI = re.compile(r"pasqu|ferragost|maggio|aprile|giugno|repubblica|valentin|natal|capodann|stefano|epifan|immacolat|vigilia", re.I)
# nome della festa dal nome del menù (Pasquetta prima di Pasqua)
FESTA_NOMI = [("San Valentino", r"valentin"), ("Pasquetta", r"pasquetta|luned[iì] dell'angelo"), ("Pasqua", r"pasqu"),
              ("25 Aprile", r"25 ?aprile|aprile"), ("1° Maggio", r"maggio"), ("2 Giugno", r"giugno|repubblica"),
              ("Ferragosto", r"ferragost"), ("Immacolata", r"immacolat"), ("Vigilia di Natale", r"vigilia"),
              ("Natale", r"natal"), ("Santo Stefano", r"stefano"), ("Capodanno", r"capodann"), ("Epifania", r"epifan")]


def _pasqua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mese = (h + l - 7 * m + 114) // 31
    giorno = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(y, mese, giorno)


def festa_del_giorno(g):
    """Festività con menù «a grosso numero» per data."""
    p = _pasqua(g.year)
    fisse = {(2, 14): "San Valentino", (4, 25): "25 Aprile", (5, 1): "1° Maggio", (6, 2): "2 Giugno", (8, 15): "Ferragosto",
             (12, 8): "Immacolata", (12, 24): "Vigilia di Natale", (12, 25): "Natale", (12, 26): "Santo Stefano",
             (1, 1): "Capodanno", (1, 6): "Epifania"}
    if g == p:
        return "Pasqua"
    if g == p + dt.timedelta(days=1):
        return "Pasquetta"
    return fisse.get((g.month, g.day))


def festa_dal_nome(testo):
    for nome, rx in FESTA_NOMI:
        if re.search(rx, testo, re.I):
            return nome
    return None
EVENTI_GRUPPI = [
    ("Scuole", r"scuol|gita|classe"), ("Comunioni", r"comunion"), ("Cresime", r"cresim"), ("Battesimi", r"battesim"),
    ("Compleanni", r"compleann"), ("Lauree", r"laure"), ("Anniversari", r"anniversar"), ("Matrimoni", r"matrimon|nozz|spos"),
    ("Associazioni e sport", r"associaz|\basd\b|club|polisport|squadra"), ("Camere e gruppi", r"camer|gruppo"),
]


def _gruppo_evento(nome):
    for g, rx in EVENTI_GRUPPI:
        if re.search(rx, nome, re.I):
            return g
    return "Altri eventi"


def ripartizione(db, dal, al):
    """Divide l'incasso al banco (ditte escluse) in ristorante, pizzeria, eventi e camere.
    Al tavolo: pizze → pizzeria; primi, secondi e menù → ristorante; coperti divisi così:
    coperti pizzeria = numero di pizze (al massimo i coperti del conto), il resto ristorante.
    Bevande, antipasti, contorni, dolci, coperto e sconti vanno in proporzione ai coperti
    (senza coperti: in proporzione al valore di pizze e piatti del ristorante). I totali tornano al centesimo."""
    p = {"dal": dal, "al": al}
    rows = db.all(with_(DOCS, sel()) + """
    SELECT s.iddoc, s.cliente, s.tot AS doc_tot, s.giorno, s.num, s.pagamento,
           COALESCE(NULLIF(btrim(r."desc"), ''), a."desc", '') AS piatto, btrim(COALESCE(a.nomecategoria, '')) AS cat,
           COALESCE(r.qta, 0)::float8 AS qta, COALESCE(r.importoivatoriga, 0)::float8 AS imp
    FROM sel s LEFT JOIN easyfatt.tdocrighe r ON r.iddoc = s.iddoc
    LEFT JOIN easyfatt.tarticoli a ON a.idarticolo = r.idarticoloscaricato
    ORDER BY s.iddoc""", p)
    docs = {}
    for r in rows:
        docs.setdefault(r["iddoc"], {"cliente": r["cliente"], "tot": r["doc_tot"], "giorno": r["giorno"], "num": r["num"],
                                     "pagamento": r["pagamento"], "iddoc": r["iddoc"], "righe": []})
        if r["piatto"] or r["imp"]:
            docs[r["iddoc"]]["righe"].append(r)

    out = {
        "ristorante": {"tot": 0.0, "coperti": 0, "conti": 0, "proporzione": 0.0,
                       "sub": {"Alla carta": [0.0, 0, 0], "Menù fisso": [0.0, 0, 0]}},
        "feste": {"tot": 0.0, "coperti": 0, "conti": 0, "adulti": 0.0, "bambini": 0.0, "sub": {}},
        "pizzeria": {"tot": 0.0, "coperti": 0, "conti": 0, "proporzione": 0.0, "pizze": 0,
                     "sub": {"Pizze": [0.0, 0, 0], "Bevande, antipasti e altro (in proporzione)": [0.0, 0, 0]}},
        "asporto": {"tot": 0.0, "conti": 0, "pizze": 0, "sub": {"Pizze": [0.0, 0, 0], "Altro (bibite, fritti…)": [0.0, 0, 0]}},
        "eventi": {"tot": 0.0, "coperti": 0, "conti": 0, "sub": {}, "pizzeria": 0.0, "ristorante": 0.0,
                   "coperti_pizzeria": 0, "coperti_ristorante": 0, "adulti": 0, "bambini": 0},
        "camere": {"tot": 0.0, "conti": 0, "sub": {"Mezza pensione privati": [0.0, 0, 0], "Pernottamento": [0.0, 0, 0]}},
    }

    eventi_lista, camere_lista, feste_lista = [], {}, {}

    def add(area, sub, amount, cop=0, conto=1):
        s_ = out[area]["sub"].setdefault(sub, [0.0, 0, 0])
        s_[0] += amount
        s_[1] += conto
        s_[2] += cop

    for doc in docs.values():
        cliente = doc["cliente"] or ""
        cop_righe = menu_q = n_pizze = v_p = v_r = cam = 0.0
        festivo = has_menu = False
        festa_menu = None
        adulti = bambini = 0.0
        cam_sub = {}
        cam_qta = 0.0
        for r in doc["righe"]:
            cat = r["cat"].lower()
            piatto = r["piatto"] or ""
            if cat == "camere" or (not cat and re.match(r"camer", piatto, re.I)):
                k = "Mezza pensione privati" if re.search(r"mezza\s*pens", piatto, re.I) else "Pernottamento"
                cam_sub[k] = cam_sub.get(k, 0.0) + r["imp"]
                cam += r["imp"]
                cam_qta += r["qta"]
            elif cat == "pizze":
                n_pizze += r["qta"]
                v_p += r["imp"]
            elif cat in RIST_CAT:
                v_r += r["imp"]
                if cat.startswith("men"):
                    has_menu = True
                    if re.match(r"men[uù]", piatto, re.I):
                        menu_q += r["qta"]
                        if re.search(r"bambin|ragazz|baby", piatto, re.I):
                            bambini += r["qta"]
                        else:
                            adulti += r["qta"]
                    if FESTIVI.search(piatto):
                        festivo = True
                        festa_menu = festa_menu or festa_dal_nome(piatto)
            elif piatto.upper().startswith("COPERT"):
                cop_righe += r["qta"]
        cop = int(round(max(cop_righe, menu_q)))
        for k, v in cam_sub.items():
            add("camere", k, v)
        resto = doc["tot"] - cam
        if cam_sub:
            out["camere"]["tot"] += cam
            out["camere"]["conti"] += 1
            nome = re.sub(r"^(h[ar]|z) ?- ?", "", cliente, flags=re.I).strip() or "Camera"
            strutt = ("Agriturismo" if re.search(r"agrit|^ha\b", cliente, re.I)
                      else "Residence" if re.search(r"resid|monolocale|^hr\b", cliente, re.I) else "Altro")
            c = camere_lista.setdefault(nome.lower(), {"nome": nome, "struttura": strutt, "conti": 0, "tot": 0.0,
                                                        "mezza_pensione": 0.0, "pernottamento": 0.0, "qta": 0.0, "extra": 0.0,
                                                        "dal": doc["giorno"], "al": doc["giorno"]})
            c["conti"] += 1
            c["tot"] += cam
            c["mezza_pensione"] += cam_sub.get("Mezza pensione privati", 0.0)
            c["pernottamento"] += cam_sub.get("Pernottamento", 0.0)
            c["qta"] += cam_qta
            c["extra"] += resto
            c["dal"] = min(c["dal"], doc["giorno"])
            c["al"] = max(c["al"], doc["giorno"])
        if abs(resto) < 0.005:
            continue
        neutro = resto - v_p - v_r
        if cop > 0:
            pcop = int(min(n_pizze, cop))
            wp = pcop / cop
        else:
            pcop = 0
            pp, rr = max(v_p, 0), max(v_r, 0)
            wp = pp / (pp + rr) if pp + rr > 0 else (1.0 if n_pizze > 0 else 0.0)
        rcop = cop - pcop
        piz = v_p + neutro * wp
        ris = resto - piz
        # eventi a grosso numero (feste): menù della festa, oppure menù fisso nel giorno di una festa
        festa = None
        if festivo or has_menu:
            festa = festa_del_giorno(doc["giorno"]) if has_menu else None
            festa = festa or festa_menu
        if re.match(r"z ?-", cliente, re.I) and not festa_menu:
            festa = None                                  # banchetto privato in un giorno di festa: resta banchetto
        if festa:
            F = out["feste"]
            F["tot"] += resto
            F["coperti"] += cop
            F["conti"] += 1
            F["adulti"] += adulti
            F["bambini"] += bambini
            add("feste", festa, resto, cop)
            fl = feste_lista.setdefault(festa, {"nome": festa, "giorni": set(), "conti": 0, "tot": 0.0, "coperti": 0,
                                                "adulti": 0.0, "bambini": 0.0})
            fl["giorni"].add(doc["giorno"])
            fl["conti"] += 1
            fl["tot"] += resto
            fl["coperti"] += cop
            fl["adulti"] += adulti
            fl["bambini"] += bambini
            continue
        if re.match(r"z ?-", cliente, re.I):          # evento privato: stessa divisione pizzeria/ristorante
            g = _gruppo_evento(cliente)
            add("eventi", g, resto, cop)
            Ev = out["eventi"]
            Ev["tot"] += resto
            Ev["coperti"] += cop
            Ev["conti"] += 1
            Ev["pizzeria"] += piz
            Ev["ristorante"] += ris
            Ev["coperti_pizzeria"] += pcop
            Ev["coperti_ristorante"] += rcop
            Ev["adulti"] += adulti
            Ev["bambini"] += bambini
            eventi_lista.append({
                "iddoc": doc["iddoc"], "num": doc["num"], "giorno": doc["giorno"], "gruppo": g,
                "nome": re.sub(r"^z ?- ?", "", cliente, flags=re.I).strip() or "Evento",
                "tot": round(resto, 2), "pizzeria": round(piz, 2), "ristorante": round(ris, 2),
                "coperti": cop, "coperti_pizzeria": pcop, "coperti_ristorante": rcop,
                "adulti": int(round(adulti)), "bambini": int(round(bambini)), "pizze": int(round(n_pizze)),
                "menu": has_menu, "pagamento": doc["pagamento"]})
            continue
        if re.match(r"asporto", cliente, re.I):     # conto d'asporto: voce a parte
            A = out["asporto"]
            A["tot"] += resto
            A["conti"] += 1
            A["pizze"] += n_pizze
            add("asporto", "Pizze", v_p)
            add("asporto", "Altro (bibite, fritti…)", resto - v_p, 0, 0)
            continue
        if abs(piz) >= 0.005:
            P = out["pizzeria"]
            P["tot"] += piz
            P["coperti"] += pcop
            P["conti"] += 1
            P["pizze"] += n_pizze
            P["proporzione"] += neutro * wp
            add("pizzeria", "Pizze", v_p, pcop)
            add("pizzeria", "Bevande, antipasti e altro (in proporzione)", neutro * wp, 0, 0)
        if abs(ris) >= 0.005:
            R = out["ristorante"]
            R["tot"] += ris
            R["coperti"] += rcop
            R["conti"] += 1
            R["proporzione"] += neutro * (1 - wp)
            add("ristorante", "Menù fisso" if has_menu else "Alla carta", ris, rcop)

    res = {}
    for k, a in out.items():
        a["sub"] = [{"nome": n, "tot": round(v[0], 2), "conti": v[1], "coperti": v[2]} for n, v in a["sub"].items() if abs(v[0]) >= 0.005]
        a["sub"].sort(key=lambda x: -x["tot"])
        for f in ("tot", "proporzione"):
            if f in a:
                a[f] = round(a[f], 2)
        if "pizze" in a:
            a["pizze"] = int(round(a["pizze"]))
        res[k] = a
    for f in ("pizzeria", "ristorante"):
        res["eventi"][f] = round(res["eventi"][f], 2)
    res["eventi"]["adulti"] = int(round(res["eventi"]["adulti"]))
    res["feste"]["adulti"] = int(round(res["feste"]["adulti"]))
    res["feste"]["bambini"] = int(round(res["feste"]["bambini"]))
    ordine = [n for n, _ in FESTA_NOMI]
    res["feste_lista"] = sorted(({**f, "giorni": sorted(f["giorni"]), "tot": round(f["tot"], 2), "adulti": int(round(f["adulti"])),
                                  "bambini": int(round(f["bambini"]))} for f in feste_lista.values()),
                                key=lambda f: f["giorni"][0])
    res["eventi"]["bambini"] = int(round(res["eventi"]["bambini"]))
    res["eventi_lista"] = sorted(eventi_lista, key=lambda e: (e["giorno"], e["num"] or 0), reverse=True)[:500]
    res["camere_lista"] = sorted(({**c, "tot": round(c["tot"], 2), "mezza_pensione": round(c["mezza_pensione"], 2),
                                   "pernottamento": round(c["pernottamento"], 2), "extra": round(c["extra"], 2),
                                   "qta": round(c["qta"], 1)} for c in camere_lista.values()), key=lambda c: -c["tot"])
    res["totale"] = round(sum(res[k]["tot"] for k in out), 2)
    res["totale_conti"] = round(sum(d["tot"] for d in docs.values()), 2)

    # ditte: fatture emesse /A nel periodo e conti di ditte registrati al banco (esclusi dalle vendite)
    fe = db.one(with_(FE) + """
    SELECT count(*) AS n, COALESCE(sum(CASE WHEN tipo = 'Nota di credito' THEN -abs(totale) ELSE totale END), 0)::float8 AS tot,
           count(DISTINCT cliente_key) AS clienti
    FROM fe WHERE datadoc BETWEEN %(dal)s AND %(al)s""", p)
    banco = db.all("""
    SELECT btrim(COALESCE(d.anagr_nome, '')) AS cliente, count(*) AS n, COALESCE(sum(d.totdoc), 0)::float8 AS tot
    FROM easyfatt.tdoctestate d
    WHERE d.tipodoc = 'B' AND d.data BETWEEN %(dal)s AND %(al)s AND """ + DITTA_COND + """
    GROUP BY 1 ORDER BY 3 DESC""", p)
    res["ditte"] = {"fatture_n": fe["n"], "fatture_tot": round(fe["tot"], 2), "clienti": fe["clienti"],
                    "banco_n": sum(b["n"] for b in banco), "banco_tot": round(sum(b["tot"] for b in banco), 2),
                    "banco": banco[:30]}
    return res


def offerti(db, dal, al):
    """Conti chiusi come «OFFERTO»: fuori dall'incasso, contati a parte."""
    r = db.one(with_(DOCS_OFFERTI, sel(), RIGHE, COPERTI) + """
    SELECT count(*) AS conti, COALESCE(sum(tot), 0)::float8 AS tot, COALESCE(sum(c.coperti), 0)::float8 AS coperti
    FROM sel LEFT JOIN cop c USING (iddoc)""", {"dal": dal, "al": al})
    return r


def riduzioni(db, dal, al):
    """Omaggi, sconti e arrotondamenti del periodo.
    - conti «OFFERTO»: fuori dall'incasso. Il valore pagato a prezzo pieno (totale del conto) è un omaggio;
      se una riga negativa abbassa o azzera il conto, la differenza col valore pieno è uno sconto.
    - righe negative (sconto, arrotondamento, importo libero) nei conti normali: arrotondamenti, già tolti dall'incasso."""
    p = {"dal": dal, "al": al}
    off = db.all(with_(DOCS_OFFERTI, sel(), RIGHE, COPERTI) + """
    , l AS (SELECT iddoc, COALESCE(sum(importo) FILTER (WHERE importo > 0), 0) AS lordo FROM righe GROUP BY iddoc)
    SELECT s.iddoc, s.num, s.giorno, s.ts, s.cliente, s.canale, s.servizio, 'Offerto' AS pagamento,
           s.tot, GREATEST(COALESCE(l.lordo, 0), s.tot) AS lordo, COALESCE(c.coperti, 0) AS coperti
    FROM sel s LEFT JOIN l USING (iddoc) LEFT JOIN cop c USING (iddoc) ORDER BY s.giorno DESC, s.ts DESC NULLS LAST""", p)
    arr = db.all(with_(DOCS, sel(), RIGHE) + """
    SELECT giorno, count(*) AS righe, count(DISTINCT iddoc) AS conti, -sum(importo) AS tot
    FROM righe WHERE importo < 0 GROUP BY giorno ORDER BY giorno DESC""", p)
    om = {"conti": 0, "tot": 0.0, "coperti": 0.0}
    sc = {"conti": 0, "tot": 0.0, "coperti": 0.0}
    giorni = {}
    for r in off:
        g = giorni.setdefault(r["giorno"], {"giorno": r["giorno"], "omaggi": 0.0, "sconti": 0.0, "arrotondamenti": 0.0})
        omaggio = max(r["tot"], 0)
        sconto = max(r["lordo"] - r["tot"], 0)
        r["omaggio"], r["sconto"] = round(omaggio, 2), round(sconto, 2)
        if omaggio >= 0.005:
            om["conti"] += 1
            om["tot"] += omaggio
            om["coperti"] += r["coperti"] if sconto < 0.005 else 0
            g["omaggi"] += omaggio
        if sconto >= 0.005:
            sc["conti"] += 1
            sc["tot"] += sconto
            sc["coperti"] += r["coperti"]
            g["sconti"] += sconto
    ar = {"righe": 0, "conti": 0, "tot": 0.0}
    for r in arr:
        ar["righe"] += r["righe"]
        ar["conti"] += r["conti"]
        ar["tot"] += r["tot"]
        g = giorni.setdefault(r["giorno"], {"giorno": r["giorno"], "omaggi": 0.0, "sconti": 0.0, "arrotondamenti": 0.0})
        g["arrotondamenti"] += r["tot"]
    for d in (om, sc, ar):
        d["tot"] = round(d["tot"], 2)
    offerti_tot = {"conti": len(off), "tot": round(sum(r["lordo"] for r in off), 2), "coperti": sum(r["coperti"] for r in off)}
    for g in giorni.values():
        g["offerti"] = round(g["omaggi"] + g["sconti"], 2)
    return {"offerti": offerti_tot, "omaggi": om, "sconti": sc, "arrotondamenti": ar,
            "per_giorno": sorted(giorni.values(), key=lambda x: x["giorno"], reverse=True),
            "conti_offerti": off[:1000]}
