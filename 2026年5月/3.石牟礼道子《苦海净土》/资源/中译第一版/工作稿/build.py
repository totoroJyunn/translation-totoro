import json,re,hashlib,zipfile,html,unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET
src=next(Path('../..').glob('*.epub'))
sha=hashlib.sha256(src.read_bytes()).hexdigest()
assert sha=='0728cbcabe1389bedcd1b1c08c773582172e6e141b5fdd208233aa15f488f33c'
dest=Path('..')
tracks=json.loads(Path('tracks.json').read_text())
assert len(tracks)==57 and all((Path('../..')/t['file']).is_file() for t in tracks)
a=json.loads(Path('source.json').read_text())
zh={}
for t,first,last in [('one',32,499),('two',500,913),('three',914,1350),('four',1351,1924)]:
 lines=Path(t+'.txt').read_text().splitlines()
 assert [int(x.split()[0])for x in lines]==list(range(first,last+1))
 for row in lines:
    i,s=row.split(' ',1)
    zh[int(i)]=s.strip()
def fix(ids,old,new):
 for i in [ids] if isinstance(ids,int) else ids:
    assert old in zh[i],(i,old)
    zh[i]=zh[i].replace(old,new)
fix(476,'咱们又不是水俣人，像是靠着公司过日子的','咱们又不像水俣人那样，得靠着公司过日子')
fix(485,'摇晃病','摇摆瘫')
fix(492,'渔业公会','渔协')
fix(517,'中冈五月','中冈皋月')
fix([539,1189,1210],'卫生科','卫生课')
fix(688,'抱着炸药同工厂一道殉情','抱着炸药跟工厂同归于尽')
fix(818,'裸礁','裸濑')
fix(867,'米糠作饵','糠作饵')
fix([923,960],'鲻鱼篓','鲻鱼笼')
fix([1201,1205],'洋气病','时髦病')
fix(1381,'弁天菩萨','辩才天女')
fix(1436,'水俣河口','水俣川河口')
fix(1445,'给人焚尸','给人火化遗体')
fix(1453,'你拿一半的钱买上一把，余下的买豆腐还找得开哪','只买一把，剩下那一半钱买了豆腐还有得找哩')
fix(1463,'我张着嘴，嘴里想起了','我张口结舌，口腔里回响起')
fix(1470,'在我这个于体育一道尤其白痴的人看来','对我这个尤其不懂体育的白痴来说')
fix(1514,'首获世界性之成功','在全世界率先取得成功')
fix(1529,'水俣开埠以来','水俣有史以来')
fix(1560,'不再结实','不再结果')
fix(1658,'一名〈黑衣人〉','一名〈在幕后帮忙的黑衣人〉')
fix(1693,'小学女教导主任','小学副校长')
fix(1703,'安保游行','反安保游行')
fix(1703,'水俣鲜鱼零售工会','水俣市鲜鱼零售商组合')
fix(1703,'农民工会','农民协会')
fix(1761,'那染白发的颜色已经褪掉、没能拢上去的头发从中散落下来的发髻','那褪了染发剂颜色的发髻，看着没能挽上去、从髻边散落下来的白发')
fix(1773,'西方阿雪','西方雪')
fix(1780,'从她那微微打着颤','从阿雪那微微打着颤')
fix(1877,'我家里一个没剩','我家里没一个逃过')
fix(1880,'那个离家出走的、令人心痛的未来','那个出奔了的、令人心痛的未来')
fix(1888,'头一个要说给她听的，便是我自己','我说唱给自己听，胜过说唱给任何人听')
fix(1890,'连那仿佛是追随死者而去、要与他们一同殉死的运动的旋涡，也不得不时常出没其间','不得不时常出没于一场运动的旋涡里，那运动仿佛要追随死者而去，与他们一同殉死')
for i,s in zh.items():
 for old,new in [('水俣河','水俣川'),('坂上阿雪','坂上雪'),('惠比寿神','惠比须神'),('市公所','市政府'),('学用患者','教学研究病例'),('教学病例','教学研究病例'),('————','……'),('智索株式会社','智索公司'),('新日本窒素肥料株式会社','新日本窒素肥料公司')]:
    s=s.replace(old,new)
 if 1488<=i<=1514:s=re.sub('(?<=[一二三四五六七八九十百千万])元','日元',s)
 zh[i]=s
chap=[32,409,705,914,1161,1431,1547,1862,1887,1894]
heads=sorted(set(chap+[t['section'] for t in tracks]+[153]))
assert len(heads)==30
zh[1]='目录'
for k,h in enumerate(heads,2):zh[k]=zh[h]
zh[31]='〔资料〕纠纷调解方案《契约书》（昭和三十四年十二月三十日）'
assert sorted(zh)==list(range(1,1925))
notes={
104:'日期待核。叙述为九月二日，对读第 282 段病历。',282:'此处病历记为二日夜的次日凌晨，参看第 104 段。',
197:'病历中的 V 暂按维生素处理，另见 221、222 段。',
475:'口述和第 688 段对发病至去世的时间记载有别。',688:'时长与第 475 段口述不同，两处照原书保留。',
590:'原电子书中汉诗疑有脱字。此处去掉训读符号，待核纸本。',
721:'原文作“昭治”，据第 713 段同一人物的出生年份暂作“明治”。',
902:'みっちゃん 的昵称暂译“小美”，另见下一段。',
1302:'原文此处作“二四一”，未标明单位，待核纸本。',
1313:'正文为第 41 号，另见第 1395 段的研究病例编号 No.4。两者可能分属不同编号系统。',
1395:'原书此处作 No.4，另见第 1313 段。',
1655:'原文「筋強剛転度」疑为「筋強剛軽度」，暂按“轻度”译。',
1721:'请愿书原文作昭和三十八年，第 1666 段作二十八年末。两处照录。',
1875:'タカエ 的汉字写法待核，暂作“高江”。',
1916:'底本以顿号开头，疑缺条款编号。暂译“依前述规定”，未补具体款号。'}
title='苦海净土：我的水俣病'
for row in a:
 i=row['id'];assert zh[i] and not re.search('[ぁ-ヺ�]',zh[i]),(i,zh[i]);row.update(zh=zh[i],heading=i in heads or i in [1390,1392,1394,1408,1410,1413,1714,1803,1804,1897,1923],note=notes.get(i,''))
for n in [104,282,475,688,590,721,902,1302,1313,1395,1655,1721,1875,1916]:assert a[n-1]['id']==n
sections=[]
for k,h in enumerate(heads):
 end=heads[k+1]-1 if k+1<len(heads) else 1924
 if h in chap[:7]:
    sections.append(dict(start=h,end=end,name=zh[h],audio=heads[k+1]))
 else:
    sections.append(dict(start=h,end=end,name=('　' if h not in chap else '')+(zh[h] if h!=1894 else '资料 · 契约书'),audio=h))
# Keep each chapter heading and its epigraph with its first section.
for h in reversed(chap[:7]):
 pos=next(p for p,s in enumerate(sections) if s['start']==h)
 s=sections.pop(pos);sections[pos]['start']=h;sections[pos]['name']=s['name']+'　/ '+sections[pos]['name']
assert [j for s in sections for j in range(s['start'],s['end']+1)]==list(range(32,1925))
data=dict(title=title,author='石牟礼道子',status='AI 初译，待人工校对',source=src.name,sha256=sha,rows=a,tracks=tracks,sections=sections)
data['version']=hashlib.sha256(json.dumps(a,ensure_ascii=False).encode()).hexdigest()
js=json.dumps(data,ensure_ascii=False)
Path('对照底稿.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
(dest/'苦海净土·听校.html').write_text(Path('listen.html').read_text().replace('__BOOK__',js.replace('<',r'\u003c')))
def tidy(i):
 t=zh[i]
 if i in heads:return '\n\n'+t+'\n'
 return ('' if i<32 or a[i-1]['heading'] or t.startswith(('——','“','〔'))else '　　')+t
(dest/'苦海净土·中文初译.txt').write_text('苦海净土　我的水俣病\n石牟礼道子　著\n第一部　·　中文初译　·　待校\n\n'+'\n'.join(tidy(i) for i in range(1,1925))+'\n')
(dest/'听校说明.txt').write_text('苦海净土　我的水俣病　｜　石牟礼道子\n\n第一部，中文初译，尚未经人工校订。本稿依所给 EPUB，原书目录 31 段，正文、附文及标题 1893 段。\n\n在本文件夹内用浏览器打开「苦海净土·听校.html」。日文与中文逐段对照，录音按小节对应，未做逐句时间轴。直接修改中文，核对无误后可标为已核。更改仅暂存在这台设备当前浏览器中，务必在结束校对前点「导出校对稿」保存 JSON。可在「选项」中重新导入。中文纯文本及 EPUB 为初译快照，不随页面改动而变化。无需改动工作稿文件。\n\n选轨以文件名前的序号为准。九龙权现大人缺标⑤、海石缺标③，未确认是漏录还是编号跳过。细川一博士报告书、改稿之际、资料无独立同名音轨，需查相邻录音。\n\n建议复核\n'+'\n'.join(f'{k:04d}　{v}' for k,v in notes.items())+'\n\n本地录音索引\n'+'\n'.join(f"{t['file'][:2]}　{zh[t['section']]} · {t['part']}　{t['duration']//60}:{t['duration']%60:02d}　对应小节标题 {t['section']:04d}"for t in tracks)+'\n')
print(len(a),sum(len(v)for v in zh.values()),len(sections),len(notes))
from datetime import datetime,timezone
from xml.sax.saxutils import escape as e
from uuid import uuid5,NAMESPACE_URL
epub=dest/'苦海净土·中文初译（待校）.epub'
def page(name,body):
 return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-Hans" lang="zh-Hans"><head><title>{e(name)}</title><link rel="stylesheet" type="text/css" href="book.css"/></head><body>{body}</body></html>'''
css='''body {font-family:serif;line-height:1.8;margin:5%}p{margin:.2em 0;text-indent:2em;orphans:2;widows:2}
h1,h2,h3{font-weight:500;page-break-after:avoid;line-height:1.55}h1{font-size:1.55em;margin:2em 0 1.8em}h2{font-size:1.22em;margin:1.7em 0 1.1em}h3{font-size:1.05em}
.title{text-align:center;padding:15% 0 10%;border-top:.18em solid #537774}
.title h1{font-size:2.35em;letter-spacing:.2em;margin:1em auto 0}.title p{margin:.8em;text-indent:0}.title .draft{font-size:.8em;margin-top:5em}
a{color:inherit;text-decoration:none}li{list-style:none;margin:.6em 0}nav>ol{padding-left:0}li ol{font-size:.9em;padding-left:1.5em}
.verse,.document{text-indent:0;margin-left:1em}.verse{margin-top:0;margin-bottom:0}.document{font-size:.95em}.date{text-align:right;text-indent:0}
'''
def para(i):
 t='h1' if i in chap else 'h2' if i in heads else 'h3' if a[i-1]['heading'] else 'p'
 cls='date' if i in [1885,1886,1892,1893] else 'verse' if i in [33,34] or 1613<=i<=1616 or 1623<=i<=1627 or 1635<=i<=1648 or 1650<=i<=1652 or 1672<=i<=1680 or 1705<=i<=1708 else 'document' if 1390<=i<=1430 or 1714<=i<=1733 or 1802<=i<=1824 or 1895<=i else ''
 return f'<{t} id="p{i}"'+(f' class="{cls}"' if cls else '')+'>'+e(zh[i])+f'</{t}>'
files={'book.css':css,'front.xhtml':page(title,'<section class="title" epub:type="titlepage"><h1>苦海净土</h1><p>我的水俣病</p><p>石牟礼道子　著</p><p class="draft">第一部　·　中文初译<br/>AI 译稿　待人工校订</p></section>')}
toc=''
spine=['front','nav']
for k,h in enumerate(chap):
 end=chap[k+1] if k+1<len(chap) else 1925
 f=f'c{k+1:02d}';spine.append(f)
 files[f+'.xhtml']=page(zh[h],'<section epub:type="chapter">'+'\n'.join(para(i)for i in range(h,end))+'</section>')
 toc+=f'<li><a href="{f}.xhtml#p{h}">{e(zh[h] if h!=1894 else zh[31])}</a>'
 sub=[j for j in heads if h<j<end]
 if sub:toc+='<ol>'+''.join(f'<li><a href="{f}.xhtml#p{j}">{e(zh[j])}</a></li>'for j in sub)+'</ol>'
 toc+='</li>'
files['nav.xhtml']=page('目录','<nav epub:type="toc"><h1>目录</h1><ol>'+toc+'</ol></nav>')
manifest='<item id="css" href="book.css" media-type="text/css"/>'+''.join('<item id="'+f+'" href="'+f+'.xhtml" media-type="application/xhtml+xml"'+(' properties="nav"'if f=='nav'else '')+'/>'for f in spine)
refs=''.join(f'<itemref idref="{f}"/>'for f in spine)
uid=uuid5(NAMESPACE_URL,'urn:shiyi:kuhai:'+data['version'])
opf=f'''<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">urn:uuid:{uid}</dc:identifier><dc:title>{title}（中文初译·待校）</dc:title><dc:creator>石牟礼道子</dc:creator><dc:language>zh-Hans</dc:language><meta property="dcterms:modified">{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}</meta></metadata><manifest>{manifest}</manifest><spine>{refs}</spine></package>'''
with zipfile.ZipFile(epub,'w',zipfile.ZIP_DEFLATED)as z:
 z.writestr('mimetype','application/epub+zip',compress_type=zipfile.ZIP_STORED)
 z.writestr('META-INF/container.xml','<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
 z.writestr('EPUB/book.opf',opf)
 for f,c in files.items():z.writestr('EPUB/'+f,c)
with zipfile.ZipFile(epub)as z:
 assert not z.testzip()
 docs={f:ET.fromstring(z.read(f)) for f in z.namelist()if f.endswith(('xml','opf','xhtml'))}
 links=docs['EPUB/nav.xhtml'].findall('.//{*}a');assert len(links)==30
 for link in links:
    path,id=link.attrib['href'].split('#');assert docs['EPUB/'+path].find('.//*[@id="'+id+'"]') is not None
 content=[(int(q.get('id')[1:]),q.text) for f in spine[2:]for q in docs['EPUB/'+f+'.xhtml'].iter()if q.get('id')]
 assert content==[(i,zh[i])for i in range(32,1925)]
 print('EPUB verified',len(links),len(content))
