# TCP: "D n seed" -> n deterministic bytes; "U n" -> receive n, reply sha256.  UDP: count,size request -> numbered datagrams
import socket,threading,hashlib,random,struct,time,sys
def h(c):
    f=c.makefile('rwb'); q=f.readline().split()
    if q[0]==b'D':
        n=int(q[1]); b=random.Random(int(q[2])).randbytes(1<<20)
        while n>0: k=min(n,1<<20); c.sendall(b[:k]); n-=k
    else:
        n=int(q[1]); s=hashlib.sha256()
        while n>0:
            d=f.read(min(n,1<<20)); 
            if not d: break
            s.update(d); n-=len(d)
        c.sendall(s.digest())
    c.close()
def t():
    s=socket.create_server(('0.0.0.0',7000),backlog=512)
    while 1: threading.Thread(target=h,args=(s.accept()[0],),daemon=True).start()
def u(a):
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,1<<20); s.bind((a,7001))
    def one(n,sz,p):
        for i in range(n):
            try: s.sendto(struct.pack('!I',i)+bytes(sz-4),p)
            except OSError: pass
            if sz!=1001 and i%8==7: time.sleep(0.0006)
    while 1:
        d,p=s.recvfrom(64); n,sz=struct.unpack('!II',d); threading.Thread(target=one,args=(n,sz,p),daemon=True).start()
for i in range(1,5): threading.Thread(target=u,args=('198.51.100.%d'%i,),daemon=True).start()
t()
