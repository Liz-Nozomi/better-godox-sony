"""Generate the X5-S P6 update or P5 rollback locally from a stock iT32 V1.18 package."""
import argparse
import bz2
import hashlib
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZE = 921_640
STOCK_SHA256 = '34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'
VERSION = 'P6'
OUTPUT_SHA256 = {
    'P6': 'a61cd52d9f9f72bb91283e826bff2eeea321b92bc533dc7867982e425c8a0f3b',
    'P5': 'e78837055ded88e441eb9f78abf3ae70de0a429888cdf3ef6b75f5d487affbcb',
}


def unpack(data, size):
    decoder = bz2.BZ2Decompressor()
    block = decoder.decompress(data, max_length=size + 1)
    if not decoder.eof or decoder.unused_data or len(block) != size:
        raise ValueError('补丁数据不完整或长度有误。')
    return block


def apply(stock, patch, version=VERSION):
    if len(stock) != SIZE or hashlib.sha256(stock).hexdigest() != STOCK_SHA256:
        raise ValueError('底包不匹配。请使用解压后的普通版原厂 iT32_V1.18.bin。')
    if len(patch) < 32 or patch[:8] != b'BSDIFF40':
        raise ValueError('补丁格式错误。')
    ctrl_len, diff_len, size = struct.unpack_from('<QQQ', patch, 8)
    mid, end = 32 + ctrl_len, 32 + ctrl_len + diff_len
    if size != SIZE or not 32 < mid < end < len(patch):
        raise ValueError('补丁头无效。')
    # Each bundled patch consists of a single fixed-length delta with no appended data.
    if unpack(patch[32:mid], 24) != struct.pack('<QQQ', SIZE, 0, 0):
        raise ValueError('补丁与底包不匹配。')
    delta = unpack(patch[mid:end], SIZE)
    unpack(patch[end:], 0)
    image = bytes((a + b) & 255 for a, b in zip(stock, delta))
    if hashlib.sha256(image).hexdigest() != OUTPUT_SHA256[version]:
        raise ValueError(f'{version} 输出校验失败，请重新获取补丁。')
    return image


def main():
    parser = argparse.ArgumentParser(description='为 Sony X5-S 生成 P6 升级包或 P5 回退包，不连接设备。')
    parser.add_argument('stock', type=Path, help='普通版原厂 iT32_V1.18.bin 路径')
    parser.add_argument('--version', choices=tuple(OUTPUT_SHA256), default=VERSION,
                        help='默认生成 P6。回退到上一版时选 P5。')
    parser.add_argument('--out', type=Path, default=HERE / 'out', help='输出目录，默认 x5S/out')
    args = parser.parse_args()
    patch = HERE / f'X5-S_iT32_V1.18_{args.version}.bsdiff'
    output = args.out / f'iT32_V1.18_X5S_{args.version}.bin'
    try:
        image = apply(args.stock.read_bytes(), patch.read_bytes(), args.version)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as f:
            f.write(image)
    except FileExistsError:
        parser.error(f'不会覆盖已有文件：{output}。请用 --out 指定其他目录。')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'已生成并校验 {output}，未写入设备。请保留原厂底包用于回刷。')


if __name__ == '__main__':
    main()
