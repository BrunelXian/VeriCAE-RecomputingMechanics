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
        ignored = IGNORED if folder == ROOT else {"__pycache__", ".pytest_cache"}
        if folder.is_relative_to(ROOT / '.agents' / 'skills'):
            ignored = set()  # Inspect hidden skill folders too, including extensionless scripts.
        folders[:] = sorted(x for x in folders if x not in ignored)
        for name in sorted(names):
            yield folder / name


def needs_record(p):
    if p.is_relative_to(ROOT / '.agents' / 'skills'):
        return not (p.parent.name == '__pycache__' and p.suffix == '.pyc')
    return (p.suffix.lower() in CODE or p == ROOT / 'docs/evolution/experience.json' or
            (p.is_relative_to(ROOT / 'inputs') and p.suffix in ('.csv', '.json')))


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


def render(records, retired):
    lines = ['# 技术目录', '', '[项目首页](../../README.md) · [记录与证据摘要](registry.json) · [维护手册](../maintenance/izsha.md)', '',
             '## 从一次离线交接开始', '',
             '在仓库根目录使用已核验的 Python 3.12 绝对路径。下面的示例只用自制的两点场，不调用求解器。', '',
             '```powershell', '& $py -I -B -X utf8 tools/ec001.py', '```', '',
             '先看 [TECH-0128](#tech-0128) 的输出。它用 [场收件](#tech-0126) 拒绝错件，按'
             '[位置与分量](#tech-0127) 核对正常件，再对已签收的旧版读数做[数值判定](#tech-0125)。'
             '最后[换版](#tech-0003)，用[账本](#tech-0006)确认旧结果不再可用。', '',
             '## 检索与复算', '',
             '公开阶段用 [TECH-0130](#tech-0130) 查经验和撤回条件，按[使用说明](../evolution/usage.md)选择视图。'
             '冻结前由隔离区外的协调者只取固定盲测响应。经授权后用 [TECH-0131](#tech-0131) 在私有目录留存候选。'
             '复算悬臂梁低载图见 [TECH-0129](#tech-0129)。', '',
             '## 按目标查找', '',
             '在仓库根目录按首页准备 Python 3.12。以下 PowerShell 示例中的 `$py` 是虚拟环境解释器的绝对路径，`$summary` 指向按首页演示生成的 summary.json。'
             '下方另列的 run001 历史实验和测试可能发起本地数值求解。只做离线交接时使用上面的单条命令。', '']
    for area in dict.fromkeys(r['area'] for r in records):
        choices = ' · '.join(f'[{r["name"]}](#{r["id"].lower()})' for r in records if r['area'] == area)
        lines += [f'**{area}**　{choices}', '']
    lines += ['## 如何解读', '',
              f'共 {len(records)} 项公开能力。未列的历史编号继续保留。每项摘要覆盖所列源码、示例和验证文件。'
              '验证说明的范围限于所列版本与场景。run001 的历史结果不代表 EC001 重新求解。'
              '宿主提供原生委派，研究者核读原文和选择主张。签收成功、数值相容和论文主张获得支持分别判断。', '']
    for r in records:
        lines += [f'<a id="{r["id"].lower()}"></a>', f'### {r["id"]}　{r["name"]}', '',
                  f'{r["purpose"]}。{r["implementation"]} · {r["validation"]} · {r["reuse"]} · {r["visibility"]}', '',
                  f'- 来源　{r["origin"]}。维护者 {r["owner"]}。',
                  f'- 输入为{r["inputs"]}。输出为{r["output"]}。',
                  f'- 调用 `{r["entry"]}`。源码见 {linked(r["sources"])}。',
                  f'- 最小示例　{linked(r["examples"])}',
                  f'- 验证　{linked(r["tests"])}。{r["result"]}。失败判据为{r["failure"]}。',
                  f'- 范围　{r["scope"]}。{r["adaptation"]}。{r["limitations"]}。', '',
                  '```powershell', r['example'], '```', '']
    if retired:
        lines += ['## 已退役', '']
        for old in retired:
            target = old['replaced_by']
            note = f'转到 [{target}](#{target.lower()})' if target else '无替代项'
            lines += [f'- {old["id"]}　{note}']
        lines.append('')
    return '\n'.join(lines)


def check(write=False):
    db = json.loads((CATALOG / 'registry.json').read_text(encoding='utf8'))
    records = db['records']
    active = [r['id'] for r in records]
    ids = active + [r['id'] for r in db['retired']]
    require(ids and all(re.fullmatch(r'TECH-[0-9]{4}', i) for i in ids), 'invalid ID')
    require(len(ids) == len(set(ids)), 'duplicate ID')
    last = db['issued_through']
    require(type(last) is int and 1 <= last <= 9999, 'invalid last issued ID')
    reserved = set()
    for lo, hi in db['reserved_ranges']:
        require(type(lo) is type(hi) is int and 1 <= lo <= hi <= last, 'invalid reservation')
        span = set(range(lo, hi + 1))
        require(not reserved.intersection(span), 'overlapping reservations')
        reserved.update(span)
    numbers = {int(i[5:]) for i in ids}
    require(not numbers.intersection(reserved), 'reserved ID')
    require(numbers | reserved == set(range(1, last + 1)), 'unaccounted ID')
    for old in db['retired']:
        require(old['replaced_by'] is None or old['replaced_by'] in active, 'unknown replacement')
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
    missing = [p.relative_to(ROOT).as_posix() for p in public if needs_record(p)
               and p.relative_to(ROOT).as_posix() not in owned]
    require(not missing, 'unregistered implementation or input ' + ', '.join(missing))
    for name in ('izsha', 'evolution_chamber'):
        config = f'.codex/agents/{name}.toml'
        require(config in owned, 'unregistered role ' + name)
        role = tomllib.loads(path(config).read_text(encoding='utf8'))
        require(role['name'] == name and all(isinstance(role[k], str) and role[k].strip()
                for k in ('description', 'developer_instructions')), 'invalid role ' + name)
    expected = render(records, db['retired'])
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
