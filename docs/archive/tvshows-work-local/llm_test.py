import os,json,urllib.request,time
def call(url,key,model,msg):
    req=urllib.request.Request(url,data=json.dumps({"model":model,"messages":[{"role":"user","content":msg}],"temperature":0.2}).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","User-Agent":"tvshows-pipeline/0.1"})
    t=time.time()
    try:
        r=json.load(urllib.request.urlopen(req,timeout=90)); return round(time.time()-t,1), r['choices'][0]['message']['content'][:400], r.get('usage')
    except Exception as e: return 'ERR', str(e)[:200], None
msg="把下面越南语自动字幕（有识别错误）改正并翻译成简体中文，输出JSON数组[{vi,zh}]：'Ông ơi ông cứ kệ nó con gọi điện Triệu tập nó về' 'nhưng cứ có cảm giác gần cũi thế nào ấy'"
print('deepseek',call("https://api.deepseek.com/chat/completions",os.environ['DEEPSEEK_API_KEY'],"deepseek-chat",msg))
print('glm',call("https://open.bigmodel.cn/api/paas/v4/chat/completions",os.environ['GLM_API_KEY'],"glm-4-flash",msg))
