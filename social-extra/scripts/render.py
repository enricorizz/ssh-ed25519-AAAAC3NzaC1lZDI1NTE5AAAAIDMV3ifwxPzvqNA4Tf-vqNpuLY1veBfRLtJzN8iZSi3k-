# Rende i contenuti extra di Claude: post 4:5 (citazione), storie 9:16, reel 9:16 con voce.
# Uso: python3 render.py MMDD voce.mp3   (la voce contiene i 4 reel separati da pause lunghe)
import sys, os, re, random, subprocess, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contenuti as C
F='/usr/share/fonts/truetype/liberation/'
SI=F+'LiberationSerif-Italic.ttf'; SANS='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
CREAM=(243,230,196); GOLD=(205,165,110); GREY=(175,165,155)
SRC='/mnt/project-files/instagram-30-giorni'
def fnt(p,s): return ImageFont.truetype(p,s)

def bg_frame(seed,W,H):
    """Sfondo: fotogramma di un reel del piano 30 giorni, ripulito da testi e scurito."""
    r=random.Random(seed); n=r.randint(1,30)
    tmp=f'/tmp/fr{n}.png'
    if not os.path.exists(tmp):
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss','0.95','-i',f'{SRC}/giorno-{n:02d}/reel.mp4','-frames:v','1',tmp],check=True)
    im=Image.open(tmp).convert('RGB').crop((0,420,1080,1300))   # zona senza scritte
    s=max(W/im.width,H/im.height)*1.06
    im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    x=(im.width-W)//2; y=(im.height-H)//2; im=im.crop((x,y,x+W,y+H))
    im=im.filter(ImageFilter.GaussianBlur(3))
    dark=Image.new('RGB',(W,H),(8,6,12)); im=Image.blend(im,dark,0.45)
    return im.convert('RGBA')

def shadow(img,xy,t,f,fill,blur=6):
    sh=Image.new('RGBA',img.size,(0,0,0,0)); ImageDraw.Draw(sh).text(xy,t,font=f,fill=(0,0,0,235),anchor='mm')
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); ImageDraw.Draw(img).text(xy,t,font=f,fill=fill,anchor='mm')

def lines_block(img,text,f,cy,fill,lh=1.25):
    ls=text.split('\n'); h=f.size*lh; y0=cy-h*(len(ls)-1)/2
    for i,l in enumerate(ls): shadow(img,(img.width//2,int(y0+i*h)),l,f,fill)

def brand(img,y):
    shadow(img,(img.width//2,y),'S O N N O   P R O I B I T O',fnt(SANS,26),GOLD,4)

def post(d,i,p):
    img=bg_frame(f'p{d}{i}',1080,1350); brand(img,80)
    lines_block(img,p['q'],fnt(SI,84),640,CREAM)
    shadow(img,(540,1240),'storie audio per adulti · 18+ · voce generata con AI',fnt(SANS,22),GREY,3)
    return img.convert('RGB')

def story(d,i,s):
    img=bg_frame(f's{d}{i}',1080,1920); brand(img,300)
    lines_block(img,s['big'],fnt(SI,96),880,CREAM)
    shadow(img,(540,1400),s['small'],fnt(SANS,32),GOLD,3)
    shadow(img,(540,1700),'sonnoproibito-bot.vercel.app · 18+',fnt(SANS,26),GREY,3)
    return img.convert('RGB')

def split_voice(mp3,n,out):
    r=subprocess.run(['ffmpeg','-i',mp3,'-af','silencedetect=noise=-40dB:d=0.9','-f','null','-'],capture_output=True,text=True).stderr
    st=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',r)]; en=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',r)]
    dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',mp3],capture_output=True,text=True).stdout)
    gaps=sorted(zip(st,en),key=lambda g:g[1]-g[0],reverse=True)[:n-1]; gaps.sort()
    cuts=[0.0]; 
    for a,b in gaps: cuts+= [a+0.15, b-0.15]
    cuts.append(dur); segs=[(cuts[2*k],cuts[2*k+1]) for k in range(n)]
    for k,(a,b) in enumerate(segs):
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',f'{a:.3f}','-to',f'{b:.3f}','-i',mp3,f'{out}/v{k}.wav'],check=True)
    return segs

def chunks(vo):
    t=re.sub(r'\[[^\]]+\]','',vo).strip()
    s=[x.strip() for x in re.findall(r'[^.?!]+(?:\.\.\.|[.?!])?',t) if x.strip()]
    out=[]
    for x in s:
        if out and len(out[-1])<28: out[-1]+=' '+x
        else: out.append(x)
    if len(out)>1 and len(out[-1])<20: out[-2]+=' '+out.pop()
    return out

def wrap(t,f,maxw):
    out=[];line=''
    for w in t.split():
        c=(line+' '+w).strip()
        if f.getlength(c)>maxw and line: out.append(line); line=w
        else: line=c
    out.append(line); return '\n'.join(out)

def reel(d,i,r,wav,tmp):
    W,H=1080,1920
    dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',wav],capture_output=True,text=True).stdout)
    lead=0.6; end=2.8; total=lead+dur+0.6+end
    bg=bg_frame(f'r{d}{i}',1216,2162); brand(bg,300); bg.convert('RGB').save(f'{tmp}/bg.png')
    ch=chunks(r['vo']); L=sum(len(c) for c in ch); t=lead; subs=[]
    for k,c in enumerate(ch):
        dt=dur*len(c)/L; im=Image.new('RGBA',(W,H),(0,0,0,0))
        lines_block(im,wrap(c,fnt(SI,64),900),fnt(SI,64),1380,CREAM); p=f'{tmp}/s{k}.png'; im.save(p); subs.append((p,t,t+dt)); t+=dt
    im=Image.new('RGBA',(W,H),(8,6,10,235)); brand(im,640)
    lines_block(im,'Stanotte la storia\ncontinua al buio.',fnt(SI,86),830,CREAM)
    shadow(im,(540,1030),'ascolta dal browser · link in bio',fnt(SANS,34),GREY,3)
    shadow(im,(540,1090),'sonnoproibito-bot.vercel.app',fnt(SANS,34),GOLD,3)
    shadow(im,(540,1700),'solo maggiorenni · 18+ · voce generata con AI',fnt(SANS,26),GREY,3)
    im.save(f'{tmp}/end.png'); te=total-end
    inp=['-loop','1','-framerate','30','-t',f'{total:.2f}','-i',f'{tmp}/bg.png','-loop','1','-framerate','30','-t',f'{total:.2f}','-i',f'{tmp}/end.png']
    for p,_,_ in subs: inp+=['-loop','1','-framerate','30','-t',f'{total:.2f}','-i',p]
    ai=2+len(subs); inp+=['-i',wav,'-f','lavfi','-t',f'{total:.2f}','-i','anoisesrc=color=brown:amplitude=0.6:seed=%d'%(i+7)]
    fc=(f"[0:v]crop=1080:1920:x='68+68*sin(t/{total:.2f}*PI-PI/2)*-1':y='121-121*t/{total:.2f}',noise=alls=5:allf=t,format=yuv420p,fade=in:st=0:d=0.8[v0];")
    cur='v0'
    for k,(p,a,b) in enumerate(subs):
        fc+=f"[{2+k}:v]format=rgba,fade=in:st={a:.2f}:d=0.25:alpha=1,fade=out:st={b-0.25:.2f}:d=0.25:alpha=1[sb{k}];[{cur}][sb{k}]overlay[v{k+1}];"; cur=f'v{k+1}'
    fc+=f"[1:v]format=rgba,fade=in:st={te:.2f}:d=0.5:alpha=1[ec];[{cur}][ec]overlay=enable='gte(t,{te:.2f})'[vout];"
    fc+=(f"[{ai}:a]adelay={int(lead*1000)}|{int(lead*1000)},apad,loudnorm=I=-16:TP=-1.5[vo];"
         f"[{ai+1}:a]lowpass=f=500,volume=0.2,afade=in:d=1.5,afade=out:st={total-1.5:.2f}:d=1.5[bed];"
         f"[vo][bed]amix=inputs=2:normalize=0:duration=longest,atrim=0:{total:.2f},aformat=channel_layouts=stereo[aout]")
    out=f'{OUT}/reel-{r["t"].replace(":","")}.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error']+inp+['-filter_complex',fc,'-map','[vout]','-map','[aout]','-c:v','libx264','-preset','veryfast','-crf','23','-maxrate','3500k','-bufsize','7000k','-r','30','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-ar','44100','-movflags','+faststart','-t',f'{total:.2f}',out],check=True)
    return round(total,1)

if __name__=='__main__':
    d=sys.argv[1]; mp3=sys.argv[2]; day=C.DAYS[d]
    OUT=f'/home/claude/extra/out/{d}'; os.makedirs(OUT,exist_ok=True); tmp=f'/tmp/r{d}'; os.makedirs(tmp,exist_ok=True)
    for i,p in enumerate(day['posts']): post(d,i,p).save(f'{OUT}/post-{p["t"].replace(":","")}.jpg',quality=92)
    for i,s in enumerate(day['stories']): story(d,i,s).save(f'{OUT}/storia-{s["t"].replace(":","")}.jpg',quality=92)
    segs=json.loads(sys.argv[3]); [subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(a),'-to',str(b),'-i',mp3,f'{tmp}/v{k}.wav'],check=True) for k,(a,b) in enumerate(segs)]; print('segs',[(round(a,1),round(b,1)) for a,b in segs])
    for i,r in enumerate(day['reels']):
        for f in os.listdir(tmp):
            if f.startswith('s') and f.endswith('.png'): os.remove(f'{tmp}/{f}')
        print('reel',r['t'],reel(d,i,r,f'{tmp}/v{i}.wav',tmp))
