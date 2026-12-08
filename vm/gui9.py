# gui.py CMD... : click:X,Y dbl:X,Y key:a-b type:text wait:S shot:NAME  (screen pixels, QMP on qmp.sock)
import socket,sys,time,json
s=socket.socket(socket.AF_UNIX);s.connect('qmp.sock');f=s.makefile('rw')
def q(c,**a):
    f.write(json.dumps({"execute":c,"arguments":a})+"\n");f.flush()
    while True:
        r=json.loads(f.readline())
        if 'return' in r or 'error' in r:
            if 'error' in r: print(r)
            return r
f.readline();q('qmp_capabilities')
W,H=1280,800
def ev(*e): q('input-send-event',events=list(e))
def click(x,y):
    ev(*[{"type":"abs","data":{"axis":a,"value":int(v*32767/m)}} for a,v,m in(("x",x,W),("y",y,H))]);time.sleep(.25)
    for d in(True,False): ev({"type":"btn","data":{"down":d,"button":"left"}});time.sleep(.06)
M={' ':'spc','-':'minus','.':'dot','/':'slash'}
def key(k): q('human-monitor-command',**{'command-line':'sendkey '+k});time.sleep(.12)
for a in sys.argv[1:]:
    c,_,v=a.partition(':')
    if c in('click','dbl'):
        x,y=map(int,v.split(','));click(x,y)
        if c=='dbl':
            time.sleep(.04)
            for d in(True,False): ev({"type":"btn","data":{"down":d,"button":"left"}});time.sleep(.04)
    elif c=='rclick':
        x,y=map(int,v.split(','));ev(*[{'type':'abs','data':{'axis':a,'value':int(p*32767/m)}} for a,p,m in(('x',x,W),('y',y,H))]);time.sleep(.25)
        for d in(True,False): ev({'type':'btn','data':{'down':d,'button':'right'}});time.sleep(.06)
    elif c=='key': key(v)
    elif c=='type':
        for ch in v: key(M.get(ch) or ('shift-'+ch.lower() if ch.isupper() else ch))
    elif c=='wait': time.sleep(float(v))
    elif c=='shot':
        q('screendump',filename=v+'.ppm');time.sleep(.4)
        import subprocess;subprocess.run(['convert',v+'.ppm',v+'.png'],check=False)
