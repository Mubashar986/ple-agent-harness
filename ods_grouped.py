"""Bounded grouped native ODS projection of annual numeric series.

Explicit title/units and two-level group/subheader labels, not forward-fill.
This operator supports contiguous year rows with a blank left header,
unique textual group anchors and identical contiguous subheaders separated
by blank columns. Other formats must be refused or handled elsewhere.
"""
import csv,hashlib,io,re
from ods_projection import checked_workbook,cell_value,count,T,O,X
def grouped_value(cell):
    # Legacy headers have explicit ODF whitespace; normalize that markup
    # but reject rich links, formulas, covered cells, and nested content.
    if cell.get(O+'value-type')!='string':return cell_value(cell)
    if cell.tag!=T+'table-cell' or T+'formula' in cell.attrib or count(cell,'number-columns-spanned',16384)!=1 or count(cell,'number-rows-spanned',1048576)!=1:raise ValueError('unsupported header span/formula')
    parts=[]
    for para in cell:
        if para.tag!=X+'p':raise ValueError('unsupported header markup')
        text=para.text or ''
        for ch in para:
            if ch.tag!=X+'s' or len(ch) or ch.text:raise ValueError('unsupported header markup')
            n=ch.get(X+'c','1')
            if not re.fullmatch('[0-9]{1,3}',n) or not 1<=int(n)<=100:raise ValueError('invalid whitespace markup')
            text+=' '*int(n)+(ch.tail or '')
        parts.append(text)
    v=' '.join(' '.join(parts).split())
    if not v or len(v)>400:raise ValueError('invalid header string')
    return v,'string'
def sparse_row(row):
    sparse={};j=0
    if count(row,'number-rows-repeated',1048576)!=1:raise ValueError('repeated used row unsupported')
    for cell in row:
        n=count(cell,'number-columns-repeated',16384)
        if j+n>16384:raise ValueError('column bound')
        value,kind=grouped_value(cell)
        if kind is not None:
            if n!=1 or j>=128:raise ValueError('unsupported nonblank repeat or wide used range')
            sparse[j]=(value,kind)
        j+=n
    return sparse
def txt(s):
    if any(kind!='string' for _,kind in s.values()):raise ValueError('expected text header')
    return {j:v for j,(v,_) in s.items()}
def project_grouped_ods(raw,sheet,title,unit,first_year,last_year,groups,leaf):
    if type(sheet) is not str or not re.fullmatch('[A-Za-z0-9 _.-]{1,80}',sheet):raise ValueError('invalid sheet')
    if any(type(s) is not str or not 1<=len(s)<=200 or s!=' '.join(s.split()) for s in (title,unit,leaf)):raise ValueError('invalid text anchors')
    if unit!='Thousand tonnes of oil equivalent':raise ValueError('unsupported unit; no implicit conversion')
    if type(first_year) is not int or type(last_year) is not int or not 1000<=first_year<=last_year<=9999 or last_year-first_year>100:raise ValueError('invalid year interval')
    if type(groups) is not list or not 1<=len(groups)<=12 or any(type(g) is not str or not g or len(g)>100 or g!=' '.join(g.split()) for g in groups) or len(set(groups))!=len(groups):raise ValueError('invalid group list')
    book=checked_workbook(raw); matches=[t for t in book.findall(T+'table') if t.get(T+'name')==sheet]
    if len(matches)!=1:raise ValueError('sheet absent or ambiguous')
    table=matches[0]
    if table.findall('.//'+T+'table'):raise ValueError('nested table unsupported')
    rows=table.findall(T+'table-row')
    if not 5<=len(rows)<=2000 or len(rows)!=len(table.findall('.//'+T+'table-row')):raise ValueError('unsupported row layout')
    logical_rows=sum(count(r,'number-rows-repeated',1048576) for r in rows)
    if logical_rows>1048576:raise ValueError('logical row bound')
    # The first two rows are exact title and unit anchors, not inferred labels.
    if txt(sparse_row(rows[0]))!={0:title} or txt(sparse_row(rows[1]))!={0:unit}:raise ValueError('title/units mismatch')
    top=txt(sparse_row(rows[2]));bottom=txt(sparse_row(rows[3]))
    if not top or min(top)!=1 or 0 in bottom or len(top)!=len(set(top.values())):raise ValueError('ambiguous group anchors')
    starts=sorted(top);resolved={};reference=None;used=set()
    for pos,start in enumerate(starts):
        end=starts[pos+1] if pos+1<len(starts) else max(bottom)+2
        indices=[j for j in range(start,end) if j in bottom]
        if not indices or indices!=list(range(start,start+len(indices))) or indices[-1]>=end-1:raise ValueError('missing contiguous leaves or separator')
        leaves=[bottom[j] for j in indices]
        if len(leaves)!=len(set(leaves)) or leaf not in leaves:raise ValueError('subheader missing or ambiguous')
        if reference is None:reference=leaves
        elif leaves!=reference:raise ValueError('different group leaf sequences unsupported')
        used.update(indices)
        resolved[top[start]]=indices[leaves.index(leaf)]
    if used!=set(bottom) or not set(groups)<=set(resolved):raise ValueError('group coverage mismatch')
    selected=[0]+[resolved[g] for g in groups];data={};ended=False
    for row in rows[4:]:
        # Post-table notes can contain rich text. Inspect only the leading
        # cell to rule out a later hidden annual data row; do not expand.
        if not len(row):raise ValueError('empty row structure')
        first=row[0]
        if first.tag!=T+'table-cell':raise ValueError('invalid year cell')
        v=first.get(O+'value','')
        if first.get(O+'value-type')=='float':
            if ended or not re.fullmatch('[0-9]{4}',v):raise ValueError('unexpected later or invalid year')
            sparse=sparse_row(row)
            if set(sparse)!=used|{0} or any(kind!='float' for _,kind in sparse.values()):raise ValueError('missing, extra or nonnumeric data')
            y=int(v)
            if y in data or (data and y!=next(reversed(data))+1):raise ValueError('duplicate or discontinuous history')
            data[y]=[sparse[j][0] for j in selected]
        else:
            if not data:raise ValueError('no data immediately after headers')
            ended=True
    years=list(range(first_year,last_year+1))
    if not set(years)<=set(data):raise ValueError('requested years missing')
    out=io.StringIO(newline='');writer=csv.writer(out,lineterminator='\n')
    writer.writerow(['Year']+[f'{g} / {leaf} (ktoe)' for g in groups])
    writer.writerows(data[y] for y in years)
    payload=out.getvalue().encode()
    if len(payload)>100_000:raise ValueError('output too large')
    return payload,{'source_sha256':hashlib.sha256(raw).hexdigest(),'sheet':sheet,'logical_rows':logical_rows,'physical_rows':len(rows),'history_years':len(data),'group_anchors':top,'selected_column_indices':selected,'rows':len(years),'fields':(len(years)+1)*len(selected)}
