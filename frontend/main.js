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
  for(const id of ['#history','#fresh','#mode','#pdf','#upload'])$(id).disabled=pending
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
      turn.answer=(await res.json()).reply.trim()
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

const pdf=$('#pdf'), sources=new Map([['','Expectations.pdf']])
function register(doc){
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
  const prompts=['Summarize the main ideas in this PDF.','Explain a key concept with an example.','Check my understanding.']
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
  const last=localStorage.getItem('petal-source')
  if(!current&&sources.has(last))choose(last)
}).catch(()=>$('#notice').textContent='Could not load the PDF library.')

function renderFiles(){
  const list=$('#files')
  list.replaceChildren()
  $('#total').textContent=sources.size
  $('#source span').textContent=sources.get(pdf.value)
  for(const [id,name] of sources){
    const b=el('button',list)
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
