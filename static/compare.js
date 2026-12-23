'use strict'
const reportHeader=['File name','Vehicle ID','Model reading','Latin digits','Confidence','Reviewer correction','Alternative 1','Alternative 2','Status','Job ID']
const cleanName=s=>String(s??'').normalize('NFC').trim().split(/[\\/]/).pop().toLowerCase()
const cleanPlate=s=>String(s??'').normalize('NFC').toUpperCase().replace(/[٠-٩۰-۹]/g,c=>String(c.charCodeAt(0)%16)).replace(/[\s.·•٫٬‐‑–—\-\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g,'')
const header=s=>String(s??'').toLowerCase().replace(/[^a-z0-9]/g,'')
function parseSheets(sheets,reference,corrected=false,strict=false){
  const files=new Map(),jobs=new Map(),ids=new Set()
  for(const {name,rows} of sheets){
    const head=rows.findIndex((row,i)=>i<20&&row.some(x=>['filename','sourcefile','file','mediafile'].includes(header(x))))
    if(head<0)continue
    const cols=rows[head].map(header)
    const col=(...keys)=>keys.map(k=>cols.indexOf(k)).find(i=>i>=0)??-1
    const file=col('filename','sourcefile','file','mediafile')
    const plate=reference?col('latindigits','referenceplate','reference','correctplate','platenumber','licenseplate','plate','localdigits'):col('modelreading','platewiseresult','selectedreading','recognizedplate','reading','platenumber','licenseplate','plate','result','latindigits')
    if(plate<0)continue
    const label=col('labelstatus'),status=col('status'),fix=col('yourcorrection','reviewercorrection'),id=col('vehicleid','plateid','vehicle','vehicleindex','plateindex')
    if(reference&&cols.includes('modelreading'))throw Error('Choose the reference workbook first. This file is a Platewise report.')
    if(!reference&&label>=0&&cols.includes('yourcorrection'))throw Error('Select a Platewise results report, not the reference workbook.')
    for(const row of rows.slice(head+1)){
      const raw=String(row[file]??'').trim(),key=cleanName(raw)
      if(!key){
        if(row[plate])throw Error('A plate in '+name+' has no filename.')
        continue
      }
      if(!files.has(key))files.set(key,{name:raw,items:[],held:[],folder:row[col('zipfolder')]||''})
      const f=files.get(key)
      if(f.name!==raw||f.folder!==(row[col('zipfolder')]||''))throw Error('Ambiguous file name in '+name+': '+raw)
      const job=row[col('jobid')]
      if(job&&jobs.has(key)&&jobs.get(key)!==job)throw Error('Multiple runs for '+raw+'. Keep a single run per file.')
      if(job)jobs.set(key,job)
      if(!reference&&header(row[status])==='nodetection')continue
      const rid=row[id]
      if(rid){
        const ident=JSON.stringify([key,rid])
        if(ids.has(ident))throw Error('Repeated vehicle ID '+rid+' for '+raw+'. Use one row per vehicle.')
        ids.add(ident)
      }
      const override=(reference||corrected)&&String(row[fix]??'').trim()
      const value=override||row[plate]||''
      const text=cleanPlate(value)
      const quality=override?'Corrected':row[label]||''
      const item={text,id:rid||String(f.items.length+f.held.length+1),quality,frame:row[col('frameindex')]||''}
      if(text.length>64)throw Error('Check the registration column for '+raw+'. Use one plate per row.')
      if(reference&&(!text||text.includes('?')||(!override&&label>=0&&quality!=='Dataset'&&(strict||quality!=='Visual review')))){
        f.held.push(item);continue
      }
      f.items.push(item)
      if(f.items.length>500)throw Error('More than 500 vehicle rows in '+raw+'. Check the report format.')
    }
  }
  if(!files.size)throw Error('No '+(reference?'reference':'report')+' rows found. Include File name and '+(reference?'Latin digits':'Model reading')+' columns.')
  return files
}
function partial(a,b){
  if(!b||!b.includes('?')||a.length!==b.length)return false
  let n=0
  for(let i=0;i<a.length;i++){
    if(b[i]==='?')continue
    if(a[i]!==b[i])return false
    n++
  }
  return 10*n>=7*a.length
}
// Lock exact matches first. Augmenting paths then maximize the number of
// compatible partial references without using a prediction more than once.
function pair(expected,actual){
  const matches=new Map(),used=new Set()
  for(const a of expected){
    const b=actual.find(x=>!used.has(x)&&x.text===a.text)
    if(b){matches.set(a,b);used.add(b)}
  }
  const owners=new Map()
  const candidates=actual.filter(b=>!used.has(b)&&b.text.includes('?')).sort((x,y)=>x.text.split('?').length-y.text.split('?').length)
  function assign(a,seen){
    for(const b of candidates){
      if(seen.has(b)||!partial(a.text,b.text))continue
      seen.add(b)
      if(!owners.has(b)||assign(owners.get(b),seen)){
        owners.set(b,a);return true
      }
    }
    return false
  }
  for(const a of expected)if(!matches.has(a))assign(a,new Set())
  for(const [b,a] of owners){matches.set(a,b);used.add(b)}
  return {matches,used}
}
function compare(ref,rep,whole){
  const groups=new Map(),detail=[],files=[],tot={expected:0,reported:0,exact:0,partial:0,missing:0,extra:0,held:0,unread:0,omitted:0,unknown:0,scored:0,perfect:0}
  for(const key of new Set([...rep.keys(),...ref.keys()])){
    const f=ref.get(key),g=rep.get(key),name=(f||g).name
    const emit=(status,a,b)=>detail.push([name,status,a?.id,a?.text,b?.id,b?.text,a?.quality,a?.frame])
    if(!f||(!g&&!whole)){
      const status=f?'Not submitted':'No reference'
      tot[f?'omitted':'unknown']++
      for(const a of f?[...f.items,...f.held]:g.items)emit(status,f?a:null,f?null:a)
      files.push([name,status,f?.items.length??'',g?.items.length??'','','','','',f?.held.length??''])
      continue
    }
    const expected=f.items,actual=g?.items||[]
    for(const a of f.held)emit('Reference on hold',a)
    tot.held+=f.held.length
    if(!g)tot.omitted++
    if(!expected.length){
      for(const b of actual)emit('Outside score',null,b)
      files.push([name,'Outside score',0,actual.length,'','','','',f.held.length]);continue
    }
    const {matches,used}=pair(expected,actual)
    let exact=0
    for(const a of expected){
      const b=matches.get(a)
      if(b&&a.text===b.text)exact++
      emit(!b?'Missing or incorrect':a.text===b.text?'Exact':'Partial',a,b)
    }
    for(const b of actual)if(!used.has(b))emit(b.text?'Unmatched result':'Unreadable result',null,b)
    const part=matches.size-exact,missing=expected.length-matches.size
    const reported=actual.filter(b=>b.text).length,extra=reported-used.size
    const perfect=exact===expected.length&&actual.length===exact
    files.push([name,!g?'Not submitted':perfect?'Exact set':'Check',expected.length,actual.length,exact,part,missing,extra,f.held.length])
    const folder=f.folder||'All submitted files'
    if(!groups.has(folder))groups.set(folder,[0,0,0,0,0,0,0,0])
    const values=[1,expected.length,reported,exact,part,missing,extra,Number(perfect)]
    values.forEach((v,i)=>groups.get(folder)[i]+=v)
    tot.expected+=expected.length;tot.reported+=reported;tot.exact+=exact;tot.partial+=part
    tot.missing+=missing;tot.extra+=extra;tot.unread+=actual.length-reported;tot.scored++;tot.perfect+=Number(perfect)
  }
  const breakdown=[['ZIP folder','Scored files','References','Readings','Exact','Partial','Missing or wrong','Unmatched readings','Exact files','Exact recall (%)','Exact precision (%)','F1 (%)']]
  const rate=(n,d)=>d?Math.round(n*10000/d)/100:'n/a'
  for(const [folder,values] of groups){
    const [,n,m,h]=values
    breakdown.push([folder,...values,rate(h,n),rate(h,m),rate(2*h,n+m)])
  }
  return {tot,files,detail,breakdown}
}
const byId=id=>document.getElementById(id)
let reference,report,latest,completed=[],selected=[],page=0,versions=[0,0]
const percent=(a,b)=>b?(100*a/b).toFixed(2)+'%':'n/a'
const fields=['File name','Outcome','Reference ID','Expected','Vehicle ID','Reported','Label status','Reference frame']
function reset(){
  latest=null;byId('results').hidden=true
}
function score(){
  reset()
  if(!reference||!report)return
  try{
    const ref=parseSheets(reference,true,false,byId('strict').checked)
    const rep=parseSheets(report,false,byId('corrected').checked)
    const whole=byId('whole').checked
    latest=compare(ref,rep,whole)
    const t=latest.tot
    const metrics=[
      ['Exact recall',percent(t.exact,t.expected),t.exact+' exact / '+t.expected+' eligible references'],
      ['Exact precision',percent(t.exact,t.reported),t.exact+' exact / '+t.reported+' nonblank results'],
      ['Exact or partial',percent(t.exact+t.partial,t.expected),t.partial+' additional partial matches'],
      ['Exact file sets',percent(t.perfect,t.scored),t.perfect+' of '+t.scored+' scored files had identical sets']]
    latest.summary=[['Measure','Value','Explanation'],...metrics,
      ['Exact F1',percent(2*t.exact,t.expected+t.reported),'Harmonic mean of exact precision and exact recall'],
      ...Object.entries(t).map(([k,v])=>[k,v,'']),
      ['Reference',byId('refName').textContent,''],['Report',byId('reportName').textContent,''],
      ['Scope',whole?'All reference files':'Submitted files','Files with no eligible labels are excluded.'],
      ['Labels',byId('strict').checked?'Dataset and corrections':'Dataset, visual review and corrections','Held labels are excluded.'],
      ['Readings',byId('corrected').checked?'Reviewer where available':'Model first reading','Unmatched results may be vehicles outside the reference.'],
      ['Partial','70% or more','Same length, ? for gaps and no contradictory visible characters.']]
    byId('metrics').replaceChildren(...metrics.map(([label,value,info])=>{
      const div=document.createElement('article')
      for(const [tag,text] of [['span',label],['strong',value],['small',info]]){
        const el=document.createElement(tag);el.textContent=text;div.append(el)
      }
      return div
    }))
    byId('counts').textContent=[t.missing+' missing or incorrect',t.extra+' unmatched readings',t.unread+' unreadable results','Held references '+t.held,t.omitted+' files not submitted',t.unknown+' files outside reference'].join('   •   ')
    byId('message').textContent=!t.expected?'No eligible references overlap this report. Check filenames and label settings.':t.unknown?'Some report filenames are absent from the reference. See the Files sheet.':''
    byId('results').hidden=false
    filterRows()
  }catch(e){reset();byId('message').textContent=e.message}
}
function filterRows(){
  const term=byId('find').value.trim().toLowerCase(),status=byId('outcome').value
  selected=latest.detail.filter(r=>(!status||r[1]===status)&&r[0].toLowerCase().includes(term))
  page=0;showRows()
}
function showRows(){
  const start=page*50
  byId('rows').replaceChildren(...selected.slice(start,start+50).map(r=>{
    const tr=document.createElement('tr')
    r.forEach((value,i)=>{
      const td=document.createElement('td');td.textContent=value||'—'
      if(i===3||i===5)td.className='plate'
      if(i===1)td.className=r[1]==='Exact'?'good':'check'
      tr.append(td)
    });return tr
  }))
  byId('range').textContent=selected.length?(start+1)+'–'+Math.min(start+50,selected.length)+' of '+selected.length:'No rows'
  byId('prev').disabled=!page;byId('next').disabled=start+50>=selected.length
}
function download(name,sheets){
  const link=document.createElement('a')
  link.href=URL.createObjectURL(XLSX.write(sheets));link.download=name;link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
async function load(input,isRef){
  const file=input.files[0]
  if(!file)return
  const index=Number(isRef),token=++versions[index]
  reset();byId('message').textContent='Reading workbook…'
  if(isRef)reference=null;else report=null
  byId(isRef?'refName':'reportName').textContent=file.name
  try{
    const sheets=await XLSX.read(file)
    if(token!==versions[index])return
    if(isRef)reference=sheets;else report=sheets
    byId('message').textContent='';score()
  }catch(e){if(token===versions[index])byId('message').textContent=e.message}
}
function setup(){
  byId('ref').onchange=e=>load(e.target,true)
  byId('report').onchange=e=>load(e.target,false)
  for(const id of ['strict','whole','corrected'])byId(id).onchange=score
  byId('find').oninput=filterRows;byId('outcome').onchange=filterRows
  byId('prev').onclick=()=>{page--;showRows()};byId('next').onclick=()=>{page++;showRows()}
  byId('save').onclick=()=>download('Platewise-comparison.xlsx',{Summary:latest.summary,ByFolder:latest.breakdown,Files:[['File name','Status','Eligible references','Result rows','Exact','Partial','Missing or wrong','Unmatched readings','Held references'],...latest.files],Vehicles:[fields,...latest.detail]})
  if(location.protocol==='file:')return
  byId('jobs').hidden=false
  const job=new URLSearchParams(location.search).get('job')
  fetch('/api/jobs?export=excel'+(job?'&job='+encodeURIComponent(job):''),{cache:'no-store'}).then(r=>{
    if(!r.ok)throw Error('Could not load completed jobs.')
    return r.json()
  }).then(rows=>{
    const ids=new Map(),runs=new Set()
    for(const row of rows){ids.set(cleanName(row[0]),row[9]);runs.add(row[9])}
    completed=rows.filter(r=>ids.get(cleanName(r[0]))===r[9])
    byId('jobsLabel').textContent=ids.size+' completed files'+(runs.size>ids.size?' • Latest submitted completed run per filename. '+(runs.size-ids.size)+' older runs omitted.':'')
    byId('use').disabled=byId('export').disabled=!completed.length
  }).catch(e=>byId('jobsLabel').textContent=e.message)
  byId('use').onclick=()=>{
    versions[0]++;byId('report').value='';report=[{name:'Results',rows:[reportHeader,...completed]}]
    byId('reportName').textContent=byId('jobsLabel').textContent;score()
  }
  byId('export').onclick=()=>download('Platewise-results.xlsx',{Results:[reportHeader,...completed]})
}
if(typeof document!=='undefined')setup()
if(typeof module!=='undefined')module.exports={parseSheets,compare,reportHeader}
