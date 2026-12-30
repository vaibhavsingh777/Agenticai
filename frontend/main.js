import '@fontsource-variable/dm-sans/index.css'
import 'katex/dist/katex.min.css'
import renderMath from 'katex/contrib/auto-render'
import MarkdownIt from 'markdown-it'
import { createIcons, Plus, History, ArrowUp, ArrowUpRight, ChevronDown, Sparkles, BookOpen, CircleCheck, X, Copy, FileText, PanelLeft, Upload, ChartNoAxesColumn, Trash2 } from 'lucide'
import './style.css'

const $ = s => document.querySelector(s)
const icons = () => createIcons({icons:{ Plus, History, ArrowUp, ArrowUpRight, ChevronDown, Sparkles, BookOpen, CircleCheck, X, Copy, FileText, PanelLeft, Upload, ChartNoAxesColumn, Trash2 }})
const md = MarkdownIt('default',{html:false,breaks:true})
md.disable(['image','link','autolink','table','escape'])
const input=$('textarea'), feed=$('#thread'), menu=$('#choices'), modal=$('dialog')
const modes={
  auto:['Auto','sparkles','Ask about your PDF…'],
  teach:['Teach me','book-open','What would you like to understand?'],
  check:['Check my answer','circle-check','Explain a concept in your own words…']
}
let mode='auto', current=null, pending=false, failed=false, chats=[]
try {chats=JSON.parse(localStorage.getItem('petal-v1')||'[]')} catch {}
function save(){
  chats=chats.slice(0,30)
  try{localStorage.setItem('petal-v1',JSON.stringify(chats))}
  catch{$('#status').textContent='History unavailable'}
}
function el(tag, parent, text, cls){
  const node=document.createElement(tag)
  if(text)node.textContent=text
  if(cls)node.className=cls
  parent.append(node)
  return node
}
function closeMenu(){
  menu.hidden=true
  $('#mode').setAttribute('aria-expanded','false')
}
function selectMode(key){
  mode=key
  const [title,icon,hint]=modes[key]
  input.placeholder=hint
  $('#mode').innerHTML='<i data-lucide="'+icon+'"></i>'+title+'<i data-lucide="chevron-down"></i>'
  for(const b of menu.children)b.setAttribute('aria-pressed',String(b.dataset.key===key))
  closeMenu()
  icons()
}
for(const [key,[title,icon]] of Object.entries(modes)){
  const b=el('button',menu)
  b.type='button'
  b.dataset.key=key
  b.innerHTML='<i data-lucide="'+icon+'"></i>'+title
  b.onclick=()=>{selectMode(key);input.focus()}
}
$('#mode').onclick=()=>{
  menu.hidden=!menu.hidden
  $('#mode').setAttribute('aria-expanded',String(!menu.hidden))
}
document.addEventListener('click',e=>{if(!e.target.closest('#mode,#choices'))closeMenu()})
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeMenu()})

const starters=[
 ['Explain expected value using a die','teach','book-open'],
 ['How does conditional probability work?','teach','chart-no-axes-column'],
 ['Check my understanding of variance','check','circle-check']
]
for(const [text,key,icon] of starters){
  const card=el('button',$('#cards'),null,'card')
  card.innerHTML='<i data-lucide="'+icon+'"></i><span></span><i data-lucide="arrow-up-right"></i>'
  card.querySelector('span').textContent=text
  card.onclick=()=>{
    selectMode(key)
    input.value=key==='check'?($('#pdf').value?'My understanding is ':'I think variance is '):card.querySelector('span').textContent
    resize()
    input.focus()
  }
}
function resize(){
  input.style.height='auto'
  input.style.height=Math.min(input.scrollHeight,120)+'px'
  $('#count').textContent=input.value.length>1700?input.value.length+'/2000':''
  $('#send').disabled=pending||!input.value.trim()
}
input.oninput=resize
input.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!$('#send').disabled)$('form').requestSubmit()}
}
function openChat(chat){
  if(chat)choose(chat.document||'')
  current=chat
  failed=false
  input.value=''
  selectMode(chat?.turns.at(-1)?.mode||'auto')
  draw()
  modal.close()
  input.focus()
}
$('#fresh').onclick=()=>openChat(null)
$('#history').onclick=()=>{
  const list=$('#list')
  list.replaceChildren()
  if(!chats.length)el('p',list,'Your first chat will appear here.')
  for(const chat of chats){
    const row=el('div',list,null,'row')
    const link=el('button',row)
    el('span',link,(sources.get(chat.document||'')||'Missing PDF')+' · '+chat.turns[0].question)
    link.onclick=()=>openChat(chat)
    const del=el('button',row)
    del.innerHTML='<i data-lucide="trash-2"></i>'
    del.setAttribute('aria-label','Delete chat')
    del.onclick=()=>{
      if(!confirm('Delete this chat from this browser?'))return
      chats=chats.filter(c=>c.id!==chat.id)
      save()
      if(chat.id===current?.id)openChat(null)
      else $('#history').click()
    }
  }
  icons()
  if(!modal.open)modal.showModal()
}
$('#close').onclick=()=>modal.close()
function draw(){
  document.body.classList.toggle('chat',!!current)
  document.body.classList.remove('expanded')
  input.rows=current?1:2
  for(const id of ['#history','#fresh','#mode','#pdf','#upload','#folder','#graph','#quiz','#progress'])$(id).disabled=pending
  feed.replaceChildren()
  let last
  for(const turn of current?.turns||[]){
    last=el('div',feed,turn.question,'question')
    const box=el('article',feed,null,'reply')
    el('strong',box,null,'name').innerHTML='<img alt="" src="/static/petal.svg">Petal'
    if(!turn.answer){
      if(!failed)el('p',box,'Thinking…')
      else{
        el('p',box,failed)
        el('button',box,'Try again').onclick=()=>submit(turn)
      }
      continue
    }
    const body=el('div',box)
    body.innerHTML=md.render(turn.answer)
    renderMath(body,{throwOnError:false,trust:false,delimiters:[
      {left:'$$',right:'$$',display:true},{left:'\\[',right:'\\]',display:true},
      {left:'\\(',right:'\\)',display:false},{left:'$',right:'$',display:false}
    ]})
    if(turn.references?.length){
      const refs=el('details',box)
      el('summary',refs,'Retrieved pages · '+turn.references.length)
      turn.references.forEach(ref=>sourceLink(refs,ref))
    }
    const copy=el('button',box)
    copy.innerHTML='<i data-lucide="copy"></i> Copy'
    copy.onclick=async()=>{
      try{await navigator.clipboard.writeText(turn.answer);copy.textContent='Copied'}
      catch{copy.textContent='Select text to copy'}
      setTimeout(()=>copy.textContent='Copy',1800)
    }
  }
  resize()
  icons()
  if(last)feed.scrollTop=last.getBoundingClientRect().top-feed.getBoundingClientRect().top+feed.scrollTop-12
}
$('form').onsubmit=e=>{
  e.preventDefault()
  if(pending||!input.value.trim())return
  current??={document:$('#pdf').value,id:crypto.randomUUID(),turns:[]}
  if(failed)current.turns.pop()
  const turn={question:input.value.trim(),mode}
  input.value=''
  current.turns.push(turn)
  submit(turn)
}
async function submit(turn){
  pending=true
  failed=false
  closeMenu()
  draw()
  const history=current.turns.slice(-4,-1).map(t=>({question:t.question,answer:t.answer.slice(0,4000)}))
  try{
    const res=await fetch('/conversation',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({document:current.document||null,message:turn.question,mode:turn.mode,history})})
    if(!res.ok)failed=res.status===429?'Petal is busy. Try again shortly.':'No response from the tutor. Check Ollama and retry.'
    else{
      const response=await res.json()
      turn.references=response.references
      turn.answer=response.reply.trim()
      if(!turn.answer)throw Error()
      chats=[structuredClone(current),...chats.filter(c=>c.id!==current.id)]
      save()
    }
  }catch{failed='Couldn’t get a reply. Try again.'}
  pending=false
  draw()
  statusCheck()
}
async function statusCheck(){
  let ready=false
  try{ready=(await fetch('/ready')).ok}catch{}
  $('#status').textContent=ready?'Local AI online':'Tutor offline'
  $('#status').classList.toggle('off',!ready)
}
selectMode('auto')
resize()
statusCheck()
window.addEventListener('focus',statusCheck)

const courseIds=new Map(), collections=new Set()
const pdf=$('#pdf'), sources=new Map()
function register(doc){
  if(doc.course)courseIds.set(doc.id,doc.course)
  if(doc.collection)collections.add(doc.id)
  sources.set(doc.id,doc.name)
  pdf.add(new Option(doc.name,doc.id))
  renderFiles()
}
function choose(id){
  if(!sources.has(id))register({id,name:'Unavailable PDF'})
  pdf.value=id
  pdf.title=sources.get(id)
  renderFiles()
  try{localStorage.setItem('petal-source',id)}catch{}
  const prompts=sources.get(id)==="Computer Networks"?["Explain the layers of the protocol stack","How does TCP provide reliable delivery?","Check my understanding of routing"]:['Summarize the main ideas in this PDF.','Explain a key concept with an example.','Check my understanding.']
  document.querySelectorAll('.card span').forEach((span,i)=>span.textContent=id?prompts[i]:starters[i][0])
}
pdf.onchange=()=>{choose(pdf.value);openChat(null)}
$('#upload').onclick=()=>$('#file').click()
$('#file').onchange=async e=>{
  const file=e.target.files[0]
  if(!file)return
  e.target.value=''
  const notice=$('#notice')
  if(file.size>20*1024*1024){notice.textContent='Choose a PDF under 20 MiB.';return}
  pending=true
  draw()
  notice.textContent='Reading and indexing your PDF…'
  try{
    const res=await fetch('/documents?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/pdf'},body:file})
    const doc=await res.json()
    if(!res.ok){notice.textContent=doc.detail;return}
    register(doc)
    choose(doc.id)
    notice.textContent=''
    openChat(null)
  }catch{notice.textContent='Upload failed. Check the tutor connection.'}
  finally{pending=false;draw()}
}
fetch('/documents').then(r=>r.json()).then(list=>{
  list.forEach(register)
  if(!list.length)$('#source span').textContent='Upload a PDF or course folder to begin'
  const last=localStorage.getItem('petal-source')
  if(!current && list.length)choose(sources.has(last)?last:list[0].id)
}).catch(()=>$('#notice').textContent='Could not load the PDF library.')

function renderFiles(){
  const list=$('#files')
  list.replaceChildren()
  $('#progress').hidden=$('#quiz').hidden=$('#graph').hidden=!courseIds.has(pdf.value)
  $('#total').textContent=sources.size-collections.size
  $('#source span').textContent=sources.get(pdf.value)||'Loading documents…'
  for(const [id,name] of sources){
    const b=el('button',list)
    if(collections.has(id))b.className="course"
    b.title=name
    b.setAttribute('aria-pressed',String(id===pdf.value))
    b.innerHTML='<i data-lucide="file-text"></i>'
    el('span',b,name)
    b.onclick=()=>{
      if(pending)return
      document.body.classList.remove('expanded')
      if(id!==pdf.value){pdf.value=id;pdf.onchange()}
    }
  }
  icons()
}
renderFiles()
$('#toggle').onclick=()=>document.body.classList.toggle('expanded')
$('#shade').onclick=()=>document.body.classList.remove('expanded')
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.body.classList.remove('expanded')})

const graphButton=$('#graph'), map=$('#map')
$('#folder').onclick=()=>$('#directory').click()
$('#directory').onchange=async e=>{
  const files=[...e.target.files].filter(f=>/\.pdf$/i.test(f.name))
    .sort((a,b)=>a.webkitRelativePath.localeCompare(b.webkitRelativePath,undefined,{numeric:true}))
  e.target.value=''
  const notice=$('#notice')
  document.body.classList.remove('expanded')
  if(!files.length||files.length>100||files.some(f=>f.size>20*1024*1024)){
    notice.textContent='Choose 1–100 PDFs, up to 20 MiB each.'
    return
  }
  pending=true
  draw()
  try{
    const members=[]
    for(const file of files){
      notice.textContent='Indexing '+(members.length+1)+' of '+files.length+' · '+file.name
      const r=await fetch('/documents?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/pdf'},body:file})
      if(!r.ok)throw Error('Could not index '+file.name)
      members.push((await r.json()).id)
    }
    notice.textContent='Building knowledge graph…'
    const r=await fetch('/courses',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name:files[0].webkitRelativePath.split('/')[0],members})})
    if(!r.ok)throw Error('Could not group uploaded PDFs')
    localStorage.setItem('petal-source',(await r.json()).id)
    location.reload()
  }catch(err){
    notice.textContent=err.message+'. Completed uploads remain available after refresh.'
    pending=false
    draw()
  }
}
$('#dismiss').onclick=()=>map.close()
graphButton.onclick=async()=>{
  const id=courseIds.get(pdf.value)
  const tree=$('#tree'),detail=$('#detail')
  tree.replaceChildren()
  detail.replaceChildren()
  $('#hint').textContent='Loading…'
  map.showModal()
  try{
    const res=await fetch('/courses/'+id+'/graph')
    if(!res.ok)throw Error()
    const graph=await res.json()
    $('#hint').textContent=sources.get(id)+' · '+graph.nodes.length+' concepts · '+(graph.curated?'Suggested prerequisites':'Estimated sequence from shared pages and reading order')
    const edges=graph.edges
    const buttons=new Map()
    function show(node){
      detail.replaceChildren()
      for(const [key,b] of buttons)b.setAttribute('aria-pressed',String(node.label===key))
      el('h3',detail,node.label)
      el('button',detail,'Start quiz here').onclick=()=>{map.close();startQuiz(node.label)}
      for(const [heading,from,to] of [['Study first','target','source'],['Study next','source','target']]){
        const links=edges.filter(e=>e[from]===node.label)
        if(links.length)el('h4',detail,heading)
        for(const edge of links){
          const link=el('button',detail,edge[to]+' ↗')
          link.title=edge.basis
          link.onclick=()=>{buttons.get(edge[to]).click();buttons.get(edge[to]).scrollIntoView({block:'nearest'})}
        }
      }
      el('h4',detail,'Source pages')
      for(const ref of node.refs){
        const link=el('button',detail,sources.get(ref.document)+' · p. '+ref.page)
        link.onclick=()=>{
          map.close()
          choose(ref.document)
          openChat(null)
          selectMode('teach')
          input.value='Explain '+node.label+' using this lecture.'
          resize()
        }
      }
    }
    const depth=new Map()
    function level(label){
      if(!depth.has(label))depth.set(label,Math.max(0,...edges.filter(e=>e.target===label).map(e=>level(e.source)+1)))
      return depth.get(label)
    }
    let prev=-1,group
    for(const node of graph.nodes.sort((a,b)=>level(a.label)-level(b.label))){
      const d=level(node.label)
      if(d!==prev){
        if(d)el('div',tree,'↓','connector')
        group=el('div',tree,null,'level')
        prev=d
      }
      const b=el('button',group,node.label)
      buttons.set(node.label,b)
      b.onclick=()=>show(node)
    }
    show(graph.nodes[0])
  }catch{$('#hint').textContent='Could not load course graph.'}
}

const assessment=$('#assessment'), quizBody=$('#quizBody')
let quizVersion=0
$('#finish').onclick=()=>assessment.close()
$('#quiz').onclick=()=>startQuiz()
function startQuiz(focus){
  const session=crypto.randomUUID()
  const id=courseIds.get(pdf.value), attempts=[], version=++quizVersion
  document.body.classList.remove('expanded')
  $('#quizCourse').textContent=sources.get(id)
  assessment.showModal()
  async function request(){
    quizBody.textContent='Preparing your quiz…'
    try{
      const response=await fetch('/courses/'+id+'/diagnostic',{method:'POST',
        headers:{'Content-Type':'application/json'},body:JSON.stringify({focus,attempts,session})})
      const data=await response.json()
      if(version!==quizVersion)return
      if(!response.ok){quizBody.textContent=data.detail;return}
      if(!attempts.length)ask(data)
      else feedback(data)
    }catch{
      if(version!==quizVersion)return
      quizBody.textContent='Could not reach the tutor. '
      el('button',quizBody,'Retry').onclick=request
    }
  }
  function ask(data){
    quizBody.replaceChildren()
    const q=data.question
    el('small',quizBody,'QUESTION '+(attempts.length+1)+' / '+data.total)
    el('h4',quizBody,q.question)
    q.choices.forEach((choice,i)=>{
      el('button',quizBody,String.fromCharCode(65+i)+'   '+choice,'option').onclick=()=>{
        attempts.push({id:q.id,choice,options:q.choices.length})
        request()
      }
    })
  }
  function feedback(data){
    quizBody.replaceChildren()
    const r=data.results.at(-1)
    el('small',quizBody,r.correct?'CORRECT':'REVIEW THIS CONCEPT')
    el('h4',quizBody,r.label)
    if(!r.correct)el('p',quizBody,'Your answer: '+attempts.at(-1).choice)
    el('p',quizBody,r.explanation)
    const evidence=el('details',quizBody)
    el('summary',evidence,sources.get(r.ref.document)+' · p. '+r.ref.page)
    el('p',evidence,r.excerpt)
    sourceLink(evidence,r.ref)
    el('button',quizBody,data.question?'Next question':'See results','primary').onclick=()=>{
      if(data.question)ask(data)
      else results(data)
    }
  }
  function results(data){
    quizBody.replaceChildren()
    const score=data.results.filter(r=>r.correct).length
    el('h4',quizBody,score+' of '+data.total+' correct')
    for(const r of data.results)el('p',quizBody,(r.correct?'✓  ':'Review · ')+r.label)
    const label=data.review
    if(label){
      const source=data.results.find(r=>r.label===label).ref
      el('p',quizBody,'Recommended review: '+label)
      el('button',quizBody,'Study '+label,'primary').onclick=()=>{
        assessment.close()
        choose(source.document)
        openChat(null)
        selectMode('teach')
        input.value='Explain '+label+' with a worked example and one practice question.'
        resize()
      }
    }else el('p',quizBody,'You answered this set correctly. Try another set to check more concepts.')
    el('button',quizBody,'Try another quiz').onclick=()=>startQuiz()
  }
  request()
}

function sourceLink(parent,ref){
  const a=el('a',parent,(sources.get(ref.document)||'PDF')+' · p. '+ref.page+' ↗')
  a.href='/documents/'+encodeURIComponent(ref.document)+'/pdf#page='+Number(ref.page)
  a.target='_blank'
  a.rel='noopener'
}
const dashboard=$('#dashboard')
$('#exitProgress').onclick=()=>dashboard.close()
$('#progress').onclick=async()=>{
  const course=courseIds.get(pdf.value)
  const stats=$('#stats')
  document.body.classList.remove('expanded')
  dashboard.showModal()
  stats.textContent='Loading progress…'
  try{
    const res=await fetch('/courses/'+course+'/progress')
    if(!res.ok)throw Error()
    const data=await res.json()
    stats.replaceChildren()
    el('p',stats,sources.get(course))
    const bar=el('div',stats,null,'totals')
    for(const [label,value] of [['Answered',data.attempts],['Correct',data.correct],['Due now',data.due]]){
      const tile=el('div',bar)
      el('strong',tile,String(value))
      el('small',tile,label)
    }
    function practice(topic){dashboard.close();startQuiz(topic)}
    if(data.recommendation){
      const next=el('button',stats,data.reason+' · '+data.recommendation+' →','next')
      next.onclick=()=>practice(data.recommendation)
    }
    el('p',stats,'Mastery is an estimate from quiz answers. Select a topic to practice.')
    const list=el('div',stats,null,'topicList')
    for(const t of data.topics){
      const b=el('button',list)
      el('span',b,t.label)
      el('span',b,t.attempts?t.correct+'/'+t.attempts:'New')
      el('strong',b,t.attempts?Math.round(100*t.mastery)+'%':'—')
      el('small',b,!t.due?'Unscheduled':t.due*1000<=Date.now()?'Due now':new Date(t.due*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}))
      b.onclick=()=>practice(t.label)
    }
    if(data.history.length)el('h4',stats,'Recent answers')
    for(const event of data.history){
      el('p',stats,(event.correct?'Correct':'Missed')+' · '+event.label+' · '+new Date(event.at*1000).toLocaleString())
    }
  }catch{stats.textContent='Progress unavailable. Close and try again.'}
}
