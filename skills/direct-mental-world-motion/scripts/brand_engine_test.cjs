#!/usr/bin/env node
'use strict';
const assert=require('assert/strict');
const fs=require('fs');
const path=require('path');
const vm=require('vm');
const crypto=require('crypto');
const C=require('./brand_engine_cli.cjs');
let count=0;
const check=(label,fn)=>{fn();count++;process.stdout.write('PASS '+label+'\n');};
const SPEARIX={archetypes:['Magician','Ruler','Outlaw'],worlds:['Sci-Fi'],journey:'Rites of Passage',primary_font:'Metamorphous',secondary_font:'Orbitron',aesthetics:['Angura Kei','Divine Machinery']};
check('Exact Spearix palette and ordered hue preset',()=>{
 const r=C.run(SPEARIX);
 assert.equal(r.palette.preset.id,1258);
 assert.deepEqual(r.palette.preset.hues,[315,285,346]);
 assert.deepEqual(r.palette.colours.map(c=>c.hex),['#7D326A','#6A327D','#7D3243','#0B0406','#F9F4FB']);
 assert.equal(r.creative_expression_weights,null);
});
check('Confirmed font classification distinguishes exact order from full coverage',()=>{
 const f=C.run(SPEARIX).fonts;
 assert.equal(f.confirmedPrimary.catalogueEvidence.match.tier,'exact');
 assert.equal(f.confirmedSecondary.catalogueEvidence.match.tier,'full');
 assert.equal(f.confirmedSecondary.fontName,'Orbitron');
});
check('Four-world aesthetic union is flagged; manual Angura description stays suppressed',()=>{
 const a=C.run(SPEARIX).aesthetics;
 assert.equal(a.exceedsCalculatorWorldLimit,true);
 assert.equal(a.requested[0].record.manualOverride,true);
 assert.equal(a.requested[0].record.descriptionSource,'Approved assignment only');
 assert.equal(a.requested[0].status,'outside_selected_worlds');
 assert.equal(C.run({...SPEARIX,approved_aesthetic_override:true}).aesthetics.requested[0].status,'approved_creative_override');
});
check('Missing ordered dual preset remains unavailable',()=>{
 const r=C.run({...SPEARIX,archetypes:['Magician','Ruler','Magician']});
 assert.equal(r.status,'preset_unavailable');assert.deepEqual(r.palette.colours,[]);
 assert.deepEqual(r.palette.suggestion.archetypes,['Magician','Magician','Ruler']);
});
check('Source aliases and round-half-up world defaults',()=>{
 const r=C.run({archetypes:['warrior','seeker','orphan'],worlds:['Horror'],journey:'Monster in the House'});
 assert.deepEqual(r.state.archetypes.map(a=>a.name),['Hero','Explorer','Everyman']);
 assert.equal(r.palette.brightness,15);assert.equal(r.palette.saturation,17);
});
check('Blended-world brightness and source-neutral midpoint',()=>{
 const r=C.run({...SPEARIX,worlds:['X-Punk','Fantasy']});
 assert.equal(r.palette.brightness,49);
 assert.equal(r.palette.world.black,3);assert.equal(r.palette.world.white,97);
 assert.equal(r.palette.colours[3].hex,'#0B0406');
});
check('Explicit custom hues are retained and labelled',()=>{
 const r=C.run({...SPEARIX,hue_mode:'custom',hues:[301,271,1]});
 assert.equal(r.palette.hueMode,'custom');
 assert.deepEqual(r.palette.colours.slice(0,3).map(c=>c.hsb.h),[301,271,1]);
});
check('Invalid input does not silently repair state',()=>{
 assert.throws(()=>C.run({...SPEARIX,worlds:['Fantasy','Sci-Fi','X-Punk','Horror']}));
 assert.throws(()=>C.run({...SPEARIX,brightness:100}));
 assert.throws(()=>C.run({...SPEARIX,journey:'Made up story'}));
});
check('Documentary metadata never changes the approved brand calculation',()=>{
 const baseline=C.run(SPEARIX);
 for(const style_mode of ['mental_world','documentary']){
  const input={...structuredClone(SPEARIX),style_mode,tier:'B',finishing:{grain:0.01}};
  const before=structuredClone(input);
  assert.deepEqual(C.run(input),baseline);
  assert.deepEqual(input,before);
 }
});
check('Alternating brands cannot contaminate a later Spearix result',()=>{
 const baseline=C.run(SPEARIX);
 C.run({archetypes:['Sage','Sage','Sage'],worlds:['Horror','Fantasy'],journey:'Whydunit'});
 assert.deepEqual(C.run(SPEARIX),baseline);
});
const source=process.argv[2];
if(source){
 const html=fs.readFileSync(source,'utf8'),lines=html.split(/\r?\n/);
 const original=lines.slice(226,786).join('\n')+'\n';
 const saved=fs.readFileSync(path.join(__dirname,'brand_engine.cjs'),'utf8');
 check('Bundled source equals original engine section byte-for-byte',()=>assert.equal(saved.split('\n').slice(2).join('\n'),original));
 const sandbox={module:{exports:{}},structuredClone};vm.createContext(sandbox);vm.runInContext(original,sandbox);
 const E=sandbox.module.exports;
 const cases=[SPEARIX,{archetypes:['Innocent','Innocent','Innocent'],worlds:['Neutral'],journey:'Buddy Love'}, {archetypes:['Sage','Sage','Sage'],worlds:['Horror','Fantasy'],journey:'Whydunit'}, {...SPEARIX,worlds:['Horror','Neutral'],neutral_world:'Horror'}, {...SPEARIX,archetypes:['Magician','Ruler','Magician']}];
 for(const [i,input] of cases.entries())check('Original engine parity case '+(i+1),()=>{
  const result=C.run(input);
  const originalPalette=JSON.parse(JSON.stringify(E.palette(result.state)));
  assert.deepEqual(result.palette,originalPalette);
  const originalFonts=JSON.parse(JSON.stringify(E.FontEngine.recommend(result.state,{primaryTypeface:input.primary_font||'',secondaryTypeface:input.secondary_font||''})));
  assert.deepEqual(result.fonts,originalFonts);
 });
 process.stdout.write('Original source SHA-256 '+crypto.createHash('sha256').update(html).digest('hex')+'\n');
}
process.stdout.write('Completed '+count+' checks.\n');
