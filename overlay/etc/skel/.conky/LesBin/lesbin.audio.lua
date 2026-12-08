-- GGAudioViz : spectre à bandes LED rebondissantes (dessin cairo, analyse dans GGAudioViz.py)
require 'cairo'
pcall(require, 'cairo_xlib')

-- ===== Réglages =====
local BARS    = 32      -- nombre de bandes
local GAP     = 4       -- espace entre bandes (px)
local SEG_H   = 4       -- hauteur d'un segment LED (px)
local SEG_GAP = 2       -- espace entre segments (px)
local SPRING  = 420     -- nervosité de la montée/descente
local DAMP    = 22      -- amorti (plus petit = plus de rebond)
local GRAVITY = 2.2     -- chute des pics
local BOUNCE  = 0.45    -- rebond des pics (0 = aucun, 0.9 = balle)
local LOW     = {0.45, 0.00, 0.00}   -- bas de bande
local MID     = {1.00, 0.05, 0.05}   -- milieu
local TOP     = {1.00, 0.55, 0.45}   -- haut
local CAP     = {1.00, 1.00, 1.00}   -- pics
local LINE    = 2       -- épaisseur de la ligne blanche du wallpaper (bas de fenêtre)
local DT      = 0.04    -- = update_interval du .conf
-- ====================

local DIR = debug.getinfo(1, 'S').source:match('^@(.*)/[^/]*$') or '.'
local out, seq, stale = nil, nil, 0
local target, pos, vel, cap, cvel = {}, {}, {}, {}, {}
for i = 1, BARS do target[i], pos[i], vel[i], cap[i], cvel[i] = 0, 0, 0, 0, 0 end

local function start()
    local p = io.popen('echo $PPID')   -- pid de conky : l'analyseur s'arrête avec lui
    local pid = p:read('*n'); p:close()
    out = (os.getenv('XDG_RUNTIME_DIR') or '/tmp') .. '/lesbin.audio.' .. pid
    -- rechargement de la config : arrête l'analyseur précédent de ce même conky
    os.execute(string.format("pkill -f '[l]esbin.audio.py %d ' ; sleep 0.1", pid))
    os.execute(string.format("python3 '%s/lesbin.audio.py' %d '%s' %d >/dev/null 2>&1 </dev/null &", DIR, pid, out, BARS))
end

local function read()
    local f = io.open(out, 'r')
    local l = f and f:read('*l')
    if f then f:close() end
    local s = l and l:match('^%d+')
    if not s or s == seq then
        stale = stale + 1
        if stale > 5 then for i = 1, BARS do target[i] = 0 end end
        return
    end
    seq, stale = s, 0
    local i = 0
    for v in l:sub(#s + 1):gmatch('%d+') do
        i = i + 1
        if i <= BARS then target[i] = v / 100 end
    end
end

local function physics(i)
    for _ = 1, 4 do
        local h = DT / 4
        vel[i] = vel[i] + ((target[i] - pos[i]) * SPRING - vel[i] * DAMP) * h
        pos[i] = pos[i] + vel[i] * h
        if pos[i] < 0 then pos[i], vel[i] = 0, -vel[i] * BOUNCE end
        if pos[i] > 1 then pos[i], vel[i] = 1, 0 end
        cvel[i] = cvel[i] - GRAVITY * h
        cap[i] = cap[i] + cvel[i] * h
        if cap[i] <= pos[i] then          -- la bande frappe le pic : il est lancé ou rebondit
            cap[i] = pos[i]
            cvel[i] = math.max(math.abs(cvel[i]) * BOUNCE, math.min(vel[i] * 0.25, 1.0))
            if cvel[i] < 0.12 then cvel[i] = 0 end
        end
        if cap[i] > 1 then cap[i], cvel[i] = 1, 0 end
    end
end

local function mix(a, b, t) return a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t, a[3]+(b[3]-a[3])*t end

function conky_ggviz()
    if conky_window == nil or conky_window.width < 10 then return end
    if not out then start() end
    read()
    for i = 1, BARS do physics(i) end

    local w, h = conky_window.width, conky_window.height
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable, conky_window.visual, w, h)
    local cr = cairo_create(cs)
    local pitch = SEG_H + SEG_GAP
    local rows = math.floor((h - LINE) / pitch)
    local bw = math.floor((w + GAP) / BARS) - GAP
    for r = 0, rows - 1 do               -- une seule passe par couleur : léger pour le CPU
        local t = r / (rows - 1)
        local R, G, B
        if t < 0.5 then R, G, B = mix(LOW, MID, t * 2) else R, G, B = mix(MID, TOP, t * 2 - 1) end
        local y = h - LINE - (r + 1) * pitch + SEG_GAP
        cairo_set_source_rgba(cr, R, G, B, 1)
        for i = 1, BARS do
            if pos[i] * rows > r + 0.5 then cairo_rectangle(cr, (i - 1) * (bw + GAP), y, bw, SEG_H) end
        end
        cairo_fill(cr)
    end
    cairo_set_source_rgba(cr, CAP[1], CAP[2], CAP[3], 1)
    for i = 1, BARS do
        local up = cap[i] * rows * pitch
        -- au repos, la ligne du wallpaper tient lieu de pic
        if up > 0.5 then cairo_rectangle(cr, (i - 1) * (bw + GAP), h - LINE - up, bw, 2) end
    end
    cairo_fill(cr)
    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end
