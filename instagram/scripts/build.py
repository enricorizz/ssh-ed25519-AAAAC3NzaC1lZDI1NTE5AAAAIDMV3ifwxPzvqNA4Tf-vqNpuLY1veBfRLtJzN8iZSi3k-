import sys, re, subprocess, os
sys.path.insert(0,'/home/claude/ig')
import piano
from PIL import Image, ImageDraw, ImageFont
A=[(0,13.04),(14.16,27.44),(28.36,42.64),(42.71,54.72),(55.71,69.04),(69.88,83.92),(84.04,97.28),(97.96,109.84),(110.55,122.32),(123.32,135.04),(135.72,148.48),(149.44,162.91),(164.08,176.0),(177.12,189.9),(190.74,204.08)]
B=[(0,14.0),(14.64,26.907),(27.52,38.507),(39.04,49.2),(49.76,60.187),(60.72,70.347),(70.88,79.897),(80.4,90.4),(90.96,104.267),(104.8,116.02),(116.56,128.686),(129.2,140.4),(141.02,152.32),(152.96,163.669),(164.16,175.68)]
SEG={i+1:('A',s,e) for i,(s,e) in enumerate(A)}
SEG.update({i+16:('B',s,e) for i,(s,e) in enumerate(B)})
F='/usr/share/fonts/truetype/liberation/'
fI=ImageFont.truetype(F+'LiberationSerif-Italic.ttf',64)
fB=ImageFont.truetype(F+'LiberationSerif-Regular.ttf',34)
fS=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',26)
fE=ImageFont.truetype(F+'LiberationSerif-Italic.ttf',86)
CREAM=(243,230,196,255); GOLD=(205,165,110,255); GREY=(190,180,170,255)
W,H=1080,1920
def wrap(t,font,maxw):
    out=[];line=''
    for w in t.split():
        c=(line+' '+w).strip()
        if font.getlength(c)>maxw and line: out.append(line); line=w
        else: line=c
    out.append(line); return out
def ctext(d,y,lines,font,fill,sp=1.25,shadow=True):
    for l in lines:
        x=(W-font.getlength(l))/2
        if shadow:
            for dx,dy in((3,3),(2,2)): d.text((x+dx,y+dy),l,font=font,fill=(0,0,0,200))
        d.text((x,y),l,font=font,fill=fill); y+=int(font.size*sp)
    return y
def chunks(vo):
    t=re.sub(r'\[[^\]]+\]','',vo).strip()
    s=re.findall(r'[^.?!]+(?:\.\.\.|[.?!])?',t); s=[x.strip() for x in s if x.strip()]
    out=[]
    for x in s:
        if out and (len(out[-1])<28) : out[-1]+=' '+x
        else: out.append(x)
    if len(out)>1 and len(out[-1])<20: out[-2]+=' '+out.pop()
    return out
def build(n):
    day=piano.DAYS[n-1]; src,s,e=SEG[n]
    s=max(0,s-0.05); e=e+0.35; dur=e-s
    tmp=f'/home/claude/ig/reels/t{n:02d}'; os.makedirs(tmp,exist_ok=True)
    lead=0.6; end=2.8; total=lead+dur+0.6+end
    # static overlay
    ov=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(ov)
    g=Image.new('L',(1,H));
    for y in range(H):
        a=0
        if y<420: a=int(150*(1-y/420))
        if y>1150: a=int(210*min(1,(y-1150)/600))
        g.putpixel((0,y),a)
    ov=Image.composite(Image.new('RGBA',(W,H),(0,0,0,255)),ov,g.resize((W,H))); d=ImageDraw.Draw(ov)
    ctext(d,250,['S O N N O   P R O I B I T O'],fB,GOLD,shadow=False)
    ctext(d,300,[f'notte {n:02d}'],fS,GREY,shadow=False)
    ctext(d,1700,['storie audio per adulti · 18+ · voce generata con AI'],fS,GREY,shadow=False)
    ov.save(f'{tmp}/static.png')
    # subtitles
    ch=chunks(day['vo']); L=sum(len(c) for c in ch); t=lead; subs=[]
    for i,c in enumerate(ch):
        dt=dur*len(c)/L; im=Image.new('RGBA',(W,H),(0,0,0,0)); dd=ImageDraw.Draw(im)
        lines=wrap(c,fI,900); y0=1420-len(lines)*80//2
        ctext(dd,y0,lines,fI,CREAM); p=f'{tmp}/s{i}.png'; im.save(p); subs.append((p,t,t+dt)); t+=dt
    # end card
    im=Image.new('RGBA',(W,H),(8,6,10,235)); dd=ImageDraw.Draw(im)
    ctext(dd,640,['S O N N O   P R O I B I T O'],fB,GOLD,shadow=False)
    ctext(dd,760,['La prima storia','è gratis.'],fE,CREAM,shadow=False)
    ctext(dd,1020,['link in bio · bot Telegram'],fB,GREY,shadow=False)
    ctext(dd,1080,['@sonnoproibito_bot'],fB,GOLD,shadow=False)
    ctext(dd,1700,['solo maggiorenni · 18+ · voce generata con AI'],fS,GREY,shadow=False)
    im.save(f'{tmp}/end.png'); te=total-end
    # ffmpeg
    inputs=['-loop','1','-framerate','30','-t',f'{total:.2f}','-i',f'/home/claude/ig/raw/d{n:02d}.png',
            '-i',f'{tmp}/static.png','-loop','1','-framerate','30','-t',f'{total:.2f}','-i',f'{tmp}/end.png']
    for p,_,_ in subs: inputs+=['-loop','1','-framerate','30','-t',f'{total:.2f}','-i',p]
    inputs+=['-ss',f'{s:.3f}','-t',f'{dur:.3f}','-i',f'/home/claude/ig/audio/{src}.mp3',
             '-f','lavfi','-t',f'{total:.2f}','-i','anoisesrc=color=brown:amplitude=0.6:seed=%d'%n]
    ai=3+len(subs); ni=ai+1
    fc=(f"[0:v]scale=1216:2162,crop=1080:1920:x='68+68*sin(t/{total:.2f}*PI-PI/2)*-1':y='121-121*t/{total:.2f}',"
        f"eq=brightness=-0.03:saturation=0.9,noise=alls=5:allf=t,format=yuv420p,fade=in:st=0:d=0.8[bg];"
        f"[bg][1:v]overlay[v0];")
    cur='v0'
    for i,(p,a,b) in enumerate(subs):
        fc+=f"[{3+i}:v]format=rgba,fade=in:st={a:.2f}:d=0.25:alpha=1,fade=out:st={b-0.25:.2f}:d=0.25:alpha=1[sb{i}];[{cur}][sb{i}]overlay[v{i+1}];"; cur=f'v{i+1}'
    fc+=f"[2:v]format=rgba,fade=in:st={te:.2f}:d=0.5:alpha=1[ec];[{cur}][ec]overlay=enable='gte(t,{te:.2f})'[vout];"
    fc+=(f"[{ai}:a]adelay={int(lead*1000)}|{int(lead*1000)},apad,loudnorm=I=-16:TP=-1.5[vo];"
         f"[{ni}:a]lowpass=f=500,volume=0.2,afade=in:d=1.5,afade=out:st={total-1.5:.2f}:d=1.5[bed];"
         f"[vo][bed]amix=inputs=2:normalize=0:duration=longest,atrim=0:{total:.2f},aformat=channel_layouts=stereo[aout]")
    outd=f'/mnt/project-files/instagram-30-giorni/giorno-{n:02d}/'; os.makedirs(outd,exist_ok=True)
    cmd=['ffmpeg','-y','-loglevel','error']+inputs+['-filter_complex',fc,'-map','[vout]','-map','[aout]',
         '-c:v','libx264','-preset','veryfast','-crf','23','-maxrate','3500k','-bufsize','7000k','-r','30','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-ar','44100',
         '-movflags','+faststart','-t',f'{total:.2f}','/home/claude/ig/reels/reel%02d.mp4'%n]
    subprocess.run(cmd,check=True)
    subprocess.run(['cp','/home/claude/ig/reels/reel%02d.mp4'%n,outd+'reel.mp4'],check=True)
    print(n,round(total,1),len(subs))
for a in sys.argv[1:]: build(int(a))
