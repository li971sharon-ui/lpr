// Local OOXML transport. Only read cell values, never run formulas or follow external links.
const XLSX = (() => {
  const enc = new TextEncoder(), dec = new TextDecoder()
  const crcTable = Array.from({length:256},(_,i)=>{
    for(let j=0;j<8;j++)i=(i>>>1)^((i&1)?0xedb88320:0)
    return i
  })
  function crc(bytes){
    let n=-1
    for(const b of bytes)n=(n>>>8)^crcTable[(n^b)&255]
    return (n^-1)>>>0
  }
  function requireValid(ok){if(!ok)throw Error('Invalid or unsupported Excel file. Save as an unencrypted .xlsx workbook.')}
  async function read(file){
    if(file.size>24*1024**2)throw Error('Select a workbook under 24 MB.')
    const bytes=new Uint8Array(await file.arrayBuffer()), view=new DataView(bytes.buffer)
    const u16=i=>view.getUint16(i,true),u32=i=>view.getUint32(i,true)
    let end=bytes.length-22
    while(end>=0&&end>=bytes.length-65557&&u32(end)!==0x06054b50)end--
    requireValid(end>=0&&u32(end)===0x06054b50&&u16(end+10)<=1500)
    const index=new Map()
    let offset=u32(end+16),budget=48*1024**2
    for(let i=0;i<u16(end+10);i++){
      requireValid(u32(offset)===0x02014b50)
      const n=u16(offset+28),path=dec.decode(bytes.subarray(offset+46,offset+46+n))
      requireValid(!index.has(path))
      index.set(path,offset)
      offset+=46+n+u16(offset+30)+u16(offset+32)
    }
    async function xml(path){
      const i=index.get(path)
      requireValid(i!==undefined&&!(u16(i+8)&1))
      const len=u32(i+24),method=u16(i+10),p=u32(i+42)
      requireValid(len<=budget&&[0,8].includes(method)&&u32(p)===0x04034b50)
      budget-=len
      const start=p+30+u16(p+26)+u16(p+28)
      let data=bytes.subarray(start,start+u32(i+20))
      if(method===8){
        const reader=new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader()
        data=new Uint8Array(len)
        let at=0
        while(true){
          const {value,done}=await reader.read()
          if(done)break
          if(at+value.length>len){await reader.cancel();requireValid(false)}
          data.set(value,at);at+=value.length
        }
        requireValid(at===len)
      }
      requireValid(data.length===len&&crc(data)===u32(i+16))
      const text=dec.decode(data)
      requireValid(!/<!DOCTYPE|<!ENTITY/i.test(text))
      const doc=new DOMParser().parseFromString(text,'application/xml')
      requireValid(!doc.querySelector('parsererror'))
      return doc
    }
    const tags=(e,t)=>Array.from(e.getElementsByTagNameNS('*',t))
    const rich=e=>tags(e,'t').map(t=>t.textContent).join('')
    const strings=index.has('xl/sharedStrings.xml')?tags(await xml('xl/sharedStrings.xml'),'si').map(rich):[]
    const paths=new Map(tags(await xml('xl/_rels/workbook.xml.rels'),'Relationship').map(r=>[r.getAttribute('Id'),r.getAttribute('Target')]))
    const result=[]
    for(const sheet of tags(await xml('xl/workbook.xml'),'sheet')){
      const target=paths.get(sheet.getAttributeNS('http://schemas.openxmlformats.org/officeDocument/2006/relationships','id'))
      if(!target)continue
      const path=target.startsWith('/')?target.slice(1):'xl/'+target
      if(!path.startsWith('xl/worksheets/'))continue
      const doc=await xml(path),rows=[]
      for(const row of tags(doc,'row')){
        const values=[]
        for(const c of tags(row,'c')){
          const ref=c.getAttribute('r')?.match(/^[A-Z]+/)?.[0]
          const col=ref?[...ref].reduce((n,s)=>26*n+s.charCodeAt(0)-64,0)-1:values.length
          if(col>127)continue
          const t=c.getAttribute('t'),v=tags(c,'v')[0]?.textContent??''
          values[col]=t==='s'?strings[Number(v)]:t==='inlineStr'?rich(c):v
        }
        if(values.some(Boolean))rows.push(values)
        requireValid(rows.length<=50001)
      }
      result.push({name:sheet.getAttribute('name'),rows})
    }
    return result
  }
  // Stored ZIP entries keep reports portable and avoid any network dependency.
  function pack(entries){
    const local=[],central=[]
    let offset=0,length=0
    for(const [path,content] of Object.entries(entries)){
      const name=enc.encode(path),body=enc.encode(content),a=new Uint8Array(30),b=new Uint8Array(46)
      const l=new DataView(a.buffer),c=new DataView(b.buffer)
      l.setUint32(0,0x04034b50,true);l.setUint16(4,20,true);l.setUint16(12,33,true)
      l.setUint32(14,crc(body),true);l.setUint32(18,body.length,true);l.setUint32(22,body.length,true);l.setUint16(26,name.length,true)
      c.setUint32(0,0x02014b50,true);c.setUint16(4,20,true);b.set(a.subarray(4),6);c.setUint32(42,offset,true)
      local.push(a,name,body);central.push(b,name)
      offset+=a.length+name.length+body.length;length+=b.length+name.length
    }
    const tail=new DataView(new ArrayBuffer(22))
    tail.setUint32(0,0x06054b50,true);tail.setUint16(8,central.length/2,true);tail.setUint16(10,central.length/2,true)
    tail.setUint32(12,length,true);tail.setUint32(16,offset,true)
    return new Blob([...local,...central,tail],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
  }
  function write(sheets){
    const esc=s=>String(s??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
    const main='http://schemas.openxmlformats.org/spreadsheetml/2006/main',rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    const links=items=>'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+items.map(([type,target],i)=>`<Relationship Id="rId${i+1}" Type="${rel}/${type}" Target="${target}"/>`).join('')+'</Relationships>'
    const files={'_rels/.rels':links([['officeDocument','xl/workbook.xml']])}
    const names=Object.keys(sheets)
    files['xl/workbook.xml']=`<workbook xmlns="${main}" xmlns:r="${rel}"><sheets>`+names.map((n,i)=>`<sheet name="${esc(n)}" sheetId="${i+1}" r:id="rId${i+1}"/>`).join('')+'</sheets></workbook>'
    files['xl/_rels/workbook.xml.rels']=links(names.map((_,i)=>['worksheet','worksheets/sheet'+(i+1)+'.xml']))
    const mime='application/vnd.openxmlformats-officedocument.spreadsheetml.'
    files['[Content_Types].xml']=`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="${mime}sheet.main+xml"/>`+names.map((_,i)=>`<Override PartName="/xl/worksheets/sheet${i+1}.xml" ContentType="${mime}worksheet+xml"/>`).join('')+'</Types>'
    names.forEach((name,i)=>{
      const rows=sheets[name],letter=j=>String.fromCharCode(65+j)
      const cols=rows[0].map((h,j)=>`<col min="${j+1}" max="${j+1}" width="${j===0?38:h==='Job ID'?37:h==='Explanation'?90:23}" customWidth="1"/>`).join('')
      const cells=rows.map((row,r)=>`<row r="${r+1}">`+row.map((v,j)=>`<c r="${letter(j)}${r+1}" `+(typeof v==='number'&&Number.isFinite(v)?`t="n"><v>${v}</v></c>`:`t="inlineStr"><is><t xml:space="preserve">${esc(v)}</t></is></c>`)).join('')+'</row>').join('')
      files['xl/worksheets/sheet'+(i+1)+'.xml']=`<worksheet xmlns="${main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${cols}</cols><sheetData>${cells}</sheetData><autoFilter ref="A1:${letter(rows[0].length-1)}${rows.length}"/></worksheet>`
    })
    return pack(files)
  }
  return {read,write}
})()
