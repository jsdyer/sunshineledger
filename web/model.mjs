export const provinces = {ON: 'Ontario', BC: 'British Columbia'};
export function editionLabel(province, year) {
  return province === 'BC' ? 'FY ending March ' + year : String(year);
}
export function searchGroups(groups, query) {
  const words = query.trim().toLocaleLowerCase('en-CA').split(/\s+/);
  return groups.filter(([label]) => words.every(word => label.toLocaleLowerCase('en-CA').includes(word)));
}
export function context(edition, min) {
  const time = edition.province === 'BC' ? 'fiscal year ended March 31, ' + edition.year : 'calendar year ' + edition.year;
  const threshold = edition.province === 'BC' ? '$75,000' : '$100,000';
  return provinces[edition.province] + ' · ' + time + ' · disclosure threshold ' + threshold + ' · groups with ' + min + ' or more rows';
}
