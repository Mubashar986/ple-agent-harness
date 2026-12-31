import fs from "node:fs";
import assert from "node:assert/strict";
import crypto from "node:crypto";
const root=process.argv[2];
const protocol=JSON.parse(fs.readFileSync(new URL("./protocol.json",import.meta.url)));
const read=n=>{const b=fs.readFileSync(root+"/"+n);assert.equal(crypto.createHash("sha256").update(b).digest("hex"),protocol.source_sha256[n]);return JSON.parse(b)[1]};
const p=read("population.json"),a=read("access.json"),meta=read("countries.json");
const index=rows=>new Map(rows.map(r=>[JSON.stringify([r.country.id,Number(r.date)]),r.value]));
const pm=index(p),am=index(a),regions=new Map(meta.map(r=>[r.iso2Code,r.region.value]));
assert.equal(pm.size,p.length);assert.equal(am.size,a.length);assert.equal(regions.size,meta.length);
const keys=new Set([...pm.keys(),...am.keys()]);
const summary={};let eligible=0,aggregate=0,missing=0;
for(const k of keys){
 const [id,y]=JSON.parse(k),region=regions.get(id),pv=pm.get(k),av=am.get(k);
 const t=summary[y]??={eligible:0,aggregate:0,missing:0,population:0,estimate:0};
 if(region==="Aggregates"){aggregate++;t.aggregate++}
 else if(region===undefined||pv==null||av==null){missing++;t.missing++}
 else{eligible++;t.eligible++;t.population+=pv;t.estimate+=pv*(1-av/100)}
}
const profile=rows=>({rows:rows.length,distinct_country_year:index(rows).size,distinct_iso3_year:new Set(rows.map(r=>JSON.stringify([r.countryiso3code,r.date]))).size,blank_iso3:rows.filter(r=>!r.countryiso3code).length});
console.log(JSON.stringify({population:profile(p),access:profile(a),metadata:regions.size,keys:keys.size,eligible,aggregate,missing,summary},null,2));
