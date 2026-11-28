"""Reader and byte-exact writer for Attila .cs2.parsed version 13 (building technical files).

    python cs2v13.py <file.cs2.parsed> [more files]    # print pieces, destruct levels, collision sizes, bbox, counts
    import cs2v13; x = cs2v13.parse(open(path, "rb").read()); data = cs2v13.write(x)   # data == original bytes

Faces in collision meshes are 81 bytes (the older spec said 77). Unknown fields are kept as uk_*/int_*/f_* so the
round trip is exact; edit x["pieces"][i]["destructs"][j] (col verts/tris, bbox, vfx, ...) and write() it back.
Verified against the RPFM fork's cs2_parsed v13 reader. Version 11 files (older ToB/Rome II style) are not handled.
"""
import sys, struct, json
class R:
    def __init__(s, b): s.b = b; s.o = 0
    def i32(s): v = struct.unpack_from("<i", s.b, s.o)[0]; s.o += 4; return v
    def u32(s): v = struct.unpack_from("<I", s.b, s.o)[0]; s.o += 4; return v
    def i16(s): v = struct.unpack_from("<h", s.b, s.o)[0]; s.o += 2; return v
    def u8(s): v = s.b[s.o]; s.o += 1; return v
    def f(s, n=1): v = struct.unpack_from("<%df" % n, s.b, s.o); s.o += 4*n; return v
    def us(s): n = struct.unpack_from("<H", s.b, s.o)[0]; s.o += 2; t = s.b[s.o:s.o+2*n].decode("utf-16-le"); s.o += 2*n; return t
    def o3(s): return [s.f(3) for _ in range(s.u32())]
def col(r):
    c = {"name": r.us(), "uk": (r.i32(), r.i32())}
    c["verts"] = [r.f(3) for _ in range(r.u32())]
    tris = []
    for _ in range(r.u32()):
        t = struct.unpack_from("<ib" + "i"*19, r.b, r.o); r.o += 81; tris.append(t)
    c["tris"] = tris
    return c
def parse(b):
    r = R(b); ver = r.u32(); assert ver == 13, ver
    out = {"bbox": r.f(6), "flag": (r.us(), r.f(16)), "int_1": r.i32(), "pieces": []}
    for _ in range(r.u32()):
        p = {"name": r.us(), "node": r.us(), "tf": r.f(16), "int_3": r.i32(), "destructs": []}
        for _ in range(r.u32()):
            d = {"name": r.us(), "index": r.u32(), "col": col(r), "windows": r.i32(), "doors": r.i32()}
            d["gates"] = [(col(r), col(r), r.u32(), r.u32()) for _ in range(r.i32())]
            d["outlines"] = [(r.us(), r.o3(), r.u32()) for _ in range(r.u32())]
            d["pipes"] = [(r.us(), r.o3(), r.i32()) for _ in range(r.u32())]
            d["orange"] = [[(r.f(2), r.u32()) for _ in range(r.u32())] for _ in range(r.u32())]
            d["platforms"] = [(r.f(3), r.o3(), r.u8(), r.u8(), r.u8()) for _ in range(r.u32())]
            d["uk_2"] = r.i32(); d["bbox"] = r.f(6); d["cannons"] = r.i32()
            d["arrows"] = [(r.us(), r.f(16)) for _ in range(r.u32())]
            d["docking_points"] = r.i32()
            d["soft"] = [(r.us(), r.f(16), r.i16(), r.f(2)) for _ in range(r.u32())]
            d["uk_7"] = r.i32()
            d["file_refs"] = [(r.us(), r.us(), r.f(16), r.i16()) for _ in range(r.u32())]
            d["ef_lines"] = [(r.us(), r.i32(), r.f(3), r.f(3), r.f(3), r.u32()) for _ in range(r.u32())]
            d["docking_lines"] = [(r.us(), r.f(2), r.f(2), r.f(2)) for _ in range(r.u32())]
            d["vfx"] = [(r.us(), r.f(16)) for _ in range(r.u32())]
            d["vfx_att"] = [(r.us(), r.f(16)) for _ in range(r.u32())]
            d["bin1"] = [[r.i16() for _ in range(r.u32())] for _ in range(r.u32())]
            d["bin2"] = [[r.i16() for _ in range(r.u32())] for _ in range(r.u32())]
            p["destructs"].append(d)
        p["f_6"] = r.f()[0]
        out["pieces"].append(p)
    out["_end"] = r.o; out["_size"] = len(b)
    return out
def summary(path):
    x = parse(open(path, "rb").read())
    print("##", path.replace("\\", "/").split("/")[-1], "consumed %d/%d" % (x["_end"], x["_size"]), "bbox", ["%.2f" % v for v in x["bbox"]], "int_1", x["int_1"])
    for p in x["pieces"]:
        t = p["tf"]
        print("  %s node=%r pos=(%.2f,%.2f,%.2f) int_3=%d f_6=%.3g" % (p["name"], p["node"], t[12], t[13], t[14], p["int_3"], p["f_6"]))
        for d in p["destructs"]:
            c = d["col"]
            print("    %-19s i=%d col=%r v=%d t=%d uk=%s | win=%d door=%d gates=%d outl=%s pipes=%s orange=%d plat=%d hp?=%d bbox=%s cann=%d arrows=%d dockpts=%d soft=%d uk7=%d files=%d ef=%d dockl=%d vfx=%d/%d bin=%d/%d" % (
                d["name"], d["index"], c["name"], len(c["verts"]), len(c["tris"]), c["uk"], d["windows"], d["doors"], len(d["gates"]),
                [(o[0], len(o[1]), o[2]) for o in d["outlines"]], [(q[0], len(q[1]), q[2]) for q in d["pipes"]], len(d["orange"]), len(d["platforms"]), d["uk_2"],
                ["%.2f" % v for v in d["bbox"]], d["cannons"], len(d["arrows"]), d["docking_points"], len(d["soft"]), d["uk_7"], len(d["file_refs"]), len(d["ef_lines"]), len(d["docking_lines"]), len(d["vfx"]), len(d["vfx_att"]), len(d["bin1"]), len(d["bin2"])))
if __name__ == "__main__":
    for p in sys.argv[1:]: summary(p)

# ---------------- writer (mirror of parse) ----------------
class W:
    def __init__(s): s.p = []
    def i32(s, v): s.p.append(struct.pack("<i", v))
    def u32(s, v): s.p.append(struct.pack("<I", v))
    def i16(s, v): s.p.append(struct.pack("<h", v))
    def u8(s, v): s.p.append(bytes([v]))
    def f(s, vals): s.p.append(struct.pack("<%df" % len(vals), *vals))
    def us(s, t): b = t.encode("utf-16-le"); s.p.append(struct.pack("<H", len(b)//2) + b)
    def o3(s, pts): s.u32(len(pts)); [s.f(p) for p in pts]
    def bytes(s): return b"".join(s.p)
def wcol(w, c):
    w.us(c["name"]); w.i32(c["uk"][0]); w.i32(c["uk"][1])
    w.u32(len(c["verts"])); [w.f(v) for v in c["verts"]]
    w.u32(len(c["tris"])); [w.p.append(struct.pack("<ib" + "i"*19, *t)) for t in c["tris"]]
def write(x):
    w = W(); w.u32(13); w.f(x["bbox"]); w.us(x["flag"][0]); w.f(x["flag"][1]); w.i32(x["int_1"])
    w.u32(len(x["pieces"]))
    for p in x["pieces"]:
        w.us(p["name"]); w.us(p["node"]); w.f(p["tf"]); w.i32(p["int_3"]); w.u32(len(p["destructs"]))
        for d in p["destructs"]:
            w.us(d["name"]); w.u32(d["index"]); wcol(w, d["col"]); w.i32(d["windows"]); w.i32(d["doors"])
            w.i32(len(d["gates"]))
            for g in d["gates"]: wcol(w, g[0]); wcol(w, g[1]); w.u32(g[2]); w.u32(g[3])
            w.u32(len(d["outlines"])); [(w.us(o[0]), w.o3(o[1]), w.u32(o[2])) for o in d["outlines"]]
            w.u32(len(d["pipes"])); [(w.us(q[0]), w.o3(q[1]), w.i32(q[2])) for q in d["pipes"]]
            w.u32(len(d["orange"]))
            for th in d["orange"]:
                w.u32(len(th)); [(w.f(v), w.u32(t)) for v, t in th]
            w.u32(len(d["platforms"])); [(w.f(pl[0]), w.o3(pl[1]), w.u8(pl[2]), w.u8(pl[3]), w.u8(pl[4])) for pl in d["platforms"]]
            w.i32(d["uk_2"]); w.f(d["bbox"]); w.i32(d["cannons"])
            w.u32(len(d["arrows"])); [(w.us(a[0]), w.f(a[1])) for a in d["arrows"]]
            w.i32(d["docking_points"])
            w.u32(len(d["soft"])); [(w.us(sc[0]), w.f(sc[1]), w.i16(sc[2]), w.f(sc[3])) for sc in d["soft"]]
            w.i32(d["uk_7"])
            w.u32(len(d["file_refs"])); [(w.us(fr[0]), w.us(fr[1]), w.f(fr[2]), w.i16(fr[3])) for fr in d["file_refs"]]
            w.u32(len(d["ef_lines"])); [(w.us(e[0]), w.i32(e[1]), w.f(e[2]), w.f(e[3]), w.f(e[4]), w.u32(e[5])) for e in d["ef_lines"]]
            w.u32(len(d["docking_lines"])); [(w.us(dl[0]), w.f(dl[1]), w.f(dl[2]), w.f(dl[3])) for dl in d["docking_lines"]]
            w.u32(len(d["vfx"])); [(w.us(v[0]), w.f(v[1])) for v in d["vfx"]]
            w.u32(len(d["vfx_att"])); [(w.us(v[0]), w.f(v[1])) for v in d["vfx_att"]]
            for key in ("bin1", "bin2"):
                w.u32(len(d[key]))
                for arr in d[key]: w.u32(len(arr)); [w.i16(v) for v in arr]
        w.f([p["f_6"]])
    return w.bytes()
