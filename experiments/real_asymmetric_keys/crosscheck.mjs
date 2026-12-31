import fs from "node:fs";
import assert from "node:assert/strict";
import crypto from "node:crypto";
const root=process.argv[2];
const cfg=JSON.parse(fs.readFileSync(new URL("./protocol.json",import.meta.url)));
const load=n=>{const b=fs.readFileSync(root+"/"+n);assert.equal(crypto.createHash("sha256").update(b).digest("hex"),cfg.source_sha256[n]);return JSON.parse(b)[1]};
const metadata=new Map(load("countries.json").map(r=>[r.iso2Code,r.region.value]));
const index=rows=>{
 const m=new Map();
 for(const r of rows){
   const id=r.country.id,y=Number(r.date);
   assert(metadata.has(id));
   if(r.value==null||metadata.get(id)==="Aggregates")continue;
   const k=JSON.stringify([id,y]);assert(!m.has(k));m.set(k,r.value)
 }
 return m
};
const l=index(load("loss.json")),r=index(load("renewable.json"));
const union=new Set([...l.keys(),...r.keys()]);
const coverage={both:0,loss_only:0,renewable_only:0};const annual={};
for(const k of union){
 const [,y]=JSON.parse(k),s=l.has(k)&&r.has(k)?"both":l.has(k)?"loss_only":"renewable_only";
 coverage[s]++;const a=annual[y]??={both:0,loss_only:0,renewable_only:0};a[s]++;
}
console.log(JSON.stringify({loss_records:l.size,renewable_records:r.size,union:union.size,coverage,annual},null,2));
