import fs from "node:fs";
import crypto from "node:crypto";
import assert from "node:assert/strict";
const root=process.argv[2],cfg=JSON.parse(fs.readFileSync(new URL("./protocol.json",import.meta.url)));
const out={};
for(const d of ["control","holdout"]){
 const read=n=>{const b=fs.readFileSync(root+"/"+d+"/"+n);assert.equal(crypto.createHash("sha256").update(b).digest("hex"),cfg.data[d].sha256[n]);return JSON.parse(b)[1]};
 const meta=new Map(read("countries.json").map(r=>[r.iso2Code,r.region.value]));
 const idx=rows=>{const m=new Map();for(const r of rows){const id=r.country.id;if(r.value==null||meta.get(id)==="Aggregates")continue;const k=JSON.stringify([id,+r.date]);assert(!m.has(k));m.set(k,r.value)}return m};
 const l=idx(read("left.json")),r=idx(read("right.json")),union=new Set([...l.keys(),...r.keys()]);
 let both=0,left_only=0,right_only=0;
 for(const k of union){if(l.has(k)&&r.has(k))both++;else if(l.has(k))left_only++;else right_only++;}
 out[d]={left:l.size,right:r.size,union:union.size,intersection:both,left_only,right_only};
}
console.log(JSON.stringify(out,null,2));
