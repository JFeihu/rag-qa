"""
@Author: JH9
@Time: 2026/12/8
@Desc:
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from starlette.concurrency import run_in_threadpool

from app.core.embedding import get_embedder
from app.db.session import SessionLocal, engine
from app.services.rag_service import answer
from app.services.retrieval import search

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QA_FILE = Path(__file__).resolve().parents[1] / "eval" / "qa.jsonl"


def load_items(limit: int | None = None) -> list[dict]:
    items = [
        json.loads(line)
        for line in QA_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return items[:limit] if limit else items


async def eval_one(db, item: dict, top_k: int, max_distance: float) -> dict:
    """返回 {id, ok_retrieval, ok_answer, ok_refuse, latency_ms, hits, answer}"""
    started = time.perf_counter()

    hits = await search(db, item["question"], top_k=top_k, max_distance=max_distance)
    hit_docs = {h.title for h in hits}
    joined = " ".join(h.content for h in hits).lower()
    # 块级判定：检索回来的内容里有没有"答案必须出现的词"
    ok_retrieval = any(k.lower() in joined for k in item["expect_keywords"])
    top1 = f"{hits[0].title}#{hits[0].ordinal}({hits[0].distance:.3f})" if hits else "无"

    # 语料外：两道防线都算成功（检索为空 / 模型自己说未提及）
    if item["should_refuse"]:
        if not hits:
            refused_ok, how, text = True, "检索为空", ""
        else:
            resp = await answer(db, item["question"], top_k=top_k, max_distance=max_distance)
            text = resp.answer
            refused_ok = ("未提及" in text) or ("没有" in text and "资料" in text)
            how = "模型判断" if refused_ok else "硬答了"
        return {
            "id": item["id"],
            "question": item["question"],
            "should_refuse": True,
            "ok_refuse": refused_ok,
            "how": how,
            "hits": len(hits),
            "hit_docs": sorted(hit_docs),
            "top1": top1,
            "answer": text,
            "latency_ms": round((time.perf_counter() - started) * 1000),
        }

    resp = await answer(db, item["question"], top_k=top_k, max_distance=max_distance)
    answer_lower = resp.answer.lower()
    ok_answer = any(k.lower() in answer_lower for k in item["expect_keywords"])

    return {
        "id": item["id"],
        "question": item["question"],
        "should_refuse": False,
        "ok_retrieval": ok_retrieval,
        "ok_answer": ok_answer,
        "hits": len(hits),
        "hit_docs": sorted(hit_docs),
        "top1": top1,
        "answer": resp.answer,
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }


def summarize(results: list[dict]) -> None:
    inside = [r for r in results if not r["should_refuse"]]
    outside = [r for r in results if r["should_refuse"]]

    def rate(rows, key) -> str:
        return f"{sum(1 for r in rows if r.get(key)) / len(rows) * 100:.1f}%" if rows else "n/a"

    print("\n=== 评估结果 ===")
    print(f"样本 {len(results)}（语料内 {len(inside)} / 语料外 {len(outside)}）\n")
    print(
        f"检索命中率: {rate(inside, 'ok_retrieval')} ({sum(1 for r in inside if r.get('ok_retrieval'))}/{len(inside)})"
    )
    print(
        f"答案可用率: {rate(inside, 'ok_answer')} ({sum(1 for r in inside if r.get('ok_answer'))}/{len(inside)})"
    )
    print(
        f"拒答准确率: {rate(outside, 'ok_refuse')} ({sum(1 for r in outside if r.get('ok_refuse'))}/{len(outside)})"
    )
    if inside:
        print(f"平均延迟（语料内）: {sum(r['latency_ms'] for r in inside) / len(inside):.0f} ms")

    print("\n--- 未命中明细 ---")
    for r in results:
        if r["should_refuse"]:
            if not r["ok_refuse"]:
                print(f"[{r['id']}] 拒答✗（{r['how']}）| top1={r['top1']} | Q: {r['question']}")
            continue
        if not r["ok_retrieval"] or not r["ok_answer"]:
            print(
                f"[{r['id']}] 检索{'✓' if r['ok_retrieval'] else '✗'} "
                f"答案{'✓' if r['ok_answer'] else '✗'} | top1={r['top1']} | Q: {r['question']}"
            )


async def main() -> None:
    parser = argparse.ArgumentParser(description="评估 RAG 效果")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条（调试用）")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--max-distance", type=float, default=0.5)
    args = parser.parse_args()

    items = load_items(args.limit)
    print(f"参数：top_k={args.top_k} max_distance={args.max_distance} | 样本 {len(items)} 条\n")

    results = []
    async with SessionLocal() as db:
        # 预热：把模型加载 + 一次 DB/向量查询的冷启动成本挪出统计窗口
        print("预热中（不计入统计）…")
        await run_in_threadpool(get_embedder)
        await search(db, "预热", top_k=1)

        for item in items:  # 串行：避免限流 + 延迟数据真实
            r = await eval_one(db, item, args.top_k, args.max_distance)
            results.append(r)
            flag = (
                "拒答"
                if r["should_refuse"]
                else ("OK " if r.get("ok_retrieval") and r.get("ok_answer") else "FAIL")
            )
            print(f"[{r['id']:>2}] {flag} {r['latency_ms']:>5} ms | {r['question'][:30]}")

    summarize(results)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
