from html import escape as esc


import unicodedata
from watchlist import key


def latin_digits(value):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)


def plate_text(value):
    latin=latin_digits(value)
    if latin==value:return value
    return f'\u202d{value}\u202c / \u202d{latin}\u202c'


def plate_html(value):
    latin=latin_digits(value)
    original=f'<bdo dir="ltr">{esc(value)}</bdo>'
    if latin==value:return original
    return original+f' / <bdo dir="ltr" aria-label="Latin digits">{esc(latin)}</bdo>'


def optical(item):
    checks=''.join(f'<p>{esc(c["method"])} · inspection only · {plate_html(c["text"] or "No reading")}</p><img alt="Filtered view" src="{esc(c["crop"])}">' for c in item.get('checks',[]))
    if not item.get('optical'):return checks
    return checks+f'<p>{esc(item["optical_method"])}</p><img alt="Additional OCR view" src="{esc(item["optical"])}">'


def interpretations(item, views, video):
    primary=item.get('result') if video else next(iter(item.get('readings',[])),None)
    choices=[]
    if item.get('correction'):
        choices.append((item['correction'],None,'Reviewer'))
    if primary:
        choices.append((primary['text'],primary.get('score'),'Combined' if video else 'Selected'))
    for v in views:
        for a in v.get('readings',[]):
            choices.append((a['text'],a.get('score'),'Frame '+str(v['frame']+1) if video else 'Alternative'))
    for a in item.get('candidates',[]):
        choices.append((a['text'],a.get('score'),'Aligned image'))
    # Preserve the selected score. Rank other readings without counting filters as votes.
    fixed=int(bool(item.get('correction')))+int(bool(primary))
    choices[fixed:]=sorted(choices[fixed:],key=lambda a:a[1] or 0,reverse=True)
    seen=[]
    for i,(text,score,source) in enumerate(choices):
        k=key(text)
        if i>=fixed and seen:
            # Shorter reads and incomplete variants with less evidence belong in the audit trail.
            if len(k)<len(seen[0]) or k.count('?')>seen[0].count('?'):
                continue
            if len(k)>len(seen[0]) and '?' in k:
                continue
        if not k.strip('?') or any(len(k)==len(prev) and all(a=='?' or a==b for a,b in zip(k,prev)) for prev in seen):
            continue
        seen.append(k)
        yield text,score,source
        if len(seen)==3:
            break


def best_view(options,views):
    target=key(options[0][0]) if options else ''
    def rank(v):
        reading=key((v.get('readings') or [{}])[0].get('text',''))
        same=len(reading)==len(target)
        agreement=sum(a==b!='?' for a,b in zip(reading,target)) if same else 0
        return (agreement,v.get('quality',0),v.get('score',0))
    return max(views,key=rank)


def card(number,item,views,hits,video=True,crop=False):
    options=[] if crop else list(interpretations(item,views,video))
    best=best_view(options,views)
    caption=f"Frame {best['frame']+1}" if video else 'Original plate'
    parts=[f'<section class="vehicle"><h2>{"Vehicle" if video else "Plate"} {number}</h2>',
           f'<div class="summary"><div><img src="{esc(best["crop"])}" alt="Best plate crop"><small>{caption}</small></div><div>']
    if item.get('cell'):
        parts.append(f'<small>Cell {item["cell"]}</small>')
    place=item.get('place')
    if place:
        detail=place['source']+(f" · {place['score']:.1%}" if 'score' in place else '')
        parts.append(f'<small>Location · {esc(detail)}</small>')
    if item.get('supplemental'):
        parts.append('<small>Additional tile detection · verify</small>')
    for text,score,source in options:
        confidence=f'{score:.1%}' if score is not None else 'No model score'
        prefix=(esc(place['name'])+' · ') if place else ''
        parts.append(f'<div class="option"><b>{prefix}{plate_html(text)}</b><span>{confidence}</span></div><small>{esc(source)}</small>')
    if item.get('parallel'):
        parts.append(f'<div class="option"><b>{plate_html(item["parallel"])}</b><span>{item["parallelScore"]:.1%}</span></div><small>Arabic line · same registration · verify both scripts</small>')
    if not options:
        parts.append('Extraction only' if crop else 'No consistent reading')
    parts.append('</div></div>')
    for hit in hits:
        decision=hit.get('decision')
        outcome=(decision['status']+' by '+decision['actor']+' at '+decision['when']) if decision else hit.get('holdReason','Unverified suggestion')
        matched='' if options and key(options[0][0])==key(hit['plate']) else ' · '+plate_html(hit['plate'])
        parts.append(f"<p>{esc(hit['kind'])}{matched} · {esc(outcome)} · {hit['known']}/{hit['total']} positions</p>")
    parts.append('<details><summary>Supporting evidence</summary>')
    return parts


def track_evidence(t,crop):
    parts=[f'''<h3>Track {t['number']} · Frames {t['start']+1}–{t['end']+1}</h3>
        <p>{t['count']} sightings · {len(t['views'])} retained views</p>
        <img src="{esc(t['overview'])}" alt="Source location">''']
    result=t.get('result')
    if result:
        parts.append(f"<h3>Combined suggestion {plate_html(result['text'])} · {result['score']:.1%} mean visible character score</h3>")
        parts.append(' '.join(f"{plate_html(s['char'])} [{', '.join(str(k+1) for k in s['frames']) or 'unknown'}]" for s in result.get('slots',[])))
    elif not crop:
        parts.append('<p>No consistent reading. Review the individual views.</p>')
    if t.get('motionSuggestion'):
        parts.append('<p>Motion correction for review only · '+plate_html(t['motionSuggestion'])+'</p>')
    sr=t.get('superres')
    if sr:
        frames=', '.join(str(i+1) for i in sr['frames'])
        reading=sr['readings'][0]['text'] if sr['readings'] else 'No reading'
        parts.append(f'<p>2× super-resolution · frames {frames} · review only · {plate_html(reading)}</p><img src="{esc(sr["crop"])}" alt="Reconstruction">')
        if sr.get('candidate'):
            parts.append(f'<p>Review candidate {plate_html(sr["candidate"])} · excluded from automatic matching</p>')
        if sr.get('warning'):parts.append(f'<p>{esc(sr["warning"])}</p>')
        for e in sr.get('evidence',[]):
            parts.append(f'<p>Position {e["position"]} · {plate_html(e["char"])} · supporting frames {[i+1 for i in e["agree"]]} · conflicting frames {[i+1 for i in e["disagree"]]}</p>')
    if t.get('combined'):
        parts.append(f"""<p>Aligned median of {t['aligned']} views</p><img src="{t['combined']}" alt="Composite plate">""")
        parts.extend(f"<p>Composite candidate {plate_html(a['text'])} · {a['score']:.2%}</p>" for a in t['candidates'])
    for v in t['views']:
        when = f"{v['time']:.3f} s" if v['time'] is not None else 'timing unavailable'
        parts.append(f"""<article><img alt="Plate crop" src="{v['crop']}">
        <p>Frame {v['frame']+1} · {when} · Detection {v['score']:.1%} · Box {v['box']}</p>""")
        parts.append(optical(v))
        parts.extend(f"<p>{plate_html(a['text'])} · {a['score']:.2%} · {esc(a.get('view','Original'))}</p>" for a in v['readings'])
        parts.append('</article>')
    return parts


def render(job):
    title = esc(job['name'])
    review = 'Reviewer approved' if job['mode']=='guided' else 'Automatic · unreviewed'
    script = 'Extraction only' if job['crop'] else ('Latin OCR' if job['script']=='latin' else 'Reviewer selected language' if job['script']=='ask' else 'Experimental Arabic / Persian OCR · check digit shapes and ordering')
    parts = [f"""<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1">
    <title>Platewise — {title}</title>
    <style>body{{margin:5% auto;padding:0 5%;max-width:850px;color:#173137;font:16px/1.5 system-ui;overflow-wrap:anywhere}}
    h1{{letter-spacing:-1px}}h2{{border-top:1px solid #acc5bf;padding-top:15px}}
    article{{break-inside:avoid;border-bottom:1px solid #cdd;padding:12px 0}}
    img{{max-width:100%;max-height:320px}}article img{{width:200px;vertical-align:middle}}
    b,button{{color:#016456}}button{{float:right;padding:10px 16px;cursor:pointer}}
    .vehicle{{margin:18px 0;border:1px solid #c9dcd9;border-radius:14px;padding:18px}}
    .vehicle h2{{font-size:17px;margin:0 0 14px;border:0;padding:0}}
    .summary{{display:grid;grid-template-columns:minmax(150px,34%) 1fr;gap:20px;align-items:center;break-inside:avoid}}
    .summary img{{width:100%;max-height:134px;object-fit:contain;background:#edf4f3;border-radius:6px}}
    .option{{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:6px 0}}
    .option b{{font-size:19px}}.option:first-child b{{font-size:24px}}
    small{{display:block;color:#526969;font-size:13px}}
    details{{border-top:1px solid #d7e5e3;margin-top:14px;padding-top:12px}}
    summary{{cursor:pointer;color:#016456;font-weight:600}}
    @media(max-width:580px){{.summary{{grid-template-columns:1fr}}}}
    @media print{{button,summary,details:not([open]){{display:none!important}}.vehicle:not(:has(details[open])){{break-inside:avoid}}}}</style>
    <script defer src="/static/print.js"></script><button id="print">Print / Save PDF</button><b>Platewise / Recovery report</b>
    <h1>{title}</h1><p>{review} · {script} · {esc(job['sampling'])}</p>
    <p>Scores describe model confidence and are uncalibrated. Check each suggestion against the source.
    A ? marks a gap. Partial scores cover only the displayed characters. The first reading is the selected result. Combined scores average visible character scores. Up to two alternatives show the strongest score for each reading. Expand supporting evidence for all views. Printing includes only expanded evidence.</p>"""]

    alerts={}
    for hit in job.get('alerts',[]):
        alerts.setdefault(hit['location'],[]).append(hit)
    if job.get('video'):
        tracks=job.get('tracks',[])
        by_number={t['number']:t for t in tracks}
        rows=[t for t in tracks if not t.get('duplicateOf') and not t.get('excluded')
              and (job['crop'] or not t.get('uncertain'))]
        parts.append(f"<p>{len(rows)} results · Partial minimum {job.get('minKnown',4)} known characters</p>")
        if not rows:
            parts.append('<p>No vehicle results. Check the original job for uncertain detections.</p>')
        for number,t in enumerate(rows,1):
            group=[t]+[by_number[n] for n in t.get('related',[]) if n in by_number and not by_number[n].get('excluded')]
            views=[v for member in group for v in member['views']]
            hits=[hit for member in group for hit in alerts.get('Track '+str(member['number']),[])]
            parts.extend(card(number,t,views,hits,True,job['crop']))
            for member in group:
                parts.extend(track_evidence(member,job['crop']))
            parts.append('</details></section>')
        return ''.join(parts)+'</html>'
    number=0
    for f in job['frames']:
        if not f['plates']:
            parts.append('<p>No plate detected in this frame.</p>')
        for p in f['plates']:
            number+=1
            parts.extend(card(number,p,[p],alerts.get('Plate '+str(number),[]),False,job['crop']))
            parts.append(f'''<p>{esc(f['methods'])}</p><img alt="Plate locations" src="{esc(f['annotated'])}">
                <article><img alt="Original plate" src="{esc(p['crop'])}">
                <img alt="Processed plate" src="{esc(p['corrected'])}">
                <p>{esc(p.get('script',job['script']).title())} · {'Grid crop' if p['score'] is None else 'Detection '+format(p['score'],'.1%')} · Source box {p['box']}<br>
                Original and processed crop · {esc(p['methods'])}</p>''')
            parts.append(optical(p))
            for a in p['readings']:
                parts.append(f"<p>{plate_html(a['text'])} · {a['score']:.2%} · {esc(a.get('view','Original'))}</p>")
            parts.append('</article></details></section>')
    return ''.join(parts)+'</html>'


def records(job):
    if job.get('video'):
        indexed={t['number']:t for t in job.get('tracks',[])}
        for t in indexed.values():
            if t.get('duplicateOf') or t.get('excluded') or t.get('uncertain'):
                continue
            group=[t]+[indexed[n] for n in t.get('related',[]) if n in indexed and not indexed[n].get('excluded')]
            yield t,[v for member in group for v in member['views']]
    else:
        for frame in job['frames']:
            for plate in frame['plates']:
                yield plate,[plate]


def export_rows(job):
    """One primary model result per report card, keeping corrections separate."""
    rows=[]
    for n,(item,views) in enumerate(records(job),1):
        options=list(interpretations({**item,'correction':None},views,bool(job.get('video'))))
        text,score,_=options[0] if options else ('',None,None)
        rows.append([job['name'],n,text,latin_digits(text),score,item.get('correction') or '',
                     *[options[i][0] if i<len(options) else '' for i in (1,2)],
                     'Read' if text else 'Unreadable',job['id']])
    return rows or [[job['name'],None,'','',None,'','','','No detection',job['id']]]
