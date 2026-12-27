import sys,base64,subprocess,os,json,page
from playwright.sync_api import sync_playwright
FP="Promise.all([document.fonts.load('700 40px Vz','سلام'),document.fonts.load('400 40px Vz','سلام')])";N=24
if len(sys.argv)>1:
  a,b,o=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
  with sync_playwright() as p:
    pg=p.chromium.launch().new_page();pg.goto('file://'+os.path.abspath('page.html'));pg.evaluate(FP)
    f=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-c:v','mjpeg','-framerate',str(N),'-i','-','-vf','scale=in_range=full:out_range=tv,format=yuv420p','-c:v','libx264','-crf','19','-preset','veryfast','-tune','animation','-threads','1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',o],stdin=subprocess.PIPE)
    for i in range(a,b):f.stdin.write(base64.b64decode(pg.evaluate(f"shot({i/N},.9)").split(',')[1]))
    f.stdin.close();sys.exit(f.wait())
page.build();T=json.load(open('timing.json'))['total'];n=round(T*N);m=n//2
with sync_playwright() as p:
  pg=p.chromium.launch().new_page();pg.goto('file://'+os.path.abspath('page.html'));pg.evaluate(FP);open('thumb.jpg','wb').write(base64.b64decode(pg.evaluate('thumb()').split(',')[1]))
ps=[subprocess.Popen([sys.executable,__file__,str(x),str(y),f'p{i}.mp4']) for i,(x,y) in enumerate([(0,m),(m,n)])]
assert all(q.wait()==0 for q in ps)
open('l.txt','w').write("file p0.mp4\nfile p1.mp4\n")
subprocess.check_call('ffmpeg -y -loglevel error -f concat -i l.txt -i mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 160k -shortest -movflags +faststart chera-stop-mikhore.mp4',shell=True)
