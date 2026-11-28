"""Minimal PFH4/PFH5 index reader. index(path) -> list of (name, size, offset)."""
import struct, sys, os

def index(path):
    with open(path, 'rb') as f:
        magic = f.read(4)
        flags, npk, pksz, nf, fsz = struct.unpack('<5I', f.read(20))
        ver = magic.decode()
        hdr = 24
        if ver in ('PFH4', 'PFH5'):
            f.read(4); hdr += 4  # timestamp
        if ver == 'PFH5' and flags & 0x100:
            f.read(256); hdr += 256
        f.read(pksz)
        idx = f.read(fsz)
        data_start = hdr + pksz + fsz
        has_ts = bool(flags & 0x40)
        out = []
        p = 0
        off = data_start
        for _ in range(nf):
            size = struct.unpack_from('<I', idx, p)[0]; p += 4
            if has_ts:
                p += 4
            if ver == 'PFH5':
                p += 1
            e = idx.index(b'\0', p)
            name = idx[p:e].decode('utf-8', 'replace').replace('\\', '/').lower()
            p = e + 1
            out.append((name, size, off))
            off += size
        return out

def dds_info(f, off):
    f.seek(off)
    h = f.read(148)
    if h[:4] != b'DDS ':
        return None
    height, width = struct.unpack_from('<II', h, 12)
    mips = struct.unpack_from('<I', h, 28)[0]
    fourcc = h[84:88]
    rgbbits = struct.unpack_from('<I', h, 88)[0]
    caps2 = struct.unpack_from('<I', h, 112)[0]
    fmt = fourcc.decode('latin1') if fourcc != b'\0\0\0\0' else f'rgb{rgbbits}'
    if fourcc == b'DX10':
        fmt = 'dx10_%d' % struct.unpack_from('<I', h, 128)[0]
    return width, height, mips, fmt, bool(caps2 & 0x200)

if __name__ == '__main__':
    for n, s, o in index(sys.argv[1])[:20]:
        print(s, n)
