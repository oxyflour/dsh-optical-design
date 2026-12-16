import { defineTool } from '@deepseek-ai/dsh-tools';
import { OpticalBridge } from './bridge.js';
export const name='optical-design';
export const inject=['tools'];
const s=(description,required=false)=>({type:'string',description,...(required?{required:true}:{})});
const n=(description)=>({type:'number',description});
const options={backend:s('optiland (default) or paraxial (first_order only)'),mode:s('first_order, spot, mtf'),settings_json:s('JSON object: device cpu/cuda, pixel_pitch_um, wavelength_um, pupil_grid, curve, ray_aiming (robust default, or paraxial/iterative)')};
const adOptions={method:s('Optimizer method: auto (default; multi-start AD for optiland when torch is installed), coordinate, ad_multistart, or ad_robust (single-start tolerance-aware MTF)'),starts:n('Multi-start AD start count 1..4096 (default 16)'),steps:n('Multi-start AD steps 1..200 (default 60)')};
const parse=(value,fallback)=>value===undefined?fallback:JSON.parse(value);
export function apply(ctx,config={}){
  const b=new OpticalBridge(config);
  ctx.on('dispose',()=>b.close());
  function reg(name,description,parameters,fn){ctx.tools.register(defineTool({name,description,parameters,output:{schema:{type:'json'},render:(_a,v)=>[{type:'text',text:JSON.stringify(v,null,2)}]},timeoutMs:300000,async execute(a,exec){return await fn(a,exec?.signal);}}));}
  const call=(op,make=(a)=>a)=>(a,signal)=>b.call(op,make(a),signal);
  const cfg=(a)=>({id:a.id,backend:a.backend,mode:a.mode,settings:parse(a.settings_json,{})});
  reg('optical_info','Get immutable 7P design target, backend availability and database path.',{},call('info'));
  reg('optical_workbench','Get local browser workbench URL; show the URL to the user. Do not send it outside this local session.',{},async()=>({url:await b.workbench()}));
  reg('optical_list','List saved designs with IDs and provenance.',{query:s('Optional name/tag search')},async(a,signal)=>({designs:await b.call('list',a,signal)}));
  reg('optical_search','Retrieve similar initial designs against the 7P target using paraxial features, not MTF.',{limit:n('Maximum number of candidates')},async(a,signal)=>({designs:await b.call('search',a,signal)}));
  reg('optical_get','Read immutable lens IR by ID.',{id:s('Design ID',true)},call('get'));
  reg('optical_import','Append a lens IR with provenance; JSON format as returned by optical_get.lens.',{lens_json:s('Complete lens JSON',true),tag:s('Source/tag')},call('import',a=>({lens:parse(a.lens_json),tag:a.tag})));
  reg('optical_branch','Create immutable child with changes. Changes JSON array {surface:1,parameter:"curvature",value:0.1}; surface is 1-based. Never modify target.',{id:s('Parent ID',true),name:s('Child name'),changes_json:s('Array of surface patches')},call('branch',a=>({id:a.id,name:a.name,changes:parse(a.changes_json,[])})));
  reg('optical_geometry','Check sampled surface separation and TTL, not full manufacturability.',{id:s('Design ID',true)},call('geometry'));
  reg('optical_analyze','Compute first-order, real-ray spot or sampled monochromatic MTF; logs the run. Pixel pitch and wavelength defaults provisional; no certification.',{id:s('Design ID',true),...options},call('analyze',cfg));
  reg('optical_optimize','Optimize selected variables; returns a new immutable child and history. Default auto uses multi-start batched autodiff (Adam) on Optiland systems and falls back to bounded coordinate search. Budget counts coordinate-search candidate evaluations; starts/steps control AD.',{id:s('Design ID',true),...options,...adOptions,variables_json:s('Array of {surface,parameter,min,max}; initial value must be in bounds',true),budget:n('2-200 coordinate-search evaluations'),name:s('Child name')},call('optimize',a=>({...cfg(a),variables:parse(a.variables_json),budget:a.budget??24,method:a.method,starts:a.starts,steps:a.steps,name:a.name})));
  reg('optical_runs','Read stored analyses and failed experiments for a design.',{id:s('Design ID',true)},async(a,signal)=>({runs:await b.call('runs',a,signal)}));
  reg('optical_record_lesson','Record an unreviewed design hypothesis linked to an actual experiment run.',{run_id:s('Run ID',true),text:s('Observation, hypothesis and validation plan',true)},call('record_lesson'));
  reg('optical_lessons','Read accumulated unreviewed design observations.',{},async(a,signal)=>({lessons:await b.call('lessons',a,signal)}));
}
