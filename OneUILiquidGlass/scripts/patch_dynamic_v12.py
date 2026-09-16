import struct, hashlib, zlib, sys
from pathlib import Path

data=bytearray(Path(sys.argv[1]).read_bytes())

def u32(o): return struct.unpack_from('<I',data,o)[0]
def u16(o): return struct.unpack_from('<H',data,o)[0]
def uleb(o):
    v=s=0;i=0
    while True:
        c=data[o+i]; v|=(c&0x7f)<<s; i+=1
        if not c&0x80: return v,i
        s+=7
so=u32(60); to=u32(68); ms=u32(88); mo=u32(92); cs=u32(96); co=u32(100)
cache={}
def string(i):
    if i in cache:return cache[i]
    o=u32(so+i*4);_,n=uleb(o);s=o+n;e=data.index(0,s)
    cache[i]=bytes(data[s:e]).decode('utf8','replace');return cache[i]
def typ(i):return string(u32(to+i*4))
def ident(i):
    c,p,n=struct.unpack_from('<HHI',data,mo+i*8);return typ(c),string(n)
cm={}
for c in range(cs):
    cd=co+c*32;cdo=u32(cd+24)
    if not cdo: continue
    p=cdo;sizes=[]
    for _ in range(4):v,n=uleb(p);sizes.append(v);p+=n
    for cnt in sizes[:2]:
        idx=0
        for _ in range(cnt):d,n=uleb(p);p+=n;idx+=d;_,n=uleb(p);p+=n
    for cnt in sizes[2:]:
        idx=0
        for _ in range(cnt):
            d,n=uleb(p);p+=n;idx+=d;_,n=uleb(p);p+=n;cod,n=uleb(p);p+=n;cm[idx]=cod

def method(cls,name):
    found=[i for i in range(ms) if ident(i)==(cls,name)]
    if len(found)!=1: raise RuntimeError((cls,name,found))
    return found[0]
def units(mi):
    cod=cm[mi]; sz=u32(cod+12); return cod,list(struct.unpack_from('<'+'H'*sz,data,cod+16))
def write(mi,u):
    cod=cm[mi]; sz=u32(cod+12)
    if len(u)!=sz: raise RuntimeError('size changed')
    struct.pack_into('<'+'H'*sz,data,cod+16,*u)

BC='Ldev/codex/oneuiliveblur/BackdropCapture;'
# Upstream skips capture scheduling while the notification shade is visible,
# which freezes the backdrop at the frame captured during shade opening.
mi=method(BC,'request'); cod,u=units(mi)
if u[0x61:0x6a] != [0x0071,0xb9a0,0x0000,0x060a,0x0639,0x0005,0x0071,0xb985,0x0000]:
    raise RuntimeError('unexpected request shade gate: '+str([hex(x) for x in u[0x61:0x6a]]))
u[0x65]=0x0000
u[0x66]=0x0000
write(mi,u)

# Throttle the full-display backdrop capture to about 30 FPS instead of the
# original 16 ms minimum interval, reducing GPU/CPU cost on an always-open shade.
mi=method(BC,'scheduleIfNeeded'); cod,u=units(mi)
if u[0x12:0x14] != [0x0416,0x0010]:
    raise RuntimeError('unexpected capture interval')
u[0x13]=0x0021
write(mi,u)

data[12:32]=hashlib.sha1(data[32:]).digest()
struct.pack_into('<I',data,8,zlib.adler32(data[12:])&0xffffffff)
Path(sys.argv[2]).write_bytes(data)
print('dex sha256',hashlib.sha256(data).hexdigest())
