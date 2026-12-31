import {execFileSync} from "node:child_process";
import fs from "node:fs";
import assert from "node:assert/strict";
const [archive,root]=process.argv.slice(2);
const raw=execFileSync("unzip",["-p",archive,"slump_test.data"],{encoding:"ascii"});
const [header,...rows]=raw.trimEnd().split(/\r?\n/).map(line=>line.split(","));
assert.equal(rows.length,103);
assert.deepEqual(header.slice(8),["SLUMP(cm)","FLOW(cm)","Compressive Strength (28-day)(Mpa)"]);
const names=["slump_cm","flow_cm","strength_28d_mpa"];
const computed={};
for (let j=0;j<3;j++){
 const xs=rows.map(r=>Number(r[j+8])); assert(xs.every(Number.isFinite));
 const mean=xs.reduce((a,b)=>a+b,0)/xs.length;
 const sd=Math.sqrt(xs.reduce((a,x)=>a+(x-mean)**2,0)/(xs.length-1));
 computed[names[j]]={count:String(xs.length),mean:mean.toFixed(6),min:Math.min(...xs).toFixed(6),max:Math.max(...xs).toFixed(6),sample_sd:sd.toFixed(6)};
}
const audited=[];
for (const name of ["01-full","02-adaptive","03-adaptive","04-full"]){
 const path=`${root}/${name}/result.json`;
 if(!fs.existsSync(path))continue;
 const r=JSON.parse(fs.readFileSync(path,"utf8"));
 if(!r.complete)continue;
 assert.deepEqual(r.independent_verification.statistics,computed);
 audited.push(name);
}
console.log(JSON.stringify({sourceRecords:rows.length,fieldsPerVerifiedRun:15,checkedRuns:audited,computed},null,2));
