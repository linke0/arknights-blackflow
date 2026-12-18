"""管理员密码应急重置：不经过登录接口，直接在服务器上改库。

什么时候用：
- **唯一的超管忘了密码**：网页上的「忘记密码」要另一个管理员来批，一个人时走不通；
- 账号被反复试错锁住、又不想等（锁定是内存态，重启也会清，这个脚本一并解决）；
- 误操作把管理员禁用了（`is_active=0` 之后登录会被 403 挡回去）。

用法（在 backend 目录下执行）：
    python reset_admin.py                       # 列出所有管理员
    python reset_admin.py admin                 # 给 admin 重置成随机密码
    python reset_admin.py admin NewPass1234     # 指定新密码
"""
import sys

from database import SessionLocal
from models import User
from security import hash_password, gen_temp_password
from timeutil import utcnow


def main():
    db = SessionLocal()
    args = sys.argv[1:]
    admins = db.query(User).filter(User.role == "admin").all()

    if not args:
        if not admins:
            print("库里没有管理员账号。用 `python init_db.py --admin 名称 口令` 建一个。")
            return
        print("管理员账号：")
        for u in admins:
            active = 1 if (u.is_active is None or int(u.is_active) == 1) else 0
            print(f"  #{u.user_id:<3} {u.nickname:<16} super={int(u.is_super or 0)} 启用={active}")
        print("\n用法：python reset_admin.py <昵称> [新密码]")
        return

    nick = args[0]
    user = next((u for u in admins if u.nickname.lower() == nick.lower()), None)
    if user is None:
        raise SystemExit(f"没有找到管理员「{nick}」。不带参数运行可以看到全部管理员。")

    pwd = args[1] if len(args) > 1 else gen_temp_password(12)
    if len(pwd) < 8 or not any(c.isalpha() for c in pwd) or not any(c.isdigit() for c in pwd):
        raise SystemExit("新密码至少 8 位，且要同时包含字母和数字。")

    user.password_hash = hash_password(pwd)
    user.token_version = (user.token_version or 0) + 1   # 旧会话全部失效
    user.is_active = 1                                    # 顺手解掉「已禁用」
    user.update_time = utcnow()
    db.commit()

    print(f"已重置 {user.nickname} 的密码：{pwd}")
    print("旧的登录会话已全部失效；用它登录后建议再改一次。")


if __name__ == "__main__":
    main()
