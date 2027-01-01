"""Bounded native ODS edition comparison with explicit header correspondence.

Historical descriptive comparison only; never interprets why published values
changed. Uses actual cached strings and exact Decimal subtraction.
"""
import csv,hashlib,io,re
from decimal import Decimal,localcontext
from ods_projection import checked_workbook,count,cell_value,T,O,X
HEADS=["Year","old_unadjusted","new_unadjusted","delta_unadjusted","old_corrected","new_corrected","delta_corrected"]

def flat_header(c):
    if c.tag!=T+'table-cell' or c.get(O+'value-type')!='string' or T+'formula' in c.attrib or any(count(c,k,16384)!=1 for k in ('number-columns-repeated','number-columns-spanned','number-rows-spanned')):
        raise ValueError('invalid header cell')
    if not len(c) or any(ch.tag!=X+'p' for ch in c):
        raise ValueError('unsupported header markup')
    parts=[]
    for ch in c:
        line=ch.text or ''
        for node in ch:
            if node.tag!=X+'s' or len(node) or (node.text or '').strip() or set(node.attrib)-{X+'c'}:
                raise ValueError('unsupported header inline markup')
            n=node.get(X+'c','1')
            if not re.fullmatch('[0-9]{1,3}',n) or not 1<=int(n)<=128:raise ValueError('header spacing bound')
            line+=' '*int(n)+(node.tail or '')
        parts.append(line)
    return ' '.join(' '.join(parts).split())

def native_rows(raw,sheet,headers):
    book=checked_workbook(raw)
    tables=[t for t in book.findall(T+'table') if t.get(T+'name')==sheet]
    if len(tables)!=1 or tables[0].findall('.//'+T+'table'):raise ValueError('ambiguous sheet')
    rows=tables[0].findall(T+'table-row')
    if len(rows)!=len(tables[0].findall('.//'+T+'table-row')) or not 3<=len(rows)<=2000:raise ValueError('physical row bound')
    matches=[]
    for i,r in enumerate(rows[:20]):
        try:
            if count(r,'number-rows-repeated',1048576)==1 and [flat_header(c) for c in list(r)[:len(headers)]]==headers:
                matches.append(i)
        except ValueError:continue
    if len(matches)!=1:raise ValueError('exact header absent or ambiguous')
    h=matches[0]
    # Header and every data row: required physical value cells, trailing blank cells only.
    def blanks(cells):
        width=0
        for c in cells:
            n=count(c,'number-columns-repeated',16384);width+=n
            if cell_value(c)!=('',None):raise ValueError('nonblank trailing cell')
        return width
    if len(headers)+blanks(list(rows[h])[len(headers):])>16384:raise ValueError('header width')
    out={};blank_run=False;logical=sum(count(r,'number-rows-repeated',1048576) for r in rows[:h+1])
    for r in rows[h+1:]:
        cells=list(r);repeat=count(r,'number-rows-repeated',1048576);logical+=repeat
        if logical>1048576:raise ValueError('logical row bound')
        if all(c.get(O+'value-type') is None for c in cells):
            if blanks(cells)>16384:raise ValueError('blank width')
            blank_run=True
            continue
        if blank_run or repeat!=1 or len(cells)<len(headers):raise ValueError('invalid data row')
        if len(headers)+blanks(cells[len(headers):])>16384:raise ValueError('row width')
        vals=[]
        for c in cells[:len(headers)]:
            if count(c,'number-columns-repeated',16384)!=1:raise ValueError('repeated data')
            val,kind=cell_value(c)
            if kind!='float':raise ValueError('non-numeric data')
            vals.append(val)
        y=vals[0]
        if not re.fullmatch('[0-9]{4}',y) or int(y) in out:raise ValueError('duplicate/noninteger year')
        out[int(y)]=vals
    if not out:raise ValueError('empty data')
    return out

def exact_delta(new,old):
    with localcontext() as c:
        c.prec=300
        val=Decimal(new)-Decimal(old)
    if not val:return '0'
    v=format(val,'f')
    return v.rstrip('0').rstrip('.') if '.' in v else v

def compare_editions(old_raw,new_raw,sheet,old_headers,new_headers,first,last):
    if type(sheet) is not str or not re.fullmatch('[A-Za-z0-9 _.-]{1,80}',sheet):raise ValueError('invalid sheet')
    for h in (old_headers,new_headers):
        if type(h) is not list or len(h)!=4 or h[0]!='Year' or len(set(h))!=4 or any(type(x) is not str or not x or len(x)>120 or x!=' '.join(x.split()) for x in h):raise ValueError('invalid exact header mapping')
    if type(first) is not int or type(last) is not int or not 1000<=first<=last<=9999 or last-first>100:raise ValueError('year range')
    old=native_rows(old_raw,sheet,old_headers);new=native_rows(new_raw,sheet,new_headers)
    years=list(range(first,last+1))
    if not set(years)<=set(old)&set(new):raise ValueError('requested common years absent')
    f=io.StringIO(newline='');w=csv.writer(f,lineterminator='\n');w.writerow(HEADS)
    for y in years:
        a,b=old[y],new[y]
        w.writerow([str(y),a[1],b[1],exact_delta(b[1],a[1]),a[2],b[2],exact_delta(b[2],a[2])])
    payload=f.getvalue().encode()
    return payload,{"old_sha256":hashlib.sha256(old_raw).hexdigest(),"new_sha256":hashlib.sha256(new_raw).hexdigest(),"old_years":len(old),"new_years":len(new),"common_years":len(set(old)&set(new)),"output_rows":len(years),"output_cells":(1+len(years))*len(HEADS)}
