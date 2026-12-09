-- Dessin en pilule et boutons cliquables de NowPlaying (données : NowPlaying.py)
require 'cairo'
pcall(require, 'cairo_xlib')
local FONT = 'Perfect DOS VGA 437 Win'
local FILE = (os.getenv('XDG_RUNTIME_DIR') or '/tmp') .. '/lesbin.nowplaying.state'
local H, ROW, GAP = 76, 20, 4       -- hauteur de la pilule, des lignes secondaires, espace
local X0 = 1
local SCALE = 0.85                  -- taille generale ; .conf : largeur = 450*SCALE, hauteur = 150*SCALE
local rows, n = {}, 0
local mx, my, flash, flash_until = -1, -1, nil, 0
local img, img_path = nil, ''
local buttons = {}

local function load_rows()
    local f = io.open(FILE); if not f then return end
    local t = {}
    for l in f:lines() do
        local r = {}
        for v in l:gmatch('([^\t]*)\t') do r[#r + 1] = v end
        if #r >= 12 then
            t[#t + 1] = {bus = r[1], play = r[2] == '1', kind = r[3], app = r[4], title = r[5], artist = r[6],
                         pos = tonumber(r[7]) or 0, len = tonumber(r[8]) or 0,
                         can = {Previous = r[9] == '1', Next = r[10] == '1', PlayPause = r[11] == '1'}, art = r[12]}
        end
    end
    f:close(); rows = t
end

local function set_image(path)
    if path == img_path then return end
    if img then cairo_surface_destroy(img); img = nil end
    img_path = path
    if path ~= '' then
        local s = cairo_image_surface_create_from_png(path)
        if cairo_surface_status(s) == 0 then img = s else cairo_surface_destroy(s) end
    end
end

local function pill(cr, x, y, w, h)
    local r = h / 2
    cairo_new_sub_path(cr)
    cairo_arc(cr, x + w - r, y + r, r, -math.pi / 2, math.pi / 2)
    cairo_arc(cr, x + r, y + r, r, math.pi / 2, 3 * math.pi / 2)
    cairo_close_path(cr)
end

local function panel(cr, x, y, w, h)
    pill(cr, x + 0.5, y + 0.5, w - 1, h - 1)
    cairo_set_source_rgba(cr, 0, 0, 0, 1); cairo_fill_preserve(cr)
    cairo_set_source_rgba(cr, 1, 0, 0, 1); cairo_set_line_width(cr, 1); cairo_stroke(cr)
end

local function width(cr, s)
    local e = cairo_text_extents_t:create(); tolua.takeownership(e)
    cairo_text_extents(cr, s, e); return e.x_advance
end

local function text(cr, s, x, y, c)
    cairo_set_source_rgba(cr, c[1], c[2], c[3], 1)
    cairo_move_to(cr, x, y); cairo_show_text(cr, s)
end

local function clipped(cr, s, x, y, w, c, move)   -- coupé à la largeur, défile si demandé
    cairo_save(cr)
    cairo_rectangle(cr, x, y - 12, w, 16); cairo_clip(cr)
    local tw = width(cr, s)
    if move and tw > w then
        local loop = tw + 40
        local off = math.floor(n * 2 % loop)
        text(cr, s, x - off, y, c); text(cr, s, x - off + loop, y, c)
    else text(cr, s, x, y, c) end
    cairo_restore(cr)
end

local RED, WHITE, LIGHT, GREY = {1, 0, 0}, {1, 1, 1}, {.92, .92, .92}, {.5, .5, .5}
local function dur(us)
    local s = math.max(0, math.floor(us / 1e6))
    if s >= 3600 then return string.format('%d:%02d:%02d', s // 3600, s % 3600 // 60, s % 60) end
    return string.format('%d:%02d', s // 60, s % 60)
end

local function tri(cr, x, y, d, h)      -- triangle pointant vers d (+1 droite, -1 gauche)
    cairo_move_to(cr, x, y - h); cairo_line_to(cr, x, y + h)
    cairo_line_to(cr, x + d * h * 1.5, y); cairo_close_path(cr); cairo_fill(cr)
end

local function button(cr, action, cx, cy, r, p)
    local on = p.can[action]
    local hover = on and (mx - cx) ^ 2 + (my - cy) ^ 2 <= r * r
    local down = flash == action and n < flash_until
    if on then buttons[#buttons + 1] = {a = action, x = cx, y = cy, r = r, bus = p.bus} end
    cairo_new_sub_path(cr); cairo_arc(cr, cx, cy, r, 0, 2 * math.pi)
    local full = down or hover
    cairo_set_source_rgba(cr, full and 1 or 0, 0, 0, 1); cairo_fill_preserve(cr)
    cairo_set_source_rgba(cr, 1, 0, 0, on and 1 or 0.3); cairo_set_line_width(cr, 1); cairo_stroke(cr)
    local v = full and 0 or 1
    if down then v = 1 end
    cairo_set_source_rgba(cr, v, v, v, on and 1 or 0.3)
    if action == 'PlayPause' then
        if p.play then
            cairo_rectangle(cr, cx - 5, cy - 6, 4, 12); cairo_rectangle(cr, cx + 1, cy - 6, 4, 12); cairo_fill(cr)
        else tri(cr, cx - 4, cy, 1, 7) end
    elseif action == 'Next' then
        tri(cr, cx - 5, cy, 1, 5); cairo_rectangle(cr, cx + 3, cy - 5, 2, 10); cairo_fill(cr)
    else
        tri(cr, cx + 5, cy, -1, 5); cairo_rectangle(cr, cx - 5, cy - 5, 2, 10); cairo_fill(cr)
    end
end

local function main_panel(cr, W)
    local p = rows[1]
    panel(cr, X0, 1, W, H)
    local cy = 1 + H / 2
    if not p then
        local s = 'Nothing playing'
        text(cr, s, X0 + (W - width(cr, s)) / 2, cy + 4, GREY); return
    end
    set_image(p.art)
    -- pochette ronde
    local ccx, r = X0 + H / 2, 30
    cairo_save(cr)
    cairo_new_sub_path(cr); cairo_arc(cr, ccx, cy, r, 0, 2 * math.pi)
    if img then
        cairo_clip_preserve(cr)
        cairo_set_source_surface(cr, img, ccx - 32, cy - 32); cairo_paint(cr)
        cairo_restore(cr)
    else
        cairo_restore(cr)
        cairo_set_source_rgba(cr, .15, 0, 0, 1); cairo_fill(cr)
        cairo_set_source_rgba(cr, 1, 0, 0, 1); tri(cr, ccx - 6, cy, 1, 11)
    end
    cairo_new_path(cr); cairo_arc(cr, ccx, cy, r, 0, 2 * math.pi)
    cairo_set_source_rgba(cr, 1, 0, 0, 1); cairo_set_line_width(cr, 1); cairo_stroke(cr)
    -- textes
    local x, bx = X0 + H + 4, X0 + W - 116
    local w = bx - x - 6
    local st = p.play and 'PLAYING' or 'PAUSED'
    text(cr, st, x, 17, p.play and RED or GREY)
    local kx = x + width(cr, st) + 8
    text(cr, p.kind, kx, 17, WHITE)
    local ax = kx + width(cr, p.kind) + 8
    clipped(cr, p.app, ax, 17, math.max(0, x + w - ax), GREY)
    clipped(cr, p.title, x, 33, w, WHITE, true)
    clipped(cr, p.artist, x, 48, w, LIGHT, true)
    -- progression
    if p.len > 0 then
        local t = dur(p.pos) .. '/' .. dur(p.len)
        local tw = width(cr, t)
        local bw = w - tw - 8
        cairo_set_source_rgba(cr, 1, 0, 0, .25); pill(cr, x, 58, bw, 6); cairo_fill(cr)
        local f = bw * math.min(1, p.pos / p.len)
        if f >= 6 then
            cairo_set_source_rgba(cr, p.play and 1 or .5, p.play and 0 or .5, p.play and 0 or .5, 1)
            pill(cr, x, 58, f, 6); cairo_fill(cr)
        end
        text(cr, t, x + w - tw, 65, LIGHT)
    end
    -- boutons, seulement si le lecteur se pilote
    if p.bus ~= '' then
        button(cr, 'Previous', bx + 15, cy, 13, p)
        button(cr, 'PlayPause', bx + 50, cy, 17, p)
        button(cr, 'Next', bx + 85, cy, 13, p)
    end
end

function conky_np()
    if conky_window == nil or conky_window.width < 10 then return end
    if n % 2 == 0 then load_rows() end
    n = n + 1
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable,
                                         conky_window.visual, conky_window.width, conky_window.height)
    local cr = cairo_create(cs)
    cairo_scale(cr, SCALE, SCALE)
    cairo_select_font_face(cr, FONT, CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_NORMAL)
    cairo_set_font_size(cr, 11)
    buttons = {}
    local W = conky_window.width / SCALE - 2 * X0
    main_panel(cr, W)
    for i = 2, #rows do            -- autres médias : petites pilules
        local p, y = rows[i], 1 + H + GAP + (i - 2) * (ROW + GAP)
        panel(cr, X0 + 38, y, W - 76, ROW)
        local s = p.title .. (p.artist ~= '' and ' - ' .. p.artist or '')
        cairo_set_source_rgba(cr, p.play and 1 or .5, p.play and 0 or .5, p.play and 0 or .5, 1)
        tri(cr, X0 + 50, y + ROW / 2, 1, 4)
        clipped(cr, s, X0 + 64, y + 14, W - 76 - 40, p.play and LIGHT or GREY)
    end
    cairo_destroy(cr); cairo_surface_destroy(cs)
end

-- noms de bus MPRIS uniquement : rien d'autre n'atteint le shell
local function safe(bus) return bus:match('^org%.mpris%.MediaPlayer2%.[%w%._%-]+$') end

function conky_np_mouse(e)
    if e.type == 'mouse_leave' then mx, my = -1, -1
    elseif e.x then mx, my = e.x / SCALE, e.y / SCALE end
    if e.type == 'button_down' and (e.button == 'left' or e.button_code == 1 or e.button == 1) then
        for _, b in ipairs(buttons) do
            if (mx - b.x) ^ 2 + (my - b.y) ^ 2 <= b.r ^ 2 and safe(b.bus) then
                flash, flash_until = b.a, n + 3
                os.execute("python3 ./lesbin.nowplaying.py cmd " .. b.a .. " '" .. b.bus .. "' >/dev/null 2>&1 &")
                break
            end
        end
    end
    return true
end
