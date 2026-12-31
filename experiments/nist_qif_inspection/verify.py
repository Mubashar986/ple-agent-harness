"""Independent DOM reconstruction and original inspection workbook comparison."""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
from xml.dom import minidom,Node
from openpyxl import load_workbook
def children(e,n=None):
    return [c for c in e.childNodes if c.nodeType==Node.ELEMENT_NODE and (n is None or c.localName==n)]
def only(e,n):
    a=children(e,n)
    assert len(a)==1,(n,len(a))
    return a[0]
def txt(e):
    return ''.join(c.data for c in e.childNodes if c.nodeType in (Node.TEXT_NODE,Node.CDATA_SECTION_NODE)).strip()
def desc(e,*names):
    for n in names:e=only(e,n)
    return e
def val(e,*names):
    return txt(desc(e,*names))
def optional(e,n):
    a=children(e,n);assert len(a)<=1
    return txt(a[0]) if a else ''
def ident(e): return e.getAttribute('id')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(qif,workbook,out):
    root=minidom.parse(str(qif)).documentElement
    ms=only(root,'MeasurementsResults')
    unit=val(root,'FileUnits','PrimaryUnits','LinearUnit','UnitName')
    items={ident(e):val(e,'Name') for e in children(desc(root,'Characteristics','CharacteristicItems'))}
    all_components=[c for group in children(only(ms,'ActualComponentSets'),'ActualComponentSet') for c in children(group,'ActualComponent')]
    components={ident(c):optional(c,'SerialNumber') for c in all_components}
    feature_items={ident(c) for c in children(desc(root,'Features','FeatureItems'))}
    assert len(components)==len(all_components)
    expected=[]
    for m in children(only(ms,'MeasurementResultsSet'),'MeasurementResults'):
        component=val(m,'ActualComponentIds','Id')
        features={ident(f):val(f,'FeatureItemId') for f in children(desc(m,'MeasuredFeatures','FeatureActuals'))}
        assert set(features.values())<=feature_items
        for a in children(desc(m,'MeasuredCharacteristics','CharacteristicActuals')):
            iid=val(a,'CharacteristicItemId')
            paths=children(a,'FeatureActualIds')
            refs=[features[txt(r)] for p in paths for r in children(p,'Id')]
            expected.append([ident(m),component,components[component],ident(a),iid,items[iid],';'.join(refs),val(a,'Value'),val(a,'Status','CharacteristicStatusEnum'),unit])
    fields='result_id component_id serial actual_id item_id item_name feature_item_ids value status unit'.split()
    with (out/'measurements.csv').open(newline='',encoding='utf8') as f:
        reader=csv.reader(f);header=next(reader); observed=list(reader)
    assert header==fields
    fields_correct=sum(a==b for x,y in zip(expected,observed) for a,b in zip(x,y))
    row_correct=sum(x==y for x,y in zip(expected,observed))
    assert len(observed)==len(expected) and row_correct==len(expected)
    assert len({x[3] for x in expected})==len(expected)
    groups=defaultdict(Counter)
    for row in expected:groups[tuple(row[i] for i in [4,5,6])][row[8]]+=1
    exp_summary=dict(rows=len(expected),components=len(components),missing_serial_components=sum(not x for x in components.values()),status_counts=dict(Counter(x[8] for x in expected)),groups=[dict(item_id=k[0],item_name=k[1],feature_item_ids=k[2],status_counts=dict(v)) for k,v in groups.items()])
    saved=json.loads((out/'summary.json').read_text());assert saved==exp_summary
    # The workbook is another representation of the same inspection, not new independent measurements.
    ws=load_workbook(workbook,read_only=True,data_only=True)['Sheet10']; wrows=list(ws.values)
    serials=wrows[7][2:22]; assert len(set(serials))==len(serials)
    cols={s:i+2 for i,s in enumerate(serials)}
    numeric=[(i+1,w) for i,w in enumerate(wrows) if i>=8 and all(isinstance(v,(int,float)) for v in w[2:22])]
    keys=list(groups); assert len(keys)==len(numeric)
    aliases={'DS002':'DISTANCEBETWEEN3','DS003':'DISTANCEBETWEEN2'}
    # Verify source row order and source name aliases before comparison; repeated names cannot stand alone.
    by_result=defaultdict(list)
    for row in expected:by_result[row[0]].append(row)
    delta=[]; unmatched=[]; matched=set(); names_correct=0; counts_correct=0
    for key,(rowno,w) in zip(keys,numeric):
        assert aliases.get(key[1],key[1])==w[0],(key,w[0]);names_correct+=1
        assert groups[key]['PASS']==w[26],(key,w[26]);counts_correct+=1
    for result,rs in by_result.items():
        assert [tuple(r[i] for i in [4,5,6]) for r in rs]==keys
        for row,(_,w) in zip(rs,numeric):
            if not row[2] or row[2] not in cols:
                unmatched.append(row[3]);continue
            matched.add(row[2])
            delta.append(abs(Decimal(row[7])-Decimal(str(w[cols[row[2]]]))))
    agree=sum(d<=Decimal('0.000500001') for d in delta)
    assert agree==len(delta)
    report=dict(xml_rows_exact=row_correct,xml_rows_expected=len(expected),xml_fields_exact=fields_correct,xml_fields_expected=len(expected)*len(fields),summary_exact=True,groups=len(keys),components=len(components),status_counts=exp_summary['status_counts'],missing_serial_components=exp_summary['missing_serial_components'],workbook_serials_matched=len(matched),workbook_serials_total=len(serials),workbook_values_agree=agree,workbook_values_compared=len(delta),workbook_values_unmatched_due_to_missing_serial=len(unmatched),workbook_named_rows_agree=names_correct,workbook_pass_count_rows_agree=counts_correct,maximum_displayed_value_difference_mm=str(max(delta)),qif_sha256=sha(qif),workbook_sha256=sha(workbook),outputs={n:sha(out/n) for n in ('measurements.csv','summary.json')})
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('qif',type=Path);p.add_argument('workbook',type=Path);p.add_argument('out',type=Path);a=p.parse_args();print(json.dumps(run(a.qif,a.workbook,a.out),indent=2,sort_keys=True))
