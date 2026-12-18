"""上传图片的 EXIF 剥离（纯 Python，不依赖 Pillow）。

## 为什么

手机截图/照片的 EXIF 里可能带拍摄时间、机型，甚至 GPS 坐标。
用户发到广场是分享路线，不是分享自己家在哪。

## 做法

- JPEG：按段遍历，丢掉含 `Exif\\0\\0` 的 APP1 段，其余原样保留（像素数据不动）。
- PNG：按 chunk 遍历，丢掉 `eXIf` chunk。

不做重编码 —— 重编码会掉画质、也会慢；只删元数据段足够，
而且能保证「上传什么像素，显示什么像素」。
"""
# JPEG 的段标记
_SOI, _EOI, _SOS, _APP1 = 0xD8, 0xD9, 0xDA, 0xE1
_EXIF_HEAD = b"Exif\x00\x00"


def _strip_jpeg(data: bytes) -> bytes:
    out = bytearray(data[:2])
    i = 2
    n = len(data)
    while i + 3 < n:
        if data[i] != 0xFF:
            break                     # 结构不合法，剩下的原样接上
        marker = data[i + 1]
        if marker in (_SOI, _EOI):
            out += data[i:i + 2]
            i += 2
            continue
        if marker == _SOS:            # 压缩数据开始，后面直接整段复制
            out += data[i:]
            return bytes(out)
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        seg_end = i + 2 + seg_len
        if seg_len < 2 or seg_end > n:
            out += data[i:]
            return bytes(out)
        if marker == _APP1 and data[i + 4:i + 10] == _EXIF_HEAD:
            i = seg_end               # 丢掉这段 EXIF
            continue
        out += data[i:seg_end]
        i = seg_end
    out += data[i:]
    return bytes(out)


def _strip_png(data: bytes) -> bytes:
    out = bytearray(data[:8])
    i, n = 8, len(data)
    while i + 8 <= n:
        length = int.from_bytes(data[i:i + 4], "big")
        ctype = data[i + 4:i + 8]
        end = i + 12 + length
        if end > n:
            out += data[i:]
            break
        if ctype != b"eXIf":
            out += data[i:end]
        i = end
        if ctype == b"IEND":
            break
    return bytes(out)


def strip_exif(raw: bytes) -> bytes:
    """去掉 EXIF/GPS；格式不认识就原样返回（不要因为清元数据把图弄坏）。"""
    try:
        if raw[:2] == b"\xff\xd8":
            return _strip_jpeg(raw)
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return _strip_png(raw)
    except Exception:
        return raw
    return raw
