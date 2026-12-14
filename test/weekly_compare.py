"""원본 wealthvisor-pension.netlify.app 의 DEFAULT_COMPANIES 와
work/pension-comparison-app/data/monthly-data.js 를 전수 대조한다.

사용: python3 test/weekly_compare.py data/source/wealthvisor-tmp/inline0.js
"""
import json, re, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def js_to_obj(text):
    t = text
    t = re.sub(r'([{,\[]\s*)([A-Za-z_$][\w$]*)\s*:', r'\1"\2":', t)
    t = re.sub(r'([{,]\s*)(\d+)\s*:', r'\1"\2":', t)
    t = t.replace("'", '"')
    t = re.sub(r',\s*([}\]])', r'\1', t)
    return json.loads(t)

def balanced(src, start_idx, open_ch='[', close_ch=']'):
    depth = 0
    i = start_idx
    in_str = None
    while i < len(src):
        c = src[i]
        if in_str:
            if c == '\\':
                i += 2; continue
            if c == in_str:
                in_str = None
        else:
            if c in "'\"`":
                in_str = c
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return src[start_idx:i+1]
        i += 1
    raise ValueError('unbalanced')

def remote_companies(path):
    s = open(path, encoding='utf-8').read()
    i = s.index('const DEFAULT_COMPANIES = ')
    start = s.index('[', i)
    return js_to_obj(balanced(s, start))

def local_object():
    s = open(os.path.join(ROOT, 'data/monthly-data.js'), encoding='utf-8').read()
    start = s.index('window.MONTHLY_DATA')
    start = s.index('{', start)
    return js_to_obj(balanced(s, start, '{', '}'))

def walk(prefix, a, b, out, skip=()):
    if any(prefix.startswith(x) for x in skip):
        return
    if type(a) != type(b) and not (isinstance(a,(int,float)) and isinstance(b,(int,float))):
        out.append((prefix, a, b)); return
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((f'{prefix}.{k}', '(없음)', b[k]))
            elif k not in b:
                out.append((f'{prefix}.{k}', a[k], '(없음)'))
            else:
                walk(f'{prefix}.{k}', a[k], b[k], out, skip)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((f'{prefix}[len]', len(a), len(b)))
        for idx in range(min(len(a), len(b))):
            walk(f'{prefix}[{idx}]', a[idx], b[idx], out, skip)
    else:
        if isinstance(a,(int,float)) and isinstance(b,(int,float)):
            if abs(a-b) > 1e-9:
                out.append((prefix, a, b))
        elif a != b:
            out.append((prefix, a, b))

def main():
    remote = remote_companies(sys.argv[1])
    local = local_object()
    rmap = {c['id']: c for c in remote}
    lmap = {c['id']: c for c in local['companies']}
    print('remote ids:', list(rmap))
    print('local  ids:', list(lmap))
    diffs = []
    if list(rmap) != list(lmap):
        diffs.append(('companies[id순서/구성]', list(rmap), list(lmap)))
    for cid in rmap:
        if cid not in lmap:
            diffs.append((f'{cid}', '원본에만 존재', ''))
            continue
        walk(cid, rmap[cid], lmap[cid], diffs)
    for cid in lmap:
        if cid not in rmap:
            diffs.append((f'{cid}', '', '로컬에만 존재'))
    # meta.basis / notice 기준월
    rmeta = {}
    s = open(sys.argv[1], encoding='utf-8').read()
    for key in ['기준']:
        pass
    print('\n=== meta (local) ===')
    print('basis:', local['meta'].get('basis'))
    print('notice:', local['meta'].get('notice'))
    print('\n=== %d differences ===' % len(diffs))
    for d in diffs:
        print(' *', d[0], '| remote=', d[1], '| local=', d[2])
    return 0 if not diffs else 1

if __name__ == '__main__':
    sys.exit(main())
