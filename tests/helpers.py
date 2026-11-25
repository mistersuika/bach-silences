"""Small shared fixtures for the tests."""

SAMPLE = """!!!COM: Anonymous
!!!OTL: Test chorale
**kern\t**kern\t**kern\t**kern
*I"Bass\t*I"Tenor\t*I"Alto\t*I"Soprano
*M4/4\t*M4/4\t*M4/4\t*M4/4
=1\t=1\t=1\t=1
4C\t4c\t4e\t4g
4D\t[4B\t4r\t4a
4E\t4B]\t4g\t4b
4F;\t4A;\t4f;\t4cc;
=2\t=2\t=2\t=2
4r\t4r\t4r\t4r
2G\t2B\t2d\t2g
4C\t4c\t4e\t4cc
*-\t*-\t*-\t*-
"""


def read_png_chunks(data: bytes) -> list[bytes]:
    import struct
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    i, tags = 8, []
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        tags.append(data[i + 4:i + 8])
        i += 12 + n
    return tags


def decode_png(data: bytes):
    import struct
    import zlib
    i, idat = 8, b""
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        tag, chunk = data[i + 4:i + 8], data[i + 8:i + 8 + n]
        if tag == b"IHDR":
            w, h = struct.unpack(">II", chunk[:8])
        elif tag == b"IDAT":
            idat += chunk
        i += 12 + n
    raw = zlib.decompress(idat)
    stride = w * 3
    out = bytearray()
    for y in range(h):
        out += raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)]
    return w, h, bytes(out)
