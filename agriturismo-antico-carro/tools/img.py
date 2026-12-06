import sys
from PIL import Image, ImageOps, ImageEnhance
T='/tmp/claude-tool-results/7be59259-e27b-5abc-84c0-d61d6a5a37ab/mcp-Google_Drive-blob-'
O='/home/claude/site/img/'
M={
'54ce7dac':('panorama-agriturismo-antico-carro-seminara',[960,1600,2400]),
'83472390':('agriturismo-giardino-dall-alto',[640,1260]),
'11c404bb':('vista-aerea-struttura-e-piazzale',[640,1260]),
'3bc79e7a':('ampio-piazzale-parcheggio-furgoni',[640,1280,1920]),
'2fec39ca':('piazzale-ingresso-agriturismo',[640,1260]),
'77c4bade':('pizza-crudo-forno-a-legna',[480,960]),
'b39d6f16':('calzone-stella-pizzeria',[640,1260]),
'a1ac4812':('pizza-patatine-e-bacon',[640,1260]),
'569a7696':('pizze-appena-sfornate',[480,960]),
'a92679e9':('antipasto-di-stocco-calabrese',[640,1280]),
'c73dcff5':('forno-a-legna-in-pietra',[640,1280]),
'caa8a751':('sala-ristorante-panoramica',[640,1260]),
'3829b779':('sala-ristorante-vetrate',[640,1260]),
'f68c8d15':('sala-ricevimenti-antico-carro',[640,1260]),
'3c5ad179':('saletta-con-vista',[640,1260]),
'40a3d6b0':('saletta-allestita-per-evento',[640,1280]),
'0ea2ce99':('ingresso-e-reception',[640,1260]),
'46885b89':('portico-ingresso-camere',[480,960]),
'141cf7b0':('vista-dal-portico-sul-giardino',[640,1260]),
'd16573a8':('giardino-con-area-giochi',[640,1260]),
'993beb0c':('giardino-illuminato-di-sera',[640,1260]),
'e992f28f':('agriturismo-di-sera-tra-gli-ulivi',[640,1260]),
'b3dfb18e':('facciata-agriturismo',[640,1260]),
'8c713ee3':('ruota-di-carro-nel-giardino',[640,1280]),
'c79a6509':('insegna-tra-i-campi-di-mais',[640,1280]),
}
import glob
for k,(name,ws) in M.items():
    f=glob.glob(T+'*'+k+'.*')[0]
    im=Image.open(f); im=ImageOps.exif_transpose(im).convert('RGB')
    if k in ('a92679e9','40a3d6b0','c73dcff5'):
        im=ImageOps.autocontrast(im,cutoff=0.5); im=ImageEnhance.Color(im).enhance(1.05)
    for w in ws:
        if w>im.width: w=im.width
        r=im.resize((w,round(im.height*w/im.width)),Image.LANCZOS)
        r.save(f'{O}{name}-{w}.webp','WEBP',quality=78,method=6)
    print(name,im.size,ws)
# OG image + logo
im=Image.open(glob.glob(T+'*54ce7dac.jpg')[0]).convert('RGB')
im=ImageOps.fit(im,(1200,630),Image.LANCZOS,centering=(0.5,0.62)); im.save(O+'og-antico-carro.jpg',quality=82)
lg=Image.open(glob.glob(T+'*add05524.png')[0]).convert('RGBA')
print('logo',lg.size)
lg.resize((360,360),Image.LANCZOS).save(O+'logo-antico-carro.webp','WEBP',quality=90)
lg.resize((512,512),Image.LANCZOS).save(O+'logo-antico-carro.png')
bg=Image.new('RGB',lg.size,'white'); bg.paste(lg,mask=lg.split()[3])
bg.crop((90,200,830,720)).resize((180,126)).save(O+'_tmp.png')
ImageOps.fit(bg,(180,180)).save(O+'apple-touch-icon.png')
ImageOps.fit(bg,(48,48)).save(O+'favicon.png')
