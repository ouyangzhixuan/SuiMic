import struct,time,asyncio, datetime as dt, ipaddress, socket, ssl, secrets, tempfile, webbrowser, sys, json
from pathlib import Path
from aiohttp import web, WSMsgType
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
import cv2
from audio_win import Player,devices
root=Path(__file__).resolve().parent
def tls(ip):
    k=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'Pocket Mic')])
    now=dt.datetime.now(dt.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(minutes=10))
        .not_valid_after(now+dt.timedelta(days=7)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]),False)
        .sign(k,hashes.SHA256()))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.NamedTemporaryFile(dir=root,suffix='.pem',delete_on_close=False) as tmp:
        f=Path(tmp.name)
        tmp.write(cert.public_bytes(ser.Encoding.PEM)+k.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
        tmp.close()
        ctx.load_cert_chain(f)
    return ctx,cert.fingerprint(hashes.SHA256()).hex(':').upper()
def choose():
    ips=[s for s in socket.gethostbyname_ex(socket.gethostname())[2] if ipaddress.ip_address(s).is_private and not s.startswith(('127.','169.254.','198.18.','198.19.'))]
    if len(ips)==1: return ips[0]
    return str(ipaddress.IPv4Address(input(f'请输入电脑的 WLAN IPv4 地址 {ips} > ').strip()))
async def main():
    ip=choose()
    ctx,fp=tls(ip)
    token=secrets.token_urlsafe(20)
    origin='https://'+ip+':8743'
    link=origin+'/#'+token
    qr=cv2.QRCodeEncoder_create().encode(link)
    qr=cv2.copyMakeBorder(qr,3,3,3,3,cv2.BORDER_CONSTANT,value=255)
    png=cv2.imencode('.png',cv2.resize(qr,None,fx=9,fy=9,interpolation=cv2.INTER_NEAREST))[1].tobytes()
    dev=devices()
    default=next((i for key in ('cable input','steam streaming microphone') for i,n in dev.items() if key in n.lower()),-1)
    state=dict(device=default,status='等待手机连接',level=0,delay=460,gaps=0,dropped=0,target=460,frames=0,missing=0,longest=0,detail="")
    active=None
    async def page(req):
        return web.Response(text=(root/('phone.html' if req.secure else 'desk.html')).read_text('utf-8-sig'),content_type='text/html',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    async def stream(req):
        nonlocal active
        if req.headers.get('Origin')!=origin: raise web.HTTPForbidden()
        ws=web.WebSocketResponse(compress=False,max_msg_size=8192,heartbeat=8)
        await ws.prepare(req)
        player=None
        try:
            hello=await asyncio.wait_for(ws.receive_json(),5)
            if not secrets.compare_digest(hello['key'],token): return await reject(ws,'二维码已失效，请重新扫码')
            if active is not None: return await reject(ws,'已有手机连接')
            rate=int(hello['rate'])
            if not 8000<=rate<=96000: return await reject(ws,'不支持此采样率')
            if state['device'] not in dev: return await reject(ws,'请先在电脑选择输出设备')
            active=ws
            player=Player(state['device'],rate,state['delay'])
            state.update(gaps=0,dropped=0,target=state['delay'],frames=0,missing=0,longest=0,detail='')
            if hello.get('version')!=4: return await reject(ws,'请关闭旧页面并重新扫码')
            expected=0
            prev=None
            muted=False
            state.update(status='已连接 · '+str(rate)+' Hz')
            await ws.send_str('ok')
            async for msg in ws:
                if msg.type==WSMsgType.BINARY and len(msg.data)%2==0 and msg.data:
                    if muted: continue
                    data=msg.data
                    if len(data)<=8: continue
                    sent,seq=struct.unpack_from('<II',data)
                    if seq<expected: continue
                    state['missing']+=seq-expected
                    expected=seq+1
                    data=data[8:]
                    now=time.monotonic_ns()//1000000
                    if prev:
                        dt=(sent-prev[0])%2**32
                        gap=now-prev[1]
                        state['longest']=max(state['longest'],gap)
                    prev=(sent,now)
                    before=player.gaps
                    player.play(data)
                    if before!=player.gaps:
                        state['detail']=f'上次断流前，手机发送间隔 {dt} ms，电脑接收间隔 {gap} ms'
                    state['frames']+=1
                    state.update(gaps=player.gaps,dropped=player.dropped,target=player.target)
                    state['level']=min(100,max(abs(v) for v in memoryview(data).cast('h')[::5])//100)
                elif msg.type==WSMsgType.TEXT:
                    if msg.data not in ('mute','live'): continue
                    muted=msg.data=='mute'
                    if muted: player.reset(); prev=None
                    state['status']='已静音' if msg.data=='mute' else '正在传音'
                    state['level']=0
        except RuntimeError as e:
            await reject(ws,str(e)+'，请尝试其他设备')
        except (TimeoutError,ValueError,TypeError,KeyError,ConnectionError): pass
        finally:
            if player: player.close()
            if active is ws:
                active=None
                state.update(status='等待手机连接',level=0)
        return ws
    async def reject(ws,msg):
        await ws.send_str(msg)
        await ws.close()
        return ws
    async def panel(req):
        if req.host!='127.0.0.1:8744': raise web.HTTPForbidden()
        if req.path=='/qr': return web.Response(body=png,content_type='image/png')
        if req.method=='POST':
            if req.headers.get('Origin')!='http://127.0.0.1:8744': raise web.HTTPForbidden()
            value=await req.text()
            if value.startswith('delay='):
                delay=int(value[6:])
                if delay not in (140,240,460,650): raise web.HTTPBadRequest()
                state.update(delay=delay,target=delay)
                i=-1
            else: i=int(value)
            if active is not None: await active.close()
            if i in dev: state['device']=i
        return web.json_response(dict(**state,devices=dev,link=link,fp=fp),headers={'Cache-Control':'no-store'})
    async def capture(req):
        return web.Response(text=(root/('sender.js' if req.path=='/sender.js' else 'capture.js')).read_text('utf8'),content_type='application/javascript',headers={'Cache-Control':'no-store'})
    phone=web.Application()
    phone.add_routes([web.get('/',page),web.get('/audio',stream),web.get('/capture.js',capture),web.get('/sender.js',capture)])
    desk=web.Application()
    desk.add_routes([web.get('/',page),web.get('/qr',panel),web.get('/state',panel),web.post('/state',panel)])
    runners=[]
    try:
        for app,host,port,context in [(phone,ip,8743,ctx),(desk,'127.0.0.1',8744,None)]:
            r=web.AppRunner(app,access_log=None)
            runners.append(r)
            await r.setup()
            await web.TCPSite(r,host,port,ssl_context=context).start()
        print('电脑控制台 http://127.0.0.1:8744\n手机地址',link,'\n关闭本窗口即可退出。',flush=True)
        if '--test' not in sys.argv: webbrowser.open('http://127.0.0.1:8744')
        await asyncio.Event().wait()
    finally:
        if active is not None: await active.close()
        for r in runners: await r.cleanup()
if __name__=='__main__':
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
