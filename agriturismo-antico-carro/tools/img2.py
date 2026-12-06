import json
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
S=json.load(open('srcmap.json'))
O='/home/claude/site/img/'
def load(k):
    return ImageOps.exif_transpose(Image.open(S[k])).convert('RGB')
def crop_ratio(im,box_frac,ratio=1.5):
    W,H=im.size; x0,y0,x1,y1=[int(v) for v in (box_frac[0]*W,box_frac[1]*H,box_frac[2]*W,box_frac[3]*H)]
    w=x1-x0; h=round(w/ratio)
    if h>y1-y0: h=y1-y0; w=round(h*ratio)
    cy=(y0+y1)//2; cx=(x0+x1)//2
    return im.crop((cx-w//2,max(0,cy-h//2),cx-w//2+w,max(0,cy-h//2)+h))
def wb(im,r=1,g=1,b=1):
    R,G,B=im.split()
    return Image.merge('RGB',(R.point(lambda v:min(255,v*r)),G.point(lambda v:min(255,v*g)),B.point(lambda v:min(255,v*b))))
def gamma(im,gm): return im.point(lambda v:int(255*((v/255)**gm)))
def save(im,name,ws):
    for w in ws:
        w=min(w,im.width); im.resize((w,round(im.height*w/im.width)),Image.LANCZOS).save(f'{O}{name}-{w}.webp','WEBP',quality=80,method=6)
    im.resize((min(1600,im.width),round(im.height*min(1600,im.width)/im.width)),Image.LANCZOS).save(f'/home/claude/work/sel/{name}.jpg',quality=88)
import os; os.makedirs('/home/claude/work/sel',exist_ok=True)
J=[]
# exteriors
im=load('dji0029'); im=crop_ratio(im,(0.25,0.0,1.0,0.78)); im=ImageEnhance.Contrast(im).enhance(1.04); save(im,'vista-aerea-agriturismo-giardino-e-piazzale',[640,1280,1920])
im=load('img7351'); im=crop_ratio(im,(0.0,0.08,1.0,0.92)); im=ImageEnhance.Brightness(im).enhance(1.04); save(im,'antico-carro-sotto-la-tettoia',[640,1280])
im=load('img7371'); im=ImageEnhance.Color(im).enhance(1.05); save(im,'tavolo-con-vista-sulla-campagna',[640,1280,1920])
# pizzeria
im=load('forno1'); im=crop_ratio(im,(0.0,0.05,1.0,0.85)); im=ImageEnhance.Contrast(im).enhance(1.05); save(im,'forno-a-legna-acceso',[640,1280,1920])
im=load('forno2'); im=crop_ratio(im,(0.05,0.08,0.95,0.85)); save(im,'forno-a-legna-fuoco-vivo',[640,1280])
im=load('pizzapolpo'); im=crop_ratio(im,(0.12,0.0,0.88,1.0),1.0); im=wb(im,0.99,1.0,1.02); save(im,'pizza-polpo-e-patate-forno-a-legna',[480,960])
# rooms
def room(k,name,box,adj):
    im=load(k); im=crop_ratio(im,box); im=ImageOps.autocontrast(im,cutoff=0.3); im=gamma(im,adj.get('g',0.82)); 
    im=wb(im,*adj.get('wb',(1,1,1))); im=ImageEnhance.Color(im).enhance(adj.get('sat',1.0)); im=im.filter(ImageFilter.UnsharpMask(1.2,40,3)); save(im,name,[640,1280])
room('blu','camera-blu-matrimoniale-con-balcone',(0.04,0.0,1.0,1.0),{'g':0.75})
room('viola','camera-viola-matrimoniale',(0.03,0.02,0.97,1.0),{'g':0.85})
room('gialla','camera-gialla-tripla',(0.03,0.04,0.97,1.0),{'g':0.8,'wb':(0.98,1.0,1.03)})
room('arancione','camera-arancione-tripla',(0.0,0.0,1.0,1.0),{'g':0.95,'wb':(0.96,1.0,1.06),'sat':0.85})
room('verde','camera-verde-tripla',(0.0,0.0,1.0,1.0),{'g':0.78,'wb':(1.02,0.98,1.0)})
# food
im=load('ghiotta'); im=crop_ratio(im,(0.12,0.0,0.85,1.0)); im=wb(im,0.98,1.0,1.05); save(im,'stocco-alla-ghiotta',[640,1280])
im=load('fileja'); im=crop_ratio(im,(0.05,0.0,0.95,1.0)); im=wb(im,0.99,1.0,1.02); save(im,'fileja-con-cozze-e-pomodorini',[640,1280])
# events / interiors
im=load('buffet'); im=crop_ratio(im,(0.05,0.15,1.0,0.85)); im=gamma(im,0.85); im=wb(im,0.98,1.0,1.03); save(im,'sala-allestita-buffet-dei-dolci',[640,1280])
im=load('murale'); im=crop_ratio(im,(0.28,0.12,0.8,0.86),1/1.05); im=ImageOps.autocontrast(im,cutoff=0.5); save(im,'dipinto-del-carro-con-i-buoi',[480,960])
print('ok')
