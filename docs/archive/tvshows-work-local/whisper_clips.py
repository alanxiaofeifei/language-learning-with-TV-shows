import sys,subprocess,numpy as np
from faster_whisper import WhisperModel
model=WhisperModel("large-v3-turbo",device="cpu",compute_type="int8",cpu_threads=8)
for f in sys.argv[1:]:
    a=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',f,'-f','s16le','-ac','1','-ar','16000','-'],capture_output=True).stdout,np.int16).astype(np.float32)/32768
    segs,_=model.transcribe(a,language="vi",beam_size=5)
    print(f,'|',' '.join(s.text.strip() for s in segs))
