import socket,threading,hashlib,random,struct,sys,time
bad=[];lk=threading.Lock();N=int(sys.argv[2]); mode=sys.argv[1]; SZ=int(sys.argv[3])
stats=dict(rx=0,exp=0,reord=0)
def tcp(i):
    try:
        ip='198.51.100.%d'%(i%4+1); s=socket.create_connection((ip,7000),timeout=40)
        if i%2:
            s.sendall(b'D %d %d\n'%(SZ,i)); b=random.Random(i).randbytes(1<<20); got=0
            while got<SZ:
                d=s.recv(1<<18)
                if not d: break
                o=got%(1<<20); k=0
                while k<len(d):
                    m=min(len(d)-k,(1<<20)-o)
                    if d[k:k+m]!=b[o:o+m]: raise Exception('corrupt')
                    k+=m;o=0
                got+=len(d)
            if got!=SZ: raise Exception('short %d'%got)
        else:
            b=random.Random(i).randbytes(1<<20); x=hashlib.sha256(); s.sendall(b'U %d\n'%SZ); n=SZ
            while n>0: k=min(n,1<<20); s.sendall(b[:k]); x.update(b[:k]); n-=k
            r=b''
            while len(r)<32:
                d=s.recv(32)
                if not d: break
                r+=d
            if r!=x.digest(): raise Exception('hash')
    except Exception as e:
        with lk: bad.append((i,repr(e)))
def udp(i):
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,1<<21); s.settimeout(2)
    n=3000 if SZ<2000 else 600
    s.sendto(struct.pack('!II',n,SZ),('198.51.100.%d'%(i%4+1),7001)); last=-1;c=r=0
    try:
        while c<n:
            d=s.recv(65535); q=struct.unpack('!I',d[:4])[0]
            if len(d)!=SZ: raise ValueError('size')
            if q<last: r+=1
            last=max(last,q); c+=1
    except socket.timeout: pass
    except Exception as e: bad.append((i,repr(e)))
    with lk: stats['rx']+=c;stats['exp']+=n;stats['reord']+=r
t0=time.time(); T=[threading.Thread(target=tcp if mode=='tcp' else udp,args=(i,)) for i in range(N)]
[x.start() for x in T];[x.join() for x in T]
print(mode,'flows',N,'size',SZ,'ok',N-len(bad),'%.1fs'%(time.time()-t0),stats if mode=='udp' else '%.2f Gbps'%(N*SZ*8/1e9/(time.time()-t0)),bad[:3])
sys.exit(bool(bad or stats['reord'] or (mode=='udp' and stats['rx']<stats['exp']//10)))
