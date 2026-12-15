import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
const ROOT=fileURLToPath(new URL('../',import.meta.url));
export class OpticalBridge {
  constructor(config={}) {this.config=config;this.child=null;this.pending=null;this.closed=false;}
  async start(){
    if(this.closed)throw new Error('Optical plugin disposed');
    if(this.pending)return this.pending;
    this.pending=new Promise((resolve,reject)=>{
      const py=this.config.python||process.env.DSH_OPTICAL_PYTHON||(process.platform==='win32'?'python':'python3');
      const args=['-u',join(ROOT,'engine','service.py')];
      const db=this.config.database||process.env.DSH_OPTICAL_DB;if(db)args.push('--db',db);
      const child=spawn(py,args,{cwd:ROOT,env:{...process.env,OPTICAL_PARENT_WATCH:'1'},stdio:['pipe','pipe','pipe'],windowsHide:true});this.child=child;
      let ready=false, errors='';const fail=(err)=>{if(this.child===child){this.child=null;this.pending=null;}reject(err);};
      const timer=setTimeout(()=>{child.kill();fail(new Error('Optical service startup timeout: '+errors));},15000);
      child.stderr.on('data',b=>{errors=(errors+b.toString()).slice(-4000);});
      child.stdin.on('error',()=>{});
      child.on('error',e=>{clearTimeout(timer);fail(e);});
      child.on('exit',(code)=>{clearTimeout(timer);if(this.child===child){this.child=null;this.pending=null;}if(!ready)fail(new Error(`Optical service exited ${code}: ${errors}`));});
      const lines=createInterface({input:child.stdout});lines.on('line',line=>{try{const obj=JSON.parse(line);if(obj.event==='ready'&&!ready){ready=true;clearTimeout(timer);resolve(obj);}}catch{}});
    });return this.pending;
  }
  async call(op,args={},signal){
    signal?.throwIfAborted(); const service=await this.start();signal?.throwIfAborted();
    // Abort stops waiting, not Python computation; all completed runs remain in SQLite.
    const r=await fetch(new URL('api',service.url),{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+service.token},body:JSON.stringify({op,args}),signal});
    const obj=await r.json();if(!r.ok||!obj.ok)throw new Error(obj.error||`HTTP ${r.status}`);return obj.data;
  }
  async workbench(){const x=await this.start();return x.url+'#token='+x.token;}
  close(){this.closed=true;const child=this.child;this.pending=null;if(child){child.stdin.end();child.kill();}this.child=null;}
}
