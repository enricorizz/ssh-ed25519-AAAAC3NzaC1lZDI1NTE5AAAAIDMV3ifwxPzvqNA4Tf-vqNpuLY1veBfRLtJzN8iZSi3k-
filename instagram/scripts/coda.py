import json, datetime, piano
base=datetime.date(2026,12,16); RAW='https://raw.githubusercontent.com/enricorizz/ssh-ed25519-AAAAC3NzaC1lZDI1NTE5AAAAIDMV3ifwxPzvqNA4Tf-vqNpuLY1veBfRLtJzN8iZSi3k-/claude/project-thread-cd98ln/instagram/giorni/'
items=[]
plan=json.load(open('/mnt/project-files/instagram-30-giorni/piano.json'))
for p in plan:
    n=p['n']; d=(base+datetime.timedelta(days=n-1)).isoformat(); g=f'giorno-{n:02d}'; day=piano.DAYS[n-1]
    alt='Sonno Proibito, notte '+f'{n:02d}: '+day['sub']
    items+= [
     dict(id=f'{g}-post',dueAt=f'{d}T13:00:00+01:00',type='post',asset=RAW+g+'/post.jpg',kind='image',text=p['post'],altText=alt),
     dict(id=f'{g}-storia1',dueAt=f'{d}T20:00:00+01:00',type='story',asset=RAW+g+'/storia-1-teaser.jpg',kind='image',text=f'Storia teaser giorno {n:02d}',altText=day['teaser'][:180]),
     dict(id=f'{g}-reel',dueAt=f'{d}T21:30:00+01:00',type='reel',asset=RAW+g+'/reel.mp4',kind='video',text=p['reel']),
     dict(id=f'{g}-storia2',dueAt=f'{d}T23:00:00+01:00',type='story',asset=RAW+g+'/storia-2-link.jpg',kind='image',text=f'Storia link giorno {n:02d}',altText=day['cta'][:180],link=p['link']),
    ]
json.dump(items,open('/home/claude/repo/instagram/coda.json','w'),ensure_ascii=False,indent=1)
print(len(items))
