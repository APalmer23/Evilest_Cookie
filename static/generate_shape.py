"""generate_shape.py - Squid Game cookie-cutting shape generator.

Transparent PNG with a single connected outline loop, consistent stroke width,
designed for cursor tracing (like the honeycomb cookie challenge).

Objects are recognizable silhouettes that you can ask for by choosing params.

Parameters (all decimals [0.000, 1.000], snapped to thousandths):
    sharpness   - 0 = smooth blob, 1 = angular/spiky corners
    curviness   - 0 = polygon edges, 1 = smooth curved arcs
    confusion   - 0 = perfectly regular shape, 1 = wobbly but traceable  
    precision   - 0 = coarse (~5 segments, easy tracing), 1 = detailed (~34 segments)

Images saved to ./shapes/ with unique filenames.

Usage:
    python3 generate_shape.py --sharpness 0.6 --curviness 0.7 \
                              --confusion 0.3 --precision 0.4
    
    from generate_shape import generate_and_save_image
    path = generate_and_save_image(0.6, 0.7, 0.3, 0.4)
"""

from __future__ import annotations

import math
import os
import random
import time
import argparse
import struct
import zlib


# ── constants ───────────────────────────────────────────────────────────────

DEFAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shapes")
STROKE_W = 8


def _ensure_dir(d):
    os.makedirs(d, exist_ok=True)


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def _snap3(v):
    """Round to nearest thousandth and clamp to [0,1]."""
    v = _clamp(v, 0, 1)
    return round(v / 0.001) * 0.001


# ── Catmull-Rom spline through 2D points ───────────────────────────────────

def _catmull_rom_spline_2d(control_pts, n_out):
    """Smoothly interpolate through given control vertices using Catmull-Rom.
    
    This is key: it operates directly on (x,y) coordinates, not polar space.
    For non-circular shapes like houses, cats, etc., this preserves their 
    recognizable geometry while smoothing the edges.
    """
    n = len(control_pts)
    if n < 3:
        return list(control_pts) + [(control_pts[0] if control_pts else (0,0)) for _ in range(max(0, n_out - n))]
    
    # Build padded arrays for closed-loop continuity
    px = [control_pts[-1][0], control_pts[0][0]] + [v[0] for v in control_pts] + \
         [control_pts[-2][0], control_pts[0][0]]
    py = [control_pts[-1][1], control_pts[0][1]] + [v[1] for v in control_pts] + \
         [control_pts[-2][1], control_pts[0][1]]
    
    n_edges = len(control_pts)
    
    # Determine sub-samples per edge so total ≈ n_out
    # Start with enough samples to smoothly interpolate, then downsample
    sub = 4
    for trial_sub in range(2, 20):
        candidate_count = (trial_sub + 1) * n_edges
        if candidate_count >= n_out:
            sub = trial_sub
            break
    
    # Generate all sampled points
    raw_pts = []
    for seg in range(n_edges):
        i0, i1, i2, i3 = seg, seg+1, seg+2, seg+3
        
        for sf in range(sub + 1):
            t = sf / sub
            t2, t3 = t*t, t*t*t
            c0 = -t3 + 2*t2 - t
            c1 =  3*t3 - 5*t2 + 2
            c2 = -3*t3 + 4*t2 + t
            c3 =  t3 - t2
            
            rx = (c0*px[i0] + c1*px[i1] + c2*px[i2] + c3*px[i3]) / 2.0
            ry = (c0*py[i0] + c1*py[i1] + c2*py[i2] + c3*py[i3]) / 2.0
            raw_pts.append((rx, ry))
    
    # Downsample to exactly n_out by picking evenly spaced points along the curve
    if len(raw_pts) >= n_out:
        step = len(raw_pts) / n_out
        return [raw_pts[int(i * step)] for i in range(n_out)]
    else:
        # Need more samples, retry with higher sub
        while len(raw_pts) < n_out and sub < 16:
            sub += 1
            raw_pts = []
            for seg in range(n_edges):
                i0, i1, i2, i3 = seg, seg+1, seg+2, seg+3
                for sf in range(sub + 1):
                    t = sf / sub
                    t2, t3 = t*t, t*t*t
                    c0 = -t3 + 2*t2 - t
                    c1 =  3*t3 - 5*t2 + 2
                    c2 = -3*t3 + 4*t2 + t
                    c3 =  t3 - t2
                    rx = (c0*px[i0] + c1*px[i1] + c2*px[i2] + c3*px[i3]) / 2.0
                    ry = (c0*py[i0] + c1*py[i1] + c2*py[i2] + c3*py[i3]) / 2.0
                    raw_pts.append((rx, ry))
        
        step = len(raw_pts) / n_out
        return [raw_pts[int(i * step)] for i in range(n_out)]


# ── Object silhouette generators ───────────────────────────────────────────

def _circle(n, r=180):
    """Circle."""
    return [(r*math.cos(2*math.pi*i/n), r*math.sin(2*math.pi*i/n)) for i in range(n)]


def _heart(n, s=130):
    """Parametric heart."""
    return [(s*16*math.sin(t)**3, 
             -s*(13*math.cos(t) - 5*math.cos(2*t) - 2*math.cos(3*t) - math.cos(4*t)))
            for i in range(n) for t in [2*math.pi*i/n]]


def _polygon(n_sides, r=180, offset=0):
    """Regular n-sided polygon."""
    return [(r*math.cos(2*math.pi*i/n_sides + offset), 
             r*math.sin(2*math.pi*i/n_sides + offset))
            for i in range(n_sides)]


def _star(n_points, outer_r=180, inner_r=75):
    """N-pointed star."""
    pts = []
    for i in range(2*n_points):
        r = outer_r if i%2==0 else inner_r
        angle = math.pi*i/n_points - math.pi/2
        pts.append((r*math.cos(angle), r*math.sin(angle)))
    return pts


def _house(r=150):
    """House: wall + triangular roof."""
    # These control points trace the outline clockwise, starting from bottom-left
    verts = [
        (-r,  r*0.3),   # bottom-left corner
        ( r,  r*0.3),   # bottom-right corner
        ( r, -r*0.25),  # top-right wall
        (  0, -r*0.85), # roof peak
        (-r, -r*0.25),  # top-left wall
    ]
    return verts


def _umbrella(n=40):
    """Umbrella: half-circle dome + handle."""
    verts = [
        (-160,  30),   # left edge of canopy
        (  0, 180),    # top of dome
        ( 160,  30),   # right edge of canopy
        ( 160, -20),   # bottom of canopy (right)
        ( 175,  40),   # handle start (offset from canopy bottom)
        ( 175, 200),   # handle end (bottom)
    ]
    return verts


def _cat(n=30):
    """Cat head silhouette."""
    verts = [
        (   0.0, -185.0),   # between ears top  
        (-60.0, -215.0),    # left ear tip
        (-40.0, -135.0),    # left side of head
        (-170.0,  -30.0),   # left cheek
        (-145.0,   80.0),   # left jaw
        (    0.0,  165.0),  # chin bottom
        ( 145.0,   80.0),   # right jaw  
        ( 170.0,  -30.0),   # right cheek
        (  40.0, -135.0),   # right side of head
        ( 60.0, -215.0),    # right ear tip
    ]
    return verts


def _mushroom(n=30):
    """Mushroom: cap + stem."""
    verts = [
        (     0.0, -180.0),  # cap top
        ( 150.0,  -50.0),   # right cap edge
        ( 130.0,   10.0),   # right cap underbelly
        (  45.0,   20.0),   # right stem top
        (  45.0,  170.0),   # right stem bottom  
        (    0.0,  200.0),  # center bottom
        (-45.0,  170.0),    # left stem bottom
        (-45.0,   20.0),    # left stem top
        (-130.0,  10.0),    # left cap underbelly
        (-150.0, -50.0),    # left cap edge
    ]
    return verts


def _flower(n=40):
    """Five-petal flower."""
    return [(160*(0.7+0.3*math.cos(5*t))*math.cos(t), 
             160*(0.7+0.3*math.cos(5*t))*math.sin(t))
            for i in range(n) for t in [2*math.pi*i/n]]


def _tree(n=30):
    """Tree: triangular canopy + trunk."""
    verts = [
        (   0.0, -190.0),   # canopy top
        ( 115.0,  -40.0),   # right canopy edge
        ( 145.0,   30.0),   # canopy bottom right
        (  30.0,   40.0),   # trunk top right  
        (  30.0,  180.0),   # trunk bottom right
        (-30.0,  180.0),    # trunk bottom left
        (-30.0,   40.0),    # trunk top left
        (-145.0,  30.0),    # canopy bottom left
        (-115.0, -40.0),    # left canopy edge
    ]
    return verts


def _keyhole(n=30):
    """Keyhole: circle top + trapezoid body."""
    verts = [
        (   0.0, -190.0),   # circle top  
        (-55.0, -140.0),    # left shoulder
        (-55.0,   25.0),    # right trapezoid top
        (  35.0,  180.0),   # bottom-right corner
        (    0.0,  200.0),  # center bottom
        (-35.0,  180.0),    # bottom-left corner
        (-55.0,   25.0),    # left trapezoid top
    ]
    return verts


def _diamond(n=4):
    """Diamond/rhombus."""
    return [(0,-180), (150,0), (0,120), (-150,0)]


def _egg(n=30):
    """Egg: rounded, taller at top."""
    pts = []
    for i in range(n):
        t = 2*math.pi*i/n
        # Egg shape: asymmetric vertical ellipse
        x = 145 * math.cos(t)
        y = 190 * (0.5 + 0.5*math.sin(t)) + 20*math.cos(2*t)
        pts.append((x, y))
    return pts


def _snowman(n=30):
    """Snowman: three stacked circles."""
    verts = [
        (   0.0, -185.0),   # head top
        (-55.0, -205.0),    # head left  
        (-70.0, -140.0),    # neck
        (-90.0,  -50.0),    # body left mid
        (-115.0,  50.0),    # body bottom-left
        (-80.0,  125.0),    # base edge  
        (   0.0,  160.0),   # center bottom
        ( 80.0,  125.0),    # base edge right
        (115.0,  50.0),     # body bottom-right
        (90.0, -50.0),      # body right mid
        (70.0, -140.0),     # neck right
        (55.0, -205.0),     # head right
    ]
    return verts


def _lamp_shade(n=30):
    """Lamp: trapezoid shade + pole."""
    verts = [
        (-60.0, -190.0),    # top-left of shade
        ( 60.0, -190.0),    # top-right of shade
        (130.0,   25.0),    # flare right
        ( 30.0,   40.0),    # pole top-right  
        ( 30.0,  180.0),    # pole bottom-right
        (-30.0,  180.0),    # pole bottom-left
        (-30.0,   40.0),    # pole top-left
        (-130.0,  25.0),    # flare left
    ]
    return verts


def _arrow(n=30):
    """Arrow pointing right."""
    verts = [
        (-180.0,  -5.0),   # shaft left end  
        (-65.0,  -45.0),   # arrowhead left-top
        (  25.0,  -18.0),  # arrowhead right-top
        ( 185.0,   0.0),   # arrow tip
        (  25.0,   18.0),  # arrowhead right-bottom
        (-65.0,   45.0),   # arrowhead left-bottom  
    ]
    return verts


def _book(n=4):
    """Book/rectangle with slight skew."""
    return [(-130,-95), (125,-80), (140,95), (-140,80)]


def _bell(n=30):
    """Bell shape."""
    verts = [
        (   0.0, -200.0),  # top  
        (-20.0, -165.0),   # left neck
        (-30.0,  -80.0),   # left shoulder
        (-140.0,  30.0),   # left flare
        (-160.0,  60.0),   # left rim  
        ( 160.0,  60.0),   # right rim
        ( 140.0,  30.0),   # right flare
        (  30.0, -80.0),   # right shoulder
        (  20.0,-165.0),   # right neck
    ]
    return verts


def _shield(n=30):
    """Shield shape."""
    verts = [
        (-130, -160),      # left shoulder  
        ( 130, -160),      # right shoulder
        (  90,  -20),      # right mid-out
        (  50,   80),      # right bottom
        (   0,  180),      # bottom point
        (-50,   80),       # left bottom
        (-90,  -20),       # left mid-out
    ]
    return verts


def _bat(n=30):
    """Bat with wings spread."""
    verts = [
        (    0.0,  -70.0),   # head  
        (-25.0,  -95.0),    # left ear tip
        (-80.0,  -45.0),    # left wing top  
        (-190.0,  -15.0),   # left wing far tip
        (-145.0,  45.0),    # left wing fold
        (-75.0,   65.0),    # body-wing join L
        (-25.0,  120.0),    # left foot
        (  25.0,  120.0),    # right foot  
        ( 75.0,   65.0),    # body-wing join R
        (145.0,   45.0),    # right wing fold
        (190.0,  -15.0),    # right wing far tip
        ( 80.0,  -45.0),    # right wing top
        ( 25.0,  -95.0),    # right ear tip
    ]
    return verts


def _ghost(n=30):
    """Ghost: dome top + wavy skirt."""
    verts = [
        (   0.0, -160.0),    # head top  
        (-65.0, -175.0),     # left of head  
        (-115.0, -80.0),     # left shoulder
        (-135.0,  25.0),     # body left edge  
        (-90.0,  140.0),     # left foot top
        (-50.0,  170.0),     # left foot wave peak (dip in between)
        (   0.0, 130.0),     # center dip
        ( 50.0,  170.0),     # right foot wave peak
        (90.0, 140.0),       # right foot top
        (135.0,  25.0),      # body right edge
        (115.0, -80.0),      # right shoulder  
        (65.0, -175.0),      # right of head
    ]
    return verts


# ── Object registry: deterministic selection by param hash ─────────────────

OBJECTS = [
    ("circle",  _circle),
    ("heart",   _heart),
    ("triangle", lambda n: _polygon(3, 180, -math.pi/2)),
    ("square",  lambda n: _polygon(4, 180, -math.pi/4)),
    ("pentagon", lambda n: _polygon(5, 180, -math.pi/2)),
    ("hexagon", lambda n: _polygon(6, 180, -math.pi/2)),
    ("diamond", _diamond),
    ("star4",   lambda n: _star(4, 180, 75)),
    ("star6",   lambda n: _star(6, 180, 75)),
    ("house",   _house),
    ("umbrella", _umbrella),
    ("cat",     _cat),
    ("mushroom", _mushroom),
    ("flower",  _flower),
    ("tree",    _tree),
    ("keyhole", _keyhole),
    ("egg",     _egg),
    ("snowman", _snowman),
    ("lamp",    _lamp_shade),
    ("arrow",   _arrow),
    ("book",    _book),
    ("bell",    _bell),
    ("shield",  _shield),
    ("bat",     _bat),
    ("ghost",   _ghost),
]


def _pick_object(sharp, curve, confus, precis):
    """Pick an object deterministically from the param values.
    
    Uses a hash that spreads well across different parameter combinations.
    The same params always give the same object.
    """
    # Use bit-mixing hash for even distribution across all parameter combos
    h = (int(sharp * 1000) * 47 + int(curve * 1000) * 71 +
         int(confus * 1000) * 97 + int(precis * 1000) * 131)
    h ^= h >> 16
    h = (h * 0x85ebca6b) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xc2b2ae35) & 0xFFFFFFFF
    
    # Map to object index
    idx = abs(h) % len(OBJECTS)
    return OBJECTS[idx]


# ── Confusion: smooth spatial perturbation ─────────────────────────────────

def _apply_confusion(pts, confus, rng):
    """Smoothly perturb points around their original positions.
    
    Uses sinusoidal harmonics + bounded jitter. The perturbation is
    spatially coherent (nearby points move similarly) so the shape 
    stays recognizable even at high confusion levels.
    
    Max displacement: 30% of distance from center for any point.
    """
    n = len(pts)
    if n == 0 or confus < 0.01:
        return list(pts)
    
    # Global harmonic phases (shared by all points for coherence)
    h_phases = [rng.uniform(0, 2*math.pi) for _ in range(3)]
    
    result = []
    for i in range(n):
        px, py = pts[i]
        
        dist_c = math.sqrt(px*px + py*py)
        if dist_c < 1e-6:
            result.append((0.0, 0.0))
            continue
        
        angle = math.atan2(py, px)
        
        # Sinusoidal harmonics (spatially coherent wave distortion)
        hp = sum(amp * math.sin(h*angle + phase) 
                 for h, amp, phase in zip([1,2,3], 
                                          [confus*16/1, confus*10/2, confus*5/3], 
                                          h_phases))
        
        # Per-point bounded jitter (not gaussian - uniform is smoother)
        jx = rng.uniform(-confus*10, confus*10)
        jy = rng.uniform(-confus*10, confus*10)
        
        # Smooth blending via smoothstep
        t = confus * confus * (3 - 2*confus)  # smoothstep
        
        new_x = px + (hp + jx) * t
        new_y = py + hp * 0.5 * t + jy
        
        # Clamp: max 30% displacement from center
        max_d = dist_c * 0.30
        dx = new_x - px; dy = new_y - py
        dd = math.sqrt(dx*dx + dy*dy)
        if dd > max_d and dd > 1e-6:
            s = max_d / dd
            new_x = px + dx * s
            new_y = py + dy * s
        
        result.append((new_x, new_y))
    
    return result


# ── Sharpness: corner sharpening ───────────────────────────────────────────

def _apply_sharpness(pts, sharp):
    """Sharpen vertex angles by pushing corners outward.
    
    Detects corners (large angle between adjacent edges) and pushes 
    the vertex further from center along its radial direction.
    """
    if sharp < 0.01 or len(pts) < 3:
        return list(pts)
    
    n = len(pts)
    result = []
    
    for i in range(n):
        prev_x, prev_y = pts[(i-1) % n]
        cx, cy = pts[i]
        nxt_x, nxt_y = pts[(i+1) % n]
        
        vpx = prev_x - cx; vpy = prev_y - cy
        vnx = nxt_x - cx; vny = nxt_y - cy
        
        lp = math.sqrt(vpx**2+vpy**2)
        ln = math.sqrt(vnx**2+vny**2)
        
        if lp < 1e-6 or ln < 1e-6:
            result.append((cx, cy))
            continue
        
        # Cosine of interior angle
        cos_a = max(-1.0, min(1.0, (vpx*vnx+vpy*vny)/(lp*ln)))
        
        dc = math.sqrt(cx*cx+cy*cy)
        if dc < 1e-6:
            result.append((cx, cy))
            continue
        
        pt_a = math.atan2(cy, cx)
        
        # "Corner factor": how pointy this vertex is  
        # cos=0 means 90° turn (corner), cos=-1 means sharp reverse
        corner = (1.0 - cos_a) * 0.5  # 0=straight, 1=very pointy
        push = corner * sharp * 28.0
        
        nr = dc + push
        nr = max(dc*0.45, min(dc*2.0, nr))
        
        result.append((nr*math.cos(pt_a), nr*math.sin(pt_a)))
    
    return result


# ── Main generation ────────────────────────────────────────────────────────

def generate_shape_points(sharp=0.5, curve=0.5, confus=0.5, precis=0.3):
    """Generate a recognizable object outline as a list of (x,y) points."""
    
    sharp   = _snap3(float(sharp))
    curve   = _snap3(float(curve))
    confus  = _snap3(float(confus))
    precis  = _snap3(float(precis))
    
    seed = random.randint(0, 2**31)
    rng = random.Random(seed)
    
    # Number of output points to trace
    n_out = max(5, min(40, int(precis * 39) + 1))
    
    # Pick object type from registry
    obj_name, obj_func = _pick_object(sharp, curve, confus, precis)
    
    # Generate base shape with enough control vertices
    n_ctrl = max(4, min(20, int(n_out * 0.5)))
    base_pts = obj_func(n_ctrl)
    
    # Apply confusion as smooth perturbation around the base
    if confus > 0.01:
        pts = _apply_confusion(base_pts, confus, rng)
    else:
        pts = list(base_pts)
    
    # Apply sharpness (corner sharpening)
    if sharp > 0.01:
        pts = _apply_sharpness(pts, sharp)
    
    # If curviness is high, smooth through points with Catmull-Rom
    if curve >= 0.4 and len(pts) >= 3:
        return _catmull_rom_spline_2d(pts, n_out)
    else:
        # Direct polygon: evenly sample the vertices
        if len(pts) <= n_out:
            out = list(pts)
            while len(out) < n_out:
                out.append(out[-1])
            return out[:n_out]
        else:
            step = len(pts) / n_out
            return [pts[int(i*step)] for i in range(n_out)]


# ── Rasterisation: smooth constant-width outline ───────────────────────────

def _pixel_set(x, y, data, w, h):
    """Set pixel to black (RGBA 0,0,0,255)."""
    if 0 <= x < w and 0 <= y < h:
        idx = (y*w+x)*4
        data[idx]   = 0
        data[idx+1] = 0
        data[idx+2] = 0
        data[idx+3] = 255


def _draw_segment(data, w, h, x1, y1, x2, y2, sw):
    """Draw a smooth thick line segment.
    
    Uses midpoint subdivision for diagonal aliasing, then fills 
    perpendicular bands at each sample point for consistent width.
    Also draws circular caps at endpoints for connectivity.
    """
    dx = x2-x1; dy = y2-y1
    seg_len = math.sqrt(dx*dx+dy*dy)
    
    if seg_len < 0.5:
        # Just draw a filled circle at this point
        ix, iy = int(round(x1)), int(round(y1))
        for oy in range(-sw//2-1, sw//2+2):
            r2 = (sw//2+1)**2 - oy*oy
            if r2 < 0: continue
            max_ox = int(math.sqrt(r2))
            for ox in range(-max_ox, max_ox+1):
                _pixel_set(ix+ox, iy+oy, data, w, h)
        return
    
    # Subdivide long segments to prevent diagonal aliasing
    if seg_len > sw * 0.4:
        mx = (x1+x2)/2; my = (y1+y2)/2
        _draw_segment(data, w, h, x1, y1, mx, my, sw)
        _draw_segment(data, w, h, mx, my, x2, y2, sw)
        return
    
    # Unit direction and left normal  
    ux = dx/seg_len; uy = dy/seg_len
    nx = -uy; ny = ux
    
    half_sw = sw // 2
    steps = max(3, int(seg_len * 2))  # two samples per pixel of segment length
    
    for s in range(steps + 1):
        t = s / max(steps, 1)
        cx = x1 + dx*t; cy = y1 + dy*t
        
        # Draw cross-section: perpendicular line with rounded ends
        radius = half_sw
        for oy in range(-radius-1, radius+2):
            r2 = (radius+1)*(radius+1) - oy*oy
            if r2 < 0: continue
            max_ox = int(math.sqrt(r2))
            for ox in range(-max_ox, max_ox+1):
                # Transform offset back to screen space
                px = int(round(cx + nx*ox + ux*oy))
                py = int(round(cy + ny*ox + uy*oy))
                _pixel_set(px, py, data, w, h)


# ── PNG encoder ─────────────────────────────────────────────────────────────

def _encode_png(width, height, pixels):
    """Encode RGBA pixel tuples into PNG bytes."""
    def chunk(ct, d):
        c = ct + d
        crc = struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
        return struct.pack(">I", len(d)) + c + crc
    
    sig = b'\x89PNG\r\n\x1a\n'
    ihdr = chunk(b'IHDR', struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            r,g,b,a = pixels[y*width+x]
            raw.extend([r,g,b,a])
    
    return sig + ihdr + chunk(b'IDAT', zlib.compress(bytes(raw))) + chunk(b'IEND', b'')


# ── Internal image builder ─────────────────────────────────────────────────

def _build_image_data(sharp, curve, confus, precis):
    """Build RGBA pixel data for a shape outline. Returns (pixels_tuple_list, w, h)."""
    
    points = generate_shape_points(sharp, curve, confus, precis)
    
    if not points:
        return [(0,0,0,0)], 400, 400
    
    # Center the shape
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    
    margin = 50
    w = int(max_x - min_x + 2*margin)
    h = int(max_y - min_y + 2*margin)
    if w % 2: w += 1
    if h % 2: h += 1
    
    cx_c = w/2.0; cy_c = h/2.0
    shifted = [(p[0] - (min_x+max_x)/2 + cx_c, 
                p[1] - (min_y+max_y)/2 + cy_c) for p in points]
    
    # Close the loop
    closed = shifted + [shifted[0]]
    
    # Render to RGBA bitmap
    data = bytearray(w * h * 4)
    sw = STROKE_W
    
    for i in range(len(closed)-1):
        x1, y1 = shifted[i][0], shifted[i][1]
        x2, y2 = closed[i+1][0], closed[i+1][1]
        _draw_segment(data, w, h, x1, y1, x2, y2, sw)
    
    pixels = [(data[i], data[i+1], data[i+2], data[i+3]) 
              for i in range(0, len(data), 4)]
    return pixels, w, h


# ── Public API ─────────────────────────────────────────────────────────────

def generate_and_save_image(sharpness=None, curviness=None, confusion=None, precision=None, out_dir=None):
    """Generate a shape/object image and save to disk.
    
    The object type is deterministically selected from a hash of the
    parameter values — same params always produce the same object.
    
    Args:
        sharpness:  [0.000-1.000] corner sharpness (default random)
        curviness:  [0.000-1.000] curve vs straight edges (default random)  
        confusion:  [0.000-1.000] regularity — 0=perfect, 1=wobbly but recognizable (default random)
        precision:  [0.000-1.000] tracing granularity (default random)
        out_dir:    Optional output directory (default: ./shapes/)
    
    Returns:
        str: Absolute path to the saved PNG file.
    
    Examples:
        from generate_shape import generate_and_save_image
        
        # Easy default shape:
        path = generate_and_save_image()
        
        # Specific request (same params always give same object):
        path = generate_and_save_image(0.6, 0.7, 0.3, 0.4)
        
        # Hard version of the same shape:
        path = generate_and_save_image(0.95, 0.95, 0.85, 0.95)
    """
    # Randomize parameters if not provided
    if sharpness is None:
        sharpness = round(random.random(), 3)
    if curviness is None:
        curviness = round(random.random(), 3)
    if confusion is None:
        confusion = round(random.random(), 3)
    if precision is None:
        precision = round(random.random(), 3)
    
    sharp   = _snap3(float(sharpness))
    curve   = _snap3(float(curviness))
    confus  = _snap3(float(confusion))
    precis  = _snap3(float(precision))
    
    if out_dir is None:
        out_dir = DEFAULT_DIR
    
    out_dir = os.path.abspath(out_dir)
    _ensure_dir(out_dir)
    
    pixels, w, h = _build_image_data(sharp, curve, confus, precis)
    png_bytes = _encode_png(w, h, pixels)
    
    ts = int(time.time() * 1000000)
    fn = f"shape_s{int(sharp*1000):03d}_c{int(curve*1000):03d}"
    fn += f"_f{int(confus*1000):03d}_p{int(precis*1000):03d}_{ts}.png"
    filepath = os.path.join(out_dir, fn)
    
    with open(filepath, "wb") as f:
        f.write(png_bytes)
    
    return filepath


# ── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate a transparent PNG cookie-cutting shape outline.")
    parser.add_argument("--sharpness",  type=float, default=None)
    parser.add_argument("--curviness",  type=float, default=None)
    parser.add_argument("--confusion",  type=float, default=None)
    parser.add_argument("--precision",  type=float, default=None)
    parser.add_argument("-o","--output", type=str, default=None,
                        help="Output directory (default: ./shapes/)")
    args = parser.parse_args()
    
    # Randomize CLI params if not provided on command line
    if args.sharpness is None:
        args.sharpness = round(random.random(), 3)
    if args.curviness is None:
        args.curviness = round(random.random(), 3)
    if args.confusion is None:
        args.confusion = round(random.random(), 3)
    if args.precision is None:
        args.precision = round(random.random(), 3)
    
    s,c,cf,p = (_snap3(args.sharpness), _snap3(args.curviness),
                _snap3(args.confusion), _snap3(args.precision))
    
    path = generate_and_save_image(s, c, cf, p, out_dir=args.output)
    print(f"Saved: {path}")
