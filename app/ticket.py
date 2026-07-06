from app.risk import classify_question


def build_ticket_draft(description: str, user: str | None = None, department: str | None = None) -> dict[str, str]:
    classification = classify_question(description)
    priority = _priority(classification.risk_level, description)
    category = _category(description)

    return {
        "工单标题": f"【{category}】{description[:40]}" + ("..." if len(description) > 40 else ""),
        "工单分类": category,
        "优先级": priority,
        "申请人": user or "待补充",
        "所属部门": department or "待补充",
        "问题描述": description,
        "影响范围": _impact_scope(description),
        "已尝试操作": "待补充。建议用户补充已尝试的排查步骤。",
        "附件建议": "请补充报错截图、设备编号、发生时间、受影响账号、网络环境等信息。",
        "派单建议": _assignment(category, classification.risk_level),
    }


def _priority(risk_level: str, text: str) -> str:
    if risk_level == "高" or any(keyword in text for keyword in ["全公司", "多个部门", "核心", "无法办公", "数据"]):
        return "P1"
    if any(keyword in text for keyword in ["部门", "多人", "主管", "经理", "业务"]):
        return "P2"
    if risk_level == "中":
        return "P3"
    return "P4"


def _category(text: str) -> str:
    rules = [
        ("打印机问题", ["打印", "打印机", "扫描"]),
        ("网络问题", ["网络", "wifi", "WiFi", "连不上", "VPN", "网速"]),
        ("邮箱问题", ["邮箱", "邮件", "收不到", "发不出"]),
        ("网盘问题", ["网盘", "共享文件", "同步"]),
        ("飞书 / OA 系统", ["飞书", "OA", "审批"]),
        ("账号与权限", ["账号", "权限", "登录", "密码"]),
        ("加密系统问题", ["加密", "解密", "外发"]),
        ("业务系统", ["ERP", "MES", "HR", "PLM", "SRM", "WMS", "OMS"]),
        ("软件安装与使用", ["软件", "安装", "卸载", "客户端"]),
        ("硬件故障", ["电脑", "显示器", "键盘", "鼠标", "蓝屏"]),
    ]
    for category, keywords in rules:
        if any(keyword.lower() in text.lower() for keyword in keywords):
            return category
    return "其他"


def _impact_scope(text: str) -> str:
    if any(keyword in text for keyword in ["全公司", "所有人"]):
        return "全公司"
    if any(keyword in text for keyword in ["多个部门", "部门"]):
        return "部门级"
    if any(keyword in text for keyword in ["多人", "很多人"]):
        return "多人"
    return "单人或待确认"


def _assignment(category: str, risk_level: str) -> str:
    if risk_level == "高":
        return "建议派给二线系统负责人或 IT 主管确认，必要时升级为重大故障。"
    if category == "网络问题":
        return "建议派给网络运维负责人。"
    if category in {"业务系统", "飞书 / OA 系统"}:
        return "建议派给对应系统负责人。"
    if category == "账号与权限":
        return "建议派给账号权限管理员，并确认审批流程。"
    return "建议派给一线 IT 支持处理。"
