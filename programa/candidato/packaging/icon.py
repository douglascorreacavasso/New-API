"""Generate an original multi-size ICO using only the standard library."""
import struct
from pathlib import Path

sizes = (16, 32, 48, 64)
entries = []
offset = 6 + 16 * len(sizes)
for n in sizes:
    px = bytearray()
    for y in reversed(range(n)):
        for x in range(n):
            u,v = (x+.5)/n,(y+.5)/n
            border = not (.06 < u < .94 and .06 < v < .94)
            bars = (.25<u<.38 and .23<v<.77) or (.25<u<.73 and .23<v<.36) or (.25<u<.63 and .44<v<.56)
            spark = abs(u-.70) + abs(v-.73) < .13
            r,g,b,a = (0,0,0,0) if border else (250,176,95,255) if bars or spark else (27,34,48,255)
            px.extend((b,g,r,a))
    blob = struct.pack("<IIIHHIIIIII",40,n,n*2,1,32,0,len(px),0,0,0,0) + px + bytes(((n+31)//32)*4*n)
    entries.append((struct.pack("<BBBBHHII",n,n,0,0,1,32,len(blob),offset),blob))
    offset += len(blob)
Path(__file__).with_name("forja.ico").write_bytes(struct.pack("<HHH",0,1,len(sizes))+b"".join(x for x,_ in entries)+b"".join(y for _,y in entries))
