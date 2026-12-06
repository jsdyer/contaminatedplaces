import {historyRows,money,yearLabel} from './mine-model.mjs';
const get=id=>document.getElementById(id);
const data=JSON.parse(get('data').textContent);
const query=new URLSearchParams(location.search);
let cumulative=query.get('mode')==='total', index=data.years.indexOf(query.get('year'));
if(index<0)index=data.years.length-1;
const select=get('year'),chart=get('chart');
const names=['Giant','Faro'];
const display=value=>value===null?'No entry':money(value);
for(const [i,year] of data.years.entries()){
 select.add(new Option(yearLabel(year),i));
 const button=document.createElement('button');
 button.type='button';
 button.addEventListener('click',()=>pick(i));
 button.append(document.createElement('i'),document.createElement('i'));
 chart.append(button);
}
let rows;
function draw(){
 rows=historyRows(data,cumulative);
 const peak=Math.max(1,...rows.flatMap(r=>r.sites.map(s=>s.total||0)));
 get('ceiling').textContent='Top of scale · '+money(peak);
 for(const [i,{year,sites}] of rows.entries()){
  const button=chart.children[i];
  button.title=yearLabel(year)+' · '+sites.map((s,j)=>names[j]+' '+display(s.total)).join(' · ');
  button.setAttribute('aria-label',button.title);
  for(const [j,s] of sites.entries()){
   button.children[j].style.height=(100*(s.total||0)/peak)+'%';
   button.children[j].textContent=s.total===null?'?':'';
  }
 }
 for(const mode of ['annual','cumulative'])get(mode).setAttribute('aria-pressed',String((mode==='cumulative')===cumulative));
 pick(index,false);
}
function pick(i,update=true){
 index=i;
 const {year,sites}=rows[index];
 select.selectedIndex=index;
 get('when').textContent=yearLabel(year);
 get('prev').disabled=index===0;
 get('next').disabled=index===rows.length-1;
 for(const [j,b] of [...chart.children].entries()){
  b.setAttribute('aria-pressed',String(j===index));
  b.tabIndex=j===index?0:-1;
 }
 const [a,b]=sites.map(s=>s.total);
 const result=a===null||b===null?'One mine has no entry in this year.':a===b?'The reported amounts match.':
  names[a>b?0:1]+' was '+money(Math.abs(a-b))+' higher.';
 const period=(cumulative?'Total through ':'Spending in ')+yearLabel(year);
 get('comparison').textContent=period+' · '+names[0]+' '+display(a)+' · '+names[1]+' '+display(b)+'. '+result;
 for(const site of sites){
  const card=document.querySelector('[data-site="'+site.id+'"]');
  card.querySelector('.amount').textContent=display(site.total);
  card.querySelector('.period').textContent=period;
  const pieces=(site.parts||[]).flatMap((v,j)=>v?[data.labels[j]+' '+money(v)]:[]);
  card.querySelector('.breakdown').textContent=pieces.join(' · ')||(site.total===0?'All four reported amounts are zero.':'No amount plotted.');
 }
 const url=new URL(location.href);
 url.search=new URLSearchParams({year,mode:cumulative?'total':'annual'});
 url.hash='spending';
 get('share').href=url;
 if(update)history.replaceState(null,'',url);
}
select.onchange=()=>pick(select.selectedIndex);
get('prev').onclick=()=>pick(index-1);
get('next').onclick=()=>pick(index+1);
chart.onkeydown=e=>{
 const next={ArrowLeft:index-1,ArrowRight:index+1,Home:0,End:rows.length-1}[e.key];
 if(typeof next!=='number')return;
 e.preventDefault();
 pick(Math.max(0,Math.min(rows.length-1,next)));
 chart.children[index].focus();
};
for(const mode of ['annual','cumulative'])get(mode).onclick=()=>{
 cumulative=mode==='cumulative';draw();history.replaceState(null,'',get('share').href);
};
for(const y of [data.years[0],data.years.at(-1)]){
 const text=document.createElement('span');text.textContent=yearLabel(y);get('ticks').append(text);
}
draw();
document.querySelector('.plot').hidden=false;
if(['#spending','#giant','#faro','#giant-contract','#faro-contract','#security','#contracts','#sources'].includes(location.hash))get(location.hash.slice(1)).scrollIntoView();
