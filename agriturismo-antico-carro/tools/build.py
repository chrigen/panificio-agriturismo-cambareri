import json, os, html
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
OUT = str(HERE.parent / 'site') + '/'
SITE = 'https://www.agriturismoanticocarro.it'   # dominio da confermare
TEL = '+39 338 407 0084'
TEL_HREF = 'tel:+393384070084'
WA = 'https://wa.me/393384070084'
MAPS = 'https://www.google.com/maps/search/?api=1&query=Agriturismo+L%27Antico+Carro+Via+Piani+Corona+4+Barritteri+Seminara'
FB = 'https://www.facebook.com/AgriturismoAnticoCarro'
IG = 'https://www.instagram.com/agriturismoanticocarro/'
ADDR = 'Via Piani Corona 4, 89028 Barritteri di Seminara (RC)'

W = {}
for f in os.listdir(OUT + 'img'):
    if f.endswith('.webp') and f[-9:-5].strip('-').isdigit():
        base, w = f[:-5].rsplit('-', 1)
        W.setdefault(base, []).append(int(w))

def pic(name, alt, sizes='(max-width:860px) 100vw, 50vw', cls='', eager=False):
    ws = sorted(W[name])
    srcset = ', '.join(f'img/{name}-{w}.webp {w}w' for w in ws)
    big = ws[-1]
    from PIL import Image
    im = Image.open(f'{OUT}img/{name}-{big}.webp')
    lazy = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    c = f' class="{cls}"' if cls else ''
    return (f'<img{c} src="img/{name}-{ws[min(1,len(ws)-1)]}.webp" srcset="{srcset}" sizes="{sizes}" '
            f'width="{im.width}" height="{im.height}" alt="{html.escape(alt)}" {lazy}>')

NAV = [('index.html', 'Home'), ('camere.html', 'Camere'), ('ristorante-pizzeria.html', 'Ristorante e pizzeria'),
       ('ricevimenti-eventi.html', 'Ricevimenti'), ('soggiorni-aziende-operai.html', 'Aziende e operai'),
       ('dove-siamo-contatti.html', 'Dove siamo')]

ICON = {
 'plate': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="3.5"/><path d="M2.5 4v6M4 4v16M5.5 4v6M21 4c-1.5 1-2 3-2 6h2v10"/></svg>',
 'fire': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 20h18M5 20v-6a7 7 0 0 1 14 0v6"/><path d="M12 19c-2 0-3-1.3-3-3 0-2 2-3 2-5 1.5 1 4 3 4 5 0 1.7-1 3-3 3z"/></svg>',
 'glass': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 3h5l-.5 6a2 2 0 0 1-4 0zM13 3h5l-.5 6a2 2 0 0 1-4 0zM8.5 11v8M15.5 11v8M6 21h5M13 21h5"/></svg>',
 'bed': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 19V6M2 15h20v4M22 15v-3a3 3 0 0 0-3-3h-8v6M6.5 12.5a2 2 0 1 0 0-.1"/></svg>',
 'van': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 6h12v10H2zM14 9h4l3 3.5V16h-7"/><circle cx="6" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/></svg>',
}
WA_SVG = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 3a13 13 0 0 0-11.2 19.6L3 29l6.6-1.7A13 13 0 1 0 16 3zm0 23.6c-2 0-4-.6-5.7-1.6l-.4-.2-3.9 1 1-3.8-.3-.4A10.6 10.6 0 1 1 16 26.6zm5.8-7.9c-.3-.2-1.9-.9-2.2-1-.3-.1-.5-.2-.7.2l-1 1.2c-.2.2-.4.2-.7.1a8.7 8.7 0 0 1-4.3-3.8c-.3-.6.3-.5.9-1.6.1-.2 0-.4 0-.5l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6a1.2 1.2 0 0 0-.9.4 3.6 3.6 0 0 0-1.1 2.7 6.3 6.3 0 0 0 1.3 3.3 14.3 14.3 0 0 0 5.5 4.9c2 .9 2.8.9 3.9.8.6-.1 1.9-.8 2.2-1.6.3-.8.3-1.4.2-1.6l-.6-.3z"/></svg>'

GRAPH_BASE = {
 '@context': 'https://schema.org',
 '@graph': [
  {'@type': 'WebSite', '@id': SITE + '/#website', 'url': SITE + '/', 'name': "Agriturismo L'Antico Carro", 'inLanguage': 'it-IT'},
  {'@type': ['LodgingBusiness', 'LocalBusiness'], '@id': SITE + '/#agriturismo', 'name': "Agriturismo L'Antico Carro",
   'alternateName': ['Antico Carro', "L'Antico Carro Seminara"],
   'description': "Agriturismo verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2 (Reggio Calabria), con ristorante di cucina tipica calabrese, pizzeria con forno a legna, sala ricevimenti e 8 camere climatizzate con colazione inclusa. Soggiorni per aziende e squadre di lavoro con mezza pensione o pensione completa.",
   'url': SITE + '/', 'telephone': TEL, 'image': [SITE + '/img/og-antico-carro.jpg', SITE + '/img/panorama-agriturismo-antico-carro-seminara-2400.webp'],
   'logo': SITE + '/img/logo-antico-carro.png',
   'address': {'@type': 'PostalAddress', 'streetAddress': 'Via Piani Corona 4', 'addressLocality': 'Barritteri, Seminara', 'postalCode': '89028', 'addressRegion': 'RC', 'addressCountry': 'IT'},
   'numberOfRooms': 8, 'priceRange': '€€', 'starRating': {'@type': 'Rating', 'ratingValue': '3'},
   'amenityFeature': [{'@type': 'LocationFeatureSpecification', 'name': n, 'value': True} for n in
      ['Aria condizionata in camera', 'Wi-Fi gratuito', 'Parcheggio gratuito', 'Ampio piazzale per furgoni e mezzi da lavoro', 'Colazione inclusa', 'Ristorante', 'Pizzeria con forno a legna', 'Sala ricevimenti', 'Giardino', 'Terrazza', 'Area giochi per bambini', 'Mezza pensione e pensione completa']],
   'areaServed': ['Seminara', 'Palmi', 'Monte Sant\'Elia', 'Bagnara Calabra', 'Bagnara Calabra', 'Scilla', 'Gioia Tauro', 'Piana di Gioia Tauro', 'Reggio Calabria'],
   'sameAs': [FB, IG]},
  {'@type': 'Restaurant', '@id': SITE + '/#ristorante', 'name': "Ristorante Pizzeria L'Antico Carro", 'url': SITE + '/ristorante-pizzeria.html',
   'servesCuisine': ['Cucina tipica calabrese', 'Pizza cotta nel forno a legna'], 'acceptsReservations': True, 'telephone': TEL,
   'address': {'@type': 'PostalAddress', 'streetAddress': 'Via Piani Corona 4', 'addressLocality': 'Barritteri, Seminara', 'postalCode': '89028', 'addressRegion': 'RC', 'addressCountry': 'IT'},
   'containedInPlace': {'@id': SITE + '/#agriturismo'}},
 ]}

def page(fn, title, desc, h1, sub, hero, hero_alt, body, faq=None, crumbs=True):
    g = json.loads(json.dumps(GRAPH_BASE))
    g['@graph'].append({'@type': 'WebPage', '@id': f'{SITE}/{fn}#pagina', 'url': f'{SITE}/{"" if fn=="index.html" else fn}', 'name': title, 'description': desc,
        'isPartOf': {'@id': SITE + '/#website'}, 'about': {'@id': SITE + '/#agriturismo'}, 'inLanguage': 'it-IT'})
    if crumbs and fn != 'index.html':
        name = dict(NAV)[fn]
        g['@graph'].append({'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': name, 'item': f'{SITE}/{fn}'}]})
    faq_html = ''
    if faq:
        g['@graph'].append({'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq]})
        faq_html = ('<section class="band wash"><div class="wrap faq"><h2>Domande frequenti</h2>' +
                    ''.join(f'<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>' for q, a in faq) +
                    '</div></section>')
    nav = ''.join(f'<a href="{h}"{" aria-current=\"page\"" if h==fn else ""}>{t}</a>' for h, t in NAV)
    canon = SITE + '/' + ('' if fn == 'index.html' else fn)
    hero_cls = 'hero' if fn == 'index.html' else 'hero sub'
    doc = f'''<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canon}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="Agriturismo L'Antico Carro">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{SITE}/img/og-antico-carro.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="geo.region" content="IT-RC"><meta name="geo.placename" content="Barritteri, Seminara">
<meta name="theme-color" content="#e6dcc6">
<meta name="color-scheme" content="light only">
<link rel="icon" type="image/png" href="img/favicon.png">
<link rel="apple-touch-icon" href="img/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&family=Marcellus&display=swap">
<link rel="stylesheet" href="style.css?v=4">
<script type="application/ld+json">{json.dumps(g, ensure_ascii=False)}</script>
</head>
<body>
<header class="top"><div class="in">
<a class="brand" href="index.html"><img src="img/logo-antico-carro.webp" width="56" height="56" alt="Logo Agriturismo L'Antico Carro"><span><b>L'Antico Carro</b><small>Agriturismo · Seminara</small></span></a>
<button class="menu" id="menuBtn" aria-expanded="false" aria-controls="nav">Menu</button>
<nav class="nav" id="nav" aria-label="Menu principale">{nav}</nav>
<a class="btn gold call" href="{TEL_HREF}">Chiama {TEL[4:]}</a>
</div></header>
<main>
<section class="{hero_cls}">
<picture>{pic(hero, hero_alt, '100vw', eager=True)}</picture>
<div class="wrap"><h1>{h1}</h1><p>{sub}</p>
<div class="row"><a class="btn gold" href="{WA}">Scrivici su WhatsApp</a><a class="btn ghost" href="{TEL_HREF}">Chiama <span class="nowrap">{TEL[4:]}</span></a></div></div>
</section>
{body}
{faq_html}
</main>
<footer class="foot band"><div class="wrap">
<div><img src="img/logo-antico-carro.webp" width="96" height="96" alt="" loading="lazy">
<p><b>Agriturismo L'Antico Carro</b><br>Ristorante · Pizzeria · Sala ricevimenti · Camere</p></div>
<div><h3>Contatti</h3><ul><li>{ADDR}</li><li>Telefono e WhatsApp: <a href="{TEL_HREF}" class="nowrap">{TEL}</a></li><li><a href="{MAPS}">Indicazioni su Google Maps</a></li></ul></div>
<div><h3>Seguici</h3><ul><li><a href="{FB}">Facebook</a></li><li><a href="{IG}">Instagram</a></li></ul>
<h3 style="margin-top:18px">Pagine</h3><ul>{''.join(f'<li><a href="{h}">{t}</a></li>' for h,t in NAV[1:])}</ul></div>
</div><div class="wrap legal">© Agriturismo L'Antico Carro · Verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2</div></footer>
<a class="wa" href="{WA}" aria-label="Scrivici su WhatsApp">{WA_SVG}</a>
<script src="app.js" defer></script>
</body>
</html>
'''
    open(OUT + fn, 'w').write(doc)
    return canon

exec(open(HERE / 'pages.py').read())
