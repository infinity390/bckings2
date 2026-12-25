import numpy as np
from OpenGL.GL import *

_cache = {}

def loft(rings, color, cut=None, cover=None, n=28):
    """rings: (y, rx, rz, zoffset) top to bottom. Below fraction `cut` use `cover`."""
    key = (tuple(rings), color, cut, cover)
    if key not in _cache:
        r = np.array(rings, float)
        t = np.linspace(0, 1, len(r))
        tt = np.linspace(0, 1, 24)
        if cut is not None and 0 < cut < 1:
            tt = np.sort(np.append(tt, [cut-1e-3, cut+1e-3]))
        y, rx, rz, zo = (np.interp(tt, t, r[:,i]) for i in range(4))
        under = tt > (cut if cut is not None else 2)
        col = np.where(under[:,None], cover or color, color)
        a = np.linspace(0, 2*np.pi, n)
        v = np.stack([np.outer(rx, np.cos(a)),
                      np.repeat(y[:,None], n, 1),
                      np.outer(rz, np.sin(a)) + zo[:,None]], -1)
        nrm = np.cross(np.gradient(v, axis=1), np.gradient(v, axis=0))
        out = v.copy(); out[...,1] = 0; out[...,2] -= zo[:,None]
        if np.sum(nrm*out) < 0: nrm = -nrm
        idx = np.arange(len(tt)*n).reshape(len(tt), n)
        quads = np.stack([idx[:-1,:-1], idx[1:,:-1], idx[1:,1:], idx[:-1,1:]], -1)
        _cache[key] = (v.reshape(-1,3).astype(np.float32),
                       nrm.reshape(-1,3).astype(np.float32),
                       np.repeat(col, n, 0).astype(np.float32),
                       quads.ravel().astype(np.uint32))
    v, nr, c, q = _cache[key]
    for state in (GL_VERTEX_ARRAY, GL_NORMAL_ARRAY, GL_COLOR_ARRAY):
        glEnableClientState(state)
    glVertexPointer(3, GL_FLOAT, 0, v)
    glNormalPointer(GL_FLOAT, 0, nr)
    glColorPointer(3, GL_FLOAT, 0, c)
    glDrawElements(GL_QUADS, len(q), GL_UNSIGNED_INT, q)

def blob(x, y, z, rx, ry, rz, color):
    a = np.linspace(0, np.pi, 11)
    rings = [(float(ry*np.cos(i)), float(rx*np.sin(i)), float(rz*np.sin(i)), 0.) for i in a]
    glPushMatrix(); glTranslatef(x, y, z); loft(rings, color, n=18); glPopMatrix()
