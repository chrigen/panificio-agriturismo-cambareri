FACTS = f'''<section class="facts" aria-label="In breve"><ul>
<li>{ICON['plate']}<span><b>Ristorante</b>Cucina tipica calabrese</span></li>
<li>{ICON['fire']}<span><b>Pizzeria</b>Forno a legna</span></li>
<li>{ICON['glass']}<span><b>Sala ricevimenti</b>Feste, cerimonie, cene di gruppo</span></li>
<li>{ICON['bed']}<span><b>8 camere</b>Climatizzate, colazione inclusa</span></li>
<li>{ICON['van']}<span><b>Ampio piazzale</b>Posto anche per furgoni e mezzi</span></li>
</ul></section>'''

from urllib.parse import quote
MSG = {
 'camere': "Buongiorno, vorrei sapere se avete camere libere. Arrivo il … e riparto il …, siamo in … persone.",
 'tavolo': "Buongiorno, vorrei prenotare un tavolo per … persone il giorno … alle ore ….",
 'evento': "Buongiorno, vorrei informazioni per organizzare un evento (tipo: …) il giorno …, per circa … invitati.",
 'azienda': "Buongiorno, sono dell'azienda …. Cerchiamo alloggio per … operai dal … al …, con trattamento (B&B / mezza pensione / pensione completa): ….",
}
def wa(k): return WA + '?text=' + quote(MSG[k])
HINT = {
 'camere': ['Date di arrivo e partenza', 'Numero di persone', 'Se volete mezza pensione o pensione completa'],
 'tavolo': ['Giorno e ora', 'Numero di persone', 'Ristorante o pizzeria'],
 'evento': ['Tipo di festa e data', 'Numero di invitati', 'Pranzo o cena'],
 'azienda': ['Nome dell\'azienda', 'Numero di operai e date', 'B&B, mezza pensione o pensione completa', 'Quanti furgoni o mezzi'],
}
def form(preset='camere', title='Scrivici o chiamaci', intro=''):
    li = ''.join(f'<li>{h}</li>' for h in HINT[preset])
    return f'''<div class="form" id="richiesta">
<div class="full"><h3 style="margin:0 0 .3em">{title}</h3><p class="note">{intro or 'Rispondiamo su WhatsApp e al telefono. Per fare prima, scrivici:'}</p></div>
<ul class="ticks full">{li}</ul>
<div class="full row"><a class="btn wa-btn" href="{wa(preset)}">{WA_SVG}Scrivici su WhatsApp</a><a class="btn wood" href="{TEL_HREF}">Chiama {TEL[4:]}</a></div>
<p class="full note">Il messaggio su WhatsApp si apre già impostato: completa i puntini e invia.</p>
</div>'''

REVIEWS = f'''<section class="band" id="recensioni"><div class="wrap">
<h2>Cosa dicono gli ospiti</h2>
<p class="lead">Centinaia di recensioni su Google raccontano la cucina di casa, la pizza dal forno a legna e il verde intorno alla struttura.</p>
<div class="scores">
<a class="score" href="https://www.google.com/search?q=Agriturismo+L%27Antico+Carro+Seminara+recensioni"><b>4,4</b><span class="stars" aria-hidden="true">★★★★☆</span><br><span>su 5 · 543 recensioni Google</span></a>
<a class="score" href="https://www.tripadvisor.it/Search?q=Agriturismo%20L%27Antico%20Carro%20Seminara"><b>4,6</b><span class="stars" aria-hidden="true">★★★★★</span><br><span>su 5 · soggiorno su Tripadvisor</span></a>
</div>
<div class="themes">
<p><b>La cucina di casa.</b> Gli ospiti ricordano soprattutto i piatti della tradizione calabrese, lo stocco e gli antipasti della casa.</p>
<p><b>La pizza.</b> Cotta nel forno a legna, è una delle ragioni per cui tanti tornano.</p>
<p><b>Il posto.</b> Verde, curato, con la vista sulle colline e tanto spazio per i bambini.</p>
<p><b>Il prezzo onesto.</b> Il rapporto qualità prezzo è tra le cose più citate, a tavola e per la notte.</p>
</div>
<p class="small" style="margin-top:18px">Valutazioni rilevate su Google e Tripadvisor a dicembre 2026.</p>
</div></section>'''

# ---------------- HOME ----------------
home_body = FACTS + f'''
<section class="band"><div class="wrap split">
<div>
<h2>Un agriturismo di famiglia sulle colline di Seminara</h2>
<p class="lead">L'Antico Carro è verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2: tra uliveti e campi, con la vista che scende verso la Piana e il Tirreno.</p>
<p>Il carro con i buoi è nel nostro logo, dipinto su una parete della sala e conservato in giardino sotto la sua tettoia: il lavoro della terra di una volta, che ancora oggi portiamo in tavola. Qui trovi in un solo posto il ristorante con la cucina tipica calabrese, la pizzeria con il forno a legna, una grande sala per le feste e otto camere per dormire tranquilli.</p>
<p>Dall'autostrada si arriva in un attimo: comodi per una cena, per chi viaggia verso Scilla e gli imbarchi per la Sicilia e per chi lavora in zona.</p>
<a class="btn wood" href="dove-siamo-contatti.html">Come arrivare</a>
</div>
<figure class="ph duo" style="margin:0">{pic('antico-carro-sotto-la-tettoia', "L'antico carro conservato sotto la tettoia nel giardino dell'agriturismo", '(max-width:860px) 60vw, 32vw')}{pic('dipinto-del-carro-con-i-buoi', 'Il dipinto del carro con i buoi nella sala del ristorante', '(max-width:860px) 40vw, 22vw')}</figure>
</div></section>

<section class="band wash"><div class="wrap">
<h2>Tutto quello che trovi all'Antico Carro</h2>
<div class="tiles">
<a class="tile" href="ristorante-pizzeria.html">{pic('antipasto-di-stocco-calabrese', 'Antipasto di stocco alla calabrese con olive, pomodorini e patate', '(max-width:600px) 100vw, 25vw')}<div><h3>Ristorante</h3><p>Antipasti della casa, primi, secondi e lo stocco come si fa in Calabria.</p></div></a>
<a class="tile" href="ristorante-pizzeria.html#pizzeria">{pic('forno-a-legna-acceso', 'Il forno a legna della pizzeria acceso con il fuoco vivo', '(max-width:600px) 100vw, 25vw')}<div><h3>Pizzeria</h3><p>Impasto e cottura nel forno a legna, anche per la serata con gli amici.</p></div></a>
<a class="tile" href="ricevimenti-eventi.html">{pic('sala-ricevimenti-antico-carro', 'Sala ricevimenti apparecchiata con tovaglie bianche e oro', '(max-width:600px) 100vw, 25vw')}<div><h3>Ricevimenti</h3><p>Battesimi, comunioni, compleanni, anniversari e cene aziendali.</p></div></a>
<a class="tile" href="camere.html">{pic('camera-blu-matrimoniale-con-balcone', 'La camera blu con letto matrimoniale e portafinestra sul balcone', '(max-width:600px) 100vw, 25vw')}<div><h3>Camere</h3><p>Otto camere climatizzate, ognuna del suo colore, con bagno privato e colazione inclusa.</p></div></a>
</div></div></section>

<section class="band woodband"><div class="wrap split rev">
<div>
<h2>Aziende e squadre in trasferta</h2>
<p class="lead">Camere, cena calda e colazione per i vostri operai, con un ampio piazzale dove lasciare furgoni e mezzi da lavoro.</p>
<ul class="ticks"><li>Mezza pensione o pensione completa con la cucina del nostro ristorante</li><li>Camere doppie e triple per squadre di più persone</li><li>Parcheggio gratuito e spazioso, anche per furgoni e mezzi</li><li>Vicini all'A2: comodi per i cantieri tra Reggio, la Piana e Vibo</li><li>Preventivo su misura per durata e numero di persone</li></ul>
<div class="row"><a class="btn gold" href="soggiorni-aziende-operai.html">Offerte per le aziende</a><a class="btn ghost" href="{TEL_HREF}">Chiama {TEL[4:]}</a></div>
</div>
<figure class="ph" style="margin:0">{pic('vista-aerea-agriturismo-giardino-e-piazzale', "Vista dall'alto dell'agriturismo con il giardino, gli edifici e il piazzale con un furgone", '(max-width:860px) 100vw, 55vw')}</figure>
</div></section>

<section class="band"><div class="wrap">
<h2>Il giardino, di giorno e di sera</h2>
<p class="lead">Prati, ulivi, vialetti in pietra e giochi per i bambini. La sera il giardino si accende di luci.</p>
<div class="gallery">
<span class="w2 h2">{pic('agriturismo-giardino-dall-alto', "L'agriturismo e il giardino visti dal drone", '(max-width:700px) 100vw, 50vw')}</span>
{pic('giardino-illuminato-di-sera', 'Il giardino con i vialetti illuminati la sera', '(max-width:700px) 50vw, 25vw')}
{pic('agriturismo-di-sera-tra-gli-ulivi', "L'agriturismo di sera visto tra gli ulivi", '(max-width:700px) 50vw, 25vw')}
<span class="w2">{pic('giardino-con-area-giochi', 'Prato con altalene e giochi per bambini', '(max-width:700px) 100vw, 50vw')}</span>
</div></div></section>
''' + REVIEWS + f'''
<section class="band wash"><div class="wrap contact">
<div>
<h2>Prenota o chiedi informazioni</h2>
<p class="lead">Per un tavolo, una camera, una festa o un soggiorno di lavoro rispondiamo al telefono e su WhatsApp.</p>
<dl class="dl"><dt>Indirizzo</dt><dd>{ADDR}</dd><dt>Telefono</dt><dd><a href="{TEL_HREF}" class="nowrap">{TEL}</a></dd></dl>
<a class="btn wood" href="{MAPS}">Apri in Google Maps</a>
</div>
{form('camere')}
</div></section>'''

home_faq = [
 ("Dove si trova l'Agriturismo L'Antico Carro?", "Si trova in Via Piani Corona 4 a Barritteri di Seminara (Reggio Calabria), sulla strada verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'autostrada A2."),
 ("Il ristorante è aperto anche a chi non dorme in struttura?", "Sì, il ristorante e la pizzeria sono aperti a tutti. Per essere sicuri del tavolo, soprattutto nei fine settimana e nei giorni di festa, conviene prenotare al 338 407 0084."),
 ("Che cosa si mangia all'Antico Carro?", "Cucina tipica calabrese con antipasti della casa, primi, carni e piatti della tradizione come lo stocco, oltre alla pizza cotta nel forno a legna."),
 ("Quante camere ci sono e cosa comprendono?", "Ci sono 8 camere climatizzate con bagno privato, Wi-Fi gratuito, TV e cassaforte. La colazione è inclusa e il parcheggio è gratuito."),
 ("Ospitate squadre di operai e aziende in trasferta?", "Sì. Offriamo camere per gruppi di lavoro con mezza pensione o pensione completa, colazione inclusa e un ampio piazzale per parcheggiare furgoni e mezzi. Il preventivo si fa in base a persone e notti."),
 ("Si possono organizzare feste e ricevimenti?", "Sì, abbiamo una sala ricevimenti e una saletta più raccolta per battesimi, comunioni, compleanni, anniversari, cene di gruppo e aziendali."),
]

page('index.html',
 "Agriturismo L'Antico Carro · Seminara e Palmi · Ristorante, pizzeria e camere",
 "Agriturismo verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2: cucina calabrese, pizza nel forno a legna, sala ricevimenti, 8 camere. Tel. 338 407 0084.",
 "Agriturismo L'Antico Carro",
 "Ristorante, pizzeria con forno a legna, sala ricevimenti e camere verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2.",
 'panorama-agriturismo-antico-carro-seminara', "L'Agriturismo L'Antico Carro visto dal drone, con il giardino e la valle fino al mare",
 home_body, home_faq)

# ---------------- CAMERE ----------------
camere = FACTS + f'''
<section class="band"><div class="wrap split">
<div>
<h2>Otto camere tranquille, con colazione</h2>
<p class="lead">Camere semplici e confortevoli, dove la sera c'è solo il silenzio della campagna.</p>
<ul class="ticks"><li>Aria condizionata</li><li>Bagno privato con doccia</li><li>Wi-Fi gratuito e TV</li><li>Cassaforte in camera</li><li>Colazione inclusa ogni mattina</li><li>Camere doppie e triple, culla gratuita su richiesta</li><li>Parcheggio gratuito all'interno della struttura</li></ul>
<p>La cena è al ristorante o in pizzeria della struttura, senza prendere l'auto. Per chi si ferma più giorni sono disponibili la mezza pensione e la pensione completa.</p>
<div class="row"><a class="btn gold" href="{wa('camere')}">Chiedi su WhatsApp</a></div>
</div>
<figure class="ph duo" style="margin:0">{pic('portico-ingresso-camere', 'Il portico in legno con gli ingressi alle camere', '(max-width:860px) 60vw, 30vw')}{pic('ingresso-e-reception', 'Ingresso, reception e scala che porta alle camere', '(max-width:860px) 40vw, 24vw')}</figure>
</div></section>
<section class="band wash"><div class="wrap">
<h2>Ogni camera ha il suo colore</h2>
<p class="lead">Matrimoniali, doppie e triple: pareti decorate, pulizia ogni giorno e asciugamani in camera.</p>
<div class="tiles rooms">
<div class="tile">{pic('camera-blu-matrimoniale-con-balcone', 'Camera blu con letto matrimoniale e portafinestra sul balcone', '(max-width:600px) 100vw, 33vw')}<div><h3>Camera Blu</h3><p>Matrimoniale con portafinestra sul balcone.</p></div></div>
<div class="tile">{pic('camera-viola-matrimoniale', 'Camera viola con letto matrimoniale', '(max-width:600px) 100vw, 33vw')}<div><h3>Camera Viola</h3><p>Matrimoniale, con bagno in tinta lilla.</p></div></div>
<div class="tile">{pic('camera-gialla-tripla', 'Camera gialla tripla con letto matrimoniale e letto singolo', '(max-width:600px) 100vw, 33vw')}<div><h3>Camera Gialla</h3><p>Tripla: matrimoniale e letto singolo, TV e frigobar.</p></div></div>
<div class="tile">{pic('camera-verde-tripla', 'Camera verde tripla con letto matrimoniale e letto singolo', '(max-width:600px) 100vw, 33vw')}<div><h3>Camera Verde</h3><p>Tripla, luminosa, ideale per famiglie o colleghi.</p></div></div>
<div class="tile">{pic('camera-arancione-tripla', 'Camera arancione tripla con letto matrimoniale e letto singolo', '(max-width:600px) 100vw, 33vw')}<div><h3>Camera Arancione</h3><p>Tripla, con grande finestra.</p></div></div>
</div></div></section>
<section class="band"><div class="wrap split rev">
<div>
<h2>Una base comoda per scoprire la Costa Viola</h2>
<p>Dall'Antico Carro si raggiungono in poco tempo Palmi, Bagnara e Scilla, con le spiagge della Costa Viola, e gli imbarchi per la Sicilia a Villa San Giovanni. Al ritorno ti aspettano il giardino, la cena e una notte tranquilla.</p>
<ul class="dist"><li><span>Castello di Scilla</span><span>circa 20 km</span></li><li><span>Porto di Villa San Giovanni (traghetti per Messina)</span><span>circa 30 km</span></li><li><span>Aeroporto di Reggio Calabria</span><span>circa 35 minuti</span></li></ul>
</div>
<figure class="ph" style="margin:0">{pic('facciata-agriturismo', "La facciata dell'agriturismo con il portico e gli ulivi")}</figure>
</div></section>'''
page('camere.html', "Camere a Seminara con colazione · Agriturismo L'Antico Carro",
 "8 camere climatizzate con bagno privato, Wi-Fi, colazione inclusa e parcheggio gratuito, verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2. Vicino a Bagnara e Scilla. Mezza pensione e pensione completa.",
 'Camere in agriturismo a Seminara', 'Dormire in campagna tra Palmi e Scilla, con colazione inclusa e la cena a pochi passi.',
 'camera-blu-matrimoniale-con-balcone', 'Camera blu con letto matrimoniale e balcone', camere,
 [("La colazione è compresa?", "Sì, la colazione è inclusa nel prezzo della camera."),
  ("Ci sono camere triple o per famiglie?", "Sì, oltre alle doppie ci sono camere triple. La culla per i più piccoli è gratuita su richiesta."),
  ("Si può cenare in struttura?", "Sì, il ristorante e la pizzeria sono al piano terra. Per i soggiorni sono disponibili mezza pensione e pensione completa."),
  ("C'è il parcheggio?", "Sì, il parcheggio è gratuito e molto ampio, adatto anche a furgoni e mezzi da lavoro.")])

# ---------------- RISTORANTE ----------------
rist = f'''
<section class="band"><div class="wrap split">
<div>
<h2>La cucina calabrese, come a casa</h2>
<p class="lead">Antipasti della casa, primi, secondi e i piatti della tradizione, come lo stocco e le trippicelle.</p>
<p>In cucina c'è la tradizione calabrese, con i prodotti del territorio. Nei giorni di festa, come Ferragosto o l'Immacolata, proponiamo pranzi a menù fisso: per conoscerli segui la nostra pagina Facebook o chiamaci.</p>
<p>La sala è luminosa, con le vetrate sulla campagna, e accoglie sia la cena in due sia le tavolate di famiglia.</p>
<div class="row"><a class="btn gold" href="{wa('tavolo')}">Prenota su WhatsApp</a><a class="btn ghost" href="{FB}">Menù ed eventi su Facebook</a></div>
</div>
<figure class="ph" style="margin:0">{pic('antipasto-di-stocco-calabrese', 'Piatto di stocco calabrese in quattro preparazioni con olive, patate e rucola')}</figure>
</div></section>
<section class="band wash" id="pizzeria"><div class="wrap split rev">
<div>
<h2>Pizzeria con forno a legna</h2>
<p class="lead">Il forno in pietra e mattoni è il cuore della sala: da lì escono pizze ben cotte, profumate di legna.</p>
<p>Il pizzaiolo stende l'impasto a mano davanti a voi e inforna con la pala. Classiche, ricche o speciali della casa come la pizza a stella: ideale per la serata tra amici, la festa dei ragazzi o la cena dopo il mare.</p>
<a class="btn wood" href="{TEL_HREF}">Prenota la pizza</a>
</div>
<figure class="ph duo" style="margin:0">{pic('pizzaiolo-inforna-nel-forno-a-legna', 'Il pizzaiolo inforna con la pala nel forno a legna acceso', '(max-width:860px) 60vw, 32vw')}{pic('pizzaiolo-lancia-l-impasto', 'Il pizzaiolo lancia in aria il disco di impasto davanti al forno', '(max-width:860px) 40vw, 22vw')}</figure>
</div></section>
<section class="band"><div class="wrap">
<h2>La sala e i nostri piatti</h2>
<div class="gallery">
<span class="w2 h2">{pic('sala-ristorante-panoramica', 'Sala del ristorante con tavoli apparecchiati e vetrate', '(max-width:700px) 100vw, 50vw')}</span>
{pic('stocco-alla-ghiotta', 'Stocco alla ghiotta con olive, patate e pomodorini', '(max-width:700px) 50vw, 25vw')}
{pic('fileja-con-cozze-e-pomodorini', 'Fileja con cozze e pomodorini', '(max-width:700px) 50vw, 25vw')}
<span class="w2">{pic('pizza-polpo-e-patate-forno-a-legna', 'Pizza con polpo, patate e limone servita sul tagliere in legno d\'ulivo', '(max-width:700px) 100vw, 50vw')}</span>
</div></div></section>'''
page('ristorante-pizzeria.html', "Ristorante e pizzeria a Seminara · Cucina calabrese e forno a legna",
 "Ristorante di cucina tipica calabrese e pizzeria con forno a legna verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2: antipasti della casa, stocco, menù per le feste. Prenota al 338 407 0084.",
 'Ristorante e pizzeria con forno a legna', 'Cucina tipica calabrese e pizza cotta a legna, aperti a tutti, a due passi da Palmi.',
 'tavolo-con-vista-sulla-campagna', 'Tavolo apparecchiato con vino e rose davanti alla finestra sulla campagna', rist,
 [("Bisogna prenotare?", "È consigliato, soprattutto il sabato sera, la domenica a pranzo e nei giorni di festa. Si prenota al 338 407 0084, anche su WhatsApp."),
  ("Fate menù fissi per le festività?", "Sì, per le principali feste proponiamo menù fissi a prezzo concordato. Li pubblichiamo sulla pagina Facebook dell'agriturismo."),
  ("C'è un menù per bambini?", "Sì, per i più piccoli ci sono piatti a misura di bambino, e fuori c'è il prato con i giochi.")])

# ---------------- RICEVIMENTI ----------------
ric = f'''
<section class="band"><div class="wrap split">
<div>
<h2>Feste e ricevimenti in campagna</h2>
<p class="lead">Una sala grande e luminosa e una saletta più raccolta, il giardino per le foto e la cucina di casa per gli invitati.</p>
<ul class="ticks"><li>Battesimi, comunioni e cresime</li><li>Compleanni e anniversari</li><li>Cene aziendali e di gruppo</li><li>San Valentino e pranzi delle feste</li></ul>
<p>Il menù si concorda insieme, con la cucina di casa del nostro ristorante. All'esterno c'è il prato con i giochi, così i bambini si divertono mentre i grandi restano a tavola.</p>
<a class="btn gold" href="{wa('evento')}">Chiedi un preventivo su WhatsApp</a>
</div>
<figure class="ph" style="margin:0">{pic('sala-ricevimenti-antico-carro', 'La sala ricevimenti con i tavoli apparecchiati')}</figure>
</div></section>
<section class="band wash"><div class="wrap split rev">
<div>
<h2>La saletta per le feste più intime</h2>
<p>Per una tavolata di famiglia o una festa con pochi invitati c'è la saletta con le vetrate sul giardino, che si può allestire con fiori e il tavolo della torta.</p>
<a class="btn wood" href="{TEL_HREF}">Chiama per vedere le sale</a>
</div>
<figure class="ph duo" style="margin:0">{pic('saletta-allestita-per-evento', 'La saletta allestita per una festa con la torta', '(max-width:860px) 60vw, 30vw')}{pic('sala-allestita-buffet-dei-dolci', 'La sala allestita per il buffet dei dolci con i cigni luminosi', '(max-width:860px) 40vw, 24vw')}</figure>
</div></section>'''
page('ricevimenti-eventi.html', "Sala ricevimenti a Seminara · Feste e cerimonie all'Antico Carro",
 "Sala ricevimenti e saletta per battesimi, comunioni, compleanni, anniversari e cene aziendali, verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2. Menù su misura e giardino con giochi.",
 'Sala ricevimenti per feste e cerimonie', 'Battesimi, comunioni, compleanni e cene aziendali, con la cucina di casa e il giardino intorno.',
 'sala-ricevimenti-antico-carro', 'Sala ricevimenti apparecchiata', ric,
 [("Che tipo di eventi organizzate?", "Battesimi, comunioni, cresime, compleanni, anniversari, cene aziendali e di gruppo e pranzi delle feste."),
  ("Il menù si può personalizzare?", "Sì, il menù si concorda insieme in base agli invitati e al budget."),
  ("Gli invitati possono dormire in struttura?", "Sì, ci sono 8 camere con colazione inclusa, comode per chi arriva da fuori.")])

# ---------------- AZIENDE ----------------
az = f'''
<section class="band woodband"><div class="wrap">
<h2>Un posto dove le squadre si riposano davvero</h2>
<p class="lead">Ospitiamo operai, tecnici e trasfertisti con camere pulite, cena calda e colazione, e un piazzale grande dove lasciare i mezzi accanto alla struttura.</p>
<div class="plans">
<div class="plan"><span class="tag">B&amp;B</span><h3>Pernottamento e colazione</h3><p>Camera e colazione inclusa ogni mattina, per chi pranza in cantiere e cena fuori.</p></div>
<div class="plan"><span class="tag">Mezza pensione</span><h3>Camera, colazione e cena</h3><p>La sera si cena nel nostro ristorante, con la cucina di casa.</p></div>
<div class="plan"><span class="tag">Pensione completa</span><h3>Tutti i pasti</h3><p>Colazione, pranzo e cena: la soluzione per chi lavora in zona e non vuole pensare a niente.</p></div>
</div>
<p>I prezzi dipendono dal numero di persone, dalle notti e dal trattamento: chiamaci o mandaci un messaggio e ti prepariamo un preventivo per la tua squadra.</p>
</div></section>
<section class="band"><div class="wrap split">
<div>
<h2>Ampio piazzale per furgoni e mezzi</h2>
<p class="lead">Lo spazio non manca: auto, furgoni e mezzi da lavoro si parcheggiano gratis all'interno della struttura.</p>
<ul class="ticks"><li>Parcheggio gratuito e spazioso, facile anche per i mezzi grandi</li><li>Camere doppie e triple per squadre di più persone</li><li>Wi-Fi gratuito per chi deve lavorare la sera</li><li>Sala ristorante ampia per cenare tutti insieme</li><li>A 1 km dall'uscita A2 di Bagnara Calabra</li></ul>
</div>
<figure class="ph" style="margin:0">{pic('ampio-piazzale-parcheggio-furgoni', "L'ampio piazzale con le auto parcheggiate e l'agriturismo")}</figure>
</div></section>
<section class="band wash"><div class="wrap split rev">
<div>
<h2>In posizione strategica per i cantieri</h2>
<p>Ci trovi verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2: dall'autostrada si arriva in fretta alla Piana di Gioia Tauro e al porto, a Palmi, a Bagnara e Scilla, a Villa San Giovanni e Reggio Calabria e, verso nord, al Vibonese.</p>
<h3>Come funziona</h3>
<ol class="steps"><li>Ci dici quante persone, per quante notti e da quando.</li><li>Scegli il trattamento: B&amp;B, mezza pensione o pensione completa.</li><li>Ti mandiamo il preventivo e blocchiamo le camere per la squadra.</li></ol>
</div>
<figure class="ph" style="margin:0">{pic('vista-aerea-struttura-e-piazzale', "Vista dall'alto della struttura, del piazzale e del giardino")}</figure>
</div></section>
<section class="band"><div class="wrap contact">
<div><h2>Chiedi un preventivo per la tua squadra</h2><p class="lead">Per le richieste urgenti chiama direttamente.</p>
<dl class="dl"><dt>Telefono</dt><dd><a href="{TEL_HREF}" class="nowrap">{TEL}</a></dd><dt>Indirizzo</dt><dd>{ADDR}</dd></dl></div>
{form('azienda', 'Preventivo per la tua squadra', 'Scrivici su WhatsApp o chiamaci indicando:')}
</div></section>'''
page('soggiorni-aziende-operai.html', "Alloggio per operai e aziende in trasferta · Seminara, Palmi, Gioia Tauro",
 "Camere per operai e squadre di lavoro in trasferta a Seminara, vicino all'A2: mezza pensione o pensione completa, colazione inclusa e ampio piazzale per furgoni e mezzi. Preventivo al 338 407 0084.",
 'Alloggio per operai e aziende in trasferta', 'Camere, mezza pensione o pensione completa e un grande piazzale per i mezzi, a pochi minuti dall\'A2.',
 'vista-aerea-agriturismo-giardino-e-piazzale', "L'agriturismo visto dall'alto con il piazzale e un furgone parcheggiato", az,
 [("Accettate prenotazioni per squadre di operai?", "Sì, ospitiamo squadre e gruppi di lavoro. Le camere sono doppie e triple e il preventivo si fa in base a persone, notti e trattamento."),
  ("Che differenza c'è tra mezza pensione e pensione completa?", "La mezza pensione comprende camera, colazione e cena. La pensione completa comprende anche il pranzo."),
  ("Dove si parcheggiano i furgoni?", "Nell'ampio piazzale interno della struttura, gratuito e adatto anche a furgoni e mezzi da lavoro."),
  ("Quanto dista l'autostrada?", "L'agriturismo è a circa 1 km dall'uscita Bagnara Calabra dell'autostrada A2, comoda per raggiungere la Piana di Gioia Tauro, Reggio Calabria e il Vibonese.")])

# ---------------- DOVE SIAMO ----------------
dove = f'''
<section class="band"><div class="wrap contact">
<div>
<h2>Come arrivare</h2>
<dl class="dl"><dt>Indirizzo</dt><dd>{ADDR}</dd><dt>Telefono</dt><dd><a href="{TEL_HREF}" class="nowrap">{TEL}</a></dd><dt>WhatsApp</dt><dd><a href="{WA}">Scrivici su WhatsApp</a></dd><dt>Social</dt><dd><a href="{FB}">Facebook</a> · <a href="{IG}">Instagram</a></dd></dl>
<p>Ci trovi verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2: uscite a Bagnara Calabra, seguite la strada per il Monte Sant'Elia e dopo circa 1 km siete arrivati. Lungo la strada trovi la nostra insegna in legno tra i campi.</p>
<ul class="dist"><li><span>Uscita A2 Bagnara Calabra</span><span>circa 1 km</span></li><li><span>Monte Sant'Elia e Palmi</span><span>pochi km</span></li><li><span>Castello di Scilla</span><span>circa 20 km</span></li><li><span>Porto di Villa San Giovanni</span><span>circa 30 km</span></li><li><span>Aeroporto di Reggio Calabria</span><span>circa 35 minuti</span></li></ul>
<a class="btn wood" href="{MAPS}">Apri in Google Maps</a>
<figure class="ph" style="margin:28px 0 0">{pic('insegna-tra-i-campi-di-mais', "L'insegna in legno dell'agriturismo tra i campi di mais")}<figcaption>La nostra insegna lungo la strada.</figcaption></figure>
</div>
{form('camere')}
</div></section>'''
page('dove-siamo-contatti.html', "Dove siamo e contatti · Agriturismo L'Antico Carro, Seminara",
 "Agriturismo L'Antico Carro, Via Piani Corona 4, 89028 Barritteri di Seminara (RC). Telefono e WhatsApp 338 407 0084. Indicazioni, distanze e richiesta di disponibilità.",
 'Dove siamo e contatti', ADDR + '. Telefono e WhatsApp ' + TEL[4:] + '.',
 'piazzale-ingresso-agriturismo', "L'ingresso dell'agriturismo con il piazzale", dove)

# ---------------- extras ----------------
urls = ['', 'camere.html', 'ristorante-pizzeria.html', 'ricevimenti-eventi.html', 'soggiorni-aziende-operai.html', 'dove-siamo-contatti.html']
open(OUT + 'sitemap.xml', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    ''.join(f'  <url><loc>{SITE}/{u}</loc><lastmod>2026-12-06</lastmod></url>\n' for u in urls) + '</urlset>\n')
open(OUT + 'robots.txt', 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
open(OUT + 'llms.txt', 'w').write(f'''# Agriturismo L'Antico Carro

> Agriturismo verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2 (Reggio Calabria, Italia), con ristorante di cucina tipica calabrese, pizzeria con forno a legna, sala ricevimenti e 8 camere con colazione inclusa. Ospita anche aziende e squadre di operai in trasferta con mezza pensione o pensione completa e un ampio piazzale per furgoni e mezzi.

- Indirizzo: {ADDR}
- Telefono e WhatsApp: {TEL}
- Facebook: {FB}
- Instagram: {IG}
- Posizione: verso il Monte Sant'Elia di Palmi, a 1 km dall'uscita Bagnara Calabra dell'A2; circa 20 km dal Castello di Scilla e circa 30 km dal porto di Villa San Giovanni.
- Valutazioni: 4,4/5 su Google (543 recensioni, dicembre 2026), 4,6/5 su Tripadvisor per il soggiorno.

## Pagine
- [Home]({SITE}/): panoramica di ristorante, pizzeria, sala, camere e offerte per aziende
- [Camere]({SITE}/camere.html): 8 camere climatizzate, bagno privato, Wi-Fi, TV, cassaforte, colazione inclusa, parcheggio gratuito
- [Ristorante e pizzeria]({SITE}/ristorante-pizzeria.html): cucina tipica calabrese (antipasti della casa, stocco, trippicelle), pizza nel forno a legna, menù fissi per le feste
- [Ricevimenti ed eventi]({SITE}/ricevimenti-eventi.html): sala ricevimenti e saletta per battesimi, comunioni, compleanni, anniversari, cene aziendali
- [Aziende e operai]({SITE}/soggiorni-aziende-operai.html): camere per squadre di lavoro, B&B, mezza pensione o pensione completa, ampio piazzale per furgoni e mezzi
- [Dove siamo e contatti]({SITE}/dove-siamo-contatti.html): indirizzo, distanze, telefono, richiesta di disponibilità
''')
print('ok')
