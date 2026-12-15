import piano, datetime, json
base=datetime.date(2026,12,16)
CH="\n\nSu Telegram c'è anche il canale gratuito: @Sonnoipnoticoproibito"
FOOT="\n\nSolo maggiorenni · 18+ · Voce generata con AI"
mesi=['gen','feb','mar','apr','mag','giu','lug','ago','set','ott','nov','dic']
gg=['lun','mar','mer','gio','ven','sab','dom']
md=["# Sonno Proibito · Instagram, 30 giorni (16 dic 2026 – 14 gen 2027)\n",
"Ogni cartella `giorno-NN/` contiene: `post.jpg` (feed 4:5), `reel.mp4` (9:16, voce di Elena + sottotitoli), `storia-1-teaser.jpg`, `storia-2-link.jpg`, e le didascalie pronte.\n",
"Orari (ora italiana): **post 13:00 · storia teaser 20:00 · reel 21:30 · storia con link 23:00**.\n",
"Su ogni pubblicazione: etichetta \"Creato con AI\" attiva. Nella storia con link: sticker link al bot (URL sotto, traccia la fonte nelle /stats).\n"]
plan=[]
for i,d in enumerate(piano.DAYS):
    n=i+1; day=base+datetime.timedelta(days=i); tag=piano.HASHTAGS[i%3]
    post=d['cap']+CH+FOOT+"\n\n"+tag
    reel=f"{d['sub']}\n\nAlza il volume, metti le cuffie. La prima storia completa è gratis: link in bio."+FOOT+"\n\n"+tag
    folder=f'/mnt/project-files/instagram-30-giorni/giorno-{n:02d}/'
    open(folder+'didascalia-post.txt','w').write(post)
    open(folder+'didascalia-reel.txt','w').write(reel)
    link=f"https://t.me/sonnoproibito_bot?start=ig_st{n:02d}"
    open(folder+'link-storia.txt','w').write(link+"\n")
    ds=day.isoformat()
    plan.append(dict(n=n,date=ds,post=post,reel=reel,link=link))
    md.append(f"\n## Giorno {n:02d} · {gg[day.weekday()]} {day.day} {mesi[day.month-1]} · «{d['sub']}»\n")
    md.append(f"- 13:00 post: `giorno-{n:02d}/post.jpg`\n- 20:00 storia: `storia-1-teaser.jpg`\n- 21:30 reel: `reel.mp4`\n- 23:00 storia con link: `storia-2-link.jpg` → {link}\n")
    md.append("\n**Didascalia post**\n\n```\n"+post+"\n```\n\n**Didascalia reel**\n\n```\n"+reel+"\n```\n")
open('/mnt/project-files/instagram-30-giorni/CALENDARIO.md','w').write(''.join(md))
json.dump(plan,open('/mnt/project-files/instagram-30-giorni/piano.json','w'),ensure_ascii=False,indent=1)
