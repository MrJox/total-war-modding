"""Minimal DXBC (SM4/SM5) container + SHEX operand rewriter for CA .fxc files.

A CA .fxc is a CA header followed by a DXBC container that runs to the end of the file (no size field in the CA header).
This module:
  - splits / rebuilds the DXBC container and recomputes its checksum (D3D's modified MD5),
  - walks SHEX/SHDR instructions generically (instruction length from the opcode token, operands parsed until the end),
  - replaces constant-buffer source operands cbS[R].comp with immediate literals, or remaps them to another cb register.
"""
import struct

# ---------------------------------------------------------------- checksum (MD5 with D3D's own final block)
_S = [7, 12, 17, 22] * 4 + [5, 9, 14, 20] * 4 + [4, 11, 16, 23] * 4 + [6, 10, 15, 21] * 4
_K = [int(abs(__import__('math').sin(i + 1)) * 2 ** 32) & 0xffffffff for i in range(64)]


def _rotl(x, c):
    return ((x << c) | (x >> (32 - c))) & 0xffffffff


def _md5_block(state, block):
    M = struct.unpack('<16I', block)
    a, b, c, d = state
    for i in range(64):
        if i < 16:
            f, g = (b & c) | (~b & d), i
        elif i < 32:
            f, g = (d & b) | (~d & c), (5 * i + 1) % 16
        elif i < 48:
            f, g = b ^ c ^ d, (3 * i + 5) % 16
        else:
            f, g = c ^ (b | ~d & 0xffffffff), (7 * i) % 16
        f = (f + a + _K[i] + M[g]) & 0xffffffff
        a, d, c = d, c, b
        b = (b + _rotl(f, _S[i])) & 0xffffffff
    return [(x + y) & 0xffffffff for x, y in zip(state, (a, b, c, d))]


def dxbc_checksum(container):
    """Checksum over container[20:], as d3dcompiler computes it."""
    data = container[20:]
    n = len(data)
    bits = n * 8
    state = [0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476]
    full = n & ~63
    for o in range(0, full, 64):
        state = _md5_block(state, data[o:o + 64])
    last = data[full:]
    if len(last) >= 56:
        blk = last + b'\x80' + b'\0' * (63 - len(last))
        state = _md5_block(state, blk)
        tail = struct.pack('<I', bits) + b'\0' * 56 + struct.pack('<I', (bits >> 2) | 1)
        state = _md5_block(state, tail)
    else:
        blk = struct.pack('<I', bits) + last + b'\x80'
        blk += b'\0' * (60 - len(blk)) + struct.pack('<I', (bits >> 2) | 1)
        state = _md5_block(state, blk)
    return struct.pack('<4I', *state)


# ---------------------------------------------------------------- container
def split(fxc):
    i = fxc.find(b'DXBC')
    return fxc[:i], fxc[i:]


def chunks(dx):
    n = struct.unpack_from('<I', dx, 28)[0]
    out = []
    for k in range(n):
        off = struct.unpack_from('<I', dx, 32 + 4 * k)[0]
        fcc = dx[off:off + 4]
        sz = struct.unpack_from('<I', dx, off + 4)[0]
        out.append([fcc, dx[off + 8:off + 8 + sz]])
    return out


def build(dx_orig, chs):
    hdr_len = 32 + 4 * len(chs)
    body = b''
    offs = []
    for fcc, data in chs:
        offs.append(hdr_len + len(body))
        body += fcc + struct.pack('<I', len(data)) + data
    total = hdr_len + len(body)
    head = b'DXBC' + b'\0' * 16 + dx_orig[20:24] + struct.pack('<II', total, len(chs)) + b''.join(struct.pack('<I', o) for o in offs)
    c = head + body
    return c[:4] + dxbc_checksum(c) + c[20:]


# ---------------------------------------------------------------- RDEF (cbuffer slots + variable offsets)
def _cstr(b, o):
    return b[o:b.index(b'\0', o)].decode('latin1')


def rdef(data):
    ncb, cbo, nres, reso, ver, typ = struct.unpack_from('<IIIIHH', data, 0)
    slots = {}
    for k in range(nres):
        name, t, rt, dim, ns, bp, bc, fl = struct.unpack_from('<8I', data, reso + 32 * k)
        if t == 0:  # D3D_SIT_CBUFFER
            slots[_cstr(data, name)] = bp
    cbs = {}
    vsize = 24 if ver < 0x500 else 40
    for k in range(ncb):
        name, nv, vo, size, fl, ty = struct.unpack_from('<6I', data, cbo + 24 * k)
        vs = {}
        for j in range(nv):
            vn, so, sz, vfl = struct.unpack_from('<4I', data, vo + vsize * j)
            vs[_cstr(data, vn)] = (so, sz)
        cbs[_cstr(data, name)] = vs
    return slots, cbs


# ---------------------------------------------------------------- SHEX walking
DECL_OPCODES = set(range(0x58, 0x6b)) | set(range(0x8f, 0xa3)) | {0x71, 0x72, 0x73, 0x74}
OP_CUSTOMDATA = 0x35
T_IMM32, T_IMM64, T_CB = 4, 5, 8


class ParseError(Exception):
    pass


def _operand(tok, i):
    """Parse one operand at tok[i]. Returns (end_index, info dict)."""
    t = tok[i]
    info = dict(start=i, num=t & 3, sel=(t >> 2) & 3, comp=(t >> 4) & 0xff, type=(t >> 12) & 0xff,
                dim=(t >> 20) & 3, rep=[(t >> 22) & 7, (t >> 25) & 7, (t >> 28) & 7], mod=0, ext_at=None)
    i += 1
    ext = t >> 31
    while ext:
        e = tok[i]
        if e & 0x3f == 1:
            info['mod'] = (e >> 6) & 0xff
            info['ext_at'] = i
        ext = e >> 31
        i += 1
    if info['type'] == T_IMM32:
        return i + (1 if info['num'] == 1 else 4), info
    if info['type'] == T_IMM64:
        return i + (2 if info['num'] == 1 else 8), info
    idx = []
    for d in range(info['dim']):
        r = info['rep'][d]
        if r == 0:
            idx.append(('imm', tok[i])); i += 1
        elif r == 1:
            idx.append(('imm64', None)); i += 2
        elif r == 2:
            i, _ = _operand(tok, i); idx.append(('rel', None))
        elif r == 3:
            i += 1; i, _ = _operand(tok, i); idx.append(('rel', None))
        elif r == 4:
            i += 2; i, _ = _operand(tok, i); idx.append(('rel', None))
        else:
            raise ParseError('index rep %d' % r)
    info['idx'] = idx
    info['end'] = i
    return i, info


def _components(info):
    if info['num'] != 2:
        return None
    if info['sel'] == 1:   # swizzle
        return [(info['comp'] >> (2 * k)) & 3 for k in range(4)]
    if info['sel'] == 2:   # select 1
        return [info['comp'] & 3]
    return None            # mask mode on a source: not handled


def _f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def _apply_mod(v, mod):
    if mod in (2, 3):
        v = abs(v)
    if mod in (1, 3):
        v = -v
    return v


def rewrite(shex, consts, remap):
    """consts: {(slot, reg, comp): float}; remap: {(slot, reg, comp): (slot2, reg2, comp2)}.
    Returns (new_shex_bytes, n_const, n_remap, problems)."""
    tok = list(struct.unpack('<%dI' % (len(shex) // 4), shex))
    out = tok[:2]
    i = 2
    n_c = n_r = 0
    problems = []
    while i < len(tok):
        t = tok[i]
        op = t & 0x7ff
        if op == OP_CUSTOMDATA:
            ln = tok[i + 1]
            out += tok[i:i + ln]; i += ln; continue
        ln = (t >> 24) & 0x7f
        if ln == 0:
            raise ParseError('zero-length instruction at %d' % i)
        end = i + ln
        if op in DECL_OPCODES:
            out += tok[i:end]; i = end; continue
        j = i + 1
        ext = t >> 31
        while ext:
            ext = tok[j] >> 31; j += 1
        new = tok[i:j]
        while j < end:
            k, info = _operand(tok, j)
            seg = tok[j:k]
            if info['type'] == T_CB and info['dim'] == 2 and all(x[0] == 'imm' for x in info['idx']):
                slot, reg = info['idx'][0][1], info['idx'][1][1]
                comps = _components(info)
                keys = [(slot, reg, c) for c in comps] if comps else []
                hitc = [c for c in keys if c in consts]
                hitr = [c for c in keys if c in remap]
                if hitc and len(hitc) == len(keys):
                    vals = [_apply_mod(consts[c], info['mod']) for c in keys]
                    if len(vals) == 1:
                        seg = [0x00004001, _f2u(vals[0])]
                    else:
                        seg = [0x00004002] + [_f2u(v) for v in vals]
                    n_c += 1
                elif hitr and len(hitr) == len(keys):
                    targets = [remap[c] for c in keys]
                    s2, r2 = {(a, b) for a, b, _ in targets}.pop(), None
                    if len({(a, b) for a, b, _ in targets}) != 1:
                        problems.append('mixed remap at %d' % j)
                    else:
                        s2, r2 = targets[0][0], targets[0][1]
                        tok0 = tok[j] & ~(0xff << 4)
                        if info['sel'] == 1:
                            sw = 0
                            for q, (_, _, c2) in enumerate(targets):
                                sw |= c2 << (2 * q)
                        else:
                            sw = targets[0][2]
                        seg = list(seg)
                        seg[0] = tok0 | (sw << 4)
                        # indices are the last two dwords of an immediate-indexed 2D operand
                        seg[-2], seg[-1] = s2, r2
                        n_r += 1
                elif hitc or hitr:
                    problems.append('operand mixes patched and unpatched components at token %d' % j)
            new += seg
            j = k
        if j != end:
            raise ParseError('operand parse overran instruction at %d' % i)
        new[0] = (new[0] & ~(0x7f << 24)) | (len(new) << 24)
        if len(new) > 0x7f:
            raise ParseError('instruction too long')
        out += new
        i = end
    out[1] = len(out)
    return struct.pack('<%dI' % len(out), *out), n_c, n_r, problems
