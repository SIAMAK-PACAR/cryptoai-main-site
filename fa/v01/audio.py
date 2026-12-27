import json,glob,subprocess,numpy as np,soundfile as sf
from script import S
V='/home/claude/dl/crypto/r/fa/v01/voice/';sr=48000;W=json.load(open(V+'words.json'))
out=[np.zeros(int(.35*sr))];pos=len(out[0]);T=[]
for i,(sc,t) in enumerate(S):
    subprocess.check_call(['ffmpeg','-y','-loglevel','error','-i',f'{V}{i:02d}.mp3','-ar',str(sr),'-ac','1',f'wav/{i:02d}.wav'])
    x,_=sf.read(f'wav/{i:02d}.wav');e=abs(x)>.012;a=max(0,e.argmax()-int(.04*sr));b=min(len(x),len(x)-e[::-1].argmax()+int(.09*sr));x=x[a:b]
    last=i==len(S)-1;gap=2.2 if last else (.85 if S[i+1][0]!=sc else .38)
    st=pos/sr;T.append(dict(s=sc,t=t,a=round(st,3),b=round(st+len(x)/sr,3),w=[[round(w[0]-a/sr,3),w[2]] for w in W[i]]))
    g=np.zeros(int(gap*sr));out+=[x,g];pos+=len(x)+len(g)
v=np.concatenate(out);n=len(v);D=n/sr
tt=np.arange(n)/sr;m=np.zeros(n);ch=[[110,164.81,220,261.63],[87.31,130.81,174.61,220],[98,146.83,196,246.94],[82.41,123.47,164.81,196]];bar=8.
for k in range(int(D/bar)+1):
    a=int(k*bar*sr);b=min(n,int((k*bar+bar+2)*sr));u=np.arange(b-a)/sr;env=np.clip(u/2,0,1)*np.clip((bar+2-u)/2,0,1)
    for f in ch[k%4]:m[a:b]+=env*(np.sin(2*np.pi*f*u)+.35*np.sin(2*np.pi*f*1.003*u)+.15*np.sin(4*np.pi*f*u))*.25
m*=.9/abs(m).max();rng=np.random.default_rng(1);fx=np.zeros(n);P=None
for l in T:
    if P and l['s']!=P:
        L=int(.5*sr);u=np.arange(L)/L;nz=np.convolve(rng.normal(size=L),np.ones(24)/24,'same');i=int((l['a']-.45)*sr);fx[i:i+L]+=nz*np.sin(np.pi*u)**2*.5
    P=l['s']
v*=.8/abs(v).max();mix=v+m*.022+fx*.10;f=int(1.5*sr);mix[-f:]*=np.linspace(1,0,f);sf.write('mix0.wav',mix,sr)
subprocess.check_call('ffmpeg -y -loglevel error -i mix0.wav -af loudnorm=I=-15:TP=-1.5:LRA=9 -ar 48000 mix.wav',shell=True)
json.dump(dict(total=D,L=T),open('timing.json','w'),ensure_ascii=False);print(D)
