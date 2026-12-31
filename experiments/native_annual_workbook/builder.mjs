import fs from "node:fs/promises";
import { Workbook, SpreadsheetFile, FileBlob } from "@oai/artifact-tool";

// Fixed local renderer. Input is the trusted aggregate audit, not model code.
const [input,out,previewDir]=process.argv.slice(2);
const a=JSON.parse(await fs.readFile(input,"utf8"));
const rows=a.partitions;
if(!rows.length||rows.length>12)throw Error("partition limit");
const wb=Workbook.create({defaultFont:"Helvetica Neue"});
const overview=wb.worksheets.add("Summary");
const sources=wb.worksheets.add("Sources");
const start=7, last=start+rows.length-1, pooled=last+2, equal=pooled+1;
function title(sheet,label,lastcol,lastrow){
  sheet.showGridLines=false;
  sheet.getRange(`A1:${lastcol}${lastrow}`).format.font={name:"Helvetica Neue",size:10,color:"#203343"};
  sheet.getRange("A:A").format.columnWidth=2;
  sheet.getRange("A2").values=[["x"]];sheet.getRange("A2").format.font.color="#b1b9bd";
  sheet.getRange("B2").values=[[label]];sheet.getRange("B2").format.font={name:"Helvetica Neue",size:14,bold:true,color:"#203343"};
  sheet.getRange(`B2:${lastcol}2`).format.borders={bottom:{style:"thin",color:"#bbced7"}};
  sheet.getRange("B3").values=[[sheet.name]];
}
function header(sheet,range){sheet.getRange(range).format={fill:"#e7eef2",font:{name:"Helvetica Neue",size:10,bold:true,color:"#203343"},wrapText:true,horizontalAlignment:"center",verticalAlignment:"center",rowHeight:32};}
title(overview,"Annual measured emission concentrations","E",equal+3);
overview.getRange("B5").values=[["Recorded rows, mg/m³. Historical description only."]];
overview.getRange("B5").format.font.italic=true;
overview.getRange("B6:E6").values=[["Year / aggregation","Measured rows","CO mean (mg/m³)","NOx mean (mg/m³)"]];header(overview,"B6:E6");
overview.getRange("B:B").format.columnWidth=31;overview.getRange("C:E").format.columnWidth=23;
overview.getRange(`C${start}:E${equal}`).format.horizontalAlignment="right";
overview.getRange(`C${start}:C${equal}`).setNumberFormat("#,##0");overview.getRange(`D${start}:E${equal}`).setNumberFormat("0.000000");
title(sources,"Source partition totals and provenance","K",last+2);
sources.getRange("B5").values=[[a.source_url]];sources.getRange("B5").format.font={name:"Helvetica Neue",size:10,color:"#146b84",underline:"single"};
sources.getRange("B6:K6").values=[["Year","Rows","CO sum (mg/m³)","CO min","CO max","NOx sum (mg/m³)","NOx min","NOx max","File","Projected SHA-256"]];header(sources,"B6:K6");
sources.getRange("B:B").format.columnWidth=12;sources.getRange("C:C").format.columnWidth=13;sources.getRange("D:I").format.columnWidth=18;sources.getRange("J:J").format.columnWidth=25;sources.getRange("K:K").format.columnWidth=77;
sources.getRange(`B${start}:K${last}`).values=rows.map(x=>[x.year,x.rows,Number(x.CO.sum),Number(x.CO.min),Number(x.CO.max),Number(x.NOX.sum),Number(x.NOX.min),Number(x.NOX.max),x.source,x.sha256]);
sources.getRange(`C${start}:C${last}`).setNumberFormat("#,##0");sources.getRange(`D${start}:I${last}`).setNumberFormat("0.000000");sources.getRange(`C${start}:I${last}`).format.horizontalAlignment="right";
for(let r=start;r<=last;r++){
  overview.getRange(`B${r}:E${r}`).formulas=[[`=Sources!B${r}`,`=Sources!C${r}`,`=IF(COUNT(Sources!C${r}:D${r})=2,IF(C${r}>0,Sources!D${r}/C${r},"n.a."),"n.a.")`,`=IF(COUNT(Sources!C${r},Sources!G${r})=2,IF(C${r}>0,Sources!G${r}/C${r},"n.a."),"n.a.")`]];
}
overview.getRange(`B${pooled}`).values=[["Pooled row-weighted mean"]];
overview.getRange(`C${pooled}`).formulas=[[`=SUM(C${start}:C${last})`]];
for(const [dest,source] of [["D","D"],["E","G"]]){
  overview.getRange(`${dest}${pooled}`).formulas=[[`=IF(AND(COUNT(Sources!C${start}:C${last})=${rows.length},MIN(Sources!C${start}:C${last})>0,COUNT(Sources!${source}${start}:${source}${last})=${rows.length}),SUM(Sources!${source}${start}:${source}${last})/C${pooled},"n.a.")`]];
  overview.getRange(`${dest}${equal}`).formulas=[[`=IF(COUNT(${dest}${start}:${dest}${last})=${rows.length},AVERAGE(${dest}${start}:${dest}${last}),"n.a.")`]];
}
overview.getRange(`B${equal}`).values=[["Mean of annual means"]];
overview.getRange(`B${pooled}:E${pooled}`).format.fill="#e7eef2";overview.getRange(`B${pooled}:E${pooled}`).format.font.bold=true;
overview.getRange(`B${equal+2}`).values=[["These are concentration means, not total emitted mass."]];overview.getRange(`B${equal+3}`).values=[["Pooled mean weights each reported row equally; annual mean weights years equally."]];
overview.getRange(`B${equal+2}:B${equal+3}`).format.font.italic=true;
wb.recalculate();
const check=await wb.inspect({kind:"table",range:`Summary!B6:E${equal}`,include:"values,formulas",tableMaxRows:20,tableMaxCols:4});
const errors=await wb.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:100}});
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(out);
if(previewDir){
  await fs.mkdir(previewDir,{recursive:true});
  const reopened=await SpreadsheetFile.importXlsx(await FileBlob.load(out));
  reopened.recalculate();
  for(const [name,range] of [["Summary",`A1:E${equal+3}`],["Sources",`A1:K${last+1}`]]){
    const image=await reopened.render({sheetName:name,range,scale:1,format:"png"});
    await fs.writeFile(`${previewDir}/${name}.png`,new Uint8Array(await image.arrayBuffer()));
  }
  await fs.writeFile(`${previewDir}/inspection.txt`,check.ndjson+"\n"+errors.ndjson);
}
