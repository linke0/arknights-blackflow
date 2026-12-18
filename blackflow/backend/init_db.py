"""初始化数据库：建库（走迁移）+ 可选种子数据 / 管理员。

用法：
    python init_db.py                          # 建库（26 张表）+ 写 schema_version
    python init_db.py --seed                   # 另加词条种子 + 示例玩家
    python init_db.py --admin 名称 口令         # 另建管理员（角色仅此途径可获得）

自评审 C-01：管理员**不能**通过注册接口产生，只能由本脚本在服务器侧创建。
"""
import sys

from database import engine, SessionLocal
from migrations import run_migrations
from models import User, Region, Operator, Relic
from security import hash_password

DEMO_PASSWORD = "DemoPass123"


def seed(db):
    """种子数据：示例玩家 + 词条。昵称不与测试/冒烟脚本冲突（P-30）。"""
    if db.query(User).filter(User.nickname == "示例玩家").first() is None:
        db.add(User(nickname="示例玩家", password_hash=hash_password(DEMO_PASSWORD),
                    role="player"))
    if db.query(Region).count() == 0:
        db.add_all([
            Region(layer=1, name="玻利瓦尔肤层", action_points_base=12),
            Region(layer=2, name="甜美的伤口", action_points_base=14),
        ])
    if db.query(Operator).count() == 0:
        db.add_all([
            Operator(name="示例近卫", profession="近卫", rarity=6, theme_version="沉沦者的黑流树海"),
            Operator(name="示例术师", profession="术师", rarity=5, theme_version="沉沦者的黑流树海"),
        ])
    if db.query(Relic).count() == 0:
        db.add(Relic(name="示例藏品", effect_text="攻击力+10%", tags="攻击",
                     theme_version="沉沦者的黑流树海"))
    db.commit()


def create_admin(db, nickname: str, password: str):
    if len(password) < 8:
        raise SystemExit("口令至少 8 位")
    if db.query(User).filter(User.nickname == nickname).first():
        raise SystemExit(f"昵称 {nickname} 已存在")
    db.add(User(nickname=nickname, password_hash=hash_password(password), role="admin"))
    db.commit()
    print(f"✅ 已创建管理员：{nickname}")


if __name__ == "__main__":
    run_migrations(engine, note="init_db.py")
    print("✅ 建库完成：", engine.url)

    db = SessionLocal()
    if "--seed" in sys.argv:
        seed(db)
        print(f"✅ 种子数据已填充（示例玩家口令：{DEMO_PASSWORD}）")

    if "--admin" in sys.argv:
        i = sys.argv.index("--admin")
        try:
            create_admin(db, sys.argv[i + 1], sys.argv[i + 2])
        except IndexError:
            raise SystemExit("用法：python init_db.py --admin 昵称 口令")
    db.close()

    from sqlalchemy import inspect
    tables = inspect(engine).get_table_names()
    print(f"共 {len(tables)} 张表：")
    for t in sorted(tables):
        print("  -", t)
