import ctypes as c
import numpy as np
from collections import deque
w=c.windll.winmm
P=c.c_void_p
D=c.c_uint32
class Format(c.Structure):
    _pack_=2
    _fields_=list(zip("tag channels rate speed align bits extra".split(),[c.c_ushort]*2+[D,D]+[c.c_ushort]*3))
class Header(c.Structure):
    _fields_=list(zip("data size done user flags loops next reserved".split(),[P,D,D,P,D,D,P,P]))
def devices():
    result={}
    for i in range(w.waveOutGetNumDevs()):
        b=c.create_string_buffer(84)
        if not w.waveOutGetDevCapsW(i,b,84):
            result[i]=c.wstring_at(c.addressof(b)+8)
    return result
def check(code):
    if code: raise RuntimeError(f'Windows 音频错误 {code}')
class Player:
    def __init__(self,index,rate,target=140):
        self.h=P()
        self.q=deque()
        self.rate=rate
        self.target=target
        self.queued=self.gaps=self.dropped=0
        self.running=False
        self.trend=self.frac=0.0
        self.tail=None
        fmt=Format(1,1,rate,rate*2,2,16,0)
        check(w.waveOutOpen(c.byref(self.h),index,c.byref(fmt),0,0,0))
    def reset(self):
        check(w.waveOutReset(self.h))
        for hdr,buf in self.q:
            check(w.waveOutUnprepareHeader(self.h,c.byref(hdr),c.sizeof(hdr)))
        self.q.clear()
        self.queued=0
        self.running=False
    def pace(self,data):
        # Low-pass queue error so a single delayed packet does not change pitch.
        x=np.frombuffer(data,dtype='<i2')
        n=len(x)
        if not self.running:
            self.tail=int(x[-1])
            self.trend=self.frac=0.
            return data
        error=self.target-(self.queued+n)*1000/self.rate
        self.trend+=min(1,n/self.rate)*(error-self.trend)
        adjust=min(.009,max(-.009,self.trend/9000)) if abs(self.trend)>12 else 0
        self.frac+=n*adjust
        delta=round(self.frac)
        self.frac-=delta
        tail=self.tail
        self.tail=int(x[-1])
        if not delta or n<32: return data
        # Interpolate including previous boundary, without dropping complete frames.
        return np.interp(np.arange(1,n+delta+1)*n/(n+delta),np.arange(n+1),
                         np.concatenate(([tail],x))).astype('<i2').tobytes()
    def play(self,data):
        while self.q and self.q[0][0].flags&1:
            check(w.waveOutUnprepareHeader(self.h,c.byref(self.q[0][0]),c.sizeof(Header)))
            self.queued-=self.q.popleft()[0].size//2
        if not self.q:
            if self.running:
                self.gaps+=1
                self.target=min(900,self.target+100)
            self.running=False
            check(w.waveOutPause(self.h))
        if self.queued>self.rate*4:
            raise RuntimeError('播放积压超过 4 秒，已停止连接')
        data=self.pace(data)
        buf=c.create_string_buffer(data)
        hdr=Header(c.addressof(buf),len(data))
        check(w.waveOutPrepareHeader(self.h,c.byref(hdr),c.sizeof(hdr)))
        self.q.append((hdr,buf))
        check(w.waveOutWrite(self.h,c.byref(hdr),c.sizeof(hdr)))
        self.queued+=len(data)//2
        if not self.running and self.queued*1000>=self.rate*self.target:
            check(w.waveOutRestart(self.h))
            self.running=True
    def close(self):
        w.waveOutReset(self.h)
        for hdr,buf in self.q:
            w.waveOutUnprepareHeader(self.h,c.byref(hdr),c.sizeof(hdr))
        w.waveOutClose(self.h)
