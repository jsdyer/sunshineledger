export const provinces = {ON:'Ontario',BC:'British Columbia',AB:'Alberta',MB:'Manitoba'};
export function editionLabel(province,year){
  return province==='BC'?'FY ending March '+year:province==='MB'?year+' edition':String(year);
}
export function kinds(province){
  const base=[['titles','Job title'],['employers',province==='AB'?'Ministry':'Employer']];
  if(province==='BC')return base.slice(0,1);
  if(province==='MB')return [...base.map(([k,v])=>[k,v+' · calendar']),...base.map(([k,v])=>['fiscal_'+k,v+' · fiscal'])];
  return base;
}
export function searchGroups(groups,query){
  const words=query.trim().toLocaleLowerCase('en-CA').split(/\s+/);
  return groups.filter(([label])=>words.every(word=>label.toLocaleLowerCase('en-CA').includes(word)));
}
export function context(e,min,kind='titles'){
  const suffix=' · groups with '+min+' or more rows';
  if(e.province==='MB')return 'Manitoba · '+e.year+' edition · '+(kind.startsWith('fiscal')?'fiscal':'calendar')+' reports · total compensation. Reporting dates vary within editions. The threshold changed from $75,000 to $85,000 in 2023.'+suffix;
  if(e.province==='AB')return 'Alberta government · calendar year '+e.year+' · base salary only · '+(e.threshold?'annual threshold $'+e.threshold.toLocaleString('en-CA'):'threshold varies by year')+'. Severance can trigger disclosure. Reported zero base salaries are included.'+suffix;
  const time=e.province==='BC'?'fiscal year ended March 31, '+e.year:'calendar year '+e.year;
  return provinces[e.province]+' · '+time+' · disclosure threshold '+(e.province==='BC'?'$75,000':'$100,000')+suffix;
}

// The x axis uses actual edition years. A gap always starts a new segment.
export function plot(series,metric){
  const known=series.filter(p=>p[metric]!=null);
  if(!known.length)return [];
  const first=series[0].year,last=series.at(-1).year;
  const low=Math.min(...known.map(p=>p[metric])),high=Math.max(...known.map(p=>p[metric]));
  const segments=[];
  for(const p of known){
    const x=last===first?70:6+128*(p.year-first)/(last-first);
    const y=high===low?21:36-30*(p[metric]-low)/(high-low);
    if(segments.at(-1)?.at(-1)?.year!==p.year-1)segments.push([]);
    segments.at(-1).push({...p,x,y});
  }
  return segments;
}
