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
