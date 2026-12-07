const $ = id => document.getElementById(id);
const thread = $('thread'), input = $('input'), sendBtn = $('send');
let chatId = null, busy = false;

const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const MARK = '<svg viewBox="0 0 32 32" width="44" height="44" aria-hidden="true">'
  + '<rect x="4" y="21" width="10" height="7" rx="2" fill="#4ade80"/>'
  + '<rect x="4" y="12" width="18" height="7" rx="2" fill="#fbbf24"/>'
  + '<rect x="4" y="3" width="24" height="7" rx="2" fill="#a78bfa"/></svg>';
const EXAMPLES = [
  'Who wrote Romeo and Juliet?',
  'What is the hostel curfew for first-year students?',
  'Draw a simple logo for a coffee shop'
];

function tierOf(d){
  if (!d || !d.path) return 'none';
  const p = String(d.path).toLowerCase();
  if (p.includes('large') || p.includes('draw')) return 'large';
  if (p.includes('medium')) return 'medium';
  if (p.includes('easy')) return 'easy';
  return 'none';
}
function statsHtml(d){
  if (!d) return '';
  const steps = String(d.path || '').split('>').map(s => s.trim()).filter(Boolean);
  const pills = steps.map(s =>
    '<span class="pill p-' + s.replace(/[^a-z_]/gi, '').toLowerCase() + '">' + esc(s) + '</span>'
  ).join('<span class="arrow">&rsaquo;</span>');
  const chips = [];
  chips.push('<span class="stat">' + (d.latency_ms / 1000).toFixed(1) + ' s</span>');
  chips.push('<span class="stat">$' + Number(d.cost).toFixed(5) + '</span>');
  if (d.confidence !== undefined) chips.push('<span class="stat">conf ' + Number(d.confidence).toFixed(2) + '</span>');
  if (d.escalated) chips.push('<span class="stat warn">escalated</span>');
  if (d.used_upload) chips.push('<span class="stat">your files</span>');
  return '<div class="meta"><div class="route">' + pills + '</div><div class="stats">' + chips.join('') + '</div></div>';
}
function renderAssistant(div, content, details){
  div.dataset.tier = tierOf(details);
  div.innerHTML = '<div class="body">' + md(content) + '</div>' + statsHtml(details)
    + detailsHtml(details, $('showDetails').checked);
}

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
  thread.innerHTML = '<div class="empty"><div>' + MARK + '</div><h1>Right-sized reasoning.</h1>'
    + '<p>Easy questions stay small. Hard ones get more. See the route behind every answer.</p>'
    + '<div class="examples"></div></div>';
  const box = thread.querySelector('.examples');
  EXAMPLES.forEach(t => {
    const b = document.createElement('button');
    b.textContent = t;
    b.onclick = () => { input.value = t; autosize(); input.focus(); };
    box.appendChild(b);
  });
}
function addMessage(role, content, details){
  const e = thread.querySelector('.empty'); if (e) e.remove();
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (role === 'user') div.innerHTML = '<div class="body">'+esc(content)+'</div>';
  else renderAssistant(div, content, details);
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
      renderAssistant(wait, data.answer, data.details);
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

// voice: record audio; the server transcribes it and detects the language automatically
let recorder = null, chunks = [], recStream = null;

async function startRecording(){
  if (!navigator.mediaDevices || !window.MediaRecorder){
    alert('Voice input is not supported in this browser.'); return;
  }
  try { recStream = await navigator.mediaDevices.getUserMedia({audio:true}); }
  catch(e){ alert('Please allow microphone access.'); return; }
  chunks = [];
  recorder = new MediaRecorder(recStream);
  recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
  recorder.onstop = sendRecording;
  recorder.start();
  $('mic').classList.add('on');
}
function stopRecording(){
  if (recorder && recorder.state !== 'inactive') recorder.stop();
}
// convert the recording to 16 kHz mono WAV, which every speech service accepts
async function toWav(blob){
  const buf = await blob.arrayBuffer();
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const audio = await ctx.decodeAudioData(buf);
  ctx.close();
  const rate = 16000;
  const off = new OfflineAudioContext(1, Math.ceil(audio.duration * rate), rate);
  const src = off.createBufferSource();
  src.buffer = audio; src.connect(off.destination); src.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  const out = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const w = (o, s) => { for (let i = 0; i < s.length; i++) out.setUint8(o + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); out.setUint32(4, 36 + pcm.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
  out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true);
  out.setUint16(32, 2, true); out.setUint16(34, 16, true);
  w(36, 'data'); out.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++){
    const s = Math.max(-1, Math.min(1, pcm[i]));
    out.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([out], {type: 'audio/wav'});
}

async function sendRecording(){
  $('mic').classList.remove('on');
  recStream.getTracks().forEach(t => t.stop());
  const type = recorder.mimeType || 'audio/webm';
  const ext = type.includes('mp4') ? 'mp4' : type.includes('ogg') ? 'ogg' : 'webm';
  const raw = new Blob(chunks, {type});
  if (raw.size < 1000) return;
  const prev = input.placeholder; input.placeholder = 'Transcribing...';
  const fd = new FormData();
  try { fd.append('audio', await toWav(raw), 'voice.wav'); }
  catch(e){ fd.append('audio', raw, 'voice.' + ext); }   // fall back to the raw recording
  try {
    const res = await fetch('/api/transcribe', {method:'POST', body: fd});
    let data = {}; try { data = await res.json(); } catch(e){}
    if (res.ok && data.text){
      input.value = (input.value ? input.value + ' ' : '') + data.text; autosize();
    } else {
      alert(data.error || 'No speech was detected. Check your microphone and try again.');
    }
  } catch(e){ alert('Could not reach the server.'); }
  input.placeholder = prev; input.focus();
}
$('mic').onclick = () => {
  (recorder && recorder.state === 'recording') ? stopRecording() : startRecording();
};

$('clearDocs').onclick = async () => { await fetch('/api/files', {method:'DELETE'}); renderFiles([]); };
$('newChat').onclick = newChat;
sendBtn.onclick = send;
input.addEventListener('input', autosize);
input.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault();       alert(data.error || (res.ok
        ? 'No speech was detected. Check your microphone and try again.'
        : 'Server error (HTTP ' + res.status + '). Is /api/transcribe in server.py and the server restarted?'));send(); }
});
fetch('/api/files').then(r => r.json()).then(renderFiles);
showEmpty(); loadChats();