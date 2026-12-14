"""Fonts of the HUD: the built-in dot font, or any installed font drawn by FreeType (system library, through ctypes).
A font gives, for each character, its advance and the pixels it covers (one bit per pixel, no smoothing: the layer copies whole pixels)."""
import ctypes as C, functools, subprocess

PIXEL = 'minihud pixel'  # the built-in font
CELL, LINE = 6, 10  # dots per character, dots per line of the built-in font
GLYPH = {
    '0': '01110 10001 10011 10101 11001 10001 01110', '1': '00100 01100 00100 00100 00100 00100 01110',
    '2': '01110 10001 00001 00110 01000 10000 11111', '3': '01110 10001 00001 00110 00001 10001 01110',
    '4': '00010 00110 01010 10010 11111 00010 00010', '5': '11111 10000 11110 00001 00001 10001 01110',
    '6': '00110 01000 10000 11110 10001 10001 01110', '7': '11111 00001 00010 00100 01000 01000 01000',
    '8': '01110 10001 10001 01110 10001 10001 01110', '9': '01110 10001 10001 01111 00001 00010 01100',
    '%': '11000 11001 00010 00100 01000 10011 00011', 'C': '01110 10001 10000 10000 10000 10001 01110',
    "'": '00100 00100 00100 00000 00000 00000 00000', ' ': '00000 00000 00000 00000 00000 00000 00000',
    'M': '10001 11011 10101 10101 10001 10001 10001', 'H': '10001 10001 10001 11111 10001 10001 10001',
    'z': '00000 00000 11111 00010 00100 01000 11111',
}
SIZES = range(8, 49)  # pixels; bigger does not fit the layer's picture

def families():
    """Names of the installed fonts, sorted; the built-in one first."""
    try:
        out = subprocess.run(['fc-list', ':scalable=true', 'family'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    return [PIXEL] + sorted({line.split(',')[0].strip() for line in out.splitlines() if line.strip()}, key=str.lower)

def font_file(family):
    """The file fontconfig chooses for this name (it may be a similar font when the name is unknown)."""
    try:
        r = subprocess.run(['fc-match', '-f', '%{file}', f'{family}:style=Regular'], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None

class Pixel:
    """The built-in dot font, each dot a square of `dot` pixels."""
    def __init__(self, size):
        self.dot = max(1, min(5, round(size / 7)))  # 5: the widest line still fits the layer
        self.line, self.space = LINE * self.dot, CELL * self.dot
    def glyph(self, ch):
        rows = GLYPH.get(ch)
        if rows is None: return self.space, []
        d = self.dot
        return CELL * d, [(x * d + i, y * d + j) for y, row in enumerate(rows.split()) for x, bit in enumerate(row) if bit == '1'
                          for j in range(d) for i in range(d)]

# ---- FreeType, only the fields that are read ----
class Generic(C.Structure): _fields_ = [('data', C.c_void_p), ('finalizer', C.c_void_p)]
class Vector(C.Structure): _fields_ = [('x', C.c_long), ('y', C.c_long)]
class Bitmap(C.Structure):
    _fields_ = [('rows', C.c_uint), ('width', C.c_uint), ('pitch', C.c_int), ('buffer', C.POINTER(C.c_ubyte)),
                ('num_grays', C.c_ushort), ('pixel_mode', C.c_ubyte), ('palette_mode', C.c_ubyte), ('palette', C.c_void_p)]
class GlyphSlot(C.Structure):
    _fields_ = [('library', C.c_void_p), ('face', C.c_void_p), ('next', C.c_void_p), ('glyph_index', C.c_uint), ('generic', Generic),
                ('metrics', C.c_long * 8), ('linearHoriAdvance', C.c_long), ('linearVertAdvance', C.c_long), ('advance', Vector),
                ('format', C.c_uint), ('bitmap', Bitmap), ('bitmap_left', C.c_int), ('bitmap_top', C.c_int)]
class SizeMetrics(C.Structure):
    _fields_ = [('x_ppem', C.c_ushort), ('y_ppem', C.c_ushort), ('x_scale', C.c_long), ('y_scale', C.c_long),
                ('ascender', C.c_long), ('descender', C.c_long), ('height', C.c_long), ('max_advance', C.c_long)]
class SizeRec(C.Structure): _fields_ = [('face', C.c_void_p), ('generic', Generic), ('metrics', SizeMetrics)]
class FaceRec(C.Structure):
    _fields_ = [('num_faces', C.c_long), ('face_index', C.c_long), ('face_flags', C.c_long), ('style_flags', C.c_long),
                ('num_glyphs', C.c_long), ('family_name', C.c_char_p), ('style_name', C.c_char_p), ('num_fixed_sizes', C.c_int),
                ('available_sizes', C.c_void_p), ('num_charmaps', C.c_int), ('charmaps', C.c_void_p), ('generic', Generic),
                ('bbox', C.c_long * 4), ('units_per_EM', C.c_ushort), ('ascender', C.c_short), ('descender', C.c_short),
                ('height', C.c_short), ('max_advance_width', C.c_short), ('max_advance_height', C.c_short),
                ('underline_position', C.c_short), ('underline_thickness', C.c_short),
                ('glyph', C.POINTER(GlyphSlot)), ('size', C.POINTER(SizeRec)), ('charmap', C.c_void_p)]
LOAD_RENDER, LOAD_TARGET_MONO, PIXEL_MODE_MONO = 4, 2 << 16, 1

@functools.lru_cache(1)
def freetype():
    ft = C.CDLL('libfreetype.so.6')
    lib = C.c_void_p()
    if ft.FT_Init_FreeType(C.byref(lib)): raise OSError('FreeType does not start')
    ft.FT_New_Face.argtypes = [C.c_void_p, C.c_char_p, C.c_long, C.POINTER(C.POINTER(FaceRec))]
    ft.FT_Set_Pixel_Sizes.argtypes = [C.POINTER(FaceRec), C.c_uint, C.c_uint]
    ft.FT_Load_Char.argtypes = [C.POINTER(FaceRec), C.c_ulong, C.c_int32]
    return ft, lib

class Outline:
    """An installed font at a size in pixels."""
    def __init__(self, path, size):
        ft, lib = freetype()
        self.ft, self.face = ft, C.POINTER(FaceRec)()
        if ft.FT_New_Face(lib, path.encode(), 0, C.byref(self.face)): raise OSError(f'{path}: not a font FreeType can read')
        if ft.FT_Set_Pixel_Sizes(self.face, 0, size): raise OSError(f'{path}: no size {size}')
        m = self.face.contents.size.contents.metrics
        self.ascent = (m.ascender + 63) >> 6
        self.line = max(size, (m.height + 63) >> 6)
        self.space = self.glyph('0')[0] or size // 2
    def glyph(self, ch):
        if self.ft.FT_Load_Char(self.face, ord(ch), LOAD_RENDER | LOAD_TARGET_MONO): return getattr(self, 'space', 0), []
        g = self.face.contents.glyph.contents
        b = g.bitmap
        px = []
        if b.pixel_mode == PIXEL_MODE_MONO and b.buffer:
            for y in range(b.rows):
                row = b.buffer[y * b.pitch: y * b.pitch + (b.width + 7) // 8] if b.pitch > 0 else []
                px += [(g.bitmap_left + x, self.ascent - g.bitmap_top + y) for x in range(b.width) if row[x >> 3] & (0x80 >> (x & 7))]
        return (g.advance.x + 63) >> 6, px

@functools.lru_cache(8)
def get(family, size):
    """The font to draw with; the built-in one when the file is missing or unreadable."""
    if family != PIXEL:
        path = font_file(family)
        if path:
            try: return Outline(path, size)
            except OSError: pass
    return Pixel(size)

def text_pixels(font, text, top):
    """Pixels of a line of text whose top is at `top`."""
    out, x = [], 0
    for ch in text:
        adv, px = font.glyph(ch)
        out += [(x + gx, top + gy) for gx, gy in px]
        x += adv
    return out
