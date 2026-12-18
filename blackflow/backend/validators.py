"""输入校验的小工具：文本非空、口令强度。

## 为什么单独抽出来

上线前实测：`{"content":"   "}` 能发帖，存进库就是空字符串；
改密时把新口令设成 8 个空格也能成功。前端有 trim 和提示，
但直接调接口的人不受前端约束 —— 校验必须在服务端再兜一次。
"""
import re

from fastapi import HTTPException

_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def require_text(raw: str, label: str = "内容", min_len: int = 1) -> str:
    """去掉首尾空白后不为空才放行，返回可直接入库的字符串。

    顺带把控制字符（除换行/制表）挡掉：它们在页面上看不见，
    但会撑破表格、污染 CSV、让日志难读。
    """
    s = (raw or "").strip()
    if len(s) < min_len:
        raise HTTPException(400, detail={"code": "EMPTY_CONTENT",
                                        "message": f"{label}不能为空" if min_len == 1
                                        else f"{label}至少 {min_len} 个字"})
    # 允许 \n \t，其余控制字符一律拒绝
    if _CTRL.search(s.replace("\n", "").replace("\t", "")):
        raise HTTPException(400, detail={"code": "BAD_CHARS",
                                        "message": f"{label}含有不可见字符"})
    return s


def require_password(raw: str) -> str:
    """口令强度：至少 8 位，且同时包含字母和数字。

    不要求大小写和符号 —— 这是给同学用的小站，太严只会让人把密码写在便签上。
    但纯数字、纯字母、纯空格必须挡住。
    """
    pwd = raw or ""
    if len(pwd) < 8:
        raise HTTPException(400, detail={"code": "WEAK_PASSWORD",
                                        "message": "密码至少 8 位"})
    if len(pwd) > 128:
        raise HTTPException(400, detail={"code": "WEAK_PASSWORD",
                                        "message": "密码最长 128 位"})
    if pwd.strip() != pwd or not pwd.strip():
        raise HTTPException(400, detail={"code": "WEAK_PASSWORD",
                                        "message": "密码不能以空格开头或结尾"})
    if not re.search(r"[A-Za-z]", pwd) or not re.search(r"\d", pwd):
        raise HTTPException(400, detail={"code": "WEAK_PASSWORD",
                                        "message": "密码要同时包含字母和数字"})
    return pwd
