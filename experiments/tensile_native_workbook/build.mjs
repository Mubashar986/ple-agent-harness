import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook, SpreadsheetFile, FileBlob} from '@oai/artifact-tool';
const [input,outdir]=process.argv.slice(2);
const data=JSON.parse(await fs.readFile(input,'utf8'));
const wb=Workbook.create({defaultFont:'Helvetica Neue'});
const summary=wb.worksheets.add('Summary');
const sheets=data.sources.map(s=>wb.worksheets.add(s.output_sheet));
function header(sheet,address){
 const f=sheet.getRange(address).format;
 f.fill='#F2F2F2'; f.font.bold=true; f.horizontalAlignment='center'; f.verticalAlignment='center';f.wrapText=true;f.rowHeight=26;
}
function widths(sheet, cols){for(const [col,w] of Object.entries(cols)) sheet.getRange(col+':'+col).format.columnWidth=w;}
function title(sheet,label,last){
 sheet.showGridLines=false;
 sheet.getRange('B2').values=[[label]];
 sheet.getRange('B2:'+last+'2').format.borders={bottom:{style:'thin',color:'#B9C8D6'}};
 sheet.getRange('B2').format.font={name:'Helvetica Neue',size:14,bold:true,color:'#20384B'};
 sheet.getRange('B3').values=[[sheet.name]];
 sheet.getRange('A:A').format.columnWidth=2;
}
for(let i=0;i<sheets.length;i++){
 const sh=sheets[i],s=data.sources[i];const end=10+s.records.length;
 title(sh,'Carbon fibre tensile-test records',F());
 function F(){return 'F'}
 sh.getRange('B5').values=[[s.file]];
 sh.getRange('B6').values=[[data.citation]];
 sh.getRange('B7').values=[[data.source_url]];
 sh.getRange('B7').format.font={color:'#175CA4',underline:'single'};
 sh.getRange('B8:F8').values=[['Source sheet',s.source_sheet,'Excluded physical rows',s.excluded_rows,'Original rows: '+s.total_physical_rows]];
 sh.getRange('A10').values=[['x']];
 sh.getRange('B10:F10').values=[['Source row','Specimen',...data.properties.map(x=>x.name+' ['+x.unit+']')]];
 header(sh,'B10:F10');
 sh.getRange('B11:F'+end).values=s.records;
 sh.getRange('D11:F'+end).setNumberFormat('#,##0.000');
 sh.getRange('B11:B'+end).setNumberFormat('0');
 sh.getRange('B11:F'+end).format.font.size=10;
 sh.getRange('D11:F'+end).format.horizontalAlignment='right';
 sh.freezePanes.freezeRows(10);
 widths(sh,{A:2,B:22,C:18,D:25,E:23,F:25});
}
title(summary,'Carbon fibre tensile-test summary','K');
summary.getRange('B5').values=[['Public experimental specimens; 20 and 30 mm nominal gauges']];
summary.getRange('B6').values=[[data.scope_note]];
summary.getRange('B6:K6').format.font.italic=true;
summary.getRange('A8').values=[['x']];
summary.getRange('B8:D8').values=[['Nominal gauge [mm]','Accepted specimens','Excluded physical rows']];
header(summary,'B8:D8');
for(let i=0;i<data.sources.length;i++){
 const s=data.sources[i],r=9+i,end=10+s.records.length;
 summary.getRange('B'+r).values=[[s.gauge_mm]];
 summary.getRange('C'+r).formulas=[[`=COUNTA('${s.output_sheet}'!C11:C${end})`]];
 summary.getRange('D'+r).formulas=[[`='${s.output_sheet}'!E8`]];
}
summary.getRange('A12').values=[['x']];
summary.getRange('B12:K12').values=[['Gauge [mm]','Property','Unit','Count','Mean','Sample SD','Median','Min','Max','CV [%]']];
header(summary,'B12:K12');
let r=13;const fn={count:'COUNT',mean:'AVERAGE',sample_sd:'STDEV.S',median:'MEDIAN',min:'MIN',max:'MAX'};
for(const s of data.sources){
 const last=10+s.records.length;
 for(let i=0;i<data.properties.length;i++){
  const p=data.properties[i],col='DEF'[i],range=`'${s.output_sheet}'!${col}11:${col}${last}`;
  summary.getRange('B'+r+':D'+r).values=[[s.gauge_mm,p.name,p.unit]];
  summary.getRange('E'+r+':K'+r).formulas=[data.operations.map(op=>{
   if(op==='cv_pct')return `=IF(F${r}=0,"n.a.",G${r}/F${r}*100)`;
   if(!(op in fn))throw Error('unapproved op');
   return '='+fn[op]+'('+range+')';
  })];r++;
 }
}
summary.getRange('E13:E18').setNumberFormat('0');
summary.getRange('F13:K18').setNumberFormat('#,##0.00');
summary.getRange('E13:K18').format.horizontalAlignment='right';
summary.getRange('B20').values=[['CV = sample standard deviation / mean × 100. Values are not design allowables.']];
summary.getRange('B21').values=[['Source tabs preserve specimen IDs, original row numbers and original property units.']];
summary.getRange('B20:K21').format.font.italic=true;
widths(summary,{A:2,B:22,C:23,D:23,E:13,F:14,G:14,H:14,I:14,J:14,K:14});
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'Summary!B8:K18',include:'values,formulas',tableMaxRows:11,tableMaxCols:10})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:100},summary:'formula error scan'})).ndjson);
await fs.mkdir(outdir,{recursive:true});
const fname=path.join(outdir,'carbon_tensile_summary.xlsx');
await (await SpreadsheetFile.exportXlsx(wb)).save(fname);
const re=await SpreadsheetFile.importXlsx(await FileBlob.load(fname));
for(const [s,range] of [['Summary','A1:K22'],['Source20','A1:F20'],['Source30','A1:F20']]){
 const blob=await re.render({sheetName:s,range,scale:1,format:'png'});
 await fs.writeFile(path.join(outdir,s+'.png'),new Uint8Array(await blob.arrayBuffer()));
}
console.log('saved and reimported',fname);
