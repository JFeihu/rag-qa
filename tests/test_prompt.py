"""
    @Author: JH9
    @Time: 2026/12/8
    @Desc: 
"""
from app.services.rag_service import build_user_prompt
from app.services.retrieval import Hit


def _hit(ordinal: int, content: str, distance: float = 0.3) -> Hit:
    return Hit(chunk_id=1, document_id=1, title="day02",
               ordinal=ordinal, content=content, distance=distance)


def test_prompt_wraps_docs_with_numbered_tags():
    prompt = build_user_prompt([_hit(3, "HAVING 在 GROUP BY 之后执行")], "HAVING 是什么")
    assert '<doc id="1"' in prompt
    assert "HAVING 在 GROUP BY 之后执行" in prompt


def test_prompt_index_starts_from_one():
    prompt = build_user_prompt([_hit(1, "A"), _hit(2, "B")], "q")
    assert '<doc id="1"' in prompt
    assert '<doc id="2"' in prompt
    assert '<doc id="0"' not in prompt     # 编号从 1 开始，前端 sources[0] 对应 [1]


def test_prompt_contains_question():
    assert "问题：测试问题" in build_user_prompt([_hit(1, "x")], "测试问题")