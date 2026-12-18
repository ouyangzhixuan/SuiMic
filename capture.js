class Capture extends AudioWorkletProcessor {
 constructor(){
  super()
  this.frame=new Float32Array(Math.round(sampleRate/100))
  this.offset=0
  this.out=this.port
  this.port.onmessage=e=>{this.offset=0;if(e.data.port)this.out=e.data.port}
 }
 process(inputs){
  const x=inputs[0]?.[0]
  if(x)for(let i=0;i<x.length;i++){
   this.frame[this.offset++]=x[i]
   if(this.offset===this.frame.length){
    this.out.postMessage(this.frame)
    this.offset=0
   }
  }
  return true
 }
}
registerProcessor('capture',Capture)
