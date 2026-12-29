from pathlib import Path
import json,re,collections
a=json.loads(Path('source.json').read_text())
zh={}
for t,first,last in [('one',32,499),('two',500,913),('three',914,1350),('four',1351,1924)]:
 rows=Path(t+'.txt').read_text().splitlines()
 assert [int(x.split(' ')[0])for x in rows]==list(range(first,last+1))
 for row in rows:
    i,s=row.split(' ',1)
    zh[int(i)]=s.strip()
    assert s.strip()
print(sum(len(x)for x in zh.values()))
for i,v in zh.items():
 j=a[i-1]['ja'].strip()
 if (len(j)>14 and len(v)/len(j)<.48) or (len(j)>20 and len(v)/len(j)>1.65) or re.search('[ぁ-ゖァ-ヺ]',v) or re.search('AI|原文|译者|ERROR|待译',v):print(i,j[:40],v[:40])
for term in '渡辺|上野|坂上|葬祭|中岡|弔慰|茂平|蓬氏|杉原|タカエ|フミコ|杢太郎|茂道|月ノ浦|湯の児|漁業組合長|熊大|阿賀野川|窒素肥料株式会社|患者家庭互助会|新日窒|山本亦由|不知火号|保養院|多賀谷|とんとん村|中津美芳|細川一|湯堂|船あまめ|舟あまめ|徳臣|恋路島|日吉|江頭|岩坂|出月|阿久根|発光|エチール水銀|寒川'.split('|'):
 ids=[i for i in zh if term in a[i-1]['ja']]
 if not ids:continue
 print(term,len(ids), ' / '.join(str(i)+' '+zh[i][:37]for i in sorted(set(ids[:1]+[n for n in ids if n>=500][:1]+[n for n in ids if n>=914][:1]+[n for n in ids if n>=1351][:1]))))
