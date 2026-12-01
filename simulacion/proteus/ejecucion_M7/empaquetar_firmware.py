"""Replace the LittleFS application in the supplied MicroPython flash image."""

import argparse
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

from littlefs import LittleFS, UserContext


def vfs_partition(image):
    for pos in range(0x8000, 0x9000, 32):
        magic, kind, subtype, offset, length, label, _ = unpack_from("<HBBII16sI", image, pos)
        if magic != 0x50AA:
            break
        if kind == 1 and subtype == 0x83 and label.rstrip(b"\0") == b"vfs":
            if offset + length <= len(image) and length % 4096 == 0:
                return offset, length
    raise ValueError("Expected a LittleFS vfs partition within the merged image")


def build(original, source):
    offset, size = vfs_partition(original)
    compile(source, "main.py", "exec")
    config = dict(block_size=4096, block_count=size // 4096, read_size=16,
                  prog_size=16, cache_size=256, lookahead_size=32)
    original_fs = LittleFS(context=UserContext(buffer=bytearray(original[offset:offset + size])),
                           **config)
    if original_fs.listdir("/") != ["main.py"]:
        raise ValueError("The input LittleFS contains additional files")
    original_fs.unmount()

    context = UserContext(buffer=bytearray(b"\xff" * size))
    fs = LittleFS(context=context, mount=False, **config)
    fs.format()
    fs.mount()
    with fs.open("main.py", "wb") as stream:
        stream.write(source)
    fs.unmount()
    verified = LittleFS(context=UserContext(buffer=bytearray(context.buffer)), **config)
    with verified.open("main.py", "rb") as stream:
        if stream.read() != source:
            raise ValueError("LittleFS readback differs from the input source")
    verified.unmount()
    return original[:offset] + context.buffer + original[offset + size:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() in (args.original.resolve(), args.source.resolve()):
        parser.error("Use a separate output path")
    image = build(args.original.read_bytes(), args.source.read_bytes())
    args.output.write_bytes(image)
    print(f"{sha256(image).hexdigest()}  {args.output.name}")


if __name__ == "__main__":
    main()
