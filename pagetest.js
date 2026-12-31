/* Page test. Paste into the browser console (or run with the browser tool) on the built page. Every "bad" list must be empty and every "wide" 0 or less.
   1. every tab at five different periods   2. every large view: each set of figures, each way to draw it, each measure   3. the period bar by keyboard */
await (async()=>{
 const out={tabs:{},views:0,bad:[],errors:[]},wait=t=>new Promise(r=>setTimeout(r,t)),BAD=/could not be drawn|NaN|undefined|Infinity/,keep=console.error;
 console.error=(...a)=>{out.errors.push(a.map(String).join(' '));keep(...a)};
 for(const [name,a,b] of [['5 years',CY.NOW-5,CY.NOW],['1 year',CY.NOW-1,CY.NOW],['3 months',CY.NOW-.25,CY.NOW],['2005-2008',2005,2008],['all',-Infinity,CY.NOW]]){
  CY.setRange({a,b});for(const [g] of CY.PG){location.hash=g;await wait(160);const c=[...document.querySelectorAll('.c')];
   out.tabs[g+', '+name]={bad:c.filter(x=>BAD.test(x.innerHTML)).map(x=>x.dataset.c),empty:c.filter(x=>/No figures in this/.test(x.textContent)).length,wide:document.documentElement.scrollWidth-document.documentElement.clientWidth}}}
 out.wide=Math.max(...Object.values(out.tabs).map(x=>x.wide));out.badTabs=Object.entries(out.tabs).filter(([,x])=>x.bad.length);out.emptyAll=Object.entries(out.tabs).filter(([k,x])=>/, all$/.test(k)&&x.empty).map(x=>x[0]);delete out.tabs;
 CY.setRange({a:CY.NOW-5,b:CY.NOW});location.hash='today';await wait(200);
 const d=document.getElementById('dlg'),look=n=>{out.views++;if(BAD.test(d.innerHTML)||!d.querySelector('#x-svg').innerHTML)out.bad.push(n)},all=a=>[...d.querySelectorAll(`[data-a=${a}] button`)].map(b=>b.dataset.v),press=(a,v)=>d.querySelector(`[data-a=${a}] [data-v="${v}"]`)?.click();
 for(const id in CY.K){CY.enlarge(id);look(id);for(const t of all('tab').length?all('tab'):['0']){press('tab',t);for(const k of all('kind').length?all('kind'):['']){if(k)press('kind',k);for(const m of all('m').length?all('m'):['']){if(m)press('m',m);look([id,t,k,m].join('/'))}}}d.close();await wait(0)}
 const h=document.querySelectorAll('#rb .h')[0],L=()=>document.querySelector('#rb b').textContent,was=L();h.dispatchEvent(new KeyboardEvent('keydown',{key:'PageDown',bubbles:true}));await wait(80);out.bar=was+' -> '+L();CY.setRange({a:CY.NOW-5,b:CY.NOW});console.error=keep;return out})()
