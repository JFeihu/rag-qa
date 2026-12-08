"""把文档灌入知识库：读文件 → 分块 → 批量向量化 → 入库（幂等）。

设计要点：
1. `--dry-run` 零副作用：不连数据库、不加载模型、不写库（只算块数）。
2. 幂等：用文件内容的 SHA-256 判重，重复跑不会产生重复数据。
3. 批量：一次 encode 整篇文档的所有块，而不是逐块调用。
4. 事务：document + 所有 chunks 一起提交，中途失败不会留半篇。
5. 逐文件隔离：某个文件失败不影响其它文件，最后汇总失败数。

用法：
    uv run python -m scripts.ingest --path corpus --dry-run
    uv run python -m scripts.ingest --path corpus
    uv run python -m scripts.ingest --path corpus --size 400 --overlap 40
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy import text as sql_text
from starlette.concurrency import run_in_threadpool

from app.core.embedding import get_embedder
from app.db.models import Chunk, Document
from app.db.session import SessionLocal, engine
from app.services.chunking import split_text, clean_markdown

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt"}

# Windows 控制台默认 GBK，中文/符号可能抛 UnicodeEncodeError
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="把 md/txt 文档灌入知识库")
    parser.add_argument("--path", default="corpus", help="目录或单个文件")
    # 400/40 是实测结论：bge-small-zh 上限 512 token，中文约 1 字 = 0.905 token
    parser.add_argument("--size", type=int, default=400, help="每块字符数")
    parser.add_argument("--overlap", type=int, default=40, help="相邻块重叠字符数")
    parser.add_argument("--dry-run", action="store_true", help="只算块数，不连库不写库")
    return parser.parse_args()


def iter_files(path: Path) -> list[Path]:
    """单文件直接用；目录则递归找 md/txt。"""
    if path.is_file():
        return [path]
    if not path.exists():
        return []
    return sorted(p for p in path.rglob("*") if p.suffix.lower() in SUPPORTED_SUFFIXES)


def file_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def check_db() -> None:
    """启动自检：把晦涩的 WinError 1225 换成一句人话。"""
    try:
        async with engine.connect() as conn:
            await conn.execute(sql_text("SELECT 1"))
    except OSError as exc:
        raise SystemExit(
            "无法连接数据库（127.0.0.1:5432）。\n"
            "请先执行：docker compose up -d db\n"
            f"原始错误：{exc}"
        ) from exc


async def ingest_file(
    db,
    file_path: Path,
    *,
    size: int,
    overlap: int,
    dry_run: bool,
) -> tuple[str, int]:
    """处理单个文件，返回 (状态, 块数)。状态：dry / skipped / added / empty。"""
    text = file_path.read_text(encoding="utf-8", errors="replace")

    text = clean_markdown(text)   # 清洗

    # ① 纯计算：先分块（不依赖任何外部资源）
    chunks_text = split_text(text, size=size, overlap=overlap)
    if not chunks_text:
        print(f"[EMPTY] {file_path.name}: 没有可入库的内容")
        return "empty", 0

    # ② dry-run 在这里返回：不查库、不加载模型、不写库
    if dry_run:
        print(f"[DRY] {file_path.name}: {len(chunks_text)} 块（未写库）")
        return "dry", len(chunks_text)

    # ③ 判重（幂等）
    content_hash = file_hash(text)
    exists = await db.scalar(
        select(Document.id).where(Document.content_hash == content_hash)
    )
    if exists:
        print(f"[SKIP] 内容已导入过: {file_path.name}")
        return "skipped", 0

    # ④ 批量向量化（同步 CPU 计算 → 放线程池，别阻塞事件循环）
    embedder = get_embedder()
    vectors = await run_in_threadpool(embedder.encode, chunks_text)

    # ⑤ 一个事务写入 document + 全部 chunks
    doc = Document(
        title=file_path.stem,
        source=str(file_path),
        content_hash=content_hash,
    )
    db.add(doc)
    await db.flush()  # 拿到自增 id，但还没提交

    db.add_all(
        [
            Chunk(document_id=doc.id, ordinal=i, content=c, embedding=v)
            for i, (c, v) in enumerate(zip(chunks_text, vectors, strict=True))
        ]
    )
    await db.commit()
    print(f"[OK] {file_path.name}: {len(chunks_text)} 块")
    return "added", len(chunks_text)


async def main() -> None:
    args = parse_args()
    path = Path(args.path)

    files = iter_files(path)
    if not files:
        print(f"[WARN] {path} 下没有可处理的文件（支持 md / markdown / txt）")
        return

    if not args.dry_run:
        await check_db()

    print(
        f"参数：size={args.size} overlap={args.overlap} "
        f"| 文件 {len(files)} 个{'（dry-run，不写库）' if args.dry_run else ''}\n"
    )

    stats = {"added": 0, "skipped": 0, "failed": 0, "chunks": 0}
    started = time.perf_counter()

    async with SessionLocal() as db:
        for file_path in files:
            try:
                status, n_chunks = await ingest_file(
                    db,
                    file_path,
                    size=args.size,
                    overlap=args.overlap,
                    dry_run=args.dry_run,
                )
                if status in ("added", "skipped"):
                    stats[status] += 1
                stats["chunks"] += n_chunks
            except Exception as exc:  # 单个文件失败不影响其它文件
                stats["failed"] += 1
                await db.rollback()
                print(f"[FAIL] {file_path.name}: {type(exc).__name__}: {exc}")

    elapsed = time.perf_counter() - started
    print("\n--- 汇总 ---")
    print(
        f"文件 {len(files)} 个 | 新增 {stats['added']} | 跳过 {stats['skipped']} "
        f"| 失败 {stats['failed']} | 块 {stats['chunks']} | 耗时 {elapsed:.2f}s"
    )

    await engine.dispose()  # 脚本结束释放连接池，否则可能报 Event loop is closed

    if stats["failed"]:
        raise SystemExit(1)  # 有失败就给非零退出码，便于脚本/CI 判断


if __name__ == "__main__":
    asyncio.run(main())
