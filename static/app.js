const $ = s => document.querySelector(s)
const escapeHTML = value => String(value).replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[c])
const latinDigits = text => String(text).replace(/[٠-٩۰-۹]/g,c=>String(c.charCodeAt(0)%16))
function plateHTML(value){
  const latin=latinDigits(value)
  const original='<bdo dir="ltr">'+escapeHTML(value)+'</bdo>'
  return latin===value?original:original+' / <bdo dir="ltr" aria-label="Latin digits">'+escapeHTML(latin)+'</bdo>'
}
function plateText(value){
  const latin=latinDigits(value)
  return latin===value?value:'\u202d'+value+'\u202c / \u202d'+latin+'\u202c'
}
const limits = 'Latin recognition covers A–Z and 0–9. Choose Egypt · Arabic or Iran · Farsi for supported layouts. Other Arabic and Persian readings are experimental. Check digit shapes and reading order. Model scores are uncalibrated.'
$('.limits').textContent = limits
$('#info').onclick = () => $('#guide').showModal()
for (const btn of document.querySelectorAll('.close')) btn.onclick = () => btn.closest('dialog').close()
const review = $('#review')
let mode = 'guided', files = [], jobs = [], active, busy = false, generation = 0
const stages = ['', 'Enhancement', 'Extraction', 'Recognition']
const states = {queued:'Queued', running:'Running', paused:'Paused', review:'Needs review', stopped:'Stopped', done:'Complete', failed:'Failed'}
function setMode(selected) {
  mode = selected
  for (const b of document.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed', b.dataset.mode === selected)
  $('#explain').textContent = selected === 'guided' ? 'Approve each stage before continuing.' : ($('#script').value==='ask'?'Pause only for language input.':'Run every stage without approval.')
}
$('#script').onchange=()=>setMode(mode)
for (const b of document.querySelectorAll('[data-mode]')) b.onclick = () => setMode(b.dataset.mode)
const fileScripts=new WeakMap()
function fileLanguage(file,i) {
  if(!file.type.startsWith('video/') && !/\.(mp4|mov|avi|m4v|mkv|webm|3gp|ts|m2ts|mts|mpeg|mpg|wmv|flv|h265|h264|hevc|dav)$/i.test(file.name))return ''
  const options=[['','Batch setting'],...Array.from($('#script').options,o=>[o.value,o.text])]
  return '<select class="movieLanguage" aria-label="Language for movie '+(i+1)+'" data-file-language="'+i+'">'+options.map(([v,label])=>'<option value="'+v+'" '+(fileScripts.get(file)===v?'selected':'')+'>'+escapeHTML(label)+'</option>').join('')+'</select>'
}
$('#batch').onchange=e=>{
  if(e.target.hasAttribute('data-file-language'))fileScripts.set(files[Number(e.target.dataset.fileLanguage)],e.target.value)
}
function showFiles() {
  $('#batch').innerHTML = files.map((f,i) => `<div class="item"><span>${i+1}. ${escapeHTML(f.name)}</span>${fileLanguage(f,i)}<small>${(f.size/1048576).toFixed(1)} MB</small>${i?'<button title="Move earlier" aria-label="Move earlier" data-earlier="'+i+'">↑</button>':''}<button data-remove="${i}" aria-label="Remove ${escapeHTML(f.name)}">×</button></div>`).join('')
  $('#start').disabled = !files.length || busy
}
$('#batch').onclick = e => {
  if (e.target.hasAttribute('data-earlier')) {
    const i=Number(e.target.dataset.earlier)
    files.splice(i-1,0,files.splice(i,1)[0])
    showFiles()
  }
  if (e.target.hasAttribute('data-remove')) {
    files.splice(+e.target.dataset.remove,1)
    showFiles()
  }
}
function add(items) {
  files.push(...items)
  showFiles()
  $('#notice').textContent = ''
}
$('#drop').onclick = () => $('#files').click()
$('#files').onchange = e => { add(e.target.files); e.target.value = '' }
$('#drop').ondragover = e => { e.preventDefault(); $('#drop').classList.add('drag') }
$('#drop').ondragleave = () => $('#drop').classList.remove('drag')
$('#drop').ondrop = e => {
  e.preventDefault()
  $('#drop').classList.remove('drag')
  add(e.dataTransfer.files)
}
$('#sample').onclick = async () => {
  try {
    const res = await fetch('/static/car.jpg')
    if (!res.ok) throw Error()
    add([new File([await res.blob()], 'Sample.jpg', {type:'image/jpeg'})])
  } catch { $('#notice').textContent = 'Could not load the sample.' }
}
async function request(url, options) {
  const res = await fetch(url, options)
  if (!res.ok) {
    const message = await res.json().catch(() => ({}))
    throw Error(message.error || 'Request failed. Please try again.')
  }
  return res
}
$('#collage').onchange=()=>{$('#gridSettings').hidden=!$('#collage').checked}
$('#start').onclick = async () => {
  const grid=$('#collage').checked
  if(grid&&(!$('#gridH').reportValidity()||!$('#gridW').reportValidity()))return
  if(grid&&Number($('#gridH').value)*Number($('#gridW').value)>144){
    $('#notice').textContent='Use at most 144 cells per image.'
    return
  }
  const layoutOptions='&layout='+$('#plateLayout').value+'&markers='+($('#markers').checked?1:0)+
    (grid?'&grid='+$('#gridH').value+'x'+$('#gridW').value:'')
  const minimum=$('#minKnown')
  if(!minimum.reportValidity())return
  const minimumValue=minimum.value
  try{if(settings.account)localStorage.setItem('pw.minimum.'+settings.account,minimumValue)}catch{}
  busy = true
  const batch = files.splice(0)
  const batchScript=$('#script').value, batchMode=mode
  const mapped=['parallel','dubai'].includes($('#plateLayout').value)
  const errors = []
  showFiles()
  for (const [index,file] of batch.entries()) {
    $('#start span').textContent = 'Uploading ' + (index+1) + '/' + batch.length
    const chosen=fileScripts.get(file)||batchScript
    const script=mapped&&chosen!=='crop'?'latin':chosen
    const opts=layoutOptions+'&minKnown='+minimumValue+'&mode='+batchMode+(script==='crop'?'&crop=1':'&script='+script)
    try {
      await request('/api/jobs?name='+encodeURIComponent(file.name)+opts,{method:'POST',body:file})
      if(index===batch.length-1 || index%10===0)await refresh()
    } catch (e) { files.push(file); errors.push(file.name + ' — ' + e.message) }
  }
  $('#notice').textContent = errors.join(' • ')
  busy = false
  $('#start span').textContent = 'Start processing'
  showFiles()
  if (!errors.length) $('#queue').scrollIntoView({block:'nearest'})
}
function controls(job, detail) {
  const action = (verb,title,style='') => `<button class="${style}" data-rev="${job.revision||0}" data-action="${verb}" data-stage="${job.stage}">${title}</button>`
  let html = ''
  if (['queued','running'].includes(job.status)) html += action('pause','Pause')
  if (['paused','stopped','failed'].includes(job.status) ||
      (job.status==='queued' && !jobs.some(j=>j.status==='running') && Date.now()-progressAt>=10000))
    html += action('resume','Resume','primary')
  if (['queued','running','paused','review'].includes(job.status)) html += action('stop','Stop')
  if(settings.admin)html += action('delete','Delete','danger')
  if (!detail) html += action('open',job.status==='review' ? 'Review' : 'Details',job.status==='review' ? 'primary' : '')
  if (detail && job.status === 'review') html += action('approve',job.stage === (job.crop ? 2 : 3) ? 'Approve entire report' : 'Approve whole job stage','primary')
  if (detail && job.status === 'done' && !job.crop) html += `<a href="/static/compare.html?job=${encodeURIComponent(job.id)}" target="_blank" rel="noopener">Excel &amp; accuracy</a>`
  if (job.status === 'done') html += `<a class="primary" href="/report/${encodeURIComponent(job.id)}" target="_blank" rel="noopener">View report</a>`
  return html
}
const percent = x => x >= .9995 ? '≥99.95%' : (100*x).toFixed(1)+'%'
function describe(j) {
  return (j.owner?escapeHTML(j.owner)+' · ':'')+`${j.mode==='auto'?'Automatic':'Guided'} · ${j.crop?'Extract only · ':j.script==='ask'?'Reviewer language · ':j.script==='eg'?'Egypt · ':j.script==='ir'?'Iran · ':j.script==='arabic'?'Arabic · ':j.script==='persian'?'Persian · ':'Latin · '}${stages[j.stage]||'Preparing'}`
}
function badge(j) {
  return `<span class="status ${escapeHTML(j.status)}">${states[j.status]}${j.status==="queued"?" #"+j.queuePosition:""}${j.status==='running'?(j.video && j.stage===2?' '+(j.scanned||0)+' frames':' '+Math.round(j.progress)+'%'):''}</span>`
}
function figure(url,title) {
  return `<figure><figcaption>${escapeHTML(title)}</figcaption><a href="${escapeHTML(url)}" target="_blank" rel="noopener"><img loading="lazy" src="${escapeHTML(url)}" alt="${escapeHTML(title)}"></a></figure>`
}
function locationLabel(item){
  const place=item.place
  return (item.supplemental?'<small>Additional tile detection · verify</small> ':'')+(item.cell?'<small>Cell '+item.cell+'</small> ':'')+(place?
    '<b>'+escapeHTML(place.name)+'</b> <small>'+escapeHTML(place.source)+(place.score==null?'':' · '+percent(place.score))+'</small> ':'')+
    (item.parallel?'<p>Arabic line · '+plateHTML(item.parallel)+' · '+percent(item.parallelScore)+' · verify both scripts</p>':'')
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-place]')
  if(!b||!active)return
  const value=prompt('Country or city prefix. Clear to remove it.',b.dataset.current)
  if(value===null)return
  try{
    await request('/api/jobs/'+active+'/place?index='+b.dataset.place+'&revision='+b.dataset.rev,{method:'POST',body:value.trim()||' '})
    await refresh()
  }catch(err){alert(err.message)}
})
function correction(j,item,index,url){
  if(j.crop || j.stage!==3 || !['done','review'].includes(j.status))return ''
  return '<div class="tools"><button data-train="'+escapeHTML(url)+'">Inspect character</button><button data-layout="'+escapeHTML(item.script||j.script)+'" data-current="'+escapeHTML(item.correction||'')+'" data-rev="'+(j.revision||0)+'" data-correct="'+index+'">Enter reading</button>'+'<button data-place="'+index+'" data-rev="'+(j.revision||0)+'" data-current="'+escapeHTML(item.place?.name||'')+'">Country / city</button>'+(item.correction?'Reviewer · '+plateHTML(item.correction):'')+'</div>'
}
function opticalView(item){
  const checks=(item.checks||[]).map(c=>'<div>'+figure(c.crop,c.method)+''+plateHTML(c.text||'No reading')+'</div>').join('')
  return (checks?'<details><summary>Compare recovery methods</summary><small>Same image · inspection only</small><div class="methodViews">'+checks+'</div></details>':'')+ (item.optical ? '<details><summary>'+escapeHTML(item.optical_method)+'</summary>'+figure(item.optical,'Additional OCR view')+'</details>' : '')
}
function srView(sr){
  if(!sr)return ''
  const ids=frames=>frames.map(f=>f+1).join(', ')||'none'
  const evidence=(sr.evidence||[]).map(e=>'<p>Position '+e.position+' · '+plateHTML(e.char)+'<br>Supporting frames '+ids(e.agree)+' · Conflicting frames '+ids(e.disagree)+'</p>').join('')
  return '<details><summary>2× super-resolution · '+sr.frames.length+' frames</summary>'+figure(sr.crop,'Source frames '+ids(sr.frames))+
    '<p>Reconstruction · '+plateHTML(sr.readings[0]?.text||'No reading')+'</p>'+
    (sr.candidate?'<strong>Review candidate · '+plateHTML(sr.candidate)+'</strong>':'')+
    '<p>'+escapeHTML(sr.warning||'')+' · Review only. Excluded from automatic matching.</p>'+evidence+'</details>'
}
function track(t,j){
  const best=t.views[t.preferred||0]
  const r=t.result
  const reading = a=>'<p>'+plateHTML(a.text)+' · '+percent(a.score)+' '+escapeHTML(a.view||'')+'</p>'
  const views=t.views.map(v=>'<div class="row">'+figure(v.crop,'Frame '+(v.frame+1)+(v.time==null?'':' · '+v.time.toFixed(3)+' s'))+'<div>'+percent(v.score)+' detection score<br><small>'+escapeHTML(v.methods||'')+'</small>'+opticalView(v)+v.readings.map(reading).join('')+'</div><button data-train="'+escapeHTML(v.crop)+'">Inspect character</button></div>').join('')
  return '<section class="track"><strong>'+(t.excluded?'Excluded object ':t.uncertain?'Unverified object ':t.duplicateOf?'Additional sighting ':'Vehicle ')+t.number+'</strong><p class="meta">Frames '+(t.start+1)+'–'+(t.end+1)+' · '+t.count+' sightings · '+t.views.length+' retained</p>'+
    '<div class="pair">'+figure(t.overview,'Source location')+figure(best.crop,'Best evidence · frame '+(best.frame+1))+'</div>'+
    locationLabel(t)+(r?'<p class="readout">'+plateHTML(r.text)+' · '+percent(r.score)+' mean visible character score</p><small>Supporting frames · '+r.slots.map(s=>''+plateHTML(s.char)+' ['+s.frames.map(f=>f+1).join(', ')+']').join(' ')+'</small>':('result' in t?'<p>No consistent reading. Inspect the individual frames.</p>':''))+
    (t.combined?figure(t.combined,'Aligned median · '+t.aligned+' frames')+t.candidates.map(reading).join(''):'')+
    (t.belowMinimum?'<p>Below the minimum of '+j.minKnown+' known characters.</p>':'')+
    (t.motionSuggestion?'<p>Motion correction for review only · '+plateHTML(t.motionSuggestion)+'</p>':'')+
    (r?.completeFrame!=null?'<p>Complete view found in frame '+(r.completeFrame+1)+'. Earlier fragments are retained below.</p>':'')+
    srView(t.superres)+language(j,t.number-1)+(t.excluded?'':correction(j,t,t.number-1,best.crop))+
    (j.vehicleCount!=null&&['review','done'].includes(j.status)&&!j.crop?'<button data-exclude="'+(t.number-1)+'" data-value="'+(t.excluded?0:1)+'">'+(t.excluded?'Restore detection':'Not a plate')+'</button>':'')+'<details><summary>Source frames and alternatives</summary>'+views+'</details></section>'
}
document.addEventListener('click',async e=>{
  if(e.target.dataset.train)openTrainer(e.target.dataset.train)
  if(e.target.hasAttribute('data-correct')){
    const key=active, rev=e.target.dataset.rev
    const value=await editReading(e.target)
    if(value===null)return
    try{
      await request('/api/jobs/'+key+'/correct?revision='+rev+'&index='+e.target.dataset.correct,{method:'POST',body:value})
      await refresh()
    }catch(err){alert(err.message)}
  }
})
function frame(f,i,j) {
  const crops = f.plates.map((p,k) => {
    const readings = (p.readings || []).map(r => `<div>${plateHTML(r.text)} · ${percent(r.score)} reading score <small>${escapeHTML(r.view||"Original")}</small></div>`).join('')
    return `<div class="row">${figure(p.crop,'Original crop')}${figure(p.corrected,'Processed crop')}<div>${p.vehicle===0&&!j.crop?"Vehicle unverified · ":""}${p.score==null?'Grid crop':percent(p.score)+' detection score'}<br><small>${escapeHTML(p.methods)}</small><br><small>Box ${escapeHTML(p.box.join(', '))}</small>${opticalView(p)}</div><div>${locationLabel(p)}${readings || (j.stage===3 && !j.crop && ['review','done'].includes(j.status)?'No supported reading':'')}</div></div>${language(j,k)+correction(j,p,k,p.crop)}`
  }).join('')
  return `<section class="frame"><strong>${f.time==null?'Frame '+(f.frame_index+1)+' · timing unavailable':'Sample '+(i+1)+' · '+Number(f.time).toFixed(3)+' s'}</strong>
    <p class="meta">${escapeHTML(f.methods)}</p>
    <div class="pair">${figure(f.original,'Original')}${figure(f.enhanced,'Enhanced')}</div>
    ${f.annotated ? figure(f.annotated,'Plate locations') + (crops || '<p class="meta">No plate detected in this frame.</p>') : crops}</section>`
}
function update(el,html) {
  if (el.rendered !== html) {
    el.innerHTML = html
    el.rendered = html
  }
}
function movieResults(j){
  const rows=j.tracks||[]
  if(!rows.length)return ['review','done'].includes(j.status)?'No plates detected.':'Scanning video…'
  if(j.stage===2 && !j.crop) {
    if(j.status!=='review')return '<p>Scanning every frame. Repeat sightings will be grouped after recognition.</p>'
    return language(j,-1)+'<p>Approve once for the whole movie. Platewise groups repeat sightings after reading the characters.</p><details><summary>Inspect raw detections ('+rows.length+')</summary>'+rows.map(t=>track(t,j)).join('')+'</details>'
  }
  if(j.stage===3 && j.groupingPending && !['failed','stopped'].includes(j.status))
    return '<p>Reading plates and grouping repeat sightings…</p>'
  const visible=rows.filter(t=>!t.duplicateOf)
  function group(t){
    const others=(t.related||[]).map(n=>track(rows[n-1],j)).join('')
    return track(t,j)+(others?'<details><summary>Other sightings of this vehicle ('+t.related.length+')</summary>'+others+'</details>':'')
  }
  const uncertain=visible.filter(t=>t.uncertain)
  const main=visible.filter(t=>!t.uncertain).sort((a,b)=>a.start-b.start)
  if(j.crop)return rows.map(t=>track(t,j)).join('')
  const settings=j.vehicleCount!=null&&['review','done'].includes(j.status)?
    '<div class="mission"><label>Partial plate minimum <input id="reviewMinimum" type="number" min="1" max="15" required value="'+(j.minKnown||4)+'"></label> <button id="applyMinimum" data-rev="'+(j.revision||0)+'">Apply without rescanning</button><p>Full readings take priority. Other evidence stays available below.</p></div>':''
  return settings+main.map(group).join('')+
    (uncertain.length?'<details class="filtered"><summary>Other detections ('+uncertain.length+') · inspect possible signs or missed vehicles</summary><p>These objects do not trigger automatic alerts. Check the original before entering any correction.</p>'+uncertain.map(group).join('')+'</details>':'')
}
function render() {
  const visible=visibleJobs()
  $('#count').textContent = visible.length
  $('#removeJobs').hidden=!settings.account||!settings.admin||!visible.length
  $('#clearList').disabled=!visible.some(clearable)
  $('#batchOpen').disabled=!visible.some(reviewable)
  $('#restoreList').hidden=visible.length===jobs.length
  $('#restoreList').textContent='Restore hidden ('+(jobs.length-visible.length)+')'
  update($('#jobs'),visible.map(j => `<div class="job" data-job="${escapeHTML(j.id)}"><button class="name" data-action="open">${escapeHTML(j.name)}<small>${describe(j)}</small></button>${badge(j)}${controls(j,false)}</div>`).join('') || '<p class="empty">Your jobs will appear here when processing starts.</p>')
  update($('#watchHits'), jobs.filter(j=>j.alerts?.some(h=>!h.decision)).map(j=>'<div data-job="'+j.id+'"><button class="match" data-action="open">'+escapeHTML(j.name)+' · '+j.alerts.filter(h=>!h.decision).length+' unverified watchlist suggestion(s) · Review</button></div>').join(''))
  if (!active) return
  const job = jobs.find(j=>j.id===active)
  if (!job) {update($('#result'),'');return review.close()}
  if(!job.frames)return
  $('#jobTitle').textContent = job.name
  update($('#result'),`${badge(job)} <b>${describe(job)}</b><p class="meta">${escapeHTML(job.sampling || '')}</p>
    <p class="meta">${job.crop?'Extraction only. Text recognition is off.':limits}</p>
    ${hits(job)}
    ${job.error?'<p class="error">'+escapeHTML(job.error)+'</p>':''}
    ${job.video && job.stage>=2 ? movieResults(job):job.frames.map((f,i)=>frame(f,i,job)).join('')}`)
  update($('#actions'),controls(job,true))
}
review.onclose = () => { active = null; if(batch.open) loadBatch(true) }
document.addEventListener('click',async e => {
  if(e.target.dataset.exclude!=null && active){
    try{
      await request('/api/jobs/'+encodeURIComponent(active)+'/exclude?index='+e.target.dataset.exclude+'&value='+e.target.dataset.value,{method:'POST'})
      await refresh()
    }catch(err){alert(err.message)}
    return
  }
  if(e.target.id==='applyMinimum'){
    const input=$('#reviewMinimum')
    if(!input.reportValidity())return
    try {
      await request('/api/jobs/'+encodeURIComponent(active)+'/minimum?value='+input.value+'&revision='+e.target.dataset.rev,{method:'POST'})
      await refresh()
    }catch(err){alert(err.message)}
    return
  }
  const btn = e.target.closest('[data-action]')
  if (!btn) return
  const id = btn.closest('[data-job]')?.dataset.job || active
  const action = btn.dataset.action
  if (action === 'open') {
    active = id
    await refresh()
    if(!jobs.find(j=>j.id===id)?.frames){active=null;return}
    review.showModal()
    review.scrollTop = 0
    return
  }
  if (action === 'delete' && !confirm('Permanently delete this job, its files and its results?')) return
  btn.disabled = true
  try {
    const selections=[...review.querySelectorAll('[data-language]')].map(s=>s.value)
    if(action==='approve' && selections.includes('ask'))throw Error('Choose a language or keep the crops only.')
    await request('/api/jobs/'+encodeURIComponent(id)+'/'+action+'?revision='+btn.dataset.rev+(action==='approve'?'&stage='+btn.dataset.stage:''),{method:'POST',body:action==='approve'&&selections.length?JSON.stringify(selections):null})
    await refresh()
    if (action==='approve') review.scrollTop = 0
  } catch (err) { alert(err.message) }
  finally { btn.disabled = false }
})
let lastProgress='',progressAt=0
function queueStatus(list){
  const running=list.find(j=>j.status==='running')
  const first=running||list.find(j=>j.status==='queued')
  const panel=$('#queueState')
  if(!first){lastProgress='';panel.textContent='';return}
  const now=Date.now()
  const mark=[first.id,first.status,first.stage,first.scanned,first.progress].join('/')
  if(mark!==lastProgress){lastProgress=mark;progressAt=now}
  const elapsed=Math.floor((now-progressAt)/1000)
  panel.textContent=running?
    (elapsed>=45?'No progress update for '+elapsed+' seconds. Processing may still be active. Open Details before resubmitting.':
     'Processing '+running.name+' · '+stages[running.stage]):
    (elapsed>=10?'Waiting for the processor for '+elapsed+' seconds. Checking automatically. You can also choose Resume.':'Starting the next job…')
}
async function refresh() {
  const id = ++generation
  const controller=new AbortController()
  const timeout=setTimeout(()=>controller.abort(),15000)
  try {
    const list = await (await request('/api/jobs?detail='+encodeURIComponent(active||'-'),{signal:controller.signal})).json()
    if (id !== generation) return
    let queued=0
    for(const j of list)if(j.status==="queued")j.queuePosition=++queued
    jobs = list
    queueStatus(list)
    notifyMatches()
    render()
    if ($('#notice').textContent === 'Waiting for local server…') $('#notice').textContent = ''
  } catch (e) { if(id===generation){console.error(e); $('#notice').textContent = 'Waiting for local server…'} }
  finally {clearTimeout(timeout)}
}
async function poll() { await refresh(); setTimeout(poll,1300) }
poll()

function language(j,k){
  if(j.crop)return ''
  if(j.stage===3){
    const entry=j.video?j.tracks[k]:j.frames[0].plates[k]
    return '<small>Language · '+escapeHTML(entry.script||j.script)+'</small>'
  }
  if(j.status!=='review'||j.stage!==2||(j.video&&k!==-1))return ''
  return '<label class="lang">'+(j.video?'Language for this entire movie':'Plate language')+' <select data-language="'+k+'">'+
    [['ask','Choose language'],['latin','Latin'],['eg','Egypt · Arabic'],['ir','Iran · Farsi'],['arabic','Arabic'],['persian','Persian'],['skip','Unknown · keep crop only']].map(([v,s])=>'<option value="'+v+'" '+(v===j.script?'selected':'')+'>'+s+'</option>').join('')+'</select></label>'
}
function hits(j){
  return (j.alerts||[]).map(a=>{
    const state=a.decision
    const buttons=state?'':(['review','done'].includes(j.status)?
      ['confirmed','dismissed'].map(v=>'<button data-decide="'+v+'" data-key="'+a.key+'" data-rev="'+(j.revision||0)+'">'+(v==='confirmed'?'Confirm after source check':'Dismiss suggestion')+'</button>').join(''):'')
    return '<div class="hit"><img alt="Watchlist evidence" src="'+escapeHTML(a.crop)+'"><div><b>'+escapeHTML(a.kind)+' · '+plateHTML(a.plate)+'</b><br>'+escapeHTML(a.location)+' · '+plateHTML(a.read)+' · '+a.known+'/'+a.total+' positions · '+(a.reviewer?'Reviewer':percent(a.score)+' model score')+'<p>'+(state?escapeHTML(state.status+' by '+state.actor+' · '+state.when):a.holdReason?escapeHTML(a.holdReason)+' · Check the source.':'Unverified suggestion. Compare the original source before acting.')+'</p>'+buttons+'</div></div>'
  }).join('')
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-decide]')
  if(!b||!active)return
  if(!confirm(b.dataset.decide==='confirmed'?'Have you checked this match against the original source?':'Dismiss this watchlist suggestion?'))return
  b.disabled=true
  try{
    await request('/api/jobs/'+active+'/decision?'+new URLSearchParams({revision:b.dataset.rev,hit:b.dataset.key,choice:b.dataset.decide}),{method:'POST'})
  }catch(err){alert(err.message)}
  finally{b.disabled=false;await refresh()}
})
const listDialog=$('#watchDialog'), listNote=$('#listNote')
function watchDigits(){
  const raw=$('#plateList').value,latin=latinDigits(raw)
  const region=$('#digitRegion').value
  const digits=({eg:'٠١٢٣٤٥٦٧٨٩',arabic:'٠١٢٣٤٥٦٧٨٩',ir:'۰۱۲۳۴۵۶۷۸۹',persian:'۰۱۲۳۴۵۶۷۸۹'})[region]
  const local=digits?raw.replace(/[0-9]/g,c=>digits[Number(c)]):region==='latin'?latin:raw
  const label=local===raw?'Latin digits':local===latin?'Saved as Latin digits':'Saved digits  /  Latin digits'
  $('#digitLabel').textContent=label
  $('#watchDigits').setAttribute('aria-label',label)
  $('#digitLabel').hidden=$('#watchDigits').hidden=latin===raw&&local===raw
  $('#watchDigits').value=local===raw||local===latin?latin:local.split('\n').map(row=>row===latinDigits(row)?row:row+'  /  '+latinDigits(row)).join('\n')
}
$('#digitRegion').onchange=watchDigits
$('#plateList').addEventListener('input',watchDigits)
let watchRevision=''
$('#watch').onclick=async()=>{
  try{
    const response=await request('/api/watchlist')
    watchRevision=response.headers.get('X-Watch-Revision')||''
    $('#plateList').value=(await response.json()).join('\n')
    listNote.textContent=''
    $('#digitRegion').value=['eg','ir','persian','arabic'].includes($('#script').value)?$('#script').value:''
    watchDigits()
    listDialog.showModal()
  }catch(e){alert(e.message)}
}
$('#listType').onchange=()=>{
  $('#listScript').hidden=$('#listType').value==='table'
  $('#listFile').value=''
}
$('#listFile').onchange=async e=>{
  const file=e.target.files[0]
  if(!file)return
  let kind=$('#listType').value
  try{
    if(kind==='table'){
      kind=file.name.split('.').pop().toLowerCase()
      if(!['xlsx','csv','txt'].includes(kind))throw Error('Select the image type first or use XLSX, CSV or TXT.')
    }else if(!$('#listScript').value)throw Error('Choose the language before adding an image.')
    listNote.textContent='Reading file…'
    const lines=await (await request('/api/watchlist?preview=1&kind='+kind+'&script='+$('#listScript').value,{method:'POST',body:file})).json()
    $('#plateList').value=[$('#plateList').value.trim(),...lines].filter(Boolean).join('\n')
    watchDigits()
    listNote.textContent=lines.length+' rows added. Verify every entry before saving.'
  }catch(err){listNote.textContent=err.message}
  finally{e.target.value=''}
}
$('#saveList').onclick=async()=>{
  try{
    const entries=await (await request('/api/watchlist?revision='+watchRevision+'&digits='+$('#digitRegion').value,{method:'POST',body:$('#plateList').value})).json()
    listDialog.close()
    $('#notice').textContent=entries.length+' watchlist entries saved.'
    await refresh()
  }catch(e){listNote.textContent=e.message}
}
$('#testNotify').onclick=async()=>{
  const sent=await (await request('/api/notify',{method:'POST'})).json()
  listNote.textContent=sent.ok?'Test sent. If it did not appear, check macOS notification permissions for Script Editor.':'Desktop notification unavailable.'
}

let settings={admin:true,localAlert:true}
const seenHits=new Set(),attempts=new Map()
function receipt(key){
  if(seenHits.has(key))return true
  try{return localStorage.getItem(key)==='shown'}catch{return false}
}
function shown(key){
  seenHits.add(key)
  attempts.delete(key)
  try{localStorage.setItem(key,'shown')}catch{$('#delivery').textContent='Browser storage unavailable. Notifications may repeat after refresh.'}
}

async function setupWorkspace(){
  try{
    settings=await (await request('/api/settings')).json()
    try{hiddenJobs=new Set(JSON.parse(localStorage.getItem(listKey())||'[]'))}catch{}
    render()
    const option=$('#allAlerts'),pref='pw.allAlerts.'+settings.account
    try{
      option.checked=localStorage.getItem(pref)==='1'
      const saved=Number(localStorage.getItem('pw.minimum.'+settings.account))
      if(Number.isInteger(saved)&&saved>=1&&saved<=15)$('#minKnown').value=saved
    }catch{}
    option.onchange=()=>{
      try{localStorage.setItem(pref,option.checked?'1':'0')}catch{}
      notifyMatches()
    }
    $('.local').innerHTML='<i></i>'+(settings.shared?'Company workspace':'Local processing')
    $('#drop span').textContent='One or more files · Up to '+settings.maxMiB+' MiB each'
    if(!settings.admin){
      $('#saveList').hidden=true
      $('#saveList').style.display='none'
      $('#plateList').readOnly=true
      $('#listFile').hidden=true
      $('#dataset').hidden=true
      $('#teach').style.display='none'
      $('#library').style.display='none'
    }
    if(!settings.localAlert){
      $('#testNotify').textContent='Enable desktop alerts'
      $('#testNotify').onclick=async()=>{
        if(!window.Notification){listNote.textContent='Desktop notifications unavailable here. Use a browser with notification support.';return}
        const state=await Notification.requestPermission()
        if(state==='granted')new Notification('Platewise',{body:'Watchlist notifications enabled.'})
        listNote.textContent=state==='granted'?'Keep this page open to receive alerts.':'Desktop permission was not granted.'
      }
    }
    render()
  }catch{ $('#notice').textContent='Unable to load workspace settings.' }
}
function notifyMatches(){
  if(!settings.account||settings.localAlert)return
  const pending=jobs.flatMap(j=>(j.alerts||[]).filter(h=>!h.decision&&(!h.holdReason||$('#allAlerts').checked)))
  const status=$('#delivery')
  if(!pending.length){status.textContent='';return}
  if(!window.Notification||Notification.permission!=='granted'){
    status.textContent='Desktop alerts are off. Check the review queue or enable alerts in Watchlist.'
    return
  }
  const now=Date.now()
  const keys=pending.map(h=>'pw.alert.'+settings.account+'.'+h.key).filter(k=>!receipt(k))
  if(!keys.length){status.textContent='';return}
  const due=keys.filter(k=>!attempts.has(k)||attempts.get(k).next<=now)
  if(!due.length)return
  for(const k of due){
    const count=(attempts.get(k)?.count||0)+1
    attempts.set(k,{count,next:now+Math.min(300000,15000*2**Math.min(count-1,5))})
  }
  status.textContent='Desktop delivery unconfirmed. Check the review queue. Platewise will retry.'
  try{
    const note=new Notification('Platewise',{body:'Open your workspace to review new suggestions.',tag:'platewise-review'})
    note.onshow=()=>{for(const k of due)shown(k);status.textContent=''}
    note.onerror=()=>{status.textContent='Desktop delivery failed. Check the review queue. Platewise will retry.'}
    note.onclick=()=>{window.focus();note.close()}
  }catch{status.textContent='Desktop delivery failed. Check the review queue. Platewise will retry.'}
}
setupWorkspace()

// Clearing this browser's queue leaves reports and other reviewers' queues intact.
let hiddenJobs=new Set()
const listKey=()=> 'pw.hidden.'+settings.account
const clearable=j=>['done','stopped','failed'].includes(j.status)&&!j.alerts?.some(a=>!a.decision)
const visibleJobs=()=>jobs.filter(j=>!hiddenJobs.has(j.id)||!clearable(j))
const reviewable=j=>['review','done'].includes(j.status)
function changeList(clear){
  hiddenJobs=new Set(clear?jobs.filter(clearable).map(j=>j.id):[])
  $('#listMessage').textContent=clear?'Finished, stopped and failed jobs are hidden. Files and reports are saved. Pending alerts stay visible.':''
  try{localStorage.setItem(listKey(),JSON.stringify([...hiddenJobs]))}
  catch{$('#listMessage').textContent+=' This change lasts until you reload.'}
  render()
}
$('#clearList').onclick=()=>changeList(true)
$('#restoreList').onclick=()=>changeList(false)

const batch=$('#batchReview'), shelf=$('#batchList'), allCards=$('#batchAll'), accept=$('#batchAccept')
let cards=[], rangeAnchor=-1, loading=0, saving=false
function batchBusy(value){
  for(const el of batch.querySelectorAll('button,select,input'))el.disabled=value
  shelf.inert=value
  if(!value)syncBatch()
}
function syncBatch(){
  let count=0, available=0
  for(const c of cards){
    c.box.disabled=c.needsLanguage||saving
    if(!c.needsLanguage)available++
    if(c.box.checked)count++
  }
  allCards.checked=count>0&&count===available
  allCards.indeterminate=count>0&&count<available
  allCards.disabled=!available||saving
  accept.disabled=!count||saving
  accept.textContent=count?'Approve selected ('+count+')':'Approve selected'
}
function thumbnail(url,title){
  return '<span class="proof">'+(url?'<img loading="lazy" alt="'+title+'" src="'+escapeHTML(url)+'">':'Image unavailable')+'<small>'+title+'</small></span>'
}
function drawBatch(){
  shelf.replaceChildren()
  cards.forEach((c,i)=>{
    const row=document.createElement('div')
    row.className='reviewItem'
    row.dataset.job=c.id
    const readings=c.options.map(([text,score,source])=>'<span><strong>'+plateHTML(text)+'</strong> '+(score==null?'':percent(score))+'<small>'+escapeHTML(source==='Selected'?'Primary':source)+'</small></span>').join('')
    const fallback=c.stage===1?'Enhancement preview':c.stage===3?'No supported reading':c.score==null?'Extraction only':percent(c.score)+' detection score'
    row.innerHTML='<label><input type="checkbox"><span class="itemTitle">'+escapeHTML(c.name)+'<small>'+escapeHTML(c.label)+(c.frame!=null?' · Frame '+(c.frame+1):'')+'</small></span>'+
      thumbnail(c.before,'Before')+thumbnail(c.after,'After')+
      '<span class="choices">'+(c.place?escapeHTML(c.place)+'<br>':'')+(readings||fallback)+
      (c.warning?'<small>'+escapeHTML(c.warning)+'</small>':'')+(c.needsLanguage?'<small>Choose language in Details</small>':'')+'</span></label><button data-action="open">Details</button>'
    c.box=row.querySelector('input')
    c.box.checked=!!c.selected
    c.box.onclick=e=>{
      if(e.shiftKey&&rangeAnchor>=0){
        for(const other of cards.slice(Math.min(rangeAnchor,i),Math.max(rangeAnchor,i)+1)){
          if(!other.box.disabled)other.box.checked=c.box.checked
        }
      }
      rangeAnchor=i
      syncBatch()
    }
    shelf.append(row)
  })
  if(!cards.length)shelf.innerHTML='<p class="empty">No pending results for this stage.</p>'
  rangeAnchor=-1
  syncBatch()
}
async function loadBatch(keep=false){
  const run=++loading, phase=Number($('#phase').value)
  const selected=new Set(keep?cards.filter(c=>c.box.checked).map(c=>c.token):[])
  const pos=keep?shelf.scrollTop:0
  const list=visibleJobs().filter(j=>reviewable(j)&&j.stage===phase)
  const rows=[],errors=[]
  let cursor=0
  $('#batchStatus').textContent='Loading '+list.length+' jobs…'
  shelf.inert=true
  accept.disabled=allCards.disabled=true
  async function worker(){
    while(run===loading&&cursor<list.length){
      const i=cursor++, j=list[i]
      try{
        const data=await (await request('/api/jobs/'+j.id+'/cards')).json()
        if(data.stage===phase)rows[i]=data.cards.filter(c=>!c.accepted).map(c=>({...c,id:j.id,name:j.name,stage:phase,
          revision:data.revision,needsLanguage:data.needsLanguage,selected:!data.needsLanguage&&selected.has(c.token)}))
      }catch(e){errors.push(j.name+' · '+e.message)}
    }
  }
  await Promise.all(Array.from({length:4},worker))
  if(run!==loading)return
  cards=rows.flat()
  drawBatch()
  shelf.inert=false
  shelf.scrollTop=pos
  $('#batchStatus').textContent=cards.length+' pending'+(errors.length?' · '+errors.length+' failed to load. '+errors[0]:'')
}
$('#batchOpen').onclick=()=>{
  const ready=visibleJobs().filter(reviewable)
  $('#phase').value=(ready.find(j=>j.status==='review')||ready[0]).stage
  batch.showModal()
  loadBatch()
}
batch.oncancel=e=>{if(saving)e.preventDefault()}
batch.onclose=()=>{loading++;cards=[];shelf.replaceChildren()}
$('#phase').onchange=()=>loadBatch()
$('#batchReload').onclick=async()=>{await refresh();if(batch.open)loadBatch(true)}
allCards.onchange=()=>{
  for(const c of cards)if(!c.box.disabled)c.box.checked=allCards.checked
  rangeAnchor=-1
  syncBatch()
}
accept.onclick=async()=>{
  const groups=new Map(), accepted=new Set(), errors=[]
  for(const c of cards)if(c.box.checked&&!c.box.disabled){
    if(!groups.has(c.id))groups.set(c.id,[])
    groups.get(c.id).push(c)
  }
  saving=true
  batchBusy(true)
  for(const [id,items] of groups){
    const {stage,revision,name}=items[0]
    $('#batchStatus').textContent='Saving… '+accepted.size+' approved'
    try{
      await request('/api/jobs/'+id+'/accept?stage='+stage+'&revision='+revision,
        {method:'POST',body:JSON.stringify(items.map(c=>c.token))})
      for(const c of items)accepted.add(c.token)
      for(const c of cards)if(c.id===id)c.revision++
    }catch(e){errors.push(name+' · '+e.message)}
  }
  const pos=shelf.scrollTop
  cards=cards.filter(c=>!accepted.has(c.token))
  for(const c of cards)c.selected=c.box.checked
  drawBatch()
  shelf.scrollTop=pos
  saving=false
  batchBusy(false)
  $('#batchStatus').textContent=accepted.size+' approved · '+cards.length+' pending'+(errors.length?' · '+errors.length+' failed. Refresh to retry. '+errors[0]:'')
  await refresh()
}

// Job deletion uses its own snapshot. A plate selection never selects its source file.
const removal=$('#deleteJobs'), removeAll=$('#removeAll'), removeConfirm=$('#removeConfirm')
let removalRows=[], deletingJobs=false
function removalCount(){
  const n=removalRows.filter(r=>r.box.checked).length
  removeAll.checked=n===removalRows.length&&n>0
  removeAll.indeterminate=n>0&&n<removalRows.length
  removeConfirm.disabled=!n||deletingJobs
  removeConfirm.textContent=n?'Delete selected jobs ('+n+')':'Delete selected jobs'
}
$('#removeJobs').onclick=()=>{
  const list=$('#removeList')
  list.replaceChildren()
  $('#removeStatus').textContent=''
  removalRows=visibleJobs().map(job=>{
    const label=document.createElement('label'),box=document.createElement('input')
    box.type='checkbox'
    box.onchange=removalCount
    const pending=job.alerts?.some(a=>!a.decision)?' · Pending alert':''
    label.append(box,job.name+' · '+states[job.status]+pending+(job.owner?' · '+job.owner:''))
    list.append(label)
    return {box,job}
  })
  removalCount()
  removal.showModal()
  list.scrollTop=0
}
removeAll.onchange=()=>{
  for(const r of removalRows)r.box.checked=removeAll.checked
  removalCount()
}
removal.oncancel=e=>{if(deletingJobs)e.preventDefault()}
removeConfirm.onclick=async()=>{
  const selected=removalRows.filter(r=>r.box.checked)
  if(!selected.length||deletingJobs)return
  const names=selected.slice(0,6).map(r=>r.job.name).join('\n')
  if(!confirm('Permanently delete '+selected.length+' entire job(s) and all their results? This cannot be undone.\n\n'+names+(selected.length>6?'\n… and '+(selected.length-6)+' more':'')))return
  deletingJobs=true
  removal.inert=true
  const errors=[]
  let n=0
  for(const {job} of selected){
    $('#removeStatus').textContent='Deleting '+(++n)+' of '+selected.length+'…'
    try{
      await request('/api/jobs/'+job.id+'/delete?revision='+(job.revision||0),{method:'POST'})
    }catch(e){errors.push(job.name+' · '+e.message)}
  }
  deletingJobs=false
  removal.inert=false
  removal.close()
  $('#listMessage').textContent=(n-errors.length)+' job(s) deleted.'+(errors.length?' '+errors.length+' failed. '+errors[0]:'')
  await refresh()
}
