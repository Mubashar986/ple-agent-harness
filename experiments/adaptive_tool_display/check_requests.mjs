import fs from "node:fs";
import assert from "node:assert/strict";
const root=process.argv[2],order=["01-full","02-adaptive","03-adaptive","04-full"];
const get=(p)=>JSON.parse(fs.readFileSync(p,"utf8"));
const req=order.map(n=>get(`${root}/${n}/request-01.json`));
const strip=({tools,...other})=>other;
for (const q of req) assert.deepEqual(strip(q),strip(req[0]));
const names=q=>q.tools.map(t=>t.function.name);
assert.equal(names(req[0]).length,9);
assert.deepEqual(names(req[0]),names(req[3]));
assert.deepEqual(names(req[1]),names(req[2]));
for (const i of [1,2]) {
  assert(names(req[i]).includes("numeric_pdf_verified"));
  assert(names(req[i]).includes("zip_verified"));
  for (const t of req[i].tools) assert.deepEqual(t,req[0].tools.find(x=>x.function.name===t.function.name));
}
const rows=order.map(n=>get(`${root}/${n}/result.json`));
const output=rows.map((r,i)=>({run:order[i],initialTools:names(req[i]),verified:r.complete,
    attempts:r.provider_attempts,responses:r.provider_responses,promptTokens:r.prompt_tokens_observed,
    fallback:r.fallback_events?.length,unadvertisedCalls:r.unadvertised_calls?.length}));
console.log(JSON.stringify({firstRequestsEqualExceptSchemas:true,subsetPreservesActualSchemas:true,results:output},null,2));
