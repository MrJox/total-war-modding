"""Numpy DDS decoder (DXT1/3/5, uncompressed 32/24/8-bit) for one mip level. decode(bytes, level) -> HxWx4 uint8."""
import numpy as np, struct

def header(b):
    h, w = struct.unpack_from('<II', b, 12)
    mips = max(1, struct.unpack_from('<I', b, 28)[0])
    pf_flags = struct.unpack_from('<I', b, 80)[0]
    fourcc = b[84:88]
    bits = struct.unpack_from('<I', b, 88)[0]
    masks = struct.unpack_from('<4I', b, 92)
    off = 128
    if fourcc == b'DX10':
        off += 20
    return w, h, mips, fourcc, bits, masks, off, pf_flags

def level_size(fmt, bits, w, h):
    if fmt in (b'DXT1',):
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 8
    if fmt in (b'DXT3', b'DXT5'):
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16
    return w * h * bits // 8

def levels(b):
    w, h, mips, fmt, bits, masks, off, _ = header(b)
    out = []
    for i in range(mips):
        lw, lh = max(1, w >> i), max(1, h >> i)
        s = level_size(fmt, bits, lw, lh)
        out.append((lw, lh, off, s))
        off += s
    return out

def _565(c):
    r = ((c >> 11) & 31).astype(np.float32) * 255 / 31
    g = ((c >> 5) & 63).astype(np.float32) * 255 / 63
    bl = (c & 31).astype(np.float32) * 255 / 31
    return np.stack([r, g, bl], -1)

def _color(blk, dxt1):
    c0 = blk[:, 0].astype(np.uint32) | (blk[:, 1].astype(np.uint32) << 8)
    c1 = blk[:, 2].astype(np.uint32) | (blk[:, 3].astype(np.uint32) << 8)
    idx = blk[:, 4].astype(np.uint32) | (blk[:, 5].astype(np.uint32) << 8) | (blk[:, 6].astype(np.uint32) << 16) | (blk[:, 7].astype(np.uint32) << 24)
    p0, p1 = _565(c0), _565(c1)
    four = (c0 > c1) | (not dxt1)
    p2 = np.where(four[:, None], (2 * p0 + p1) / 3, (p0 + p1) / 2)
    p3 = np.where(four[:, None], (p0 + 2 * p1) / 3, 0)
    pal = np.stack([p0, p1, p2, p3], 1)  # N,4,3
    a3 = np.where(four, 255, 0)
    sel = np.stack([(idx >> (2 * k)) & 3 for k in range(16)], 1)  # N,16
    rgb = np.take_along_axis(pal, sel[:, :, None].astype(np.int64), 1)
    alpha = np.where(sel == 3, a3[:, None], 255) if dxt1 else np.full(sel.shape, 255)
    return rgb, alpha

def _alpha5(blk):
    a0 = blk[:, 0].astype(np.float32); a1 = blk[:, 1].astype(np.float32)
    bits = np.zeros(len(blk), np.uint64)
    for k in range(6):
        bits |= blk[:, 2 + k].astype(np.uint64) << np.uint64(8 * k)
    sel = np.stack([(bits >> np.uint64(3 * k)) & np.uint64(7) for k in range(16)], 1).astype(np.int64)
    eight = a0 > a1
    pal = [a0, a1]
    for i in range(1, 7):
        pal.append(np.where(eight, ((7 - i) * a0 + i * a1) / 7, 0))
    for i in range(1, 5):
        pal[1 + i] = np.where(eight, pal[1 + i], ((5 - i) * a0 + i * a1) / 5)
    pal[6] = np.where(eight, pal[6], 0); pal[7] = np.where(eight, pal[7], 255)
    pal = np.stack(pal, 1)
    return np.take_along_axis(pal, sel, 1)

def decode(b, level=0):
    w, h, mips, fmt, bits, masks, _, _ = header(b)
    lw, lh, off, s = levels(b)[level]
    raw = np.frombuffer(b, np.uint8, s, off)
    if fmt in (b'DXT1', b'DXT3', b'DXT5'):
        bw, bh = max(1, (lw + 3) // 4), max(1, (lh + 3) // 4)
        bs = 8 if fmt == b'DXT1' else 16
        blk = raw.reshape(-1, bs)
        if fmt == b'DXT1':
            rgb, a = _color(blk, True)
        else:
            rgb, _ = _color(blk[:, 8:], False)
            if fmt == b'DXT5':
                a = _alpha5(blk[:, :8])
            else:
                ab = blk[:, :8]
                a = np.stack([((ab[:, k // 2] >> (4 * (k % 2))) & 15) * 17 for k in range(16)], 1)
        img = np.concatenate([rgb, a[:, :, None]], -1).reshape(bh, bw, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(bh * 4, bw * 4, 4)
        return np.clip(img[:lh, :lw], 0, 255).astype(np.uint8)
    # uncompressed
    if bits == 32:
        v = raw.view('<u4').reshape(lh, lw)
    elif bits == 24:
        r3 = raw.reshape(lh, lw, 3).astype(np.uint32); v = r3[..., 0] | (r3[..., 1] << 8) | (r3[..., 2] << 16)
    elif bits == 8:
        v = raw.reshape(lh, lw).astype(np.uint32)
    else:
        raise ValueError('bits %d' % bits)
    out = []
    for m in masks:
        if m == 0:
            out.append(np.full(v.shape, 255, np.uint8)); continue
        sh = (m & -m).bit_length() - 1
        mx = m >> sh
        out.append(((v & m) >> sh).astype(np.float32) * 255 / mx)
    if bits == 8:
        out = [v.astype(np.float32)] * 3 + [np.full(v.shape, 255, np.float32)]
    return np.clip(np.stack(out, -1), 0, 255).astype(np.uint8)
