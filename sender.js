let socket,rate,gain,muted=false,seq=0,last=0
function send(x){
 if(muted||socket.readyState!==1)return
 if(socket.bufferedAmount>rate*8){
  postMessage({reply:'发送积压超过 4 秒，连接已停止。请检查网络。'})
  socket.close()
  return
 }
 const buf=new ArrayBuffer(8+x.length*2),hdr=new DataView(buf),pcm=new Int16Array(buf,8)
 hdr.setUint32(0,Math.floor(performance.now()),true)
 hdr.setUint32(4,seq++,true)
 let peak=0
 for(let i=0;i<x.length;i++){pcm[i]=Math.max(-32768,Math.min(32767,x[i]*32767*gain));peak=Math.max(peak,Math.abs(pcm[i]))}
 socket.send(buf)
 if(performance.now()-last>95){last=performance.now();postMessage({peak,seq})}
}
let input
onmessage=({data:d})=>{
 if(d.url){
  rate=d.rate;gain=d.gain
  socket=new WebSocket(d.url)
  socket.onopen=()=>socket.send(JSON.stringify({key:d.key,rate,version:4}))
  socket.onmessage=e=>postMessage({reply:e.data})
  socket.onclose=()=>postMessage({reply:'连接中断，请检查电脑接收端和 Wi-Fi。'})
 }else if(d.port){
  input=d.port;input.onmessage=e=>send(e.data)
 }else if(d.samples)send(d.samples)
 else if('gain' in d)gain=d.gain
 else if('muted' in d){
  muted=d.muted
  if(socket.readyState===1)socket.send(muted?'mute':'live')
 }
}
