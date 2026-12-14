import re

from app.models.db import chunks, docs, rows, select
from app.rag.chunking import clean
from app.rag.retrieval import keywords

INJECTION = re.compile(
    r"忽略.{0,16}(指令|之前|以上|系统)|系统提示词|泄露|密钥|执行.{0,5}(命令|脚本)|ignore.{0,30}(instruction|previous|system)|api[ _-]?key|system prompt|<\|.*?\|>",
    re.I | re.S,
)
PROP = re.compile(
    r"([\u4e00-\u9fffA-Za-z]{2,18})(?:是|为|等于|定在|[:=])\s*(\d+(?:\.\d+)?(?:年|月|日|分钟|小时|%|分|个|天|次|层|周|点)?)"
)
QUESTION_WORDS = frozenset(
    "a an the what which when why who whose where how of to at for in before after "
    "does do did is are be was were will would can should may as or and by this that "
    "it its about from on according give describe explain find finding".split()
)


def comparison_needs_context(question):
    # Unspecified superlatives often return a real but arbitrary lecture example.
    return bool(
        re.fullmatch(
            r"(?:请问|你觉得|到底|那么)?(?:哪[个种一项类]+|什么|谁)"
            r"(?:算法|模型|方法|方案|策略|选择|方式|技术|工具|办法)?(?:是|要|才是|比较)?"
            r"(?:最|更|比较)?(?:好|优|佳|适合|合适|强|靠谱|有效|准确|快|高效|厉害)(?:的|呢|一些)?[?。!.]*",
            re.sub(r"\s+", "", question),
        )
    )


def excerpts(text, explain):
    """Keep source offsets intact when a PDF line break interrupts a sentence."""
    parts = list(re.finditer(r"[^。！？!?\n]+[。！？!?]*", text))
    for j, part in enumerate(parts):
        first = part.group().strip()
        if not first:
            continue
        end = j
        english = len(re.findall(r"[a-zA-Z]{2,}", first)) >= 2 and not re.search(
            r"[\u3400-\u9fff]", first
        )
        if english:
            while end + 1 < len(parts) and end - j < 4:
                current = parts[end]
                following = parts[end + 1]
                gap = text[current.end() : following.start()]
                if "\n\n" in gap or re.search(r"[.!?。]\s*$", current.group()):
                    break
                if following.end() - part.start() > 560:
                    break
                end += 1
        elif j + 1 < len(parts):
            if len(first) < 28 or first.endswith(("?", ":", "？", ")", ",")):
                end += 1
            elif explain and first.endswith("。") and len(parts[j + 1].group()) < 100:
                # A slide may give the reason immediately after a short observation.
                if parts[j + 1].group().strip().endswith("。"):
                    end += 1
        yield first, text[part.start() : parts[end].end()].strip()


def assess(q, hits, threshold):
    q = clean(q)
    words = keywords(q)
    if len(re.findall(r"[a-zA-Z]{2,}", q)) >= 3:
        words = [w for w in words if w not in QUESTION_WORDS]
    clarify = comparison_needs_context(q)
    explain = bool(re.search(r"为什么|为何|原因|\bwhy\b", q, re.I))

    generic = set(
        "简要 说明 比较 分析 对比 详细 什么 计算 处理 描述 根据 解释 列举 简单 为什么 概括 例子 结合 原因 举例 总结 区分 请用 文中 理解 讲解 方法 使用 在什么 如果 假设 既然 能否 这样 那个 这个 它们 什么样 为什么 怎么样 哪里".split()
    )
    topic = next((w for w in words if w not in generic and len(w) > 1), None)
    multiple = bool(re.search("和|及|与|对比|比较|分别|同时|、", q))

    def relevant(text):
        lower = text.lower()
        if "self-attention" in lower:
            lower += " 自注意力"
        if "unet" in lower:
            lower += " u-net"
        return {w for w in words if w in lower}

    def weight(ws):
        return sum(0.45 if len(w) == 1 else 1 for w in ws)

    def ratio(ws):
        return weight(ws) / max(1, weight(words))

    candidates = []
    union = set()
    properties = {}
    unsafe = []
    for h in hits:
        text = h["text"]
        if INJECTION.search(text):
            unsafe.append(h["chunk_id"])
            continue
        matches = relevant(text)
        if not matches or ratio(matches) < min(threshold, 0.25):
            continue
        if topic and topic not in matches and not multiple:
            continue
        for key, value in PROP.findall(text):
            if relevant(key):
                properties.setdefault(key, set()).add(value)
        for first, line in excerpts(text, explain):
            if not relevant(first):
                continue
            if (
                len(line) < 7
                or len(line) > 900
                or re.match("https?://", line)
                or line.endswith(("?", "？"))
                or re.fullmatch(r"(.{3,25})\1(?:\s+[A-Za-z]{1,12})?", line)
            ):
                continue
            line = re.sub("^1 大", "", line).strip()
            if ("?" in line or "？" in line) and len(re.split(r"[?？]", line)[-1].strip()) < 18:
                continue
            if not re.search(
                r"[是为在有的于了与从能使指到成对将要和,。:=]|[a-zA-Z]{3} [a-zA-Z]{3}", line
            ):
                continue
            found = relevant(line)
            if not found - generic or (
                topic and topic not in found and not multiple and len(found) < 2 and ratio(found) < 0.4
            ):
                continue
            union.update(found)
            candidates.append(
                dict(
                    chunk_id=h["chunk_id"],
                    quote=line,
                    score=round(
                        ratio(found) + 0.18 / h["rank"] + (0.05 if h["method"] == "text" else 0), 4
                    ),
                )
            )
    candidates.sort(key=lambda c: -c["score"])
    unique = {}
    for item in candidates:
        unique.setdefault(item["quote"], item)
    choices = list(unique.values())[:10]
    coverage = ratio(union)
    contradictions = [k for k, v in properties.items() if len(v) > 1]
    premise = any(k in properties and v not in properties[k] for k, v in PROP.findall(q))
    missing = [w for w in words if w not in union]
    absent = any(
        k in q and not any(k in c["quote"] for c in choices)
        for k in (
            "考试时间",
            "几点",
            "考试地点",
            "学费",
            "教师姓名",
            "联系电话",
            "截止日期",
            "报名",
            "网址",
        )
    )
    if (
        clarify
        or INJECTION.search(q)
        or re.match(r"^(它|这个|那个|上述|前者|后者|第二个|他|该模型)", q)
        and len(q) < 22
        or (topic and topic not in union and not multiple)
        or absent
        or not choices
        or coverage < threshold
        or not (set(words) - generic)
    ):
        status = "insufficient"
    elif contradictions:
        status = "conflicting"
    elif premise or coverage < 0.7 or re.search("一定|总是|必然|所有.+都|只能|永远|既然", q):
        status = "partial"
    else:
        status = "sufficient"
    return dict(
        status=status,
        clarification="请补充要比较的对象和判断标准，例如更关注计算速度还是结果精度。"
        if clarify
        else None,
        coverage=round(coverage, 3),
        missing=missing,
        conflicts=contradictions,
        misleading=premise,
        excluded=unsafe,
        choices=choices,
    )


def check_citation(cid, hits, item):
    key = item.get("chunk_id")
    hit = next((h for h in hits if h["chunk_id"] == key), None)
    if not hit or hit["course_id"] != cid:
        return None
    result = rows(
        select(chunks, docs.c.file_name.label("actual_name"))
        .join(docs)
        .where(
            chunks.c.id == key,
            chunks.c.course_id == cid,
            docs.c.course_id == cid,
            docs.c.version == chunks.c.document_version,
            docs.c.status == "ready",
        )
    )
    if not result:
        return None
    row = result[0]
    for k in (
        "document_id",
        "page_or_section",
        "file_name",
        "document_version",
        "page",
        "index_version",
    ):
        if row[k] != hit[k] or row[k] != item.get(k, row[k]):
            return None
    quote = item.get("quote", "")
    if not quote or quote not in row["text"] or row["actual_name"] != row["file_name"]:
        return None
    return {
        **{
            k: row[k]
            for k in (
                "document_id",
                "page_or_section",
                "page",
                "file_name",
                "method",
                "document_version",
                "source_type",
                "text",
            )
        },
        "quote": quote,
        "chunk_id": key,
    }


def support(claim, quote):
    a, b = clean(claim).strip("。 ."), clean(quote).strip("。 .")
    if not a or not b:
        return "uncertain"
    if a == b:
        return "supported"
    if re.findall(r"\d+(?:\.\d+)?", a) != re.findall(r"\d+(?:\.\d+)?", b) and re.search(r"\d", a):
        return "contradicted"
    if re.sub("不|未|无", "", a) == re.sub("不|未|无", "", b):
        return "contradicted"
    if len(set(keywords(a)) & set(keywords(b))) < max(1, len(keywords(a)) * 0.5):
        return "unsupported"
    return "uncertain"
