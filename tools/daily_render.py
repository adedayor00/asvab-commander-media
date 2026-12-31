# usage: python3 render.py content.json OUTDIR
import sys, json, os, subprocess as S, numpy as np, wave
from PIL import Image, ImageDraw, ImageFont
C = json.load(open(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
W, H = 1080, 1920
NAVY, GOLD, OLIVE, WHITE, LIGHT = (18,32,58), (212,175,55), (107,123,58), (255,255,255), (200,210,225)
GREEN = (60,160,90)
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
REG = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
F = lambda s, b=True: ImageFont.truetype(BOLD if b else REG, s)
import datetime
D = datetime.date.fromisoformat(C['date']); DATESTR = D.strftime('%b %-d, %Y')
SR = 24000
TMP = os.path.join(OUT, '_tmp'); os.makedirs(TMP, exist_ok=True)

try:
    import torch
    if not hasattr(torch.jit, 'script'): torch.jit.script = lambda f=None, *a, **k: f  # torch>=2.16 compat
    import espeakng_loader as e
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    EspeakWrapper.set_library(e.get_library_path()); EspeakWrapper.set_data_path(e.get_data_path())
    from kokoro import KPipeline
    PIPE = KPipeline(lang_code='a')
    from misaki import espeak; PIPE.g2p.fallback = espeak.EspeakFallback(british=False)
except Exception as e:
    print('TTS unavailable:', e); PIPE = None

def tts(text):
    for a, b in [('ASVAB','Azvab'),('Sgt.','Sergeant'),('y − x','y minus x'),('3 : 5','3 to 5'),('300-lb','300 pound'),(' lb',' pounds'),('NOW','now'),('SHARE','share'),('BEFORE','before'),('CURSORY','Cursory'),("don't work","do not work")]:
        text = text.replace(a, b)
    if PIPE is None: return np.zeros(int(SR*0.1), np.float32)
    parts = [np.asarray(a, np.float32) for _, _, a in PIPE(text, voice='am_fenrir', speed=1.05)]
    return np.concatenate(parts) if parts else np.zeros(int(SR*0.1), np.float32)

def wrap(d, text, font, maxw):
    lines = []
    for para in text.split('\n'):
        if not para.strip(): lines.append(''); continue
        cur = ''
        for w in para.split():
            t = (cur + ' ' + w).strip()
            if d.textlength(t, font=font) <= maxw: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    return lines

def text_block(d, text, y, size, color, maxw=920, x=80, center=False, b=True, gap=1.25, minsize=30, maxh=None):
    while True:
        f = F(size, b); lines = wrap(d, text, f, maxw)
        h = len(lines)*size*gap
        if maxh is None or h <= maxh or size <= minsize: break
        size -= 2
    for l in lines:
        if center: d.text((W//2, y), l, font=f, fill=color, anchor='ma')
        else: d.text((x, y), l, font=f, fill=color)
        y += int(size*gap)
    return y

def base(subject=None):
    im = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(im)
    for i in range(0, H, 6):  # subtle vertical gradient
        c = tuple(int(v*(1-0.25*i/H)) for v in NAVY); d.line([(0,i),(W,i)], fill=c, width=6)
    d.rectangle((0, 0, W, 16), fill=GOLD)
    d.rectangle((40, 110, W-40, 210), fill=GOLD)
    t = f'ASVAB QUESTION FOR TODAY – {DATESTR}'; s = 40
    while d.textlength(t, font=F(s)) > W-120: s -= 1
    d.text((W//2, 160), t, font=F(s), fill=NAVY, anchor='mm')
    if subject:
        tw = d.textlength(subject, font=F(36)) + 60
        d.rounded_rectangle(((W-tw)//2, 240, (W+tw)//2, 300), 30, fill=OLIVE)
        d.text((W//2, 270), subject, font=F(36), fill=WHITE, anchor='mm')
    d.text((W//2, 1640), 'ASVAB COMMANDER', font=F(40), fill=GOLD, anchor='mm')
    d.text((W//2, 1695), 'asvabcommander.com', font=F(34, False), fill=LIGHT, anchor='mm')
    return im, d

def q_frame(q, show_hook=False, countdown=None, reveal=False):
    im, d = base(q['subject'])
    y = 350
    if show_hook:
        d.rounded_rectangle((60, 330, W-60, 330+10), 5, fill=GOLD)
        y = text_block(d, q['hook'], 380, 76, GOLD, center=True, maxw=920, maxh=420) + 40
        y = max(y, 820)
        d.text((W//2, y), 'Can you get it?', font=F(54), fill=WHITE, anchor='ma')
        return im
    y = text_block(d, q['question'], y, 50, WHITE, maxw=920, maxh=560, b=True)
    y += 30
    for i, ch in enumerate(q['choices']):
        good = reveal and i == q['ans']
        box = (70, y, W-70, y+100)
        d.rounded_rectangle(box, 20, fill=GREEN if good else (30,50,85), outline=GOLD, width=4)
        d.text((110, y+50), f"{'ABCD'[i]})", font=F(46), fill=GOLD if not good else WHITE, anchor='lm')
        s = 44
        while d.textlength(ch, font=F(s)) > W-330 and s > 26: s -= 1
        d.text((210, y+50), ch, font=F(s), fill=WHITE, anchor='lm')
        if good: d.text((W-110, y+50), '✓', font=F(60), fill=WHITE, anchor='rm')
        y += 120
    if countdown is not None:
        cy = min(y + 100, 1500)
        d.ellipse((90, cy-80, 250, cy+80), fill=GOLD)
        d.text((170, cy), str(countdown), font=F(110), fill=NAVY, anchor='mm')
        d.text((290, cy), 'Comment your answer', font=F(52), fill=WHITE, anchor='lm')
    return im

def sol_frame(q):
    im, d = base(q['subject'])
    L = 'ABCD'[q['ans']]
    d.rounded_rectangle((70, 340, W-70, 480), 24, fill=GREEN)
    t = f"ANSWER: {L}) {q['choices'][q['ans']]}"; s = 60
    while d.textlength(t, font=F(s)) > W-200 and s > 46: s -= 2
    if d.textlength(t, font=F(s)) <= W-200:
        d.text((W//2, 410), t, font=F(s), fill=WHITE, anchor='mm')
    else:
        d.text((W//2, 375), f'ANSWER: {L})', font=F(50), fill=WHITE, anchor='mm')
        c = q['choices'][q['ans']]; s = 44
        while d.textlength(c, font=F(s)) > W-200: s -= 2
        d.text((W//2, 440), c, font=F(s), fill=WHITE, anchor='mm')
    d.text((80, 540), 'STEP BY STEP', font=F(44), fill=GOLD)
    y = 620
    for i, st in enumerate(q['steps']):
        d.ellipse((80, y+4, 136, y+60), fill=GOLD); d.text((108, y+32), str(i+1), font=F(34), fill=NAVY, anchor='mm')
        y = text_block(d, st, y+4, 44, WHITE, maxw=820, x=160) + 36
    return im

def end_frame():
    im, d = base(None)
    d.text((W//2, 470), 'FOLLOW', font=F(150), fill=GOLD, anchor='mm')
    d.text((W//2, 640), '+ SHARE', font=F(150), fill=GOLD, anchor='mm')
    d.rounded_rectangle((70, 800, W-70, 1120), 28, outline=GOLD, width=5)
    text_block(d, 'Premium access to 8,000+ ASVAB questions', 840, 56, WHITE, center=True, maxw=860)
    t = '$25/month at asvabcommander.com'; s = 46
    while d.textlength(t, font=F(s)) > W-220: s -= 2
    d.text((W//2, 1040), t, font=F(s), fill=GOLD, anchor='mm')
    text_block(d, 'Did you get it right? Tell us in the comments.', 1220, 52, WHITE, center=True, maxw=900)
    return im

def music(n, seed=0):
    t = np.arange(n)/SR
    chords = [(110,138.6,164.8),(98,123.5,146.8),(87.3,110,130.8),(98,123.5,146.8)]
    out = np.zeros(n, np.float32); seg = int(SR*4)
    for k in range(0, n, seg):
        f = chords[(k//seg + seed) % 4]; tt = t[k:k+seg]
        env = np.minimum(1, np.minimum((tt-tt[0])/0.8, (tt[0]+4-tt)/0.8)).clip(0,1)
        out[k:k+seg] = env*sum(np.sin(2*np.pi*fr*tt)+0.3*np.sin(4*np.pi*fr*tt) for fr in f)/6
    return out*0.08

def write_wav(path, a):
    a = np.clip(a, -1, 1); w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((a*32767).astype(np.int16).tobytes()); w.close()

def build(name, segs, seed=0):
    """segs: list of (PIL image, seconds, voice array or None)"""
    lst = open(f'{TMP}/{name}.txt', 'w'); voice = []
    for i, (im, sec, v) in enumerate(segs):
        p = f'{TMP}/{name}_{i:02d}.png'; im.save(p)
        lst.write(f"file '{p}'\nduration {sec:.3f}\n")
        n = int(round(sec*SR)); a = np.zeros(n, np.float32)
        if v is not None: a[:min(n, len(v))] = v[:n]
        voice.append(a)
    lst.write(f"file '{p}'\n"); lst.close()
    v = np.concatenate(voice); m = music(len(v), seed)
    write_wav(f'{TMP}/{name}.wav', v*0.9 + m)
    S.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{TMP}/{name}.txt','-i',f'{TMP}/{name}.wav',
           '-vf','fps=30,format=yuv420p,fade=t=in:st=0:d=0.3','-r','30','-c:v','libx264','-preset','veryfast','-crf','22',
           '-af','loudnorm=I=-16:TP=-1.5,aresample=48000,aformat=channel_layouts=stereo','-c:a','aac','-b:a','128k','-ar','48000',
           '-shortest','-movflags','+faststart', f'{OUT}/{name}.mp4'], check=True)

END_SAY = 'Get premium access to over eight thousand ASVAB questions for twenty-five dollars a month at ASVAB Commander dot com.'
which = sys.argv[3:] or None
for k, q in enumerate(C['questions']):
    if which and q['slot'] not in which: continue
    dur = lambda a, pad: len(a)/SR + pad
    vh = tts(q['hook'])
    qtext = q.get('say_q') or q['question'].replace('\n\n', ' ').replace('"', '')
    vq = tts(qtext + ' ' + ' '.join(f"{'ABCD'[i]}, {c}." for i, c in enumerate(q.get('say_choices') or q['choices'])))
    vs = tts(q['say_steps']); ve = tts(END_SAY + ' Did you get it right? Tell us in the comments.')
    segs = [(q_frame(q, show_hook=True), max(2.5, dur(vh, 0.5)), vh),
            (q_frame(q), dur(vq, 0.6), vq)]
    segs += [(q_frame(q, countdown=c), 1.0, None) for c in (5,4,3,2,1)]
    segs += [(sol_frame(q), dur(vs, 1.0), vs), (end_frame(), max(6.0, dur(ve, 1.2)), ve)]
    tot = sum(s[1] for s in segs)
    if tot < 31: segs[-2] = (segs[-2][0], segs[-2][1] + 31 - tot, segs[-2][2])
    print(q['slot'], 'total', round(sum(s[1] for s in segs), 1), flush=True)
    build(q['slot'], segs, seed=k)

if not which or '09' in which:
    im, d = base(None)
    d.rectangle((0, 0, W, H), fill=NAVY); im, d = base(None)
    d.rectangle((40, 110, W-40, 210), fill=NAVY)
    d.text((W//2, 160), 'DAILY DISCIPLINE', font=F(52), fill=GOLD, anchor='mm')
    d.rectangle((90, 400, W-90, 410), fill=OLIVE)
    d.text((W//2, 560), '“', font=F(240), fill=GOLD, anchor='mm')
    y = text_block(d, C['quote'], 700, 84, WHITE, center=True, maxw=880, gap=1.3)
    d.rectangle((90, y+60, W-90, y+70), fill=OLIVE)
    d.text((W//2, y+140), 'ASVAB COMMANDER', font=F(44), fill=GOLD, anchor='mm')
    d.text((W//2, 1640), '', font=F(10), fill=GOLD)
    d.rectangle((0, 1600, W, 1740), fill=NAVY)
    d.text((W//2, 1670), 'asvabcommander.com', font=F(56), fill=GOLD, anchor='mm')
    im.save(f'{OUT}/09.jpg', quality=92)
    n = 10*SR; write_wav(f'{TMP}/09.wav', music(n, 2)*1.2)
    S.run(['ffmpeg','-v','error','-y','-loop','1','-framerate','30','-t','10','-i',f'{OUT}/09.jpg','-i',f'{TMP}/09.wav',
           '-vf','format=yuv420p,fade=t=in:st=0:d=1','-r','30','-c:v','libx264','-preset','veryfast','-crf','22',
           '-af','afade=t=in:d=1,afade=t=out:st=8.5:d=1.5,loudnorm=I=-20:TP=-2,aresample=48000,aformat=channel_layouts=stereo',
           '-c:a','aac','-b:a','128k','-ar','48000','-t','10','-movflags','+faststart',f'{OUT}/09.mp4'], check=True)
    print('09 done')
