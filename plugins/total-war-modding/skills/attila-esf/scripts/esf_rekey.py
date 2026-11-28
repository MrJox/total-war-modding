"""Make a copy of a game-built startpos.esf (e.g. The Dawnless Days') for another campaign key.

    python esf_rekey.py <in startpos.esf> <out startpos.esf> [--old main_attila_map] [--new rom_pro_wotr]

Why: RPFM's experimental startpos generator drops most army units (checked 2026-11-22), and a
game-run build needs the game started by hand. The prologue starts from exactly the War of the
Ring start, so its startpos can be the WotR one with the campaign key changed.

What changes: the string table entry that is exactly <old> (CAMPAIGN_SETUP in the compressed
inner ESF, CAMPAIGN_PREOPEN_MAP_INFO in the outer one). Strings that only contain <old>
(army legacy-name loc keys) stay as they are; their loc entries exist in pack1.

How: Attila CAAB files keep their string tables at the end and records point to strings by
index, so rewriting a table entry moves no offsets. The inner ESF is recompressed with the
original LZMA properties; the compressed array keeps its original length (zero padded after
the LZMA end marker, which the decoder never reads past), so no offset of the outer file moves
either. Only the u32 uncompressed size in COMPRESSED_DATA_INFO is rewritten in place.
"""
import argparse
import lzma
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "attila-modding", "scripts"))
import esf_read as E  # noqa: E402  (the toolkit's ESF reader)


def patch_ascii_table(d, old, new):
    """Rewrite the ASCII string table entry equal to old. Returns (new bytes, count)."""
    assert d[:4] == b"\xca\xab\x00\x00", "not a CAAB ESF"
    tables = struct.unpack_from("<I", d, 12)[0]
    p = tables
    n = struct.unpack_from("<H", d, p)[0]
    p += 2
    for _ in range(n):                      # record names
        ln = struct.unpack_from("<H", d, p)[0]
        p += 2 + ln
    n = struct.unpack_from("<I", d, p)[0]   # UTF-16 strings
    p += 4
    for _ in range(n):
        ln = struct.unpack_from("<H", d, p)[0]
        p += 2 + 2 * ln + 4
    n = struct.unpack_from("<I", d, p)[0]   # ASCII strings
    p += 4
    out = bytearray(d[:p])
    count = 0
    for _ in range(n):
        ln = struct.unpack_from("<H", d, p)[0]
        s = d[p + 2:p + 2 + ln]
        idx = d[p + 2 + ln:p + 6 + ln]
        if s == old:
            s = new
            count += 1
        out += struct.pack("<H", len(s)) + s + idx
        p += 6 + ln
    out += d[p:]
    return bytes(out), count


def find_array(d, node_name):
    """(offset, length) of the u8 array inside the first record node_name of the outer ESF."""
    root = E._Reader(d).root()
    cd = root.find(node_name)
    blob = next(c for c in cd.children if isinstance(c, bytes))
    off = d.find(blob)
    assert off > 0 and d.find(blob, off + 1) < 0
    return cd, off, len(blob)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--old", default="main_attila_map")
    ap.add_argument("--new", default="rom_pro_wotr")
    a = ap.parse_args()
    old, new = a.old.encode("ascii"), a.new.encode("ascii")

    d = open(a.src, "rb").read()
    cd, off, length = find_array(d, "COMPRESSED_DATA")
    info = cd.records("COMPRESSED_DATA_INFO")[0]
    size = next(c for c in info.children if isinstance(c, int) and not isinstance(c, bool))
    props = next(c for c in info.children if isinstance(c, bytes))

    inner = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(
        props + struct.pack("<Q", size) + d[off:off + length], max_length=size)
    assert len(inner) == size
    inner2, n_inner = patch_ascii_table(inner, old, new)
    if n_inner != 1:
        sys.exit("expected 1 inner string %r, found %d" % (old, n_inner))

    # recompress with the original properties (lc/lp/pb byte + dictionary size)
    pb_lp_lc = props[0]
    lc, rest = pb_lp_lc % 9, pb_lp_lc // 9
    lp, pb = rest % 5, rest // 5
    dict_size = struct.unpack("<I", props[1:5])[0]
    # Python's lzma ends the stream with an end marker. The game decodes with the LZMA SDK, which
    # stops at the known size or reads the marker; liblzma alone refuses a marker when the size is
    # known, so the check below decodes with "size unknown". (The game-built file has no marker.)
    flt = [{"id": lzma.FILTER_LZMA1, "lc": lc, "lp": lp, "pb": pb, "dict_size": dict_size,
            "preset": 9 | lzma.PRESET_EXTREME}]
    comp = lzma.compress(inner2, format=lzma.FORMAT_ALONE, filters=flt)
    assert comp[:5] == props, "LZMA properties changed: %s vs %s" % (comp[:5].hex(), props.hex())
    stream = comp[13:]
    if len(stream) > length:
        sys.exit("recompressed data (%d) is larger than the original array (%d)" % (len(stream), length))
    stream += b"\x00" * (length - len(stream))

    out = bytearray(d)
    out[off:off + length] = stream
    # uncompressed size in COMPRESSED_DATA_INFO, right after the array. CAAB stores small unsigned
    # ints compactly: type 0x16/0x17/0x18 + 1/2/3 bytes big endian, or 0x08 + u32 little endian.
    tail = bytes(out[off + length:off + length + 32])
    for t, k, enc in ((0x18, 3, "big"), (0x17, 2, "big"), (0x16, 1, "big"), (0x08, 4, "little")):
        pat = bytes([t]) + size.to_bytes(k, enc)
        i = tail.find(pat)
        if i >= 0:
            if len(inner2) >= 1 << (8 * k):
                sys.exit("new size does not fit the old size field")
            out[off + length + i + 1:off + length + i + 1 + k] = len(inner2).to_bytes(k, enc)
            break
    else:
        sys.exit("COMPRESSED_DATA_INFO size not found")

    out2, n_outer = patch_ascii_table(bytes(out), old, new)
    print("inner strings rewritten: %d, outer strings rewritten: %d" % (n_inner, n_outer))
    print("inner %d -> %d bytes, compressed %d of %d bytes used" % (size, len(inner2), len(comp) - 13, length))

    # check: decompress the result and compare everything except the string table
    check = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(
        props + b"\xff" * 8 + bytes(out2[off:off + length]), max_length=len(inner2))
    assert check == inner2, "round trip failed"
    os.makedirs(os.path.dirname(os.path.abspath(a.dst)), exist_ok=True)
    open(a.dst, "wb").write(out2)
    print("written", a.dst)


if __name__ == "__main__":
    main()
