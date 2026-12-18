"""昵称规范化与保留名。

## 为什么需要

上线前实测发现三个口子：

1. `" admin"`（前面一个空格）能注册，和真管理员撞脸；
2. `Admin`（大小写不同）也能注册，SQLite 的 `==` 区分大小写；
3. `"   "`（纯空格）也能注册，发帖后作者名是空白的，像系统消息。

这个模块统一三件事：去空白、查唯一（大小写不敏感）、挡保留名。
"""
import unicodedata

from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import User

# 完全占用的名字：这些一看就像官方账号
RESERVED_EXACT = {"admin", "administrator", "root", "system", "moderator",
                  "support", "official"}
# 昵称里出现就该挡的中文词
RESERVED_WORDS = ("管理员", "官方", "客服", "站长", "版主", "系统消息")


def fold(nick: str) -> str:
    """查重与保留名校验用的「折叠值」：全角转半角 + 大小写折叠。

    NFKC 会把「ａｄｍｉｎ」（全角）变成「admin」、把各种兼容字符归一，
    这样全角版管理员名就绕不过保留名检查，也不会和已有用户撞脸。
    更极端的同形字（西里尔 а 冒充拉丁 a）NFKC 挡不住 —— 要挡那种
    得做字符白名单，会误伤正常的外文昵称，这里选择不做。
    """
    return unicodedata.normalize("NFKC", nick or "").casefold()


def clean_nickname(raw: str) -> str:
    """去空白 / 全角空格 / 零宽字符，并做基础校验。返回可直接入库的昵称。"""
    nick = (raw or "")
    nick = nick.replace("\u3000", " ").replace("\u200b", "").replace("\ufeff", "")
    nick = nick.strip()
    if not nick:
        raise HTTPException(400, detail={"code": "BAD_NICKNAME",
                                        "message": "昵称不能为空或全是空格"})
    if any(ord(c) < 32 or ord(c) == 127 for c in nick):
        raise HTTPException(400, detail={"code": "BAD_NICKNAME",
                                        "message": "昵称不能包含换行等不可见字符"})
    if len(nick) < 2:
        raise HTTPException(400, detail={"code": "BAD_NICKNAME",
                                        "message": "昵称至少 2 个字符"})
    low = fold(nick)
    if low in RESERVED_EXACT or low.startswith("admin"):
        raise HTTPException(400, detail={"code": "RESERVED_NICKNAME",
                                        "message": "admin 开头的昵称是保留的，换一个"})
    for w in RESERVED_WORDS:
        if w in nick or w in low:
            raise HTTPException(400, detail={"code": "RESERVED_NICKNAME",
                                            "message": f"昵称不能包含「{w}」"})
    return nick


def nickname_taken(db: Session, nick: str, exclude_user_id: int | None = None) -> bool:
    """唯一性检查：全角半角、大小写都视为同一个名字。

    SQL 的 lower() 只处理大小写，挡不住全角；SQLite 也没有内置 NFKC。
    用户量还小（几十个），直接取昵称列在 Python 里折叠比对最直观。
    如果以后上万用户，应加一列 nickname_key（折叠值 + 唯一索引）来查。
    """
    key = fold(nick)
    rows = db.query(User.user_id, User.nickname).all()
    for uid, name in rows:
        if exclude_user_id is not None and uid == exclude_user_id:
            continue
        if fold(name) == key:
            return True
    return False
