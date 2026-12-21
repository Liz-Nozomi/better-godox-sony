"""Apply the bundled X3-S patches locally. No device or network access."""
import argparse
import bz2
import hashlib
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOCK_SHA256 = '3cd40ef3f91369d3147c538cf6745f9308d82e14ad94c9bad9c8f129e0753e4d'
OUTPUT_SIZE = 1_030_144
OUTPUT_CRC = {'P32': 0x45148D35, 'P39': 0x5C9086DB, 'restore': 0x9D8A1213}


def unpack(data, size):
    decoder = bz2.BZ2Decompressor()
    block = decoder.decompress(data, max_length=size + 1)
    if not decoder.eof or decoder.unused_data or len(block) != size:
        raise ValueError('补丁数据不完整或长度有误。')
    return block


def apply(stock, patch, version):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA256:
        raise ValueError('底包不匹配。请使用解压后的原厂 X3_S_v1.25_app.bin。')
    # Each bundled BSDIFF40 patch uses exactly one forward-only record.
    if len(patch) < 32 or patch[:8] != b'BSDIFF40':
        raise ValueError('补丁格式错误。')
    ctrl_len, diff_len, size = struct.unpack_from('<QQQ', patch, 8)
    mid, end = 32 + ctrl_len, 32 + ctrl_len + diff_len
    if size != OUTPUT_SIZE or not 32 < mid < end < len(patch):
        raise ValueError('补丁头无效。')
    ctrl = struct.unpack('<QQQ', unpack(patch[32:mid], 24))
    if ctrl != (len(stock), size - len(stock), 0):
        raise ValueError('补丁与底包不匹配。')
    delta = unpack(patch[mid:end], len(stock))
    tail = unpack(patch[end:], size - len(stock))
    image = bytes((a + b) & 255 for a, b in zip(stock, delta)) + tail
    if zlib.crc32(image) != OUTPUT_CRC[version]:
        raise ValueError('输出校验失败，请重新获取补丁。')
    return image


def main():
    parser = argparse.ArgumentParser(description='为 X3-S 生成 P39、P32 或原厂恢复文件，不连接设备。')
    parser.add_argument('stock', type=Path, help='原厂 X3_S_v1.25_app.bin 路径')
    target = parser.add_mutually_exclusive_group()
    target.add_argument('--version', choices=('P39', 'P32'), default='P32',
                        help='指定补丁版本。推荐 P39；省略时沿用旧版命令的 P32。')
    target.add_argument('--restore', action='store_true', help='从同一原厂底包生成恢复文件')
    parser.add_argument('--out', type=Path, default=HERE/'out', help='输出目录，默认 x3S/out')
    args = parser.parse_args()
    version = 'restore' if args.restore else args.version
    patch = HERE / f'X3-S_v1.25_{version}.bsdiff'
    output = args.out / f'X3_S_v1.25_{version}.bin'
    try:
        image = apply(args.stock.read_bytes(), patch.read_bytes(), version)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as f:
            f.write(image)
    except FileExistsError:
        parser.error(f'不会覆盖已有文件：{output}。请用 --out 指定其他目录。')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'已生成并校验 {output}，未写入设备。')


if __name__ == '__main__':
    main()
