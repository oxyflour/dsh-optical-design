import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source = readFileSync(new URL('../ui/app.js', import.meta.url), 'utf8');
const renderer = source.slice(source.indexOf('function sag('), source.indexOf('function renderTable('));
const points = line => line.split(' L').map(pair => pair.split(',').map(Number));

for (const name of ['fine-A', 'fine-B', 'd483f13a1a4f420c', 'af41033ccee24d76', '97fd55668584498e']) {
  test(name + ' fills the full outline without crossing or overlapping', () => {
    const draft = JSON.parse(readFileSync(new URL('../experiments/sensitivity/' + name + '.json', import.meta.url)));
    const layout = {};
    runInNewContext(renderer + '\ndraw()', {draft, $: () => layout, status() {}});
    const paths = [...layout.innerHTML.matchAll(/<path d="M([^"]+) Z" fill="#\w+"[^>]+stroke="#\w+"/g)].map(m => points(m[1]));
    assert.equal(paths.length, 7);
    const scale = 130 / Math.max(draft.image_height_mm, ...draft.surfaces.map(s => s.semi_diameter_mm));
    for (const [i, polygon] of paths.entries()) {
      const radii = draft.surfaces.slice(2*i, 2*i+2).map(s => s.semi_diameter_mm);
      const extent = Math.max(...polygon.map(([,y]) => Math.abs(y-155)));
      assert.ok(Math.abs(extent - scale*Math.max(...radii)) < .01);
    }
    // The outer front of L7 must follow S13, not a vertical shoulder.
    const [a,b]=draft.surfaces.slice(-2);
    const last=paths.at(-1);
    const vertex=last.find(([,y])=>y===155)[0];
    for (const j of [80,96,112,128]) {
      const r=b.semi_diameter_mm*j/128;
      const c=a.curvature;
      const sag=c*r*r/(1+Math.sqrt(1-(1+a.conic)*(c*r)**2))
        +a.asphere.reduce((sum,v,k)=>sum+v*r**(4+2*k),0);
      for (const sign of [-1,1]) {
        const point=last.find(([,y])=>Math.abs(y-155-sign*r*scale)<.01);
        assert.ok(point && Math.abs(point[0]-vertex-sag*scale)<.011);
      }
    }
    // Every horizontal slice must enter through the front, then exit
    // through the back, with air between adjacent lenses.
    for (let y=25.125; y<285; y+=.25) {
      let previous=-Infinity;
      for (const polygon of paths) {
        let front,back;
        let [x0,y0]=polygon.at(-1);
        for (const [x1,y1] of polygon) {
          if ((y0>y)!==(y1>y)) {
            const x=x0+(x1-x0)*(y-y0)/(y1-y0);
            if (y1<y0) front=x;
            else back=x;
          }
          x0=x1; y0=y1;
        }
        if (front===undefined && back===undefined) continue;
        assert.ok(previous<front && front<back, 'invalid fill at y='+y);
        previous=back;
      }
    }
  });
}
