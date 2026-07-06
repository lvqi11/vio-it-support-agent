from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

try:
    import jieba
except ModuleNotFoundError:  # 允许未安装依赖时先跑通基础试点流程
    jieba = None


TOKEN_SYNONYMS: dict[str, set[str]] = {
    "飞书": {"lark", "feishu", "文档", "oa", "审批", "知识库", "同步"},
    "lark": {"飞书", "feishu"},
    "feishu": {"飞书", "lark"},
    "飞书文档": {"飞书", "文档", "知识库"},
    "云文档": {"飞书", "飞书文档", "文档", "知识库", "协作", "权限"},
    "文档": {"飞书", "知识库", "说明", "云文档"},
    "视频会议": {"飞书", "会议", "入会", "共享屏幕", "录制", "妙记", "字幕"},
    "会议": {"飞书", "视频会议", "入会", "主持人", "等候室"},
    "妙记": {"飞书", "会议", "视频会议", "录制", "字幕", "纪要"},
    "录制": {"飞书", "会议", "视频会议", "妙记", "字幕"},
    "oa": {"飞书", "审批", "流程", "表单"},
    "审批": {"oa", "流程", "申请"},
    "打印": {"printer", "打印机", "复印", "扫描", "队列"},
    "打印机": {"打印", "printer", "复印", "扫描", "队列", "无法打印", "21f"},
    "打印任务": {"打印", "打印机", "队列"},
    "扫描": {"scanner", "打印机", "复印", "发送"},
    "复印": {"copy", "打印机", "扫描"},
    "vpn": {"远程办公", "内网", "连接", "remote", "tunnel", "登录", "访问不了"},
    "远程办公": {"vpn", "内网", "连接", "登录", "访问不了"},
    "网盘": {"共享盘", "共享文件夹", "drive", "nas", "共享"},
    "共享盘": {"网盘", "共享文件夹", "nas", "共享"},
    "邮箱": {"邮件", "mail", "outlook", "收不到", "发不出"},
    "邮件": {"邮箱", "mail", "outlook"},
    "工单": {"ticket", "反馈", "报修", "升级"},
}


@dataclass
class KnowledgeDocument:
    title: str
    category: str
    path: str
    content: str
    tokens: set[str]


@dataclass
class SearchResult:
    document: KnowledgeDocument
    score: float
    excerpt: str


class KnowledgeBase:
    def __init__(self, root: str | Path = "knowledge_base") -> None:
        self.root = Path(root)
        self.documents: list[KnowledgeDocument] = []
        self.reload()

    def reload(self) -> None:
        self.documents.clear()
        if not self.root.exists():
            return

        for file_path in sorted(self.root.rglob("*.md")):
            content = file_path.read_text(encoding="utf-8")
            title = self._extract_title(content) or file_path.stem
            category = file_path.parent.name
            relative_path = str(file_path.as_posix())
            combined_text = "\n".join([title, category, file_path.stem, content])
            self.documents.append(
                KnowledgeDocument(
                    title=title,
                    category=category,
                    path=relative_path,
                    content=content,
                    tokens=self._tokenize(combined_text),
                )
            )

    def search(self, query: str, limit: int = 4) -> list[SearchResult]:
        query = self._normalize_query_aliases(query)
        query_tokens = self._expand_tokens(self._tokenize(query))
        query_tokens.update(self._extract_domain_tokens(query))
        if not query_tokens:
            return []

        results: list[SearchResult] = []
        for document in self.documents:
            overlap = query_tokens & document.tokens
            title_tokens = self._tokenize(document.title)
            title_overlap = title_tokens & query_tokens
            title_hit = any(token in query.lower() for token in title_tokens)
            if not overlap and not title_overlap:
                continue
            score = self._score(query_tokens, document.tokens, overlap, title_overlap, title_hit, query)
            if score < self._minimum_score(query_tokens, overlap, title_overlap, title_hit):
                continue
            results.append(
                SearchResult(
                    document=document,
                    score=score,
                    excerpt=self._excerpt(document.content, query_tokens),
                )
            )

        return self._rerank(results, query_tokens, query)[:limit]

    @staticmethod
    def _normalize_query_aliases(query: str) -> str:
        normalized = query
        normalized = re.sub(r"21\s*(楼|层|f|F)", "21F", normalized)
        normalized = re.sub(r"二十一\s*(楼|层)", "21F", normalized)
        return normalized

    @staticmethod
    def _extract_title(content: str) -> str | None:
        for line in content.splitlines():
            if line.startswith("# "):
                return line.removeprefix("# ").strip()
        return None

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        lowered = text.lower()
        words = jieba.cut(lowered) if jieba else re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9_\-]{2,}", lowered)
        tokens = set()
        for word in words:
            cleaned = re.sub(r"\s+", "", word.strip())
            if len(cleaned) < 2:
                continue
            if re.fullmatch(r"[\W_]+", cleaned):
                continue
            tokens.add(cleaned)
            if re.fullmatch(r"[\u4e00-\u9fff]+", cleaned) and len(cleaned) >= 3:
                for index in range(len(cleaned) - 1):
                    tokens.add(cleaned[index : index + 2])
        return tokens

    @staticmethod
    def _expand_tokens(tokens: set[str]) -> set[str]:
        expanded = set(tokens)
        for token in tokens:
            expanded.update(TOKEN_SYNONYMS.get(token, set()))
        return expanded

    @staticmethod
    def _extract_domain_tokens(text: str) -> set[str]:
        lowered = text.lower()
        domain_tokens = set()
        patterns = [
            (r"\b(lark|feishu|飞书)\b", "飞书"),
            (r"\b(视频会议|会议|入会|参会|共享屏幕|妙记|录制|字幕)\b", "视频会议"),
            (r"\b(vpn|远程办公|内网)\b", "vpn"),
            (r"(21f|21楼|21层|二十一楼|打印机|打印|扫描|复印)", "打印机"),
            (r"(云文档|飞书文档|文档功能|文档权限|在线文档)", "云文档"),
            (r"\b(邮箱|邮件|outlook)\b", "邮箱"),
            (r"\b(网盘|共享盘|nas)\b", "网盘"),
            (r"\b(oa|审批|流程)\b", "oa"),
            (r"\b(工单|报修|反馈)\b", "工单"),
        ]
        for pattern, token in patterns:
            if re.search(pattern, lowered, flags=re.IGNORECASE):
                domain_tokens.add(token)
        return domain_tokens

    @staticmethod
    def _score(
        query_tokens: set[str],
        doc_tokens: set[str],
        overlap: set[str],
        title_overlap: set[str],
        title_hit: bool,
        query: str,
    ) -> float:
        precision = len(overlap) / max(len(query_tokens), 1)
        coverage = len(overlap) / math.sqrt(max(len(doc_tokens), 1))
        title_boost = min(len(title_overlap) * 0.18, 0.54)
        exact_title_boost = 0.3 if title_hit else 0.0
        path_boost = 0.12 if any(token in query for token in doc_tokens if len(token) >= 3) else 0.0
        category_hint = 0.08 if any(token in query.lower() for token in ["vpn", "打印", "扫描", "共享盘", "邮箱", "飞书", "oa"]) else 0.0
        return round(precision * 0.6 + coverage * 0.16 + title_boost + exact_title_boost + path_boost + category_hint, 4)

    @staticmethod
    def _minimum_score(
        query_tokens: set[str],
        overlap: set[str],
        title_overlap: set[str],
        title_hit: bool,
    ) -> float:
        if title_hit:
            return 0.18
        if title_overlap:
            return 0.22 if len(title_overlap) >= 2 else 0.28
        if len(overlap) >= 3:
            return 0.32
        if len(overlap) == 2:
            return 0.4
        if len(overlap) == 1:
            return 0.48
        return 1.0

    @staticmethod
    def _rerank(results: list[SearchResult], query_tokens: set[str], query: str) -> list[SearchResult]:
        query_lower = query.lower()
        video_query = any(
            keyword in query_lower
            for keyword in [
                "视频会议",
                "入会",
                "参会",
                "共享屏幕",
                "妙记",
                "录制",
                "字幕",
                "等候室",
                "带宽",
                "麦克风",
                "摄像头",
                "会议号",
            ]
        )
        video_join_query = video_query and any(
            keyword in query_lower for keyword in ["加入", "入会", "参会", "进入", "会议号", "会议 id", "会议id", "会议链接"]
        )
        troubleshooting_query = any(keyword in query_lower for keyword in ["打不开", "无法", "失败", "报错", "卡住", "异常", "看不到"])
        cloud_doc_query = any(keyword in query_lower for keyword in ["飞书文档", "云文档", "文档", "表格", "知识库", "幻灯片"])
        bitable_create_query = "多维表格" in query_lower and any(
            keyword in query_lower for keyword in ["创建", "新建", "建立", "入口", "快速入门", "怎么用", "怎么使用"]
        )
        netdisk_query = any(keyword in query_lower for keyword in ["网盘", "共享盘", "共享文件夹", "nas"])
        scored_results: list[SearchResult] = []
        for item in results:
            title = item.document.title.lower()
            path = item.document.path.lower()
            score = item.score
            title_overlap = KnowledgeBase._tokenize(item.document.title) & query_tokens
            if any(token in title for token in query_tokens):
                score += 0.12
            if any(token in query_lower for token in [item.document.title.lower(), path]):
                score += 0.08
            if item.document.category == "sop" and any(token in query_tokens for token in ["vpn", "远程办公", "内网"]):
                score += 0.12
            if item.document.category == "sop" and "vpn" in query_tokens and "vpn" in f"{title} {item.document.path.lower()}":
                score += 0.3
            if "vpn" in query_tokens and "vpn_remote_office_installation" in item.document.path:
                score += 0.16
            if "21f" in query_lower and "21f" in title:
                score += 0.2
            if "21f" in query_lower and "打印" in query_tokens and "扫描" not in query_tokens and "打印机" in title:
                score += 0.16
            if "21f" in query_lower and "扫描" in query_tokens and "扫描" in title:
                score += 0.16
            if any(keyword in query_lower for keyword in ["视频会议", "入会", "参会", "共享屏幕", "妙记", "录制", "字幕"]):
                if "视频会议" in title:
                    score += 0.45
                elif any(keyword in query_lower for keyword in ["妙记", "录制", "字幕"]) and "云文档" in title:
                    score -= 0.18
            if item.document.path.endswith("/index.md"):
                score -= 0.5
            if video_query and "knowledge_base/systems/feishu/video_meeting/" in item.document.path and not item.document.path.endswith("/index.md"):
                score += 0.22
            if video_join_query:
                if "/video_meeting/start_join/" in path:
                    score += 0.55
                if any(keyword in item.document.title for keyword in ["加入", "发起和加入", "预约、发起和加入"]):
                    score += 0.35
                if "/video_meeting/in_meeting/" in path:
                    score -= 0.35
            if not video_query and "knowledge_base/systems/feishu/video_meeting/" in item.document.path:
                score -= 0.65
            if item.document.path.endswith("knowledge_base/sop/feishu_video_meeting_support.md"):
                score -= 0.28
            if bitable_create_query:
                if item.document.path.endswith("knowledge_base/sop/feishu_bitable_practices.md"):
                    score += 0.85
                if "/bitable/quick_start/" in path:
                    score += 0.45
                if "/bitable/formulas_functions/" in path:
                    score -= 0.55
                if "实践：" in item.document.title:
                    score -= 0.25
            if troubleshooting_query and item.document.path.startswith(("knowledge_base/qa/", "knowledge_base/sop/")):
                score += 0.28
            if cloud_doc_query and troubleshooting_query and "飞书文档接入受阻" in item.document.title:
                score += 1.0
            if cloud_doc_query and "飞书云文档核心功能与实践指引" in item.document.title:
                score += 0.25
            if netdisk_query and "knowledge_base/systems/feishu/cloud_docs/" in item.document.path:
                score -= 0.8
            if netdisk_query and any(keyword in item.document.title for keyword in ["网盘", "共享盘"]):
                score += 0.45
            if len(title_overlap) >= 2 and not item.document.path.endswith("/index.md"):
                score += 0.16
            if "等候室" in query_lower and "等候室" in title:
                score += 1.0
            if "带宽" in query_lower and "带宽" in title and "直播" not in title:
                score += 0.7
            if ("共享屏幕" in query_lower or "共享" in query_lower) and ("没声音" in query_lower or "声音" in query_lower) and "共享" in title and "声音" in title:
                score += 1.0
            if item.document.category == "sop" and any(keyword in query_lower for keyword in ["连不上", "打不开", "无法", "失败", "报错", "卡住", "离线"]):
                score += 0.04
            scored_results.append(
                SearchResult(
                    document=item.document,
                    score=round(score, 4),
                    excerpt=item.excerpt,
                )
            )
        return sorted(scored_results, key=lambda item: item.score, reverse=True)

    @staticmethod
    def _excerpt(content: str, query_tokens: set[str], max_length: int = 220) -> str:
        paragraphs = [paragraph.strip() for paragraph in content.split("\n\n") if paragraph.strip()]
        best = ""
        best_hits = -1
        for paragraph in paragraphs:
            lowered = paragraph.lower()
            hits = sum(1 for token in query_tokens if token in lowered)
            if hits > best_hits:
                best = paragraph
                best_hits = hits
        if not best:
            best = content.splitlines()[0] if content.splitlines() else ""
        if len(best) <= max_length:
            return best
        return best[:max_length].rstrip() + "..."
