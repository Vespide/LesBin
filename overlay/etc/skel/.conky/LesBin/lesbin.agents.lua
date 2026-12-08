-- Animation de téléchargement sous le logo (indicateur d'activité, pas un pourcentage réel)
require 'cairo'
pcall(require, 'cairo_xlib')
local X, Y, W = 8, 62, 48          -- coin haut gauche et largeur (alignés sur le logo)
local SEGS, GAP = 8, 2
local FILE = (os.getenv('XDG_RUNTIME_DIR') or '/tmp') .. '/lesbin.agents.state'
local n, busy, t0 = 0, false, 0

function conky_dl()
    if conky_window == nil or conky_window.width < 10 then return end
    if n % 10 == 0 then
        local f = io.open(FILE); busy = f and f:read('*l') == 'busy' or false
        if f then f:close() end
    end
    n = n + 1
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable,
                                         conky_window.visual, conky_window.width, conky_window.height)
    local cr = cairo_create(cs)
    local cx = X + W / 2
    -- flèche qui descend dans le bac
    local dy = busy and (n % 8) or 4
    cairo_set_source_rgba(cr, 1, 0, 0, busy and 1 or 0.35)
    cairo_rectangle(cr, cx - 2, Y + dy, 4, 6)
    cairo_move_to(cr, cx - 6, Y + dy + 6); cairo_line_to(cr, cx + 6, Y + dy + 6)
    cairo_line_to(cr, cx, Y + dy + 12); cairo_close_path(cr)
    cairo_rectangle(cr, cx - 12, Y + 16, 2, 6)
    cairo_rectangle(cr, cx + 10, Y + 16, 2, 6)
    cairo_rectangle(cr, cx - 12, Y + 21, 24, 2)
    cairo_fill(cr)
    -- barre à segments qui se remplit en boucle
    local sw = (W - (SEGS - 1) * GAP) / SEGS
    local lit = busy and math.floor(n / 2) % (SEGS + 2) or 0
    for i = 0, SEGS - 1 do
        cairo_set_source_rgba(cr, 1, 0, 0, i < lit and 1 or 0.2)
        cairo_rectangle(cr, X + i * (sw + GAP), Y + 28, sw, 6)
        cairo_fill(cr)
    end
    cairo_destroy(cr); cairo_surface_destroy(cs)
end
