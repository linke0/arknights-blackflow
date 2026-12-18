"""赞助兑换码：生成与初始化。

规则很简单：**一个码只能给一个人用**。
之前是「比对环境变量里的固定字符串」，同一个码给多少人都行，
码一外流就全网白嫖。现在每个码在 `pro_code` 表里有一条记录，
用过就标记 used_by，第二次直接拒绝。
"""
import secrets

from sqlalchemy import text

from models import ProCode

# 去掉容易看错的字符：0/O、1/I/L
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _block(n: int = 4) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def make_code() -> str:
    """形如 HL-7K3M-QP9X，长度固定、可口头念。"""
    return f"HL-{_block()}-{_block()}"


def create_codes(db, count: int = 1, note: str | None = None) -> list[str]:
    """批量生成并落库，返回明文（只在这里出现一次，之后库里也存明文便于核对）。"""
    out: list[str] = []
    for _ in range(max(1, min(count, 50))):
        for _try in range(5):                 # 极小概率撞码，重试几次
            code = make_code()
            if db.query(ProCode).filter(ProCode.code == code).first() is None:
                db.add(ProCode(code=code, note=note))
                out.append(code)
                break
    db.commit()
    return out


def seed_from_env(engine) -> int:
    """把旧的环境变量码导入表里（幂等）。

    升级前已经发出去的码不能失效，否则收到码的人兑换不了。
    导入后这些码同样受「一码一用」约束。
    """
    import os

    raw = os.getenv("BLACKFLOW_PRO_CODES", "")
    codes = [c.strip().upper() for c in raw.split(",") if c.strip()]
    if not codes:
        return 0
    added = 0
    with engine.begin() as conn:
        for c in codes:
            r = conn.execute(text("SELECT 1 FROM pro_code WHERE code = :c"), {"c": c}).fetchone()
            if r:
                continue
            conn.execute(text("INSERT INTO pro_code (code, note) VALUES (:c, :n)"),
                         {"c": c, "n": "从环境变量导入"})
            added += 1
    return added
