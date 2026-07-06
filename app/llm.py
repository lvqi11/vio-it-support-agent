from __future__ import annotations

import re

from openai import OpenAI

from app.config import get_settings
from app.knowledge import SearchResult
from app.risk import Classification


SYSTEM_PROMPT = """你是企业内部 IT 运维智能体。你的职责是基于内部知识库为员工提供安全、清晰、可执行的 IT 支持。
必须遵守：
1. 优先基于提供的知识库上下文回答。
2. 不编造公司制度、链接、账号、密码、审批人。
3. 不编造知识库上下文没有明确提到的菜单路径、按钮名称、系统入口、版本能力或操作前提。
4. 如果知识库只给出通用方向而没有具体步骤，必须说明“当前知识库未覆盖更细步骤”，并给出需要补充的信息。
5. 涉及权限、账号、数据、加密系统、核心业务系统、生产变更时，必须建议人工确认或走审批。
6. 不提供破坏性操作，例如删除数据、绕过权限、关闭安全软件、修改生产配置。
7. 每个处理步骤都尽量给出验证方式。
"""


def generate_answer(
    question: str,
    classification: Classification,
    results: list[SearchResult],
    response_style: str = "full",
) -> str:
    if response_style == "concise":
        return _concise_answer(question, classification, results)
    if response_style == "grounded":
        return _grounded_answer(question, classification, results)

    settings = get_settings()
    if not settings.llm_api_key:
        return _template_answer(question, classification, results)

    context = _format_context(results)
    user_prompt = f"""
用户问题：{question}

问题类型：{classification.intent}
风险等级：{classification.risk_level}
是否建议人工介入：{'是' if classification.need_human else '否'}

内部知识库上下文：
{context or '未检索到明确知识库内容。'}

请按以下结构回答：
问题判断：
用 1-2 句话说明问题类型、风险和最可能原因。

建议处理：
只列 3-5 个最关键步骤，使用 1. 2. 3. 编号。
每个步骤必须能从内部知识库上下文得到依据；不要补充上下文没有明确写出的菜单路径、按钮名称或入口位置。
如果知识库没有覆盖具体入口或细节，请明确说明“当前知识库未覆盖该细节，以飞书实际界面和管理员配置为准”。

仍未解决：
用 1-2 句话说明需要补充哪些信息或何时转人工。

参考依据：
只列最相关的 1-2 个知识库标题。

格式要求：
不要使用 Markdown 标题符号，例如 ###、##。
不要使用加粗符号，例如 **。
不要使用代码块或反引号。
不要输出冗长背景说明。
""".strip()

    client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    return _clean_display_answer(response.choices[0].message.content or "未能生成回答，请转人工处理。")


def build_clarifying_question(question: str, results: list[SearchResult]) -> str:
    if results:
        top = results[0]
        return (
            f"我已经找到最接近的知识库条目《{top.document.title}》，"
            f"但还不够确定。请补充你是遇到【无法访问 / 无法登录 / 权限不足 / 报错信息】中的哪一种，"
            f"以及具体系统或设备名称。"
        )

    return (
        "当前没有检索到足够匹配的知识库内容。请补充以下任一信息："
        "1. 具体系统或设备名称；2. 报错截图或原文；3. 发生场景；4. 是否只有你自己受影响。"
    )


def _concise_answer(question: str, classification: Classification, results: list[SearchResult]) -> str:
    if not results:
        return (
            "暂时没有命中明确知识库。请补充具体设备、报错截图、发生时间和是否多人受影响；"
            "如影响办公，建议直接提交工单。"
        )

    top = results[0]
    steps = _extract_action_lines(top.document.content, question)
    if not steps:
        steps = [top.excerpt.strip().replace("\n", " ")[:180]]

    lead_words = ["先", "再", "然后"]
    parts = []
    for index, step in enumerate(steps[:3]):
        prefix = lead_words[index] if index < len(lead_words) else "再"
        parts.append(f"{prefix}{_trim_step(step)}")

    answer = "；".join(parts) + f"。依据：{top.document.title}"
    if classification.need_human:
        answer += "。该问题涉及较高风险，建议走工单或由 IT 人工确认。"
    return answer


def _grounded_answer(question: str, classification: Classification, results: list[SearchResult]) -> str:
    if not results:
        return (
            "问题判断：当前知识库没有命中明确条目，不能给出确定操作步骤。\n\n"
            "建议处理：\n"
            "1. 请补充具体现象、报错截图、发生时间和是否多人受影响。\n"
            "2. 如果影响办公，请提交工单给 IT 人工确认。\n\n"
            "仍未解决：知识库需要补充该场景的 SOP。\n\n"
            "参考依据：当前未检索到明确知识库依据。"
        )

    top = results[0]
    steps = _extract_action_lines(top.document.content, question)
    if not steps:
        excerpt = top.excerpt.strip().replace("\n", " ")
        steps = [excerpt] if excerpt else []

    step_lines = "\n".join(f"{index}. {_trim_step(step, limit=140)}" for index, step in enumerate(steps[:4], start=1))
    if not step_lines:
        step_lines = "1. 当前知识库没有覆盖足够细的操作步骤，请补充场景后转 IT 人工确认。"

    human_note = ""
    if classification.need_human:
        human_note = "\n该问题涉及中高风险或需要人工处理，请走工单或由 IT 人工确认。"

    source_titles = "；".join(item.document.title for item in results[:2])
    return _clean_display_answer(
        f"""问题判断：
这是 {classification.intent} 类问题，风险等级：{classification.risk_level}。以下内容只基于已命中的知识库条目，不补充知识库之外的界面细节。{human_note}

建议处理：
{step_lines}

仍未解决：
请补充报错截图、使用端（电脑端/移动端/网页端）、发生时间、是否多人受影响；若涉及权限或会议管理配置，请转 IT 人工确认。

参考依据：
{source_titles}
"""
    )


def _template_answer(question: str, classification: Classification, results: list[SearchResult]) -> str:
    source_lines = "\n".join(f"- {item.document.title}（{item.document.path}）" for item in results) or "- 当前未检索到明确知识库依据。"
    steps = _build_steps(results)
    human_note = ""
    if classification.need_human:
        human_note = "\n\n> 注意：该问题涉及中高风险或需要人工处理，请不要自行进行权限、数据、加密或核心系统变更。建议提交工单并由 IT 确认。"

    return _clean_display_answer(f"""问题判断：
问题类型：{classification.intent}
风险等级：{classification.risk_level}
处理建议：{'建议人工介入' if classification.need_human else '可先按知识库步骤自助排查'}{human_note}

建议处理：
{steps}

仍未解决：
请补充：设备编号、账号、系统名称、报错截图、发生时间、影响人数、是否紧急。系统可根据这些信息生成工单摘要。

参考依据：
{source_lines}
""")


def _build_steps(results: list[SearchResult]) -> str:
    if not results:
        return "1. 当前知识库没有命中明确方案，建议先截图保留报错信息。\n2. 确认问题发生时间、影响范围、是否仅本人出现。\n3. 提交工单给 IT 人员进一步处理。"

    lines: list[str] = []
    for index, result in enumerate(results[:2], start=1):
        lines.append(f"{index}. 参考《{result.document.title}》：{result.excerpt}")
    lines.append(f"{len(lines) + 1}. 完成后请验证问题是否恢复；如未恢复，建议转人工并附上截图。")
    return "\n".join(lines)


def _clean_display_answer(answer: str) -> str:
    cleaned = answer.replace("**", "").replace("__", "").replace("```", "").replace("`", "")
    cleaned = re.sub(r"^\s*#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*[-*]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_action_lines(excerpt: str, question: str = "") -> list[str]:
    if "## 飞书原文同步内容" in excerpt:
        excerpt = excerpt.split("## 飞书原文同步内容", 1)[1]

    relevant_text = _select_relevant_section(excerpt, question)
    if relevant_text != excerpt:
        selected_lines = _extract_action_lines_from_text(relevant_text)
        if selected_lines:
            return selected_lines

    return _extract_action_lines_from_text(excerpt)


def _extract_action_lines_from_text(text: str) -> list[str]:
    lines: list[str] = []
    in_front_matter = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line == "---":
            in_front_matter = not in_front_matter
            continue
        if in_front_matter:
            continue
        if not line or line.startswith("#"):
            continue
        if line.startswith("<") or line.startswith("|"):
            continue
        line = line.strip("-* ")
        line = line.split("：", 1)[-1] if line.startswith("验证方式：") else line
        line = line.replace("**", "").replace("__", "")
        line = re.sub(r"^\d+[.、]\s*", "", line)
        line = re.sub(r"^[一二三四五六七八九十]+[、.]\s*", "", line)
        if any(pattern in line for pattern in ["请按", "适用于", "资料来源", "安全边界", "本知识库仅提供", "飞书文档", "同步时间", "业务负责人", "关键词"]):
            continue
        if line.endswith("指引"):
            continue
        if len(line) < 6:
            continue
        if not any(verb in line for verb in ["打开", "点击", "选择", "输入", "确认", "查看", "检查", "添加", "安装", "取消", "打印", "右击", "重启", "连接", "发起", "复制", "邀请", "使用", "联系", "提供"]):
            continue
        lines.append(line)
        if len(lines) >= 3:
            break
    return lines


def _select_relevant_section(content: str, question: str) -> str:
    question = question.strip()
    if not question:
        return content

    sections: list[tuple[str, str]] = []
    current_heading = ""
    current_lines: list[str] = []
    for line in content.splitlines():
        if line.startswith("##") or line.startswith("###"):
            if current_lines:
                sections.append((current_heading, "\n".join(current_lines)))
            current_heading = line.lstrip("#").strip()
            current_lines = [line]
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_heading, "\n".join(current_lines)))

    if not sections:
        return content

    preferred_heading = _preferred_section_heading(question)
    if preferred_heading:
        for heading, section_text in sections:
            if preferred_heading in heading:
                return section_text

    query_terms = _question_terms(question)
    best_score = 0
    best_text = content
    for heading, section_text in sections:
        haystack = f"{heading}\n{section_text}"
        score = sum(1 for term in query_terms if term in haystack)
        if heading and any(term in heading for term in query_terms):
            score += 2
        if score > best_score:
            best_score = score
            best_text = section_text

    return best_text if best_score >= 2 else content


def _preferred_section_heading(question: str) -> str:
    if any(keyword in question for keyword in ["共享屏幕", "共享声音", "系统声音", "没声音", "看不到"]):
        return "共享屏幕"
    if any(keyword in question for keyword in ["妙记", "会议纪要", "纪要", "字幕", "录制"]):
        return "妙记"
    if any(keyword in question for keyword in ["进入", "加入", "入会", "已开始", "会议链接", "会议号"]):
        return "进入已经开始"
    if any(keyword in question for keyword in ["怎么使用", "怎么用", "使用", "入门"]):
        return "视频会议怎么使用"
    return ""


def _question_terms(question: str) -> set[str]:
    terms = {term for term in re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9_\-]{2,}", question.lower())}
    known_keywords = {
        "使用",
        "怎么用",
        "入门",
        "发起",
        "预约",
        "加入",
        "入会",
        "进入",
        "会议链接",
        "会议号",
        "日程",
        "共享",
        "共享屏幕",
        "屏幕",
        "声音",
        "系统声音",
        "看不到",
        "音频",
        "视频",
        "麦克风",
        "扬声器",
        "摄像头",
        "没声音",
        "卡顿",
        "录制",
        "字幕",
        "妙记",
        "纪要",
        "生成",
        "主持人",
        "联席主持人",
        "等候室",
        "静音",
        "参会",
        "导出",
        "签到",
        "数据",
    }
    terms.update(keyword for keyword in known_keywords if keyword in question)
    expanded = set(terms)
    groups = [
        {"使用", "怎么用", "入门", "发起", "预约", "加入", "入会", "进入", "会议链接", "会议号", "日程"},
        {"共享", "屏幕", "声音", "系统声音", "看不到"},
        {"音频", "视频", "麦克风", "扬声器", "摄像头", "没声音", "卡顿"},
        {"录制", "字幕", "妙记", "纪要", "生成"},
        {"主持人", "联席主持人", "等候室", "静音"},
        {"参会", "导出", "签到", "数据"},
    ]
    for group in groups:
        if expanded & group:
            expanded.update(group)
    return expanded


def _trim_step(step: str, limit: int = 80) -> str:
    cleaned = " ".join(step.split()).strip("。；;，, ")
    cleaned = re.sub(r"^(先|再|然后|请先|请)\s*", "", cleaned)
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rstrip("。；;，, ") + "..."


def _format_context(results: list[SearchResult]) -> str:
    chunks = []
    for item in results:
        chunks.append(
            f"文档：{item.document.title}\n路径：{item.document.path}\n相关片段：{item.excerpt}\n"
        )
    return "\n---\n".join(chunks)
