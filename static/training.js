const trainer=$('#trainer'), canvas=$('#glyphCanvas'), ctx=canvas.getContext('2d')
let rect, anchor, glyphImage
function paint(){
  ctx.drawImage(glyphImage,0,0,canvas.width,canvas.height)
  if(rect){
    ctx.lineWidth=Math.max(1,canvas.width/240)
    ctx.strokeStyle='#00c99d'
    ctx.strokeRect(...rect)
  }
}
function loadGlyph(src){
  $('#teach').disabled=$('#guess').disabled=true
  $('#letter').value=''
  $('#letter').dispatchEvent(new Event('input'))
  glyphImage=new Image()
  glyphImage.onload=()=>{
    canvas.width=glyphImage.width
    canvas.height=glyphImage.height
    rect=null
    paint()
    canvas.hidden=false
    $('#teach').disabled=$('#guess').disabled=false
    if(src.startsWith('blob:')) URL.revokeObjectURL(src)
  }
  glyphImage.onerror=()=>{$('#learnNote').textContent='Use PNG or JPEG for the character preview.'}
  glyphImage.src=src
}
function point(e){
  const b=canvas.getBoundingClientRect()
  return [Math.round(Math.max(0,Math.min(1,(e.clientX-b.left)/b.width))*canvas.width),Math.round(Math.max(0,Math.min(1,(e.clientY-b.top)/b.height))*canvas.height)]
}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId); anchor=point(e)}
canvas.onpointermove=e=>{
  if(!anchor)return
  let [x,y]=point(e)
  rect=[Math.min(x,anchor[0]),Math.min(y,anchor[1]),Math.abs(x-anchor[0]),Math.abs(y-anchor[1])]
  paint()
}
canvas.onpointerup=canvas.onpointercancel=()=>{anchor=null}
function region(){
  const out=document.createElement('canvas')
  const [x,y,w,h]=rect||[0,0,canvas.width,canvas.height]
  if(w<2||h<2)throw Error('Drag around a letter or digit first.')
  out.width=w;out.height=h
  out.getContext('2d').drawImage(glyphImage,x,y,w,h,0,0,w,h)
  return new Promise(resolve=>out.toBlob(resolve))
}
async function learn(op='',data=null,letter=''){
  const note=$('#learnNote')
  try{
    const res=await request('/api/alphabet'+op+'?label='+encodeURIComponent(letter),data?{method:'POST',body:data}:{})
    const info=await res.json()
    if(op==='/predict'){
      note.textContent=info.length?'Visual similarity · '+info.map(([c,s])=>plateText(c)+' '+percent(s)).join(' / '):'Teach a character first.'
      return
    }
    $('#library').innerHTML=Object.entries(info).map(([c,n])=>'<button data-forget="'+escapeHTML(c)+'">'+plateHTML(c)+' × '+n+' · Remove</button>').join('')||'No examples yet.'
    note.textContent=op?'Library updated.':''
  }catch(e){note.textContent=e.message}
}
function openTrainer(url){
  $('#letter').value=''
  trainingKeys(url?document.querySelector('[data-train="'+CSS.escape(url)+'"]')?.parentElement.querySelector('[data-layout]')?.dataset.layout:$('#script').value)
  $('#glyphFile').value=''
  $('#teach').disabled=$('#guess').disabled=true
  canvas.hidden=true
  trainer.showModal()
  if(url)loadGlyph(url)
  learn()
}
$('#training').onclick=()=>openTrainer()
$('#glyphFile').onchange=e=>{if(e.target.files.length)loadGlyph(URL.createObjectURL(e.target.files[0]))}
$('#dataset').onchange=e=>{if(e.target.files.length)learn('/teach',e.target.files[0]);e.target.value=''}
$('#library').onclick=e=>{
  const ch=e.target.closest('[data-forget]')?.dataset.forget
  if(ch && confirm('Remove every saved example of '+plateText(ch)+'?'))learn('/forget',new Blob(),ch)
}
for(const id of ['teach','guess'])$('#'+id).onclick=async()=>{
  try{
    const letter=$('#letter').value.trim()
    if(id==='teach'&&!letter)throw Error('Choose the correct letter or digit.')
    await learn(id==='teach'?'/teach':'/predict',await region(),letter)
  }catch(e){$('#learnNote').textContent=e.message}
}

const layouts={
  Arabic:['١٢٣٤٥٦٧٨٩٠','ضصثقفغعهخحجد','شسيبلاتنمكط','ئءؤرىةوزظذ','أإآٱھ'],
  'Farsi':['۱۲۳۴۵۶۷۸۹۰','ضصثقفغعهخحجچ','شسیبلاتنمکگ','ظطزرذدپوژ','آأئؤءۀ'],
  Latin:['1234567890','QWERTYUIOP','ASDFGHJKL','ZXCVBNM']
}
function keyboard(container,input,single){
  const bar=document.createElement('div'), rows=document.createElement('div')
  bar.className='layoutBar'
  bar.setAttribute('role','group')
  bar.setAttribute('aria-label','Keyboard language')
  container.append(bar,rows)
  let language='Arabic'
  function sync(){
    for(const key of rows.querySelectorAll('button'))
      key.setAttribute('aria-pressed',String(single&&key.textContent===input.value))
    const output=$(single?'#letterLatin':'#manualLatin')
    output.textContent=latinDigits(input.value)
    output.hidden=output.textContent===input.value
    if(!single){
      $('#manualSlots').replaceChildren(...Array.from(input.value,c=>{
        const cell=document.createElement('bdi')
        cell.textContent=c
        return cell
      }))
    }
  }
  input.addEventListener('input',sync)
  function draw(name){
    language=name
    for(const btn of bar.children)btn.setAttribute('aria-pressed',String(btn.textContent===name))
    rows.replaceChildren()
    for(const line of layouts[name]){
      const row=document.createElement('div')
      row.className='keyRow'
      for(const c of line+(!single&&line===layouts[name][0]?'?':'')){
        const b=document.createElement('button')
        b.type='button'
        b.textContent=c
        if(latinDigits(c)!==c){
          b.dataset.latin=latinDigits(c)
          b.setAttribute('aria-label',c+' / '+latinDigits(c))
        }
        b.onclick=()=>{
          if(single)input.value=c
          else if(input.value.length<input.maxLength)input.value+=c
          input.dispatchEvent(new Event('input'))
        }
        row.append(b)
      }
      rows.append(row)
    }
    sync()
  }
  for(const name of Object.keys(layouts)){
    const b=document.createElement('button')
    b.textContent=name
    b.onclick=()=>draw(name)
    bar.append(b)
  }
  return script=>draw(({eg:'Arabic',arabic:'Arabic',ir:'Farsi',persian:'Farsi',latin:'Latin'})[script]||language)
}
const trainingKeys=keyboard($('#trainingKeys'),$('#letter'),true)
const readingKeys=keyboard($('#readingKeys'),$('#manualPlate'),false)
function editReading(button){
  const dialog=$('#readingDialog'), field=$('#manualPlate')
  $('#platePreview').src=button.parentElement.querySelector('[data-train]').dataset.train
  field.value=button.dataset.current
  readingKeys(button.dataset.layout)
  $('#backKey').onclick=()=>{field.value=field.value.slice(0,-1);field.dispatchEvent(new Event('input'))}
  $('#blankKey').onclick=()=>{field.value='';field.dispatchEvent(new Event('input'))}
  dialog.returnValue=''
  $('#applyReading').onclick=()=>dialog.close('save')
  dialog.showModal()
  return new Promise(resolve=>dialog.onclose=()=>resolve(dialog.returnValue==='save'?field.value:null))
}
