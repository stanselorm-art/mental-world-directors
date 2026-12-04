#!/usr/bin/env node
'use strict';
/** Offline exact lookup for the user's Brand Colour Studio v4.7 data. */
const fs = require('fs');
const path = require('path');
const E = require('./brand_engine.cjs');
const REF = path.resolve(__dirname, '../references');
const LENSES = JSON.parse(fs.readFileSync(path.join(REF,'brand-creative-lenses.json'),'utf8'));
const AESTHETICS = JSON.parse(fs.readFileSync(path.join(REF,'brand-aesthetics-index.json'),'utf8'));
const ROLE_NAMES = ['Primary','Secondary','Tertiary'];
function fail(message) { throw new Error(message); }
function inputFromArgs(argv) {
  if (!argv.length || argv.includes('--help') || argv.includes('-h')) return null;
  if (argv[0] === '--input') {
    if(argv.length!==2)fail('Use --input followed by one local JSON file path.');
    return JSON.parse(fs.readFileSync(argv[1], 'utf8'));
  }
  if (argv[0] === '--json') {
    if(argv.length!==2)fail('Use --json followed by one JSON object string.');
    return JSON.parse(argv[1]);
  }
  if (argv.length===1 && argv[0]==='-') return JSON.parse(fs.readFileSync(0, 'utf8'));
  const result={};
  const mapping={'--journey':'journey','--primary-font':'primary_font','--secondary-font':'secondary_font','--neutral-world':'neutral_world'};
  for(let i=0;i<argv.length;i++) {
    const arg=argv[i];
    if(arg==='--approved-aesthetic-override'){result.approved_aesthetic_override=true;continue;}
    const value=argv[++i];if(value===undefined)fail('Missing value for '+arg);
    if(arg==='--archetypes'||arg==='--worlds')result[arg.slice(2)]=value.split(',').map(s=>s.trim()).filter(Boolean);
    else if(arg==='--aesthetics')result.aesthetics=value.split('|').map(s=>s.trim()).filter(Boolean);
    else if(arg==='--brightness'||arg==='--saturation')result[arg.slice(2)]=Number(value);
    else if(mapping[arg])result[mapping[arg]]=value;
    else fail('Unknown argument: '+arg);
  }
  return result;
}
function matchingAesthetics(requested,worlds,override) {
  if(requested===undefined)requested=[];
  if(!Array.isArray(requested)||requested.some(x=>typeof x!=='string'))fail('aesthetics must be an array of names or catalogue IDs.');
  const selected=E.AestheticEngine.normalizeWorlds(worlds);
  const records=requested.map(value=>{
    const q=value.trim().toLowerCase();
    const found=AESTHETICS.find(r=>r.name.toLowerCase()===q||r.id.toLowerCase()===q);
    if(!found)return {requested:value,status:'not_found',record:null};
    const outside=found.worlds.filter(w=>!selected.includes(w));
    const missing=selected.filter(w=>!found.worlds.includes(w));
    return {requested:value,status:outside.length?(override?'approved_creative_override':'outside_selected_worlds'):(missing.length?'compatible_component':'compatible_exact'),
      outsideSelectedWorlds:outside,uncoveredSelectedWorlds:missing,record:found};
  });
  const union=[...new Set(records.flatMap(r=>r.record?.worlds||[]))];
  return {requested:records,combinedRequestedWorlds:union,exceedsCalculatorWorldLimit:union.length>3,
    overrideApproved:override,
    policy:union.length>3?'Requested aesthetics span more than the calculator maximum of 3 worlds. Keep the palette world state valid; an approved cross-aesthetic creative override does not change palette arithmetic.':'Only compatible catalogue directions are automatic recommendations; record any approved creative override separately.'};
}
function run(input) {
  if(!input||typeof input!=='object'||Array.isArray(input))fail('Input must be a JSON object.');
  if(!Array.isArray(input.archetypes)||input.archetypes.length!==3)fail('archetypes requires exactly 3 names in Primary, Secondary, Tertiary order.');
  const normalized=input.archetypes.map(n=>E.FontEngine.normalize(n));
  if(normalized.some(n=>!n))fail('Unknown archetype. Use names from the source catalogue.');
  const worlds=E.AestheticEngine.normalizeWorlds(input.worlds);
  const journey=input.journey??input.genre;if(!journey)fail('journey is required; choose one source mental movie.');
  const custom=input.hue_mode==='custom';
  if(input.hue_mode!==undefined&&!['preset','custom'].includes(input.hue_mode))fail('hue_mode must be preset or custom.');
  if(custom&&(!Array.isArray(input.hues)||input.hues.length!==3))fail('Explicit custom hue mode needs hues with exactly 3 integers.');
  let state={...E.defaultState(),name:input.name||'',archetypes:normalized.map((name,i)=>({name,h:custom?input.hues[i]:null})),
    worlds,genre:journey,brightness:input.brightness??null,saturation:input.saturation??null,neutralWorld:input.neutral_world??'blend',hueMode:custom?'custom':'preset'};
  state=E.validateState(state);
  const palette=E.palette(state);
  const fonts=E.FontEngine.recommend(state,{primaryTypeface:input.primary_font??'',secondaryTypeface:input.secondary_font??''});
  let weights=null;
  if(input.expression_weights!==undefined){
    if(!Array.isArray(input.expression_weights)||input.expression_weights.length!==3||input.expression_weights.some(w=>!Number.isFinite(w)||w<0)||input.expression_weights.reduce((a,b)=>a+b,0)<=0)fail('expression_weights must be 3 supplied nonnegative finite values with a positive total.');
    weights={values:input.expression_weights,units:input.expression_weight_units??'unspecified user units',provenance:'Explicit input; not a default or source-mandated percentage'};
  }
  const aesthetics=E.AestheticEngine.recommend(worlds);
  const requestedAesthetics=matchingAesthetics(input.aesthetics,worlds,input.approved_aesthetic_override===true);
  const notices=[];
  if(!palette.available)notices.push('The exact ordered archetype preset is absent. No hues were invented. A suggested preset, if supplied, requires an explicit ordered-state change.');
  if(palette.hueMode==='custom')notices.push('Applied hues are explicit custom values, not the exact CSV preset.');
  if(worlds.length>1&&state.neutralWorld==='blend')notices.push('Mixed-world neutral lightness uses the HTML implementation midpoint assumption.');
  if(requestedAesthetics.exceedsCalculatorWorldLimit)notices.push(requestedAesthetics.policy);
  if(requestedAesthetics.requested.some(r=>['outside_selected_worlds','not_found'].includes(r.status)))notices.push('At least one requested aesthetic is not an automatic compatible match; inspect its status.');
  return {schema_version:'1.0',status:palette.available?'ok':'preset_unavailable',
    source:{name:'Brand Colour Studio v4.7',preset:E.PRESET_SOURCE,font:E.FontEngine.SOURCE,aesthetic:E.AestheticEngine.SOURCE},
    state,
    archetype_roles:normalized.map((name,i)=>({role:ROLE_NAMES[i],name,lens:LENSES.ARCHETYPE_LENSES[name]})),
    creative_expression_weights:weights,
    font_matching_role_weights:{values:[3,2,1],meaning:'Internal preference weights used by source font-ranking functions only; not creative brand-expression percentages.'},
    world_lenses:worlds.map(name=>({name,lens:LENSES.WORLD_LENSES[name]})),
    customer_journey:{name:journey,lens:LENSES.MOVIE_LENSES[journey],hero:'customer'},
    palette,
    fonts,
    aesthetics:{...requestedAesthetics,compatibleSummary:aesthetics.summary,compatibleCount:aesthetics.totalCount,exactCount:aesthetics.exactCount,shortlist:aesthetics.shortlist},
    notices,
    interpretation:'Source classifications and creative lenses are art-direction inputs, not scientific personality or subconscious-influence claims.'};
}
if(require.main===module){
 try{
  const input=inputFromArgs(process.argv.slice(2));
  if(input===null){
   process.stdout.write('Brand engine: offline ordered archetype, palette, font and aesthetic lookup.\n\nUsage:\n  node scripts/brand_engine_cli.cjs --input brief.json\n  node scripts/brand_engine_cli.cjs --archetypes Magician,Ruler,Outlaw --worlds Sci-Fi --journey "Rites of Passage" --primary-font Metamorphous --secondary-font Orbitron\n\nInput fields: archetypes[3], worlds[1..3], journey; optional name, brightness, saturation, neutral_world, primary_font, secondary_font, aesthetics[], approved_aesthetic_override, hue_mode/custom hues[3], expression_weights[3], expression_weight_units.\n');
  } else process.stdout.write(JSON.stringify(run(input),null,2)+'\n');
 }catch(error){process.stderr.write(JSON.stringify({status:'error',message:error.message})+'\n');process.exitCode=2;}
}
module.exports={run,inputFromArgs};
