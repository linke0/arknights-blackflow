"""图片缩略图生成（依赖 Pillow）。

## 为什么

帖子列表里显示的是「原图」：即便前端上传时压到 1600px，列表 20 张图
也要下几十 MB，手机流量和内存都吃紧。这里在**上传时顺手生成一张
宽 ≤400px 的缩略图**，列表用缩略图、点开详情用原图。

## 安全与容错

- 缩略图生成失败绝不能挡上传：原图照存，返回的 thumb 字段为 None，
  前端回落到原图。宁可没有缩略图，也不能因为 Pillow 出问题让发帖失败。
- 只对 JPEG/PNG 生成，其他格式（理论上已被 DATA_URL 限制）跳过。
"""
import os

THUMB_DIRNAME = "_thumbs"      # posts/202611/xxx.jpg → posts/202611/_thumbs/xxx.jpg
THUMB_MAX_W = 400


def make_thumbnail(raw: bytes, ext: str) -> bytes | None:
    """从原图字节生成 JPEG 缩略图。失败返回 None。"""
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw))
        im = im.convert("RGB")          # 去掉透明通道，缩略图统一 JPEG
        if im.width > THUMB_MAX_W:
            ratio = THUMB_MAX_W / im.width
            im = im.resize((THUMB_MAX_W, max(1, int(im.height * ratio))), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80, optimize=True)
        return buf.getvalue()
    except Exception as e:
        # 诊断：缩略图失败本不该影响业务，但「为什么没生成」得能查
        import logging
        logging.getLogger("blackflow").warning("缩略图生成失败：%r", e)
        return None


def thumb_relative(image_path: str) -> str | None:
    """原图相对路径 → 缩略图相对路径（若存在）。

    注意：这个返回值是要拼进 URL 的，必须用正斜杠。
    在 Windows 上开发时 os.path.join 会生成反斜杠，URL 就废了 —— 用字符串拼。
    """
    if not image_path:
        return None
    path = image_path.replace("\\", "/")
    folder, name = path.rsplit("/", 1)
    return f"{folder}/{THUMB_DIRNAME}/{name}.jpg"
