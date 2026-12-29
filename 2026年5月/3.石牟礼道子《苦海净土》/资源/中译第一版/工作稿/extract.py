from pathlib import Path
import zipfile,xml.etree.ElementTree as ET,re,json,hashlib
src=next(Path('../..').glob('*.epub')); z=zipfile.ZipFile(src)
out=[]
for ix in (1,2):
    f=f'OPS/xhtml/{ix:04}.xhtml'
    doc=ET.fromstring(z.read(f))
    for j,p in enumerate(doc.findall('.//{*}p'),1):
        def txt(el):
            if el.tag.endswith('}rt'):return ''
            return (el.text or '')+''.join(txt(c)+(c.tail or '') for c in el)
        a=txt(p)
        if not a.strip():continue
        out.append(dict(id=len(out)+1,src=f,p=j,anchor=p.get('id',''),ja=a))
Path('source.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
Path('ja.txt').write_text(''.join(str(e['id'])+' '+e['ja'].strip()+'\n' for e in out))
n=0
for e in out:
    n+=len(e['ja'])
    if e['anchor'] or e['id']%100==0 or e['id']<=32 or e['id']>len(out)-22 or re.search(r'あとがき|満ち潮|ばんざい|契約書|第七章',e['ja']) and len(e['ja'])<24: print(e['id'],n,e['ja'][:34],e['anchor'])
print(len(out),n,hashlib.sha256(src.read_bytes()).hexdigest())
