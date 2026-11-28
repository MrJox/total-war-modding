"""TEST ONLY: change one AI recruit-allocation location id in an Attila save.

    python patch_alloc_region.py IN.save OUT.save MOBILE_ID OLD_LOC NEW_LOC

Finds the CAI_ALLOCATED_FORCE_INFORMATION_VECTOR entry that starts with MOBILE_ID (the CAI
resource-mobile id), replaces its location id OLD_LOC with NEW_LOC (same ESF encoding length
required), recompresses COMPRESSED_DATA with the original LZMA properties and fixes the outer
size fields (fixed 5-byte base-128 in Attila saves) and the string-table offset. The result is
re-read and checked before it is written.
"""
import lzma
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "attila-modding", "scripts"))
from esf_read import _Reader, load_bytes  # noqa: E402


def enc_int(v):
    for t, k, order in ((0x16, 1, 'little'), (0x17, 2, 'little'), (0x18, 3, 'big')):
        if v < (1 << (8 * k)):
            return bytes([t]) + v.to_bytes(k, order)
    return b'\x08' + struct.pack('<I', v)


def size5(v):
    out = []
    for i in range(5):
        out.append((v >> (7 * (4 - i))) & 0x7f)
    return bytes([b | 0x80 for b in out[:4]] + [out[4]])


def main():
    src, dst, mob, old, new = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    d = open(src, 'rb').read()
    R = _Reader(d)
    # outer layout: root(long hdr at 16, size at 20) > COMPRESSED_DATA > u8 array, COMPRESSED_DATA_INFO
    rsz, rp = R.size(20)
    assert rp - 20 == 5
    p = rp
    while True:
        v, p2 = R.node(p)
        if getattr(v, 'name', None) == 'COMPRESSED_DATA':
            cd_hdr = p
            break
        p = p2
    t = d[cd_hdr]
    q = cd_hdr + (4 if t & 0x20 else 2)
    cd_size_pos = q
    cd_sz, q = R.size(q)
    assert q - cd_size_pos == 5
    arr_pos = q
    assert d[arr_pos] == 0x46
    arr_size_pos = arr_pos + 1
    arr_sz, data_pos = R.size(arr_size_pos)
    assert data_pos - arr_size_pos == 5
    comp = d[data_pos:data_pos + arr_sz]
    info = load_bytes(d, unpack=False).find('COMPRESSED_DATA').records('COMPRESSED_DATA_INFO')[0]
    usize = next(c for c in info.children if isinstance(c, int) and not isinstance(c, bool))
    props = next(c for c in info.children if isinstance(c, bytes))
    inner = bytearray(lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(props + struct.pack('<Q', usize) + comp, max_length=usize))
    assert len(inner) == usize

    # find the allocation entry: values mob, ..., old at index 11
    IR = _Reader(bytes(inner))
    pat = enc_int(mob)
    hits = []
    i = inner.find(pat)
    while i >= 0:
        try:
            pp = i; vals = []; offs = []
            for _ in range(15):
                offs.append(pp); v, pp = IR.node(pp); vals.append(v)
            if vals[0] == mob and len(vals) == 15 and vals[11] == old:
                hits.append(offs[11])
        except Exception:
            pass
        i = inner.find(pat, i + 1)
    if len(hits) != 1:
        sys.exit("expected exactly one allocation entry for mobile %d with location %d, found %d" % (mob, old, len(hits)))
    o = hits[0]
    a, b = enc_int(old), enc_int(new)
    assert len(a) == len(b) and bytes(inner[o:o + len(a)]) == a, (inner[o:o + 4].hex(), a.hex())
    inner[o:o + len(a)] = b
    print("patched inner offset 0x%x: %s -> %s" % (o, a.hex(), b.hex()))

    lc = props[0] % 9; rest = props[0] // 9; lp = rest % 5; pb = rest // 5
    dict_size = struct.unpack('<I', props[1:5])[0]
    c = lzma.LZMACompressor(format=lzma.FORMAT_ALONE, filters=[{"id": lzma.FILTER_LZMA1, "dict_size": dict_size, "lc": lc, "lp": lp, "pb": pb}])
    alone = c.compress(bytes(inner)) + c.flush()
    assert alone[:5] == props, (alone[:5].hex(), props.hex())
    newcomp = alone[13:]
    delta = len(newcomp) - len(comp)
    out = bytearray(d[:data_pos]) + newcomp + d[data_pos + arr_sz:]
    out[arr_size_pos:arr_size_pos + 5] = size5(arr_sz + delta)
    out[cd_size_pos:cd_size_pos + 5] = size5(cd_sz + delta)
    out[20:25] = size5(rsz + delta)
    tab = struct.unpack_from('<I', d, 12)[0]
    struct.pack_into('<I', out, 12, tab + delta)
    out = bytes(out)

    # verify: the stream ends with an end-of-stream marker (Python's encoder always writes one); a
    # decoder that knows the size (the game) stops before it, liblzma with a known size rejects it,
    # so decode with "size unknown" and compare with the patched bytes
    back = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(props + bytes([255]) * 8 + newcomp)
    assert back == bytes(inner), "round trip mismatch"
    print("round trip ok (%d bytes)" % len(back))
    import esf_read as E
    E._decompress = lambda node: back
    chk = load_bytes(out)
    found = False
    for node, path in chk.walk():
        if path and str(path[-1]).endswith('CAI_ALLOCATED_FORCE_INFORMATION_VECTOR') or (isinstance(path, tuple) and path and path[-1] == 'CAI_ALLOCATED_FORCE_INFORMATION_VECTOR'):
            v = node.values()
            if v and len(v) > 12 and v[1] == mob:
                print("verify:", v); found = v[12] == new
    if not found:
        sys.exit("verification failed; nothing written")
    open(dst, 'wb').write(out)
    print("wrote %s (%d bytes, compressed %d -> %d)" % (dst, len(out), len(comp), len(newcomp)))


main()
