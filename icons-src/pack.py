# Extracts the icon packs of IN_DIR, keeps only theme folders, hardlinks identical files, writes OUT.tar.xz
import hashlib,os,re,stat,sys,tarfile,zipfile,collections,subprocess,shutil
src,out,w=sys.argv[1:]
os.makedirs(w)
stats=collections.Counter(); skipped=[]
for p in sorted(os.listdir(src)):
    f=os.path.join(src,p); ent=[]
    if p.endswith('.zip'):
        z=zipfile.ZipFile(f)
        for i in z.infolist():
            if i.is_dir(): continue
            ln=stat.S_ISLNK(i.external_attr>>16)
            ent.append((i.filename,z.read(i).decode() if ln else None,(lambda i=i:z.read(i))))
    else:
        t=tarfile.open(f); data={}
        for m in t:
            if m.issym(): ent.append((m.name,m.linkname,None))
            elif m.isreg(): data[m.name]=t.extractfile(m).read(); ent.append((m.name,None,(lambda n=m.name:data[n])))
            elif m.islnk(): ent.append((m.name,None,(lambda n=m.linkname:data[n])))
    ent=[(n[2:] if n.startswith('./') else n,l,g) for n,l,g in ent]
    roots={n.rsplit('/',1)[0]:n for n,l,g in ent if n.endswith('/index.theme')}
    top=[r for r in roots if not any(r.startswith(q+'/') for q in roots)]
    for n,l,g in ent:
        r=next((r for r in top if n.startswith(r+'/')),None)
        if not r: continue
        name=re.sub(r'-icon-theme-[\d.]+$','',r.rsplit('/',1)[-1])
        rel=n[len(r)+1:]
        if '..' in rel.split('/') or rel.startswith('/') or ('/' not in rel and rel.endswith(('.sh','.py'))) or '/.git' in '/'+rel: skipped.append(n); continue
        d=os.path.join(w,name,rel)
        if l is not None:
            # links must stay inside the icons folder
            if l.startswith('/') or os.path.normpath(os.path.join(name,os.path.dirname(rel),l)).startswith('..'): skipped.append(n+' -> '+l); continue
        os.makedirs(os.path.dirname(d),exist_ok=True)
        if os.path.lexists(d): skipped.append('dup '+n); continue
        if l is not None: os.symlink(l,d)
        else:
            with open(d,'wb') as o: o.write(g())
    print(p,[re.sub(r'.*/','',r) for r in top][:4],len(top),flush=True)
# broken links are useless to the icon theme
br=0
for dp,ds,fs in os.walk(w):
    for x in fs+ds:
        q=os.path.join(dp,x)
        if os.path.islink(q) and not os.path.exists(q): os.unlink(q); br+=1
seen={}; n=u=0
for dp,ds,fs in os.walk(w):
    for x in sorted(fs)+[d for d in ds if os.path.islink(os.path.join(dp,d))]:
        q=os.path.join(dp,x); n+=1
        k=('l',os.readlink(q)) if os.path.islink(q) else ('f',hashlib.sha256(open(q,'rb').read()).hexdigest())
        # ext3 (live image) allows 32000 links per file
        if k in seen and os.stat(seen[k],follow_symlinks=False).st_nlink<30000:
            os.unlink(q); os.link(seen[k],q,follow_symlinks=False)
        else:
            seen[k]=q; u+=1
print('entries',n,'unique',u,'broken links removed',br,'dirs',sum(len(d) for _,d,_ in os.walk(w)))
print('skipped',len(skipped),skipped[:12])
T=sorted(os.listdir(w)); print(len(T),'themes',T)
for t in T:
    s=open(os.path.join(w,t,'index.theme'),errors='replace').read()
    m=re.search(r'^Inherits\s*=(.*)',s,re.M); print(t,'<-',m and m[1].strip())
subprocess.run(['du','-sm',w]); subprocess.run(['du','-sm','--apparent-size',w])
subprocess.run(f"chmod -R u=rwX,go=rX {w} && tar -C {w} --sort=name --owner=0 --group=0 --mtime=@0 -cf - . | XZ_OPT='-T6 -6' xz > {out}.part && mv {out}.part {out}",shell=True,check=True)
