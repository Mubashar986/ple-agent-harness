import fs from "node:fs";
import assert from "node:assert/strict";
const root=process.argv[2], order=["01-full","02-adaptive","03-adaptive","04-full"];
const get=p=>JSON.parse(fs.readFileSync(p,"utf8"));
const requests=order.map(n=>get(`${root}/${n}/request-01.json`));
const strip=({tools,...other})=>other;
for (const req of requests) assert.deepEqual(strip(requests[0]),strip(req));
assert.deepEqual(requests[0].tools,requests[3].tools);assert.deepEqual(requests[1].tools,requests[2].tools);
for(const schema of requests[1].tools) assert.deepEqual(schema,requests[0].tools.find(t=>t.function.name===schema.function.name));
const names=requests[1].tools.map(t=>t.function.name);
assert(names.includes("hourly_profile_verified")&&names.includes("zip_verified"));
const checked=[];
for(const run of order){
 const r=get(`${root}/${run}/result.json`);if(!r.complete)continue;
 const w=`${root}/${run}/workspace`;
 const [header,...data]=fs.readFileSync(`${w}/traffic-source.csv`,"utf8").trimEnd().split(/\r?\n/);
 assert.equal(header,"date_time,traffic_volume");assert.equal(data.length,48204);
 const map=new Map();let sum=0;
 for(const line of data){const [label,v]=line.split(",");const x=Number(v);assert(Number.isSafeInteger(x));sum+=x;const a=map.get(label)||[];a.push(x);map.set(label,a);}
 const stats=Array.from({length:24},(_,hour)=>({hour,agreed:0,conflict:0,rows:0,asum:0,rsum:0,multi:0}));
 for(const [k,v] of map){const a=stats[Number(k.slice(11,13))];a.rows+=v.length;a.rsum+=v.reduce((x,y)=>x+y,0);if(v.length>1)a.multi++;if(new Set(v).size===1){a.agreed++;a.asum+=v[0]}else a.conflict++}
 const lines=fs.readFileSync(`${w}/traffic-hour-profile.csv`,"utf8").trimEnd().split(/\r?\n/).slice(1);
 assert.equal(lines.length,24);for(const a of stats){assert.deepEqual(lines[a.hour].split(","),[a.hour,a.rows,a.agreed,a.conflict,a.multi,a.asum,a.rsum,a.agreed?(a.asum/a.agreed).toFixed(6):"",a.rows?(a.rsum/a.rows).toFixed(6):""].map(String))}
 const audit=get(`${w}/traffic-audit.json`);
 assert.equal(audit.unique_timestamp_labels,map.size);assert.equal(audit.reported_rows_count_sum,sum);
 assert.equal(audit.agreed_count_sum,stats.reduce((a,b)=>a+b.asum,0));assert.equal(audit.conflict_labels,stats.reduce((a,b)=>a+b.conflict,0));
 checked.push({run,profileFields:216,summaryFields:4});
}
console.log(JSON.stringify({matchedFirstRequestExceptTools:true,fullTools:requests[0].tools.length,adaptiveTools:names,checked},null,2));
