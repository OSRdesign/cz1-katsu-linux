# usage: swap_dtb.py kernel.itb original.dtb new.dtb out.itb
# replace one device tree inside a FIT image, keeping everything else byte for byte
import struct, sys, zlib, hashlib
fit, orig, dtb, out = sys.argv[1:]
b = open(fit, 'rb').read(); new = open(dtb, 'rb').read(); old = open(orig, 'rb').read()

def find_image():
    "name of the FIT image whose data is the original device tree"
    ost, ostr = struct.unpack_from('>II', b, 8); p = ost; path = []
    while True:
        t, = struct.unpack_from('>I', b, p); p += 4
        if t == 1:
            e = b.index(b'\0', p); path.append(b[p:e].decode()); p = (e + 4) & ~3
        elif t == 2: path.pop()
        elif t == 3:
            n, no = struct.unpack_from('>II', b, p); p += 8
            if path[1:2] == ['images'] and len(path) == 3 and b[ostr+no:b.index(b'\0', ostr+no)] == b'data' and b[p:p+n] == old:
                return path[2]
            p = (p + n + 3) & ~3
        elif t == 9:
            raise SystemExit('the original device tree is not in this kernel image')
image = find_image()
h = list(struct.unpack_from('>10I', b, 0))
magic, total, ost, ostr, orsv, ver, comp, cpu, sstr, sst = h
p = ost; path = []; s = bytearray(); done = []
while True:
    t, = struct.unpack_from('>I', b, p); start = p; p += 4
    if t == 1:
        e = b.index(b'\0', p); path.append(b[p:e].decode()); p = (e + 4) & ~3
    elif t == 2: path.pop()
    elif t == 3:
        n, no = struct.unpack_from('>II', b, p); p += 8
        name = b[ostr+no:b.index(b'\0', ostr+no)].decode(); data = b[p:p+n]; p = (p + n + 3) & ~3
        if path[1:3] == ['images', image] and path[-1].startswith('hash'):
            if name == 'algo': assert data.rstrip(b'\0') == b'crc32'
            if name == 'value':
                digest = struct.pack('>I', zlib.crc32(new))
                assert len(digest) == n
                s += struct.pack('>III', 3, n, no) + digest + b'\0' * (-n % 4); continue
        if path[1:] == ['images', image] and name == 'data':
            done.append(len(data))
            s += struct.pack('>III', 3, len(new), no) + new + b'\0' * (-len(new) % 4); continue
    elif t == 9:
        s += b[start:p]; break
    s += b[start:p]
assert len(done) == 1, done
strings = b[ostr:ostr+sstr]; rsv = b[orsv:ost]
ost2 = orsv + len(rsv); ostr2 = ost2 + len(s); total2 = ostr2 + len(strings)
hdr = struct.pack('>10I', magic, total2, ost2, ostr2, orsv, ver, comp, cpu, len(strings), len(s))
open(out, 'wb').write(hdr + b'\0' * (orsv - len(hdr)) + rsv + s + strings)
print('replaced', image, done[0], '->', len(new))
