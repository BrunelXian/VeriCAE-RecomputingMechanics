"""Validate the public catalog and generate its reader-facing Markdown."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import tomllib
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'docs/technology'
INDEX = CATALOG / 'README.md'
CODE = set('.py .pyw .pyx .cmd .bat .ps1 .psm1 .sh .bash .ipynb .c .h .cpp .f90 .jl .js .ts .m .r .rs .go'.split())
IGNORED = {'.git', '.venv', '__pycache__', '.pytest_cache', 'runs', 'local', 'tmp'}
TEXT = ('name', 'area', 'purpose', 'entry', 'inputs', 'output', 'example', 'failure',
        'origin', 'owner', 'dependencies', 'scope', 'adaptation', 'limitations',
        'implementation', 'validation', 'reuse', 'visibility', 'result')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def files():
    """Include untracked implementations. Do not traverse local runs or VCS state."""
    for folder, folders, names in ROOT.walk():
        folders[:] = sorted(x for x in folders if x not in (IGNORED if folder == ROOT else {"__pycache__", ".pytest_cache"}))
        for name in sorted(names):
            yield folder / name


def path(name):
    rel = PurePosixPath(name)
    p = ROOT / rel
    require(not rel.is_absolute() and '..' not in rel.parts and ':' not in name
            and '\\' not in name and rel.as_posix() == name
            and p.resolve().is_relative_to(ROOT) and p.is_file(), 'missing or unsafe path ' + name)
    return p


def signature(record):
    """Hash tested material, normalizing text checkout EOL except for JSON inputs."""
    h = sha256()
    for name in sorted(set(record['sources'] + record['examples'] + record['tests'])):
        data = path(name).read_bytes()
        if name.endswith(('.py', '.cmd', '.md', '.toml')) or (
                name.startswith('tests/fixtures/') and name.endswith('.json')):
            data = data.replace(b'\r\n', b'\n')
        h.update(name.encode() + b'\0' + sha256(data).digest())
    return h.hexdigest()


def links(doc):
    for match in re.finditer(r'\]\(([^)\n]+)\)', doc.read_text(encoding='utf-8-sig')):
        ref = match[1]
        url = urlsplit(ref)
        if url.scheme == 'https' and url.netloc:
            continue
        target = (doc.parent / unquote(url.path)).resolve() if url.path else doc
        require(not url.scheme and not url.netloc and target.is_relative_to(ROOT)
                and target.is_file(), f'broken link {doc.name} -> {ref}')
        if url.fragment:
            data = target.read_text(encoding='utf-8-sig')
            ids = set(re.findall(r"""\bid=["']([^"']+)["']""", data))
            if target.suffix == '.md':
                for heading in re.findall(r'^#+\s+(.+)$', data, re.M):
                    ids.add(re.sub(r'[^\w -]', '', heading.lower()).replace(' ', '-'))
            require(unquote(url.fragment) in ids, f'broken fragment {doc.name} -> {ref}')


def linked(names):
    return '、'.join(f'[{Path(n).name}](../../{n})' for n in names)


def render(records):
    lines = ['# 技术目录', '', '[项目首页](../../README.md) · [记录与证据摘要](registry.json) · [维护手册](../maintenance/izsha.md)', '',
             '## 按目标查找', '',
             '在仓库根目录按首页准备 Python 3.12。以下 PowerShell 示例中的 `$py` 是虚拟环境解释器的绝对路径，`$summary` 指向按首页演示生成的 summary.json。'
             '测试示例运行最小回归组，接口示例展示一次调用。每项的摘要覆盖所列源码、示例和验证文件。', '']
    for area in dict.fromkeys(r['area'] for r in records):
        choices = ' · '.join(f'[{r["name"]}](#{r["id"].lower()})' for r in records if r['area'] == area)
        lines += [f'**{area}**　{choices}', '']
    lines += ['## 如何解读', '',
              '“实测”只覆盖列出的检查。签收与数值相容分别判定。宿主提供原生委派，研究者核读原文和选择主张。'
              '当前只研究一篇论文，跨论文迁移仍需复核。工程基准、验证工具和论文案例分列。', '']
    for r in records:
        lines += [f'<a id="{r["id"].lower()}"></a>', f'### {r["id"]}　{r["name"]}', '',
                  f'{r["purpose"]}。{r["implementation"]} · {r["validation"]} · {r["reuse"]} · {r["visibility"]}', '',
                  f'- 输入为{r["inputs"]}。输出为{r["output"]}。',
                  f'- 调用 `{r["entry"]}`。源码见 {linked(r["sources"])}。',
                  f'- 最小示例　{linked(r["examples"])}',
                  f'- 验证　{linked(r["tests"])}。{r["result"]}。失败判据为{r["failure"]}。',
                  f'- 范围　{r["scope"]}。{r["adaptation"]}。{r["limitations"]}。', '',
                  '```powershell', r['example'], '```', '']
    return '\n'.join(lines)


def check(write=False):
    db = json.loads((CATALOG / 'registry.json').read_text(encoding='utf8'))
    records = db['records']
    ids = [r['id'] for r in records] + [r['id'] for r in db['retired']]
    require(ids and all(re.fullmatch(r'TECH-\d{4}', i) for i in ids), 'invalid ID')
    require(len(ids) == len(set(ids)), 'duplicate ID')
    for old in db['retired']:
        require(old['replaced_by'] is None or old['replaced_by'] in ids, 'unknown replacement')
    owned = set()
    for r in records:
        for key in TEXT:
            require(isinstance(r[key], str) and r[key].strip(), f'{r["id"]} missing {key}')
        for key in ('sources', 'examples', 'tests'):
            names = r[key]
            require(isinstance(names, list) and names and len(names) == len(set(names)),
                    f'{r["id"]} invalid {key}')
            for name in names:
                path(name)
                owned.add(name)
        if ':' in r['entry']:
            name, func = r['entry'].split(':', 1)
            require(name in r['sources'], 'entry outside sources ' + name)
            nodes = ast.parse(path(name).read_bytes()).body
            for part in func.split('.'):
                found = [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == part]
                require(found, 'unknown entry ' + r['entry'])
                nodes = found[0].body
        require(signature(r) == r['sha256'], 'material changed, review evidence for ' + r['id'])
    public = list(files())
    missing = [p.relative_to(ROOT).as_posix() for p in public if (p.suffix.lower() in CODE or (p.is_relative_to(ROOT / 'inputs') and p.suffix in ('.csv', '.json')))
               and p.relative_to(ROOT).as_posix() not in owned]
    require(not missing, 'unregistered implementation or input ' + ', '.join(missing))
    role = tomllib.loads(path('.codex/agents/izsha.toml').read_text(encoding='utf8'))
    require(role['name'] == 'izsha' and all(isinstance(role[k], str) and role[k].strip()
            for k in ('description', 'developer_instructions')), 'invalid role')
    expected = render(records)
    if write and (not INDEX.is_file() or INDEX.read_text(encoding='utf8') != expected):
        INDEX.write_text(expected, encoding='utf8', newline='\n')
    require(INDEX.read_text(encoding='utf8') == expected, 'stale technology index')
    for p in set(public + [INDEX]):
        if p.suffix == '.md':
            links(p)
    print(f'OK {len(records)} technologies, {sum(p.suffix.lower() in CODE for p in public)} implementations and tests')
    print(dict(Counter(r['validation'] for r in records)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='regenerate technology README after review')
    try:
        check(parser.parse_args().write)
    except (OSError, ValueError, TypeError, KeyError, SyntaxError) as error:
        parser.exit(1, f'FAIL {error}\n')
