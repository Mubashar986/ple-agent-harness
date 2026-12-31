// Independent source-based count control for the published semicolon data dialect.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const [source,monthly] = process.argv.slice(2);
const lines=fs.readFileSync(source,'utf8').trimEnd().split(/\r?\n/);
const fields=lines.shift().split(';').filter(Boolean);
let blanks=0,records=0;
const groups=new Map();
for(const line of lines){
  const parts=line.split(';');
  if(parts.every(x=>!x)){blanks++;continue;}
  records++;
  const [dd,mm,yyyy]=parts[0].split('/');
  const month=yyyy+'-'+mm;
  for(let i=2;i<fields.length;i++){
    const key=month+'|'+fields[i];
    const g=groups.get(key)??[0,0,0,0];
    g[0]++;
    if(parts[i]==='')g[3]++;
    else if(Number(parts[i].replace(',','.'))===-200)g[2]++;
    else g[1]++;
    groups.set(key,g);
  }
}
const rows=fs.readFileSync(monthly,'utf8').trimEnd().split('\n').slice(1);
assert.equal(rows.length,groups.size);
let compared=0;
for(const line of rows){
  const [month,metric,...rest]=line.split(',');
  const key=month+'|'+metric;
  assert.deepEqual(rest.slice(0,4).map(Number),groups.get(key));
  groups.delete(key);compared+=4;
}
assert.equal(groups.size,0);
console.log(JSON.stringify({records,blanks,counts_compared:compared}));
