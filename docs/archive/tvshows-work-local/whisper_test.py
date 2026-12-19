import time,sys
from faster_whisper import WhisperModel
m=sys.argv[1]; t=time.time()
model=WhisperModel(m,device="cpu",compute_type="int8",cpu_threads=8)
t1=time.time()
import wave,numpy as np; w=wave.open(sys.argv[2]); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
segs,_=model.transcribe(a,language="vi",beam_size=5,vad_filter=True,word_timestamps=True)
out=[(round(s.start,1),s.text) for s in segs]
print(m,"load",round(t1-t,1),"transcribe",round(time.time()-t1,1))
for o in out: print(o)
