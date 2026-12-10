import socket,sys,time
s=socket.socket(socket.AF_UNIX);s.connect('mon.sock');time.sleep(.3);s.recv(9999)
for c in sys.argv[1:]:
    s.send((c+'\n').encode());time.sleep(.4)
print(s.recv(99999).decode()[-300:])
