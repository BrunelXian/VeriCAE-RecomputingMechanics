"""Look up the local evidence for a curated claim, checking its files before printing."""
import argparse
import json
from pathlib import Path
from .dispatch import read,digest
from .host import checked
from .ledger import require

from .edition import STUDY_ID,REPORT_DIR

INDEX=f'{REPORT_DIR}/claims.json'
ROLES=('source','protocol','inputs','program','run','raw','comparison','review')
ROOT=Path(__file__).resolve().parents[1]


def check(index,hashes,requested=None):
    require(index['schema']==1,'unknown claim schema')
    seen=set()
    records=[]
    for entry in index['claims']:
        key=entry['key']
        require(key not in seen and entry['domain'] in ('paper','benchmark','workflow'),'conflicting claim')
        seen.add(key)
        if requested and key!=requested:
            continue
        require(all(isinstance(entry[k],str) and entry[k].strip() for k in
                   ('title','status','location','scope','interpretation','limits')),'missing claim description')
        require(set(entry['chain'])==set(ROLES),'missing role '+key)
        for role,files in entry['chain'].items():
            require(files or entry.get('missing',{}).get(role),'unexplained missing evidence '+key+' '+role)
            for rel in files:
                expected=index['files'].get(rel)
                require(isinstance(expected,str) and len(expected)==64 and hashes.get(rel)==expected,
                        'unmatched evidence '+key+' '+rel)
        records.append(entry)
    require(records,'claim not indexed')
    if not requested:
        linked={p for e in records for files in e['chain'].values() for p in files}
        require(linked==set(index['files']),'unreferenced claim file')
    return records


def verify(root,requested=None):
    index=read(checked(root,INDEX))
    require(index.get('study_id')==STUDY_ID,'wrong research identifier')
    hashes={}
    for item in index['claims']:
        if requested and requested!=item['key']:
            continue
        for files in item['chain'].values():
            for key in files:
                if key not in hashes:
                    hashes[key]=digest(checked(root,key))
    claims=check(index,hashes,requested)
    return claims,hashes


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('claim',nargs='?')
    p.add_argument('--root',type=Path,default=ROOT)
    a=p.parse_args()
    records,hashes=verify(a.root,a.claim)
    if a.claim:
        print(json.dumps(dict(claim=records[0],hashes=hashes),ensure_ascii=False,indent=2))
    else:
        for row in records:
            print(row['key'],row['status'],row['title'])
    print('verified',len(records),'claims',len(hashes),'distinct files')


if __name__=='__main__':
    main()
