import {context, editionLabel, searchGroups} from './model.mjs';
const $ = id => document.getElementById(id);
const number = new Intl.NumberFormat('en-CA');
const dollars = new Intl.NumberFormat('en-CA', {style:'currency',currency:'CAD',maximumFractionDigits:0});
const options = (el,items) => el.replaceChildren(...items.map(([value,label])=>new Option(label,value)));
const link = (text,url) => Object.assign(document.createElement('a'),{textContent:text,href:url});
const state = {catalogue:null,groups:null,limit:20,request:0};
async function get(path) {
  const response = await fetch('./data/' + path + '.json');
  if (!response.ok) throw new Error('Unavailable snapshot');
  return response.json();
}
function showRows() {
  if (!state.groups) return;
  const rows = searchGroups(state.groups[$('kind').value],$('query').value);
  const shown = rows.slice(0,state.limit);
  $('rows').replaceChildren(...shown.map(([label,count,pay]) => {
    const tr = document.createElement('tr');
    for (const value of [label,number.format(count),dollars.format(pay)]) {
      const td = document.createElement('td');
      td.textContent = value;
      tr.append(td);
    }
    return tr;
  }));
  $('status').textContent = rows.length ? 'Showing ' + number.format(shown.length) + ' of ' + number.format(rows.length) + ' matching groups, ordered by disclosed rows.' : 'No matching group in this edition. Try a shorter search or another year.';
  $('group-head').textContent = $('kind').value === 'titles' ? 'Job title' : 'Employer';
  $('more').hidden = shown.length >= rows.length;
}
function resetSearch() {
  state.limit = 20;
  showRows();
}
async function loadEdition() {
  const version = ++state.request;
  const province = $('province').value;
  const edition = state.catalogue.editions.find(e=>e.province===province && e.year===Number($('edition').value));
  state.groups = null;
  $('more').hidden = true;
  $('rows').replaceChildren();
  $('source').replaceChildren();
  $('status').textContent = 'Loading salary groups…';
  $('context').textContent = context(edition,state.catalogue.minimum_group);
  try {
    const groups = await get(province.toLowerCase() + '-' + edition.year);
    if (version !== state.request) return;
    state.groups = groups;
    $('source').replaceChildren(link('Official disclosure',edition.page),' · ',link(edition.mirror ? 'CSV via ' + edition.mirror_name : 'Source CSV',edition.csv));
    resetSearch();
  } catch {
    if (version === state.request) $('status').textContent = 'This edition could not load. Try another edition or open a saved salary history below.';
  }
}
function setProvince(keepQuery = false, year = '') {
  const province = $('province').value;
  options($('edition'),state.catalogue.editions.filter(e=>e.province===province).map(e=>[String(e.year),editionLabel(province,e.year)]));
  if ([...$('edition').options].some(o=>o.value===year)) $('edition').value=year;
  options($('kind'),province === 'BC' ? [['titles','Job title']] : [['titles','Job title'],['employers','Employer']]);
  if (!keepQuery) $('query').value='';
}
async function start() {
  state.catalogue = await get('status');
  const p = new URLSearchParams(location.search);
  if (['ON','BC'].includes(p.get('province'))) $('province').value = p.get('province');
  setProvince(true,p.get('year'));
  if (p.get('kind')==='employers' && $('province').value==='ON') $('kind').value='employers';
  if (p.has('q')) $('query').value = p.get('q');
  $('province').addEventListener('change',()=>{setProvince();loadEdition();});
  $('edition').addEventListener('change',loadEdition);
  $('kind').addEventListener('change',()=>{$('query').value='';resetSearch();});
  $('query').addEventListener('input',resetSearch);
  $('more').addEventListener('click',()=>{state.limit+=20;showRows();});
  await loadEdition();
}
start().catch(()=>{$('status').textContent='Showing the saved example. Data could not load for a new search.';});
