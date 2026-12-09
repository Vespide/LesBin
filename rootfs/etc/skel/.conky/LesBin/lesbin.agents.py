#!/usr/bin/env python3
# Tous les agents IA de la machine pour lesbin.agents.conf. Lecture seule, aucun accès réseau.
# N'affiche que titres de session, descriptions d'étapes et noms de fichiers.
# Les journaux sont lus de façon incrémentale (cache dans XDG_RUNTIME_DIR).
import glob, json, os, pickle, re, sys, time, unicodedata
from datetime import datetime
WMIN, WMAX, WSTEP = 32, 56, 4      # largeur en caractères : mini, maxi, pas d'agrandissement
MAXLINES = int((sys.argv[1:] or [88])[0])  # au-delà le panneau toucherait le widget disques
STEPS = 5                          # étapes affichées par agent quand il y a la place
SILENT = 900                       # sous-agent sans écriture depuis 15 min : signalé
FMT = 2                            # à changer si la structure du cache change
LOGO = '${goto 68}'
LOGOCH = 11                        # largeur du logo en caractères
HOME = os.path.expanduser('~/.claude')
RUN = os.environ.get('XDG_RUNTIME_DIR')
TCK = os.sysconf('SC_CLK_TCK')
OTHERS = {'codex': 'Codex', 'gemini': 'Gemini', 'opencode': 'OpenCode', 'aider': 'Aider',
          'goose': 'Goose', 'crush': 'Crush', 'qwen': 'Qwen', 'cursor-agent': 'Cursor',
          'copilot': 'Copilot', 'amp': 'Amp', 'droid': 'Droid', 'kimi': 'Kimi',
          'openhands': 'OpenHands', 'claude': 'Claude'}
NOTIF = re.compile(r'<task-id>([^<]+)</task-id>(?:.*?<tool-use-id>([^<]+)</tool-use-id>)?.*?<status>', re.S)

def clean(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    return ' '.join(s.split()).translate(str.maketrans('', '', '$#{}\\'))  # actifs dans conky

def cut(s, n): return s if len(s) <= n else s[:max(0, n - 1)] + '~'

def ts(x):
    try: return datetime.fromisoformat(x.replace('Z', '+00:00')).timestamp()
    except (ValueError, AttributeError): return 0

def dur(s):
    s = max(0, int(s))
    return '%dh%02d' % (s // 3600, s % 3600 // 60) if s >= 3600 else '%dm%02ds' % (s // 60, s % 60)

def model_name(m):                     # claude-opus-5-5 -> Opus 5.5
    k = re.match(r'claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-|\[|$)', m)
    return k[1].capitalize() + ' ' + '.'.join(x for x in k.groups()[1:] if x) if k else m

def save(name, data):
    try:
        f = os.path.join(RUN, name)
        with open(f + '.t', 'wb') as h: h.write(data)
        os.replace(f + '.t', f)
    except (OSError, TypeError): pass

def load():
    try:
        with open(os.path.join(RUN, 'lesbin.agents.cache'), 'rb') as h: c = pickle.load(h)
        if c.get('fmt') == FMT: return c
    except Exception: pass
    return {'fmt': FMT, 'logs': {}, 'cpu': {}}

# ---- journaux ---------------------------------------------------------------
def fresh():
    return dict(off=0, title='', model='', start=0, last=0, ctx=0, steps=[], nstep=0, nok=0, err=0,
                tasks={}, tid=0, ended=False, bg={}, fin={}, seen=set())

def feed(s, e, side):
    t = ts(e.get('timestamp'))
    if e.get('type') == 'ai-title': s['title'] = e.get('aiTitle', ''); return
    if e.get('type') == 'queue-operation':
        notif(s, e.get('content'), t); return
    m = e.get('message')
    if not isinstance(m, dict) or (e.get('isSidechain') and not side): return
    c = m.get('content')
    if t: s['last'] = t; s['start'] = s['start'] or t
    if e.get('type') == 'user':
        s['ended'] = False
        if isinstance(c, str):
            if '<task-notification>' in c: notif(s, c, t)
            elif not e.get('isMeta') and not side:
                s.update(start=t, steps=[], nstep=0, nok=0, err=0)
                s['seen'] = set()
    elif e.get('type') == 'assistant':
        s['ended'] = m.get('stop_reason') in ('end_turn', 'stop_sequence')
        u = m.get('usage')
        if u:
            if m.get('model', '<')[0] != '<': s['model'] = m['model']
            s['ctx'] = sum(u.get(k) or 0 for k in
                           ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))
    for b in c if isinstance(c, list) else []:
        if b.get('type') == 'tool_use' and b.get('id') not in s['seen']:
            s['seen'].add(b['id'])
            i, n = b.get('input') or {}, b.get('name', '?')
            lab = i.get('description') or (n + ' ' + os.path.basename(i['file_path']) if i.get('file_path') else n)
            s['steps'] = (s['steps'] + [[b['id'], clean(lab), None]])[-40:]
            s['nstep'] += 1
            if n == 'TodoWrite': s['tasks'] = {str(k): x.get('status') for k, x in enumerate(i.get('todos', []))}
            elif n == 'TaskCreate': s['tid'] += 1; s['tasks'][str(s['tid'])] = 'pending'
            elif n == 'TaskUpdate' and str(i.get('taskId')) in s['tasks'] and i.get('status'):
                s['tasks'][str(i['taskId'])] = i['status']
            elif n == 'TaskStop' and i.get('task_id'): s['fin'][i['task_id']] = t
        elif b.get('type') == 'tool_result':
            r = e.get('toolUseResult')
            r = r if isinstance(r, dict) else {}
            if r.get('backgroundTaskId'): s['bg'][r['backgroundTaskId']] = t
            if r.get('status') != 'async_launched': s['fin'][b['tool_use_id']] = t
            for x in s['steps']:
                if x[0] == b['tool_use_id'] and x[2] is None:
                    x[2] = bool(b.get('is_error')); s['nok'] += 1; s['err'] += x[2]

def notif(s, c, t):
    for m in NOTIF.finditer(c if isinstance(c, str) else ''):
        for k in m.groups():
            if k: s['fin'].setdefault(k, t)

def read(cache, path, side=False):
    s = cache['logs'].get(path)
    size = os.path.getsize(path)
    if s is None or size < s['off']: s = fresh()
    if size > s['off']:
        with open(path, 'rb') as f:
            f.seek(s['off']); data = f.read()
        data = data[:data.rfind(b'\n') + 1]        # ligne en cours d'écriture : au prochain passage
        s['off'] += len(data)
        for l in data.splitlines():
            if b'"message"' in l or b'"ai-title"' in l or b'<task-notification>' in l:
                try: feed(s, json.loads(l), side)
                except (ValueError, KeyError, TypeError): pass
    cache['used'][path] = s
    return s

# ---- processus ----------------------------------------------------------------
def stat(pid):                         # (ppid, ticks cpu, ticks de départ)
    with open('/proc/%s/stat' % pid) as f: p = f.read().rsplit(')', 1)[1].split()
    return int(p[1]), int(p[11]) + int(p[12]), p[19]

def sessions():
    for f in glob.glob(HOME + '/sessions/*.json'):
        try:
            with open(f) as h: d = json.load(h)
            if d.get('procStart') in (None, stat(d['pid'])[2]): yield d   # pid réutilisé : ignoré
        except (OSError, ValueError, KeyError, IndexError): pass

def foreign(cache, known):             # autres IA en ligne de commande, tous utilisateurs
    up = float(open('/proc/uptime').read().split()[0])
    par, hit = {}, {}
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            par[int(pid)], cpu, start = stat(pid)
            with open('/proc/%s/cmdline' % pid, 'rb') as f: a = f.read(4096).decode('utf8', 'ignore').split('\0')
            uid = os.stat('/proc/' + pid).st_uid
        except (OSError, IndexError, ValueError): continue
        n = os.path.basename(a[0])
        if re.match(r'(node|bun|deno|python[\d.]*)$', n) and len(a) > 1:
            n = re.sub(r'\.(js|mjs|cjs|py)$', '', os.path.basename(a[1]))
        if n in OTHERS: hit[int(pid)] = (n, cpu, start, uid)
    out, cpus = [], {}
    for pid, (n, cpu, start, uid) in sorted(hit.items()):
        p = pid
        while p and not (p in known or (p != pid and p in hit)): p = par.get(p, 0)
        if p: continue                 # déjà compté via sa session ou son processus parent
        cpus[pid] = cpu
        busy = cpu - cache['cpu'].get(pid, cpu) >= 4      # au moins 40 ms de calcul depuis le dernier passage
        out.append((OTHERS[n], pid, uid, busy, up - int(start) / TCK))
    cache['cpu'] = cpus
    return out

# ---- modèle ---------------------------------------------------------------------
def subagents(cache, path, d, parent):
    logs = []
    root = path[:-6] + '/subagents'
    born = (d.get('startedAt') or 0) / 1000
    for f in glob.glob(glob.escape(root) + '/**/agent-*.jsonl', recursive=True):
        try:
            mt = os.path.getmtime(f)
            if mt < born: continue
            meta = {}
            try:
                with open(f[:-6] + '.meta.json') as h: meta = json.load(h)
                if meta.get('finished'): meta['fin'] = os.path.getmtime(f[:-6] + '.meta.json')
            except (OSError, ValueError): pass
            logs.append((os.path.basename(f)[6:-6], meta, read(cache, f, True), mt))
        except OSError: pass
    fin = {}
    for s in [parent] + [x[2] for x in logs]: fin.update(s['fin'])
    run, off = [], {}
    for aid, meta, s, mt in logs:
        f = max(fin.get(aid, 0), fin.get(meta.get('toolUseId'), 0), meta.get('fin', 0))
        if s['ended'] or (f and s['last'] <= f + 5): off[aid] = (aid, meta, s, mt)
        else: run.append((aid, meta, s, mt))
    for x in run:                      # parent en pause tant qu'un descendant travaille (run grandit)
        q = off.pop(x[1].get('parentAgentId'), None)
        if q: run.append((q[0], dict(q[1], hold=True), q[2], q[3]))
    run.sort(key=lambda x: x[2]['start'])
    return run, len(off)

def build(cache):
    now, A = time.time(), []
    live = sorted(sessions(), key=lambda d: d.get('startedAt', 0))
    for d in live:
        p = glob.glob(HOME + '/projects/*/' + glob.escape(d.get('sessionId', '-')) + '.jsonl')
        s = read(cache, p[0]) if p else fresh()
        run, over = subagents(cache, p[0], d, s) if p else ([], 0)
        st = d.get('status')
        k = 'run' if st == 'busy' else 'wait' if st not in ('idle', None) else 'idle'
        born = (d.get('startedAt') or 0) / 1000
        nbg = sum(1 for b, t in s['bg'].items() if b not in s['fin'] and t >= born)
        A.append(dict(lvl=0, st=k, name=clean(s['title'] or d.get('name') or 'session'), model=model_name(s['model'] or '?'),
                      s=s, sec=(now if k == 'run' else s['last']) - s['start'] if s['start'] else 0,
                      over=over, bg=nbg, nsub=len(run), cwd=clean(os.path.basename(d.get('cwd', '')))))
        ids = {x[0]: x for x in run}
        def depth(x):
            n, q = 1, x[1].get('parentAgentId')
            while q in ids and n < 4: n, q = n + 1, ids[q][1].get('parentAgentId')
            return n
        def walk(q):                   # enfants juste sous leur parent
            for x in run:
                pa = x[1].get('parentAgentId')
                if (pa if pa in ids and pa != x[0] else None) == q:
                    quiet = now - x[3] > SILENT
                    A.append(dict(lvl=depth(x), st='hold' if x[1].get('hold') else 'quiet' if quiet else 'run',
                                  name=clean(x[1].get('agentType') or 'agent'),
                                  desc=clean(x[1].get('description') or ''), model=model_name(x[2]['model'] or '?'),
                                  s=x[2], sec=now - x[2]['start'] if x[2]['start'] else 0))
                    walk(x[0])
        walk(None)
    for n, pid, uid, busy, sec in foreign(cache, {d['pid'] for d in live}):
        try:
            import pwd; u = pwd.getpwuid(uid).pw_name
        except KeyError: u = str(uid)
        A.append(dict(lvl=0, st='run' if busy else 'idle', name=n, ext='pid %d  %s' % (pid, clean(u)), sec=sec))
    return A

# ---- affichage -------------------------------------------------------------------
ST = {'run': ('4', 'RUNNING'), 'wait': ('2', 'NEEDS YOU'), 'idle': ('3', 'IDLE'), 'quiet': ('3', 'SILENT'), 'hold': ('3', 'WAITING')}

def rows(A, k, full):                  # ligne = (couleur+texte à gauche, à droite)
    R = []
    for a in A:
        col, word = ST[a['st']]
        ind = '  ' * max(0, a['lvl'] - 1)
        t = dur(a['sec'])
        if a['lvl'] == 0:
            R.append(([(col, '* '), ('1', a['name'])], '' if full else t))
            if full: R.append(([(col, '  ' + word)], t))
            if a.get('ext'):
                if full: R.append(([('3', '  ' + a['ext'])], ''))
                continue
            s = a['s']
            if full:
                R.append(([('3', '  '), ('1', a['model']), ('3', '  ' + a['cwd'])], 'Ctx: %dk' % (s['ctx'] // 1000)))
                R.append(([('0', '  Steps: %d/%d' % (s['nok'], s['nstep']))], 'Err: %d' % s['err']))
                T = [v for v in s['tasks'].values() if v != 'deleted']
                if T and any(v != 'completed' for v in T):
                    n = sum(v == 'completed' for v in T)
                    R.append(([('2', '  Tasks: %d/%d (%d%%)' % (n, len(T), 100 * n // len(T)))], ''))
                x = [w for w in ('subagents: %d' % a['nsub'] if a['nsub'] else '', 'done: %d' % a['over'] if a['over'] else '',
                                 'bg: %d' % a['bg'] if a['bg'] else '') if w]
                if x: R.append(([('2', '  ' + '  '.join(x))], ''))
            pre, n = '  ', k if a['st'] != 'idle' else min(k, 1)
        else:
            s = a['s']
            R.append(([(col, ' ' + ind + '|_ '), ('2', a['name']), ('0', ' ' + a['desc'] if a['desc'] else '')], t))
            if full:
                R.append(([('3', '    ' + ind + a['model'] + '  %d/%d' % (s['nok'], s['nstep']) +
                            {'quiet': '  silent', 'hold': '  waits for child'}.get(a['st'], ''))], 'Ctx: %dk' % (s['ctx'] // 1000)))
            pre, n = '    ' + ind, min(k, 2)
        for _, lab, r in s['steps'][-n:] if n else []:
            on = r is None and a['st'] == 'run'
            R.append(([('4' if on else '2' if r else '3', pre + ('>' if on else '-' if r is None else 'x' if r else '+') + ' '),
                       ('4' if on else '3', lab)], ''))
    return R

def size(r): return sum(len(x) for _, x in r[0]) + (1 + len(r[1]) if r[1] else 0)

def emit(A):
    live = sum(a['st'] == 'run' for a in A)
    wait = sum(a['st'] == 'wait' for a in A)
    head = [([('0', 'LesBin 0.14 '), ('4' if live else '3', '%d active' % live)]
             + ([('2', '  %d waiting' % wait)] if wait else []), '%d agent%s' % (len(A), 's' * (len(A) > 1)))]
    for k, full in [(n, True) for n in range(STEPS, -1, -1)] + [(1, False), (0, False)]:
        R = head + rows(A, k, full)    # on réduit le détail avant de cacher un agent
        if len(R) <= MAXLINES: break
    if len(R) > MAXLINES:
        R = R[:MAXLINES - 1] + [([('2', '... +%d agents' % (len(R) - MAXLINES + 1))], '')]
    need = max(map(size, R))
    W = min(WMAX, max(WMIN, -(-need // WSTEP) * WSTEP))
    for n, (left, right) in enumerate(R):
        room, o = W - (len(right) + 1 if right else 0), ''
        for c, x in left:
            x = cut(x, room); room -= len(x)
            o += '${color%s}%s' % (c, x)
        # complété à W pour que la fenêtre prenne exactement la largeur voulue
        # conky oublie le ${goto} en mesurant la fenêtre : la 1re ligne réserve la place du logo
        print(LOGO + o + (' ' * (room + 1) + '${color1}' + right if right else ' ' * room) + ' ' * (LOGOCH if n == 0 else 0))

def main():
    cache = load(); cache['used'] = {}
    A = build(cache)
    cache['logs'] = cache.pop('used')
    save('lesbin.agents.cache', pickle.dumps(cache))
    save('lesbin.agents.state', b'busy' if any(a['st'] == 'run' for a in A) else b'idle')
    if A: emit(A)
    else: print(LOGO + '${color3}LesBin 0.14 : no agent')

if __name__ == '__main__':
    try: main()
    except Exception as e: print(LOGO + '${color3}LesBin 0.14 : cannot read (%s)' % type(e).__name__)
