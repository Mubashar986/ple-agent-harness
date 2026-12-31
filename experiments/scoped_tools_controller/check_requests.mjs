import fs from 'node:fs';
import assert from 'node:assert/strict';
const paths=process.argv.slice(2);
assert.equal(paths.length,4);
let base=null;let full=null;let scoped=null;
for(const [i,path] of paths.entries()){
 const r=JSON.parse(fs.readFileSync(path,'utf8'));
 const names=r.tools.map(t=>t.function.name);
 assert.equal(names.length,new Set(names).size);
 const expected=i===0||i===3?'full':'scoped';
 if(expected==='full'){
   assert.equal(names.length,9);
   if(full)assert.deepEqual(names,full);else full=names;
 }else{
   assert.deepEqual(names,['measurement_audit_verified','zip_verified']);
   if(scoped)assert.deepEqual(names,scoped);else scoped=names;
 }
 const {tools,...rest}=r;
 if(base)assert.deepEqual(rest,base);else base=rest;
 console.log(JSON.stringify({variant:expected,advertised:names.length}));
}
assert(scoped.every(x=>full.includes(x)));
console.log("All four actual first requests match except authorized tool schemas");
