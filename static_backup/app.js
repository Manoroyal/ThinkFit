const $ = id => document.getElementById(id);
const thread = $('thread'), input = $('input'), sendBtn = $('send');
let chatId = null, busy = false;

const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

// models often answer maths in LaTeX; turn the common bits into plain text
function cleanMath(s){
  return s.replace(/\\\[|\\\]|\\\(|\\\)/g,'')
          .replace(/\\text\{([^}]*)\}/g,'$1')
          .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g,'($1)/($2)')
          .replace(/\\times/g,'\u00d7').replace(/\\cdot/g,'\u00b7').replace(/\\div/g,'\u00f7')
          .replace(/\\approx/g,'\u2248').replace(/\\dots|\\ldots/g,'\u2026')
          .replace(/\\left|\\right/g,'').replace(/\\,|\\;|\\!/g,' ')
          .replace(/\{,\}/g,',');
}
function mdBasic(s){
  s = esc(s);
  s = s.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
  s = s.replace(/`([^`]+)`/g,'<code>$1</code>');
  return s.replace(/\n/g,'<br>');
}
function md(s){
  s = cleanMath(s || '');
  try {
    if (window.marked && window.DOMPurify)
      return DOMPurify.sanitize(marked.parse(s, {gfm:true, breaks:true}));
  } catch(e){}
  return mdBasic(s);  // fallback if the libraries could not load
}

function detailsHtml(d, open){
  if (!d) return '';
  const r = [];
  r.push('<div><b>Mode:</b> '+esc(d.mode)+'</div>');
  if (d.score !== undefined){
    r.push('<div><b>Difficulty:</b> '+d.score+'/5'+(d.high_risk?' (high-risk topic)':'')+'</div>');
    r.push('<div><b>Documents:</b> '+(d.used_upload?'your uploaded files used':(d.used_docs?'handbook used (match '+d.doc_score+')':'not needed (match '+d.doc_score+')'))+'</div>');
  } else if (d.used_upload){
    r.push('<div><b>Documents:</b> your uploaded files used</div>');
  }
  r.push('<div><b>Path:</b> '+esc(d.path)+'</div>');
  if (d.confidence !== undefined)
    r.push('<div><b>Confidence:</b> '+Number(d.confidence).toFixed(2)+(d.escalated?' (escalated)':'')+'</div>');
    if (d.budget_hit) r.push('<div><b>Stopped early:</b> time or cost budget reached</div>');
  r.push('<div><b>Time:</b> '+(d.latency_ms/1000).toFixed(1)+' s &middot; <b>Cost:</b> $'
    +Number(d.cost).toFixed(6)+' &middot; <b>Calls:</b> '+d.calls+' &middot; <b>Tokens:</b> '+d.tokens+'</div>');
  if (d.sources && d.sources.length){
    r.push('<div><b>Sources:</b></div>');
    d.sources.forEach(s => r.push('<div class="src">'+esc(s.source)+': '+esc(s.text)+'...</div>'));
  }
  return '<details class="how"'+(open?' open':'')+'><summary>Show how this was answered</summary>'+r.join('')+'</details>';
}

function scrollDown(){ const m = $('messages'); m.scrollTop = m.scrollHeight; }
function showEmpty(){
  thread.innerHTML = '<div class="empty"><h1>How can I help?</h1><p>Ask a question, or add a document with +.</p></div>';
}
function addMessage(role, content, details){
  const e = thread.querySelector('.empty'); if (e) e.remove();
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (role === 'user') div.innerHTML = '<div class="body">'+esc(content)+'</div>';
  else div.innerHTML = '<div class="body">'+md(content)+'</div>'+detailsHtml(details, $('showDetails').checked);
  thread.appendChild(div);
  scrollDown();
  return div;
}

async function loadChats(){
  const res = await fetch('/api/chats'); const chats = await res.json();
  const list = $('chatList'); list.innerHTML = '';
  chats.forEach(c => {
    const row = document.createElement('div');
    row.className = 'chat' + (c.id === chatId ? ' active' : '');
    row.innerHTML = '<span>'+esc(c.title)+'</span><button title="Delete">&times;</button>';
    row.onclick = () => openChat(c.id);
    row.querySelector('button').onclick = async e => {
      e.stopPropagation();
      await fetch('/api/chats/'+c.id, {method:'DELETE'});
      if (c.id === chatId) newChat(); else loadChats();
    };
    list.appendChild(row);
  });
}
async function openChat(id){
  chatId = id;
  const res = await fetch('/api/chats/'+id); const msgs = await res.json();
  thread.innerHTML = '';
  if (!msgs.length) showEmpty();
  msgs.forEach(m => addMessage(m.role, m.content, m.details));
  loadChats();
}
function newChat(){ chatId = null; showEmpty(); loadChats(); input.focus(); }

function autosize(){ input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight,160)+'px'; }

async function send(){
  const text = input.value.trim();
  if (!text || busy) return;
  busy = true; sendBtn.disabled = true;
  input.value = ''; autosize();
  let wait = null;
  try {
    if (chatId === null){
      const r = await fetch('/api/chats', {method:'POST'});
      chatId = (await r.json()).id;
    }
    addMessage('user', text);
    wait = addMessage('assistant', '');
    wait.querySelector('.body').innerHTML = '<span class="thinking">Thinking...</span>';
    const res = await fetch('/api/chats/'+chatId+'/ask', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({query:text, mode:$('mode').value})
    });
    let data = {};
    try { data = await res.json(); } catch(e){}
    if (!res.ok){
      wait.querySelector('.body').innerHTML = '<span class="err">'+esc(data.error || ('Request failed (HTTP '+res.status+')'))+'</span>';
    } else {
      wait.innerHTML = '<div class="body">'+md(data.answer)+'</div>'+detailsHtml(data.details, $('showDetails').checked);
    }
  } catch (e){
    if (wait) wait.querySelector('.body').innerHTML = '<span class="err">Could not reach the server.</span>';
  }
  busy = false; sendBtn.disabled = false;
  scrollDown(); loadChats(); input.focus();
}

// documents
function renderFiles(files){
  files = Array.isArray(files) ? files : [];
  $('fileList').textContent = files.length ? files.join(', ') : 'None added yet';
  const box = $('attached'); box.innerHTML = '';
  files.forEach(name => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = name + ' ';
    const x = document.createElement('button');
    x.textContent = '\u00d7'; x.title = 'Remove';
    x.style.cssText = 'background:none;border:0;cursor:pointer;color:inherit;font-size:14px';
    x.onclick = async () => {
      const r = await fetch('/api/files?name=' + encodeURIComponent(name), {method:'DELETE'});
      let d = {}; try { d = await r.json(); } catch(e){}
      renderFiles(d.files || []);
    };
    chip.appendChild(x);
    box.appendChild(chip);
  });
}
$('attach').onclick = () => $('file').click();
$('file').onchange = async () => {
  const picked = Array.from($('file').files);   // copy before the input is cleared
  $('file').value = '';
  for (const f of picked){
    const chip = document.createElement('span');
    chip.className = 'chip'; chip.textContent = 'Adding '+f.name+'...';
    $('status').appendChild(chip);
    const fd = new FormData(); fd.append('file', f);
    try {
      const res = await fetch('/api/upload', {method:'POST', body:fd});
      let data = {};
      try { data = await res.json(); } catch(e){}
      if (res.ok){
        chip.textContent = f.name+' added'; renderFiles(data.files);
        setTimeout(() => chip.remove(), 6000);
      } else {
        chip.textContent = f.name+': '+(data.error || 'Upload failed (HTTP '+res.status+')')+'  (click to dismiss)';
        chip.classList.add('err');
        chip.onclick = () => chip.remove();
      }
    } catch (e){
      chip.textContent = f.name+': could not reach the server  (click to dismiss)';
      chip.classList.add('err');
      chip.onclick = () => chip.remove();
    }
  }
};

// voice (Chrome / Edge speech recognition: fills the text box)
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null, listening = false;

// voice language: speech recognition listens in ONE language per session,
// so the user picks it (saved in the browser). Empty = browser default.
const vl = $('voiceLang');
if (vl){
  vl.value = localStorage.getItem('voiceLang') || '';
  vl.onchange = () => localStorage.setItem('voiceLang', vl.value);
}
$('mic').onclick = () => {
  if (!SR){ alert('Voice input needs Google Chrome or Microsoft Edge.'); return; }
  if (listening){ rec.stop(); return; }
  rec = new SR();
  rec.lang = (vl && vl.value) || navigator.language || 'en-US';
  rec.interimResults = true;
  const base = input.value ? input.value + ' ' : '';
  rec.onresult = e => {
    let t = '';
    for (const r of e.results) t += r[0].transcript;
    input.value = base + t; autosize();
  };
  rec.onstart = () => { listening = true; $('mic').classList.add('on'); };
  rec.onend = () => { listening = false; $('mic').classList.remove('on'); };
  rec.onerror = e => {
    listening = false; $('mic').classList.remove('on');
    if (e.error === 'language-not-supported')
      alert('Voice input does not support that language in this browser. Pick another language.');
    else if (e.error === 'not-allowed' || e.error === 'service-not-allowed')
      alert('Microphone access is blocked. Allow it in the browser address bar and try again.');
  };
  rec.start();
};

$('clearDocs').onclick = async () => { await fetch('/api/files', {method:'DELETE'}); renderFiles([]); };
$('newChat').onclick = newChat;
sendBtn.onclick = send;
input.addEventListener('input', autosize);
input.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); send(); }
});
fetch('/api/files').then(r => r.json()).then(renderFiles);
showEmpty(); loadChats();