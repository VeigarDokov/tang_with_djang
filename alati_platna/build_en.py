import re,sys
sys.path.insert(0,'/home/claude/design'); from trans import T
p='/home/claude/design/project/Main.dc.html'; s=open(p,encoding='utf8').read()
from blokovi import hr_granice
a2,b=hr_granice(s); hr=s[a2:b]
c=s.index('<sc-if value="{{ isEn }}"'); c2=s.index('\n',c)+1; x=s.index('\n</x-dc>',c2)
def tr(m):
    t=m.group(2).strip()
    return m.group(1)+m.group(2).replace(t,T[t])+m.group(3) if t in T else m.group(0)
en=re.sub(r'(>)([^<>]+)(<)',tr,hr)
en=re.sub(r'((?:alt|placeholder|aria-label)=)"([^"]+)"',lambda m:m.group(1)+'"'+T.get(m.group(2),m.group(2))+'"',en)
on='background: #3A6F1F; color: #ffffff'; off='background: transparent; color: #1F3D12'
en=re.sub(r'aria-pressed="true"([^>]*?)'+re.escape(on)+r'">HR', lambda m:'aria-pressed="false"'+m.group(1)+off+'">HR', en)
en=re.sub(r'aria-pressed="false"([^>]*?)'+re.escape(off)+r'">EN', lambda m:'aria-pressed="true"'+m.group(1)+on+'">EN', en)
en=en.replace('<div style="font-family: Archivo','<div lang="en" style="font-family: Archivo',1)
# report untranslated croatian-looking text
body=re.sub(r'<svg.*?</svg>','',en,flags=re.S)
hrchars=[t.strip() for t in re.findall(r'>([^<>]+)<',body) if t.strip() and re.search(r'[čćšđžČĆŠĐŽ]|\b(i|je|za|na|od|s)\b',t) ]
print('check:',hrchars)
s=s[:c2]+en+'\n</sc-if>'+s[x:]
open(p,'w',encoding='utf8').write(s)
