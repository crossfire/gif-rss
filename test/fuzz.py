# run in the br jail: random/malformed inner packets inside IPv6 proto 4
import socket,random,struct,sys
r=random.Random(1); n=int(sys.argv[1]); s=socket.socket(socket.AF_INET6,socket.SOCK_RAW,4); e=0
def ip(v=4,hl=5,tl=None,off=0,p=17,pl=b''):
    h=struct.pack('!BBHHHBBH4s4s',(v<<4)|hl,0,(20+len(pl)) if tl is None else tl,r.randrange(65536),off,64,p,0,bytes([198,51,100,r.randrange(1,255)]),bytes([203,0,113,9]))
    c=sum(struct.unpack('!10H',h)); c=(c&0xffff)+(c>>16); c=(c&0xffff)+(c>>16); return h[:10]+struct.pack('!H',0xffff-c)+h[12:]+pl
for i in range(n):
    k=i%10; rb=r.randbytes(r.randrange(0,60))
    d=[lambda:r.randbytes(r.randrange(0,20)),lambda:r.randbytes(r.randrange(20,1400)),lambda:ip(v=r.randrange(16),pl=rb),lambda:ip(hl=r.randrange(5),pl=rb),
       lambda:ip(hl=r.randrange(6,16),pl=rb),lambda:ip(pl=rb[:r.randrange(0,4)]),lambda:ip(p=6,pl=rb[:3]),lambda:ip(off=r.choice([0x2000,1,0x2001,0x1fff]),pl=r.randbytes(24)),
       lambda:ip(tl=r.randrange(65536),pl=rb),lambda:ip(p=r.randrange(256),pl=rb)][k]()
    try: s.sendto(d,('2001:db8::1',0))
    except OSError: e+=1
print('fuzz sent',n-e,'errors',e)
