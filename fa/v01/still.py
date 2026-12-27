import sys,base64,io,json;from PIL import Image,ImageOps;from playwright.sync_api import sync_playwright;import page,os
page.build();T=json.load(open('timing.json'))['L']
want=sys.argv[2:];ts=[]
for w in want:
    s,x=w.split(':');ids=[l for l in T if l['s']==s]
    for q in x.split(','):
        i,_,d=q.partition('+');l=ids[int(i)];ts.append(l['a']+float(d) if d else l['b']-.1)
with sync_playwright() as p:
    pg=p.chromium.launch().new_page();pg.on('pageerror',lambda e:print('ERR',e));pg.goto('file://'+os.path.abspath('page.html'));pg.evaluate("Promise.all([document.fonts.load('700 40px Vz','سلام'),document.fonts.load('400 40px Vz','سلام')])")
    I=[Image.open(io.BytesIO(base64.b64decode(pg.evaluate(f'shot({t})').split(',')[1]))).resize((960,540)) for t in ts]
n=len(I);S=Image.new('RGB',(1930,(n+1)//2*550),'#444')
for i,m in enumerate(I):S.paste(m,((i%2)*970,i//2*550))
S.save(sys.argv[1])
