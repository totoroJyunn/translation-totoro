"""按原书顺序汇集本地阅读器中的中文校订。只写新的 JSON，不替换底稿或 EPUB。"""
import collections
import json
import os
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ID = '5ab8a3831c774bc48976bf5aac26f0c0'
STUDIO = next(p/'studio' for p in Path(__file__).resolve().parents if (p/'studio/scripts/study_server.py').is_file())
sys.path.insert(0,str(STUDIO/'scripts'))
from source_files import digest

def check(ok, message):
    if not ok:
        raise ValueError(message)

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def write(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False) + '\n').encode('utf8')
    with path.open('xb') as f:
        f.write(data)

def stamp(p):
    s = p.stat()
    return (s.st_ino, s.st_size, s.st_mtime_ns)

def restore(root):
    """Read active cue versions, refusing ambiguous cross-paragraph merges or omitted edits."""
    import cue_structure, study_server as server
    m = read(root/'sources/paragraph-map.json')
    src = root/m['source']['path']
    check(digest(src) == m['source']['sha256'], '原稿快照已变化')
    draft = read(src)
    origin = {x['cue_id']:(x['row'],x['part']) for x in m['cues']}
    known = set(origin)
    refs = collections.defaultdict(list)
    seen, stamps = set(), {}
    def watch(p):
        stamps[p] = stamp(p) if p.exists() else None
    watch(root/'book.json')
    book = read(root/'book.json')
    check(book['id']==ID and not (root/'.subtitle-save-pending.json').exists(), '版本不符或有未完成的保存')
    for chapter in book['chapters']:
        source = root/chapter['folder']
        check(source.resolve().is_relative_to(root.resolve()), '章节路径不在书籍中')
        watch(source/'.cue-workspace/current.json')
        active = cue_structure.resolve(dict(folder=source))['folder']
        for name in ('entries.json','study_edits.json'):
            watch(active/name)
        cues = read(active/'entries.json')
        patch = server.reconcile_edits(server.load_json(active/'study_edits.json',{}),cues,[])
        check(not patch['unmatched'].get('entries'), f'{source.name} 尚有无法对应的修订')
        for i,cue in enumerate(cues):
            keys = {cue['cue_id'],*cue.get('ancestor_cue_ids',[]),*cue.get('parent_cue_ids',[])} & known
            source_rows = {origin[c][0] for c in keys}
            check(len(source_rows)==1, f'{source.name} 第 {i+1} 条不属于单一原段，请先核对')
            row,part = min(origin[c] for c in keys)
            seen.update(keys)
            effective = {**cue, **patch['entries'].get(str(i),{})}
            refs[row].append((part,i,effective['ru'],effective['zh']))
    check(seen == set(origin), '原稿编号覆盖不完整，未导出')
    for row in draft['rows']:
        pieces = sorted(refs[row['id']])
        ja,zh = [''.join(p[k] for p in pieces) for k in (2,3)]
        check(ja == row['ja'], f"第 {row['id']} 段日文发生变化，请核对原段后再导出")
        row['zh'] = zh
    check(all((stamp(p) if p.exists() else None) == s for p,s in stamps.items()), '导出期间有新修改，请重试')
    return draft


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='新文件名，后缀为 .json')
    args=parser.parse_args()
    check(args.output.suffix.lower()=='.json', '请指定一个新的 JSON 文件')
    write(args.output,restore(STUDIO/'imported_books'/ID))
    print('已另存',args.output)
