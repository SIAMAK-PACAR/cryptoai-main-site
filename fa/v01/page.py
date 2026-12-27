import base64
r=lambda p:open(p,encoding='utf-8').read();F='/home/claude/dl/crypto/r/academy/fonts/Vazirmatn-'
b=lambda n:base64.b64encode(open(F+n+'.ttf','rb').read()).decode()
def build():
    open('page.html','w').write(f"<!DOCTYPE html><meta charset=utf-8><style>@font-face{{font-family:Vz;font-weight:400;src:url(data:font/ttf;base64,{b('Regular')})}}@font-face{{font-family:Vz;font-weight:700 900;src:url(data:font/ttf;base64,{b('Bold')})}}body{{margin:0}}</style><canvas id=c width=1920 height=1080></canvas><script>const TIMING={r('timing.json')};</script><script>{r('kit.js')}</script><script>{r('scenes.js')}</script>")
