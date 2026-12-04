import test from 'node:test';
import assert from 'node:assert/strict';
import {searchGroups, context, editionLabel} from '../web/model.mjs';
const samples=[['Nurse Practitioner',70,120050],['Registered Nurse',22,104000],['Police Constable',75,110000]];
test('filters words in either order and preserves row order',()=>{
  assert.deepEqual(searchGroups(samples,'Regist nurse'),[samples[1]]);
  assert.deepEqual(searchGroups(samples,'nurse'),samples.slice(0,2));
  assert.deepEqual(searchGroups(samples,' '),samples);
  assert.deepEqual(searchGroups(samples,'engineer'),[]);
});
test('distinguishes fiscal and calendar edition labels',()=>{
  assert.match(editionLabel('BC',2026),/FY ending March 2026/);
  assert.match(context({province:'ON',year:2025},5),/calendar year 2025.*100,000/);
});

import {plot,kinds} from '../web/model.mjs';
test('sparklines preserve calendar spacing, separate missing years and show true zeros',()=>{
  const groups=plot([{year:2020,pay:0},{year:2021,pay:4},{year:2022},{year:2023,pay:8}],'pay');
  assert.deepEqual(groups.map(g=>g.length),[2,1]);
  assert.equal(groups[0][0].x,6);
  assert.equal(groups[1][0].x,134);
  assert.ok(groups[0][0].y>groups[1][0].y);
  assert.equal(plot([{year:2025,count:7}],'count')[0][0].y,21);
  assert.equal(plot([{year:2020,count:7},{year:2022,count:7}],'count').length,2);
});
test('Manitoba separates schedules and Alberta identifies base pay',()=>{
  assert.equal(kinds('MB').length,4);
  assert.match(context({province:'MB',year:2025},5,'fiscal_titles'),/fiscal reports.*total compensation/);
  assert.match(context({province:'AB',year:2025,threshold:133813},5),/base salary.*133,813/);
});
