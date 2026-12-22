# usage: python3 long.py OUT.mp4 "TITLE" clip.mp4="Section name" ...
import sys,subprocess as S,numpy as np,re,os
from PIL import Image,ImageDraw,ImageFont
B='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
F=lambda s:ImageFont.truetype(B,s)
BG,GOLD,CR=(11,16,11),(212,163,60),(244,238,220)
out,title,parts=sys.argv[1],sys.argv[2],[a.rsplit('=',1) for a in sys.argv[3:]]
run=lambda c:S.run(c,check=True)
def fit(d,t,x,y,w,s,c,a='la'):
    while F(s).getlength(t)>w: s-=1
    d.text((x,y),t,font=F(s),fill=c,anchor=a)
def cuts(f):
    fps=5;r=S.run(['ffmpeg','-v','error','-i',f,'-vf',f'fps={fps},scale=270:480','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=S.PIPE,check=True).stdout
    v=np.frombuffer(r,np.uint8).reshape(-1,480,270,3)[:,130:222,45:225].astype(int)
    on=((v[...,0]>225)&(v[...,1]>215)&(v[...,2]>190)).mean((1,2))>.35
    t=np.flatnonzero(on)/fps;a,b=t[0],t[-1]+1/fps
    e=S.run(['ffmpeg','-hide_banner','-i',f,'-af','silencedetect=-35dB:0.3','-f','null','-'],stderr=S.PIPE,text=True).stderr
    z=list(zip(map(float,re.findall(r'silence_start: (-?[\d.]+)',e)),map(float,re.findall(r'silence_end: ([\d.]+)',e))))
    s0=[y for x,y in z if y<=a+.6 and y>a-4];s1=[x for x,y in z if abs(x-b)<2.5]
    return max(0,(s0[-1]-.15) if s0 else a-.2),(min(s1,key=lambda x:abs(x-b))+.25) if s1 else b
def frame(i):
    im=Image.new('RGB',(1920,1080),BG);d=ImageDraw.Draw(im)
    fit(d,'ASVAB COMMANDER',60,70,520,44,GOLD);y=150
    for l in title.split('|'): fit(d,l,60,y,540,46,CR);y+=62
    y+=50
    for k,(_,n) in enumerate(parts):
        c=GOLD if k==i else (120,120,105)
        if k==i: d.rounded_rectangle((50,y-14,610,y+92),14,outline=GOLD,width=4)
        fit(d,f'PART {k+1}',76,y,480,24,c);fit(d,n,76,y+36,510,36,CR if k==i else c);y+=130
    x=1330
    fit(d,'KEEP SCORE',x,150,530,46,GOLD);fit(d,f'{5*len(parts)} questions',x,214,530,38,CR)
    fit(d,'10 seconds each',x,264,530,38,CR);fit(d,'Pause if you need more time',x,322,530,28,(170,170,150))
    d.rounded_rectangle((x-20,730,1880,1000),18,fill=GOLD)
    fit(d,'asvabcommander.com',x+10,760,500,42,BG);fit(d,'8,000+ practice questions',x+10,826,500,32,BG)
    fit(d,'Membership $25/month',x+10,876,500,32,BG);fit(d,'PDF book $35, one time',x+10,926,500,32,BG)
    im.save(f'_bg{i}.png')
def card(name,lines,sec):
    im=Image.new('RGB',(1920,1080),BG);d=ImageDraw.Draw(im);d.rectangle((40,40,1880,1040),outline=GOLD,width=6)
    h=sum(s*1.5 for _,s,_ in lines);y=540-h/2
    for t,s,c in lines: fit(d,t,960,y+s*.75,1700,s,c,'mm');y+=s*1.5
    im.save(name+'.png')
    run(['ffmpeg','-v','error','-y','-loop','1','-framerate','30','-t',str(sec),'-i',name+'.png','-f','lavfi','-t',str(sec),'-i','aevalsrc=0.05*(sin(2*PI*110*t)+sin(2*PI*164.8*t)+sin(2*PI*220*t)):s=48000','-af',f'afade=in:d=1,afade=out:st={sec-1.5}:d=1.5,aformat=channel_layouts=stereo','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-b:a','128k','-ar','48000',name+'.mp4'])
n=5*len(parts)
card('_in',[(l,96,CR) for l in title.split('|')]+[(f'{n} questions. 10 seconds each. Keep score.',52,GOLD)],5)
card('_out',[(f'Comment your score out of {n}',80,CR),('Keep practicing at asvabcommander.com',58,GOLD),('8,000+ questions with worked solutions',44,CR),('Membership $25/month   |   Complete PDF book $35, one time',44,CR)],10)
L=['_in.mp4']
for i,(f,nm) in enumerate(parts):
    a,b=cuts(f);print(f,round(a,2),round(b,2),flush=True);frame(i)
    run(['ffmpeg','-v','error','-y','-loop','1','-framerate','30','-i',f'_bg{i}.png','-ss',f'{a:.2f}','-to',f'{b:.2f}','-i',f,'-filter_complex','[1:v]scale=1080:1920,crop=810:1410:135:237,scale=620:1080:flags=lanczos,fps=30[c];[0:v][c]overlay=650:0:shortest=1,format=yuv420p[v];[1:a]loudnorm=I=-16:TP=-1.5,aresample=48000,aformat=channel_layouts=stereo[a]','-map','[v]','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','21','-c:a','aac','-b:a','128k','-ar','48000','-shortest',f'_p{i}.mp4']);L.append(f'_p{i}.mp4')
L.append('_out.mp4');open('_l.txt','w').writelines(f"file '{x}'\n" for x in L)
run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','_l.txt','-c','copy','-movflags','+faststart',out])
print(S.run(['ffprobe','-v','error','-show_entries','format=duration,size','-of','csv=p=0',out],stdout=S.PIPE,text=True).stdout)
