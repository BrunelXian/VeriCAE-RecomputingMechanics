"""Static validation of the delivered offline tree, no browser or server needed."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,unquote
import re
from . import catalog
from .edition import REPORT_DIR,REPORT,STUDY_ID

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs=[]
        self.citations=[]
        self.ids=set()
        self.structure=[]
        self.errors=[]
        self.counts={}

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        self.counts[tag]=self.counts.get(tag,0)+1
        if tag in ('script','iframe','object','embed','form') or any(k.startswith('on') for k in attrs):
            self.errors.append('active content '+tag)
        if 'id' in attrs:
            if attrs['id'] in self.ids:
                self.errors.append('duplicate id '+attrs['id'])
            self.ids.add(attrs['id'])
        for k in ('src','href','poster','srcset'):
            if k in attrs:
                ref=attrs[k] or ''
                url=urlsplit(ref)
                if tag=='a' and k=='href' and url.scheme=='https' and url.netloc:
                    self.citations.append(ref)
                else:
                    self.refs.append(ref)
        if tag not in ('br','meta','link','hr','img','source','col','input','wbr','base'):
            self.structure.append(tag)

    def handle_endtag(self,tag):
        if not self.structure or self.structure.pop()!=tag:
            self.errors.append('bad closing tag '+tag)


def parse(path):
    html=path.read_text(encoding='utf8')
    page=Page()
    page.feed(html)
    page.close()
    if page.structure or re.search(r'@import|url\s*\(|<base\b|\{\{|\ufffd',html,re.I):
        page.errors.append('dependency, unfinished content or markup')
    return page


def headings(path):
    """Recognize simple ATX headings and explicit anchors in project Markdown."""
    text=prose(path)
    found=set(re.findall(r'<a\s+(?:name|id)="([^"]+)"',text))
    for heading in re.findall(r'^#{1,6}\s+(.+)$',text,re.M):
        slug=re.sub(r'[^\w\- ]','',heading.lower().strip()).replace(' ','-')
        anchor=slug
        i=0
        while anchor in found:
            i+=1
            anchor=f'{slug}-{i}'
        found.add(anchor)
    return found


def prose(path):
    data=path.read_text(encoding='utf-8-sig')
    return re.sub(r'(?ms)^[ \t]*(\x60{3,}|~{3,}).*?^[ \t]*\1[ \t]*$','',data)


def problem(root,path,ref,pages):
    if not ref or '\\' in ref:
        return 'invalid link'
    url=urlsplit(ref)
    rel=unquote(url.path)
    if url.scheme or url.netloc or rel.startswith('/') or '\\' in rel or ':' in rel:
        return 'out of scope'
    name=(path.parent/rel).resolve() if rel else path
    if not name.is_relative_to(root):
        return 'out of scope'
    if not name.is_file() or not name.stat().st_size:
        return 'missing file'
    if url.fragment:
        target=unquote(url.fragment)
        if name.suffix=='.html':
            page=pages[name] if name in pages else parse(name)
            if target not in page.ids:
                return 'missing anchor'
        elif name.suffix=='.md' and target not in headings(name):
            return 'missing heading'
    return None


def markdown(root,pages):
    """Check relative inline links in the public reader-facing Markdown."""
    docs={root/'README.md',root/REPORT,*root.glob('README*.md')}
    if (root/'AGENTS.md').is_file():
        docs.add(root/'AGENTS.md')
    for directory in (root/REPORT_DIR,root/'docs',root/'inputs',root/'tests'):
        docs.update(directory.rglob('*.md'))
    errors=[]
    local=external=anchors=0
    for path in sorted(docs):
        label=path.relative_to(root).as_posix()
        if not path.is_file():
            errors.append('missing '+label)
            continue
        for ref in re.findall(r'\]\(([^)\n]+)\)',prose(path)):
            url=urlsplit(ref)
            if url.scheme=='https' and url.netloc:
                external+=1
                continue
            local+=1
            anchors+=bool(url.fragment)
            error=problem(root,path,ref,pages)
            if error:
                errors.append(f'{label} {error} {ref}')
    return dict(documents=len(docs),local=local,external_citations=external,
                checked_fragments=anchors,errors=errors)


def inspect(root):
    root=Path(root).resolve()
    folder=root/REPORT_DIR
    pages={f.resolve():parse(f) for f in folder.rglob('*.html')}
    errors=[]
    refs=[]
    if folder/'index.html' not in pages:
        errors.append('missing homepage')
    for path,page in pages.items():
        refs.extend(page.refs)
        for ref in page.refs:
            error=problem(root,path,ref,pages)
            if error:
                page.errors.append(error+' '+ref)
        errors.extend(path.name+' '+x for x in page.errors)
    docs=markdown(root,pages)
    errors.extend(docs['errors'])
    count=lambda name:sum(page.counts.get(name,0) for page in pages.values())
    claims=hashes=0
    try:
        entries,files=catalog.verify(root)
        claims,hashes=len(entries),len(files)
    except (KeyError,TypeError,ValueError,OSError) as exc:
        errors.append('claim catalog: '+str(exc))
    return dict(study_id=STUDY_ID,pages=len(pages),links=len(refs),distinct=len(set(refs)),
                external_citations=sum(len(page.citations) for page in pages.values()),
                sections=count('section'),svg=count('svg'),tables=count('table'),
                claims=claims,verified_files=hashes,markdown=docs,browser_tested=False,errors=errors)


if __name__=='__main__':
    import sys,json
    result=inspect(sys.argv[1] if len(sys.argv)>1 else '.')
    print(json.dumps(result,ensure_ascii=False))
    raise SystemExit(bool(result['errors']))
