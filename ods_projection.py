"""Bounded native spreadsheet projection and one-to-one annual join.
Read values rather than rendered rounded strings; never materialize blank runs.
Only direct numeric tables with explicit unique headers and keys are supported.
"""
import csv,hashlib,io,re,zipfile
from decimal import Decimal
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
X='{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
NUM=re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?')
def checked_workbook(raw):
    if len(raw)>2_000_000:raise ValueError('ODS source too large')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist(); names=[i.filename for i in info]
        if len(info)>512 or len(names)!=len(set(names)) or sum(i.file_size for i in info)>20_000_000:raise ValueError('ODS package bounds')
        if any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or '\\' in n or n.lower().startswith(('basic/','scripts/')) for n in names):raise ValueError('invalid/active ODS member')
        if 'mimetype' not in names or z.read('mimetype')!=b'application/vnd.oasis.opendocument.spreadsheet' or 'content.xml' not in names or z.testzip():raise ValueError('not a valid native ODS')
        data=z.read('content.xml')
        if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('DTD/entity unsupported')
    spreadsheet=ET.fromstring(data).find(O+'body/'+O+'spreadsheet')
    if spreadsheet is None:raise ValueError('missing ODS spreadsheet')
    return spreadsheet
def count(el,k,upper):
    v=el.get(T+k,'1')
    if not re.fullmatch('[0-9]{1,7}',v) or not 1<=int(v)<=upper:raise ValueError('ODS logical repetition out of bounds')
    return int(v)
def cell_value(c):
    if c.tag!=T+'table-cell' or T+'formula' in c.attrib or count(c,'number-columns-spanned',16384)!=1 or count(c,'number-rows-spanned',1048576)!=1:
        raise ValueError('unsupported formula, covered or merged cell')
    kind=c.get(O+'value-type')
    if kind=='float':
        v=c.get(O+'value','')
        if len(v)>64 or not NUM.fullmatch(v):raise ValueError('invalid cached numeric value')
        d=Decimal(v)
        if not d.is_finite() or (d and abs(d.adjusted())>100):raise ValueError('numeric magnitude out of bounds')
        return v,kind
    if kind=='string':
        if any(ch.tag!=X+'p' or len(ch) for ch in c):raise ValueError('unsupported rich string')
        v=' '.join(' '.join(c.itertext()).split())
        if not v or len(v)>400:raise ValueError('invalid string')
        return v,kind
    if kind is None and not len(c) and not (c.text or '').strip() and not any(k.startswith(O) for k in c.attrib):
        return '',None
    raise ValueError('unsupported cell value type')
def rows_of(table):
    if table.findall('.//'+T+'table'):raise ValueError('nested table unsupported')
    rows=table.findall(T+'table-row')
    if len(rows)!=len(table.findall('.//'+T+'table-row')) or not 2<=len(rows)<=2000:raise ValueError('unsupported physical rows')
    result=[];logical=0;blank_rows=0;blank_cells=0
    for row in rows:
        repeat=count(row,'number-rows-repeated',1048576);logical+=repeat
        if logical>1048576:raise ValueError('logical row bound')
        values=[];width=0;pending=0
        for cell in row:
            n=count(cell,'number-columns-repeated',16384);width+=n
            if width>16384:raise ValueError('logical column bound')
            v,kind=cell_value(cell)
            if kind is None:pending+=n;continue
            if n!=1 or len(values)+pending>=64:raise ValueError('nonblank repeat or wide used range unsupported')
            values.extend([('',None)]*pending);pending=0;values.append((v,kind))
        if not values:
            blank_rows+=repeat;blank_cells+=width*repeat
            continue
        if repeat!=1:raise ValueError('nonblank repeated row unsupported')
        if blank_rows:raise ValueError('nonblank after blank row run unsupported')
        blank_cells+=pending
        result.append(values)
    return result,{'logical_rows':logical,'blank_rows_skipped':blank_rows,'blank_cells_not_materialized':blank_cells}
def keyed_table(spreadsheet,name,cols):
    matches=[t for t in spreadsheet.findall(T+'table') if t.get(T+'name')==name]
    if len(matches)!=1:raise ValueError('sheet absent or ambiguous')
    rows,audit=rows_of(matches[0])
    # Headers must be unique, complete strings in a bounded preamble.
    matches=[i for i,row in enumerate(rows[:20]) if row and all(k=='string' for _,k in row) and any(v=='Year' for v,k in row)]
    if len(matches)!=1:raise ValueError('year header absent or ambiguous')
    h=matches[0]; header=[v for v,k in rows[h]]
    if len(header)!=len(set(header)) or header.count('Year')!=1:raise ValueError('duplicate header')
    selected=[c for c in cols if c in header]
    if 'Year' not in selected or len(selected)<2:raise ValueError('required columns absent')
    positions=[header.index(c) for c in selected]
    out={}
    for row in rows[h+1:]:
        if len(row)!=len(header) or any(kind!='float' for _,kind in row):raise ValueError('incomplete or nonnumeric row')
        vals={c:row[i][0] for c,i in zip(selected,positions)}
        year=vals['Year']
        if not re.fullmatch('[0-9]{4}',year) or int(year) in out:raise ValueError('invalid or duplicate year')
        out[int(year)]=vals
    if not out:raise ValueError('empty table')
    audit.update({'header_row':h,'unique_years':len(out),'selected_columns':selected})
    return out,audit
def project_ods_join(raw,left_sheet,right_sheet,first_year,last_year,columns):
    if any(type(s) is not str or not re.fullmatch('[A-Za-z0-9 _.-]{1,80}',s) for s in (left_sheet,right_sheet)) or left_sheet==right_sheet:raise ValueError('invalid sheet selection')
    if type(first_year) is not int or type(last_year) is not int or not 1000<=first_year<=last_year<=9999 or last_year-first_year>100:raise ValueError('invalid year range')
    if type(columns) is not list or not 3<=len(columns)<=16 or any(type(c) is not str or not c or len(c)>100 or c!=' '.join(c.split()) for c in columns) or len(set(columns))!=len(columns) or columns[0]!='Year':raise ValueError('invalid columns')
    book=checked_workbook(raw); left,la=keyed_table(book,left_sheet,columns);right,ra=keyed_table(book,right_sheet,columns)
    if set(left)!=set(right):raise ValueError('sheet year coverage mismatch')
    lc=set(next(iter(left.values())));rc=set(next(iter(right.values())))
    if lc|rc!=set(columns):raise ValueError('requested columns missing')
    for y in left:
        for c in lc&rc:
            if Decimal(left[y][c])!=Decimal(right[y][c]):raise ValueError('shared value mismatch')
    years=list(range(first_year,last_year+1))
    if not set(years)<=set(left):raise ValueError('requested years missing')
    output=io.StringIO(newline='');w=csv.writer(output,lineterminator='\n');w.writerow(columns)
    for year in years:
        w.writerow([left[year][c] if c in lc else right[year][c] for c in columns])
    data=output.getvalue().encode()
    if len(data)>100_000:raise ValueError('output size bound')
    return data,{'source_sha256':hashlib.sha256(raw).hexdigest(),'rows':len(years),'fields':(len(years)+1)*len(columns),'shared_checks':len(left)*len(lc&rc),'sheet_audits':[la,ra]}
