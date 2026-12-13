// List text that wraps badly: a one- or two-word last line, or two sentences run together over several lines.
// Usage: node tools/wrap_check.js decks/X.html [...]
const {chromium}=require('playwright');const path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1600,height:956}});
for(const f of process.argv.slice(2)){await p.goto('file://'+path.resolve(f));await p.waitForTimeout(600);
 const n=await p.$$eval('.slide',s=>s.length);
 for(let i=0;i<n;i++){await p.evaluate(i=>{location.hash='#s'+(i+1)},i);await p.waitForTimeout(80);
  const r=await p.evaluate(()=>{const s=document.querySelector('.slide.active');
   s.querySelectorAll('.frag').forEach(x=>x.classList.add('on'));s.querySelectorAll('.reveal,.hot').forEach(x=>x.classList.add('open'));
   const isB=c=>/block|flex|grid|table|list-item/.test(getComputedStyle(c).display);
   const blocks=[...s.querySelectorAll('*')].filter(e=>!e.closest('aside,.run,.foot,svg,.tab,.notes')&&isB(e)&&e.textContent.trim()&&![...e.children].some(isB));
   const out=[];const seen=new Set();
   for(const e of blocks){if(seen.has(e))continue;seen.add(e);const q=e.getBoundingClientRect();if(!q.width||!q.height)continue;
    const words=[];const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let t;
    while(t=w.nextNode()){const re=/\S+/g;let m;while(m=re.exec(t.data)){const rg=document.createRange();rg.setStart(t,m.index);rg.setEnd(t,m.index+m[0].length);
      const rc=rg.getClientRects()[0];if(rc&&rc.width)words.push({w:m[0],top:Math.round(rc.top)});}}
    if(words.length<2)continue;const lines=[];for(const x of words){const L=lines[lines.length-1];if(L&&Math.abs(L.top-x.top)<6)L.ws.push(x.w);else lines.push({top:x.top,ws:[x.w]});}
    if(lines.length<2)continue;const last=lines[lines.length-1].ws;const txt=words.map(x=>x.w).join(' ');
    const orphan=last.length==1||(last.length==2&&last.join(' ').length<12);
    const multi=/[.?!:]\s+[A-Z(]/.test(txt)&&!/\b(e\.g|i\.e|et al|vs|Dr|No|Fig|p)\.\s/.test(txt);
    if(orphan||multi)out.push(`${e.tagName.toLowerCase()}${e.className?'.'+String(e.className).split(' ')[0]:''} [${lines.length}L${orphan?' orphan:"'+last.join(' ')+'"':''}${multi?' 2+sentences':''}] ${txt.slice(0,110)}`);}
   return out;});
  if(r.length){console.log(`== ${path.basename(f).slice(0,3)} p${String(i+1).padStart(2,'0')}`);r.forEach(x=>console.log('  '+x));}}}
 await b.close();})();
