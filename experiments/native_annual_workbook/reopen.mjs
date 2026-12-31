import fs from "node:fs/promises";
import assert from "node:assert/strict";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const [dir,preview]=process.argv.slice(2);
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(`${dir}/emissions-summary.xlsx`));
const s=wb.worksheets.getItem("Summary"),input=wb.worksheets.getItem("Sources");
const parse=async y=>{
  const [header,...rows]=(await fs.readFile(`${dir}/emissions_${y}.csv`,"utf8")).trimEnd().split(/\r?\n/);
  assert.equal(header,"CO,NOX");
  return rows.map(x=>x.split(",").map(Number));
};
const all=await Promise.all([2011,2012,2013,2014,2015].map(parse));
const sum=(arr,i)=>arr.reduce((a,x)=>a+x[i],0);
const close=(a,b)=>assert(Math.abs(a-b)<1e-9*Math.max(1,Math.abs(b)),`${a} != ${b}`);
wb.recalculate();
const original=s.getRange("C13:E13").values[0];
assert.equal(original[0],36733);close(original[1],sum(all.flat(),0)/36733);close(original[2],sum(all.flat(),1)/36733);
const preserved=input.getRange("C7:I7").values[0];
const first=all[0].slice(0,-1),last=all[0].at(-1);
// A different subset of genuine source observations, not synthetic values;
// in-memory check only, never saved as experimental data or model result.
input.getRange("C7:I7").values=[[first.length,sum(first,0),Math.min(...first.map(x=>x[0])),Math.max(...first.map(x=>x[0])),sum(first,1),Math.min(...first.map(x=>x[1])),Math.max(...first.map(x=>x[1]))]];
wb.recalculate();
const changed=s.getRange("C13:E13").values[0],ann=s.getRange("D7:E7").values[0];
assert.equal(changed[0],36732);close(changed[1],(sum(all.flat(),0)-last[0])/36732);close(changed[2],(sum(all.flat(),1)-last[1])/36732);
close(ann[0],sum(first,0)/first.length);close(ann[1],sum(first,1)/first.length);
input.getRange("C7:I7").values=[preserved];wb.recalculate();
const restored=s.getRange("C13:E13").values[0];assert.equal(restored[0],original[0]);close(restored[1],original[1]);close(restored[2],original[2]);
if(preview){
 await fs.mkdir(preview,{recursive:true});
 for(const [name,range] of [["Summary","A1:E17"],["Sources","A1:K12"]]){
  const img=await wb.render({sheetName:name,range,scale:1,format:"png"});
  await fs.writeFile(`${preview}/${name}.png`,new Uint8Array(await img.arrayBuffer()));
 }
}
console.log(JSON.stringify({reopened:true,actual_subset_recalculation:true,actual_rows_removed:1,original,changed,restored,never_saved:true},null,2));
