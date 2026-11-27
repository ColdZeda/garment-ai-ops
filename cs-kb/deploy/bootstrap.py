# -*- coding: utf-8 -*-
"""建「租户 + 管理员」。**替代他的 `python -m app.db.seed`。**

为什么不用他的 seed：它顺带灌 20 条**他自己的家具订单**（实木床架/书桌/沙发），
而 `orders.user_id` 现在是 NOT NULL —— 整批事务回滚，连租户与管理员一起建不出来。
我们只要一个干净的租户和一个管理员。

镜像里只有 bcrypt + asyncpg（没有 passlib / psycopg），所以直接用这两个。

用法（在 deploy 目录下，把本文件挂进容器跑）：

    docker compose run --rm --no-deps -v E:/projects/garment-ai-ops/repo/cs-kb/deploy:/s `
      api python /s/bootstrap.py

幂等：租户按 slug、用户按 email 做 on conflict do nothing，重复跑不会建重。
"""
import asyncio
import os
import sys
import uuid

import asyncpg
import bcrypt

PW = os.environ["ADMIN_PASSWORD"]
EMAIL = os.environ.get("ADMIN_EMAIL", "kb-admin@local")
ROUNDS = int(os.environ.get("PASSWORD_HASH_ROUNDS", "12"))
TENANT, TENANT_NAME = "default", "garment-kb"

hashed = bcrypt.hashpw(PW.encode("utf-8"), bcrypt.gensalt(rounds=ROUNDS)).decode("utf-8")


async def main():
    conn = await asyncpg.connect(
        host=os.environ.get("POSTGRES_HOST", "postgres"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        await conn.execute(
            "insert into tenants (id, slug, name, is_active) values ($1,$2,$3,true) "
            "on conflict (slug) do nothing", uuid.uuid4(), TENANT, TENANT_NAME)
        tid = await conn.fetchval("select id from tenants where slug = $1", TENANT)
        await conn.execute(
            "insert into users (id, tenant_id, email, hashed_password, role, is_active) "
            "values ($1,$2,$3,$4,'admin',true) on conflict (email) do nothing",
            uuid.uuid4(), tid, EMAIL, hashed)
        row = await conn.fetchrow("select email, role from users where email = $1", EMAIL)
        n_docs = await conn.fetchval("select count(*) from documents")
        n_chunks = await conn.fetchval("select count(*) from chunks")
        print("[bootstrap] tenant=%s  user=%s/%s  documents=%d  chunks=%d"
              % (tid, row["email"], row["role"], n_docs, n_chunks))
        assert bcrypt.checkpw(PW.encode("utf-8"), hashed.encode("utf-8"))
        print("[bootstrap] bcrypt 自检通过")
    finally:
        await conn.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:  # noqa: BLE001
        sys.exit("[bootstrap] 失败：%s: %s" % (type(e).__name__, e))
