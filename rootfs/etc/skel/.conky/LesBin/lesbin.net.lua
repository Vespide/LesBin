-- Barre d'activité réseau sur toute la longueur, en bas : s'anime pendant un transfert (pas un pourcentage réel)
require 'cairo'
pcall(require, 'cairo_xlib')
local M, H, BOTTOM = 8, 6, 7        -- marge latérale, hauteur, distance au bas
local SEGS, GAP, PAUSE = 32, 2, 6
local FILE = (os.getenv('XDG_RUNTIME_DIR') or '/tmp') .. '/lesbin.net.state'
local n, busy = 0, false

function conky_dl()
    if conky_window == nil or conky_window.width < 10 then return end
    if n % 10 == 0 then
        local f = io.open(FILE); busy = f and f:read('*l') == 'busy' or false
        if f then f:close() end
    end
    n = n + 1
    local w, y = conky_window.width, conky_window.height - BOTTOM - H
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable,
                                         conky_window.visual, w, conky_window.height)
    local cr = cairo_create(cs)
    local sw = (w - 2 * M - (SEGS - 1) * GAP) / SEGS
    local lit = busy and n % (SEGS + PAUSE) or 0
    for i = 0, SEGS - 1 do
        cairo_set_source_rgba(cr, 1, 0, 0, i < lit and 1 or 0.2)
        cairo_rectangle(cr, M + i * (sw + GAP), y, sw, H)
        cairo_fill(cr)
    end
    cairo_destroy(cr); cairo_surface_destroy(cs)
end
