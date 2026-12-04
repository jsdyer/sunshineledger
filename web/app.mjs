import {context,editionLabel,kinds,plot,provinces,searchGroups} from './model.mjs';
const $=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
const number=new Intl.NumberFormat('en-CA');
const dollars=new Intl.NumberFormat('en-CA',{style:'currency',currency:'CAD',maximumFractionDigits:0});
const options=(el,items)=>el.replaceChildren(...items.map(([value,label])=>new Option(label,value)));
const link=(text,url)=>Object.assign(node('a',text),{href:url});
const state={catalogue:null,groups:null,limit:20,request:0,history:[]};
const cache=new Map();
async function get(path){
  const response=await fetch('./data/'+path+'.json');
  if(!response.ok)throw Error('Unavailable snapshot');
  return response.json();
}
function load(e){
  const path=e.province.toLowerCase()+'-'+e.year;
  if(!cache.has(path))cache.set(path,get(path).then(data=>({
    groups:data,index:Object.fromEntries(Object.entries(data).map(([kind,rows])=>[kind,new Map(rows.map(([label,count,pay])=>[label,{count,pay}]))]))
  })).catch(error=>{cache.delete(path);throw error;}));
  return cache.get(path);
}
function svg(tag,attrs){
  const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [key,value] of Object.entries(attrs))n.setAttribute(key,value);
  return n;
}
function trend(label){
  const metric=$('metric').value,format=metric==='pay'?dollars:number;
  const kind=$('kind').value,selected=Number($('edition').value);
  const series=state.history.map(({edition,data})=>({year:edition.year,edition,failed:!data,...data?.index[kind]?.get(label)}));
  const points=series.filter(p=>p[metric]!=null);
  const details=node('details',null,'trend'),summary=node('summary');
  const start=points[0],end=points.at(-1);
  const chart=svg('svg',{viewBox:'0 0 140 42','aria-hidden':'true'});
  for(const segment of plot(series,metric)){
    chart.append(svg('polyline',{points:segment.map(p=>p.x+','+p.y).join(' '),fill:'none',stroke:'currentColor','stroke-width':2.4}));
    for(const p of segment){
      const dot=svg('circle',{cx:p.x,cy:p.y,r:p.year===selected?4:2.7,fill:p.year===selected?'#ac4922':'currentColor'});
      const title=svg('title',{});title.textContent=p.year+' · '+format.format(p[metric]);dot.append(title);chart.append(dot);
    }
  }
  const endpoints=points.length===1?'One edition · '+start.year:start.year+'–'+end.year+' · '+points.length+' points';
  const values=points.length===1?format.format(start[metric]):format.format(start[metric])+' → '+format.format(end[metric]);
  summary.append(chart,node('span',values),node('small',endpoints+' · Open years'));
  summary.setAttribute('aria-label',label+' · '+(metric==='pay'?'Median pay':'Disclosed rows')+' · '+values+' · '+endpoints+'. Show yearly amounts and counts');
  details.append(summary);
  const list=node('ol');
  for(const p of series){
    const li=node('li');
    li.append(link(String(p.year),p.edition.page),' · '+(p.failed?'File unavailable':p.pay==null?'No qualifying group':dollars.format(p.pay)+' · '+number.format(p.count)+' rows'));
    list.append(li);
  }
  const params=new URLSearchParams({province:$('province').value,year:String(selected),kind,q:label,metric,open:'1'});
  details.append(list,link('Link to this history','?'+params));
  return details;
}
function showRows(){
  if(!state.groups)return;
  const kind=$('kind').value;
  const rows=searchGroups(state.groups[kind],$('query').value);
  const shown=rows.slice(0,state.limit);
  $('rows').replaceChildren(...shown.map(([label,count,pay])=>{
    const tr=node('tr'),history=node('td',null,'history');
    history.append(trend(label));
    tr.append(node('td',label),node('td',number.format(count)),node('td',dollars.format(pay)),history);
    return tr;
  }));
  $('status').textContent=rows.length?'Showing '+number.format(shown.length)+' of '+number.format(rows.length)+' matching groups, ordered by disclosed rows.':'No matching group in this edition. Try a shorter search or another year.';
  $('group-head').textContent=kind.endsWith('titles')?'Job title':$('province').value==='AB'?'Ministry':'Employer';
  $('trend-head').textContent=$('metric').value==='pay'?'Median pay history':'Disclosed row history';
  $('context').textContent=context(state.edition,state.catalogue.minimum_group,kind);
  $('more').hidden=shown.length>=rows.length;
}
function resetSearch(){state.limit=20;showRows();}
async function loadEdition(){
  const version=++state.request,province=$('province').value;
  const editions=state.catalogue.editions.filter(e=>e.province===province).sort((a,b)=>a.year-b.year);
  const edition=editions.find(e=>e.year===Number($('edition').value));
  state.groups=null;state.edition=edition;
  $('more').hidden=true;$('rows').replaceChildren();
  $('source').replaceChildren(link('Official disclosure',edition.page),' · ',link(edition.source_label||(edition.mirror?'CSV via '+edition.mirror_name:'Source CSV'),edition.csv),
    ' · Checked '+(edition.checked_at||state.catalogue.checked_at).slice(0,10));
  $('status').textContent='Loading annual groups…';
  $('context').textContent=context(edition,state.catalogue.minimum_group,$('kind').value);
  $('history-note').textContent='';
  const history=await Promise.all(editions.map(async e=>({edition:e,data:await load(e).catch(()=>null)})));
  if(version!==state.request)return;
  state.history=history;
  state.groups=history.find(h=>h.edition===edition).data?.groups;
  if(!state.groups){$('status').textContent='This edition could not load. Try another year or open a saved history below.';return;}
  const unavailable=history.filter(h=>!h.data).map(h=>h.edition.year);
  $('history-note').textContent=editions[0].year+'–'+editions.at(-1).year+' · Each line uses its own scale. The orange dot marks the selected edition. Gaps mean there is no matching group here. Open a line for annual pay, counts and sources.'+(unavailable.length?' Files unavailable for '+unavailable.join(', ')+'.':'');
  resetSearch();
}
function setProvince(keepQuery=false,year=''){
  const province=$('province').value;
  options($('edition'),state.catalogue.editions.filter(e=>e.province===province).map(e=>[String(e.year),editionLabel(province,e.year)]));
  if([...$('edition').options].some(o=>o.value===year))$('edition').value=year;
  options($('kind'),kinds(province));
  if(!keepQuery)$('query').value='';
}
async function start(){
  state.catalogue=await get('status');
  const p=new URLSearchParams(location.search);
  if(Object.hasOwn(provinces,p.get('province')))$('province').value=p.get('province');
  setProvince(true,p.get('year'));
  if(kinds($('province').value).some(([key])=>key===p.get('kind')))$('kind').value=p.get('kind');
  if(p.has('q'))$('query').value=p.get('q');
  else if(p.has('province'))$('query').value='';
  if(p.get('metric')==='count')$('metric').value='count';
  $('province').addEventListener('change',()=>{setProvince();loadEdition();});
  $('edition').addEventListener('change',loadEdition);
  $('kind').addEventListener('change',()=>{$('query').value='';resetSearch();});
  $('query').addEventListener('input',resetSearch);
  $('metric').addEventListener('change',showRows);
  $('more').addEventListener('click',()=>{state.limit+=20;showRows();});
  await loadEdition();
  if(p.get('example')==='1'&&state.groups){
    $('context').tabIndex=-1;
    $('context').focus({preventScroll:true});
    $('context').scrollIntoView({block:'start'});
  }
  if(p.get('open')==='1'&&state.groups){
    const matches=searchGroups(state.groups[$('kind').value],$('query').value);
    const index=matches.findIndex(r=>r[0]===p.get('q'));
    if(index>=0){
      if(index>=state.limit){state.limit=index+1;showRows();}
      const details=$('rows').children[index].querySelector('details');
      details.open=true;details.querySelector('summary').focus();
    }
  }
}
start().catch(()=>{$('status').textContent='Data could not load for a new search. Open a saved history below.';});
