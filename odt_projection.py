"""Bounded ODT projection: identify a native table by its preceding caption."""
import csv,hashlib,io,re,zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
X='{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
MAX_RAW=2_000_000
MAX_EXPANDED=20_000_000
def clean(text):return ' '.join(text.split())
def visible(el):
    parts=[]
    def visit(n):
        if n.tag==X+'s':
            count=int(n.get(X+'c','1'))
            if not 1<=count<=2000:raise ValueError('ODT whitespace bound')
            parts.append(' '*count)
        elif n.tag in (X+'line-break',X+'tab'):
            parts.append(' ')
        else:
            parts.append(n.text or '')
            for ch in n:
                visit(ch);parts.append(ch.tail or '')
    visit(el)
    return clean(''.join(parts))
def checked_xml(raw):
    if len(raw)>MAX_RAW:raise ValueError('ODT source too large')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist();names=[p.filename for p in info]
        if len(info)>512 or len(names)!=len(set(names)) or sum(i.file_size for i in info)>MAX_EXPANDED:raise ValueError('ODT package bounds')
        if any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or '\\' in n for n in names):raise ValueError('invalid ODT member')
        if any(n.lower().startswith(('basic/','scripts/')) for n in names):raise ValueError('ODT scripts unsupported')
        if 'mimetype' not in names or z.read('mimetype')!=b'application/vnd.oasis.opendocument.text' or 'content.xml' not in names:raise ValueError('not a native ODT')
        if z.testzip():raise ValueError('invalid ODT member CRC')
        rawxml=z.read('content.xml')
        if b'<!DOCTYPE' in rawxml.upper() or b'<!ENTITY' in rawxml.upper():raise ValueError('DTD/entity unsupported')
    return ET.fromstring(rawxml)
def bounded_count(node,key,limit):
    n=int(node.get(T+key,'1'))
    if not 1<=n<=limit:raise ValueError('ODT repetition/span bound')
    return n
def project_odt(raw,caption_prefix,columns):
    if type(caption_prefix) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 :._-]{1,100}',caption_prefix):raise ValueError('invalid caption prefix')
    if type(columns) is not list or not 1<=len(columns)<=12 or any(type(c) is not str or not 1<=len(c)<=80 or clean(c)!=c for c in columns) or len(set(columns))!=len(columns):raise ValueError('invalid requested columns')
    root=checked_xml(raw);body=root.find(O+'body/'+O+'text')
    if body is None:raise ValueError('not an ODT text body')
    prev='';matches=[]
    for node in body:
        if node.tag in (X+'p',X+'h'):
            label=visible(node)
            if label:prev=label
        elif node.tag==T+'table':
            if prev.startswith(caption_prefix):matches.append((prev,node))
            prev=''
        else:prev=''
    if len(matches)!=1:raise ValueError('caption must identify exactly one table')
    caption,table=matches[0]
    if len(table.findall('.//'+T+'table')):raise ValueError('nested table unsupported')
    rows=table.findall(T+'table-row')
    # Reject unsupported header/row groups, rather than silently omitting their rows.
    if len(rows)!=len(table.findall('.//'+T+'table-row')) or not 2<=len(rows)<=250:raise ValueError('unsupported table rows')
    grid=[];spans={};width=None;covered=0
    for row in rows:
        if bounded_count(row,'number-rows-repeated',250)!=1:raise ValueError('repeated rows unsupported')
        cells=list(row)
        if not 1<=len(cells)<=60:raise ValueError('column bound')
        if width is None:width=len(cells)
        if len(cells)!=width:raise ValueError('ragged table unsupported')
        out=[]
        for col,cell in enumerate(cells):
            if bounded_count(cell,'number-columns-repeated',60)!=1:raise ValueError('repeated columns unsupported')
            if cell.tag==T+'covered-table-cell':
                if col not in spans:raise ValueError('unanchored covered cell')
                val,remaining=spans[col];out.append(val);covered+=1
                if remaining==1:del spans[col]
                else:spans[col]=(val,remaining-1)
            elif cell.tag==T+'table-cell':
                if col in spans or bounded_count(cell,'number-columns-spanned',60)!=1:raise ValueError('horizontal or malformed vertical merge unsupported')
                val=clean(' '.join(visible(p) for p in cell.findall(X+'p')))
                if len(val)>2000:raise ValueError('cell text bound')
                count=bounded_count(cell,'number-rows-spanned',250)
                if count>1:spans[col]=(val,count-1)
                out.append(val)
            else:raise ValueError('unsupported table cell')
        grid.append(out)
    if spans:raise ValueError('unclosed vertical merge')
    if any(grid[0].count(c)!=1 for c in columns):raise ValueError('header absent or ambiguous')
    ids=[grid[0].index(c) for c in columns]
    output=io.StringIO(newline='');csv.writer(output,lineterminator='\n').writerows([[r[i] for i in ids] for r in grid])
    data=output.getvalue().encode()
    if len(data)>100_000:raise ValueError('CSV output bound')
    return data,{'caption':caption,'source_sha256':hashlib.sha256(raw).hexdigest(),'projected_rows':len(grid),'fields':len(grid)*len(ids),'columns':columns,'covered_cells_resolved':covered}
