from dataclasses import dataclass


HIGH_RISK_KEYWORDS = [
    "删除数据",
    "清空数据",
    "格式化",
    "重装系统",
    "开通权限",
    "修改权限",
    "管理员权限",
    "批量账号",
    "生产系统",
    "数据库",
    "加密系统",
    "解密",
    "绕过",
    "关闭杀毒",
    "关闭防火墙",
    "网络策略",
    "核心系统",
    "ERP",
    "MES",
    "PLM",
    "WMS",
    "SRM",
]

MEDIUM_RISK_KEYWORDS = [
    "账号",
    "登录不了",
    "无法登录",
    "权限",
    "审批",
    "邮箱",
    "网盘",
    "VPN",
    "OA",
    "飞书",
    "OMS",
    "多人",
    "部门",
]

INTENT_KEYWORDS = {
    "权限申请": ["权限", "开通", "申请", "授权", "账号"],
    "故障排查": ["无法", "不能", "失败", "报错", "异常", "连不上", "打不开", "卡", "慢"],
    "SOP 查询": ["流程", "步骤", "怎么处理", "SOP", "标准操作"],
    "工单创建": ["工单", "报修", "人工", "处理一下", "帮我修"],
    "知识咨询": ["怎么", "如何", "是什么", "在哪里", "使用", "安装"],
}


@dataclass(frozen=True)
class Classification:
    intent: str
    risk_level: str
    need_human: bool
    reasons: list[str]


def classify_question(question: str) -> Classification:
    normalized = question.upper()
    reasons: list[str] = []

    risk_level = "低"
    if any(keyword.upper() in normalized for keyword in HIGH_RISK_KEYWORDS):
        risk_level = "高"
        reasons.append("命中高风险关键词，涉及权限、数据、加密、核心系统或生产变更。")
    elif any(keyword.upper() in normalized for keyword in MEDIUM_RISK_KEYWORDS):
        risk_level = "中"
        reasons.append("命中中风险关键词，可能涉及账号、权限、业务系统或多人影响。")

    intent = "知识咨询"
    for candidate, keywords in INTENT_KEYWORDS.items():
        if any(keyword.upper() in normalized for keyword in keywords):
            intent = candidate
            break

    need_human = risk_level == "高" or intent in {"权限申请", "工单创建"}
    return Classification(intent=intent, risk_level=risk_level, need_human=need_human, reasons=reasons)
