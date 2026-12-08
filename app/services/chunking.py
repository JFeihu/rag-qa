"""
@Author: JH9
@Time: 2026/12/3
@Desc: 分块函数
"""

import re


def split_text(text: str, size: int = 400, overlap: int = 40) -> list[str]:
    # size 和 overlap 参数校验
    if size <= 0:
        raise ValueError("size 必须大于0")
    if overlap < 0 or overlap >= size:
        raise ValueError(
            f"overlap 必须满足 0 <= overlap < size（当前 overlap={overlap}, size={size})"
        )

    # 规范化
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    if not text:
        return []
    # 判断文本长度，为空返回[],少于size直接返回[text]
    if len(text) <= size:
        return [text]

    # 切成语义单元（每个 <= size）
    units: list[str] = []
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    for i, para in enumerate(paras):
        suffix = "\n\n" if i < len(paras) - 1 else ""

        para = para.strip()
        if not para:
            continue
        if len(para) <= size:
            units.append(para + suffix)
            continue
        for sent in re.split(r"(?<=[。！？!?])", para):
            if not sent:
                continue
            while len(sent) > size:  # 句子还超长  -》 硬切
                units.append(sent[:size])
                sent = sent[size:]
            if sent:
                units.append(sent)
        if suffix:
            units.append(suffix)

    # 装箱（每个unit 只处理一次，没有跨循环状态）
    chunks: list[str] = []
    cur = ""
    for u in units:
        while u:
            space = size - len(cur)
            if len(u) <= space:
                cur += u
                u = ""
            else:
                cut = _cut_at_sentence(u, space)
                cur += u[:cut]
                u = u[cut:]
                # 当前块还有空间就先填满（保证重叠不被丢）
                # if space > 0 and cur:
                #     cur += u[:space]
                #     u = u[space:]
                if cur:
                    chunks.append(cur)
                # 新块用上一块的尾巴打底
                cur = cur[-overlap:] if overlap else ""
                if not cur and u:
                    pass

    if cur:
        chunks.append(cur)

    # 最后一块太小就往前并一块
    if len(chunks) >= 2 and len(chunks[-1]) < size * 0.3:
        chunks[-2] += chunks[-1]
        chunks.pop()

    return chunks


def _cut_at_sentence(u: str, space: int) -> int:
    """在 u[:space] 里找最后一个句末标点，返回切点；找不到就硬切。"""
    seg = u[:space]
    idx = max(seg.rfind(ch) for ch in "。！？!?；;.\n")
    if idx >= space * 0.5:  # 至少能保留一半才值得回退，否则硬切
        return idx + 1
    return space


def clean_markdown(text: str) -> str:
    """去掉不影响语义的 Markdown 噪音（纯函数，可单测）。"""
    # ① 图片：![alt](url) → 整体删除（图片地址对检索没价值）
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    # ② 行内链接：[文字](url) → 保留文字
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # ③ 代码围栏标记：```sql / ``` → 删标记，保留代码
    text = re.sub(r"^```[a-zA-Z]*\s*$", "", text, flags=re.MULTILINE)
    # ④ HTML 标签
    text = re.sub(r"<[^>]+>", "", text)
    # ⑤ 分隔线 --- / *** / ___
    text = re.sub(r"^\s*[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)
    # ⑥ 压缩多余空行
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
