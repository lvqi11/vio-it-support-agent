from __future__ import annotations

from app.knowledge import KnowledgeBase


TEST_CASES = [
    {
        "query": "飞书文档打不开怎么办",
        "must_include": ["飞书文档接入受阻说明", "飞书云文档核心功能与实践指引"],
        "description": "飞书文档相关问题应优先命中飞书文档和云文档资料",
    },
    {
        "query": "新员工怎么加入公司飞书",
        "must_include": ["飞书新用户入门与加入企业指引"],
        "description": "飞书新用户入门问题应命中加入企业指引",
    },
    {
        "query": "飞书云文档不能复制下载怎么申请权限",
        "must_include": ["飞书云文档核心功能与实践指引"],
        "description": "云文档权限问题应命中云文档核心功能指引",
    },
    {
        "query": "多维表格自动化没有触发别人看不到数据",
        "must_include": ["飞书多维表格使用与支持指引"],
        "description": "多维表格自动化和权限问题应命中多维表格指引",
    },
    {
        "query": "飞书视频会议无法入会共享屏幕没声音",
        "must_include": ["如何处理共享屏幕期间无法共享电脑声音的问题？"],
        "description": "视频会议入会和共享问题应命中分层视频会议资料",
    },
    {
        "query": "视频会议等候室怎么设置",
        "must_include": ["使用会议等候室"],
        "description": "视频会议等候室问题应命中会议管理下的具体文章",
    },
    {
        "query": "视频会议带宽要求",
        "must_include": ["音视频会议的带宽要求"],
        "description": "视频会议带宽问题应命中常见问题下的具体文章",
    },
    {
        "query": "怎么加入视频会议",
        "must_include": ["通过网页加入飞书视频会议", "在导航栏视频会议界面预约、发起和加入会议"],
        "description": "视频会议加入类通用问法应命中入会入口文章",
    },
    {
        "query": "怎么创建多维表格",
        "must_include": ["飞书多维表格使用与支持指引"],
        "description": "多维表格创建类通用问法应优先命中通用支持指引而不是公式实践文章",
    },
    {
        "query": "飞书打卡显示未加入考勤组定位不准怎么办",
        "must_include": ["飞书假勤打卡与管理支持指引"],
        "description": "假勤打卡和考勤组问题应命中假勤支持指引",
    },
    {
        "query": "飞书知识问答查不到企业文档怎么选择知识范围",
        "must_include": ["飞书知识问答使用与支持指引"],
        "description": "知识问答知识范围问题应命中知识问答指引",
    },
    {
        "query": "飞书邮箱收不到邮件入口看不到怎么办",
        "must_include": ["飞书邮箱使用与支持指引", "邮箱与网盘常见问题问答"],
        "description": "飞书邮箱收发和入口问题应命中邮箱支持指引",
    },
    {
        "query": "21F 打印机连不上",
        "must_include": ["21F 打印机连接指引", "打印机无法打印 SOP"],
        "description": "21F 打印机问题应命中具体 SOP",
    },
    {
        "query": "21楼打印机用不了怎么办",
        "must_include": ["21F 打印机连接指引", "打印机无法打印 SOP"],
        "description": "21楼打印机问题应归一到 21F 打印机 SOP",
    },
    {
        "query": "21F 扫描后收不到文件",
        "must_include": ["21F 扫描文件指引"],
        "description": "扫描问题应命中扫描 SOP",
    },
    {
        "query": "公司共享盘没有权限",
        "must_include": ["网盘【公司共享盘】访问操作指引", "邮箱与网盘常见问题问答"],
        "description": "共享盘权限问题应命中共享盘 QA",
    },
    {
        "query": "VPN 远程办公连不上",
        "must_include": ["内网 VPN 软件安装操作指引", "远程办公与 VPN 常见问题问答"],
        "description": "VPN 问题应命中远程办公 SOP",
    },
]


def test_knowledge_search_hits_expected_documents() -> None:
    knowledge_base = KnowledgeBase()

    for case in TEST_CASES:
        results = knowledge_base.search(case["query"])
        titles = [item.document.title for item in results]
        assert titles, f"{case['description']}：没有返回任何结果"
        for expected in case["must_include"]:
            assert expected in titles, f"{case['description']}：未命中期望条目 {expected!r}，实际结果为 {titles}"


def test_knowledge_search_prioritizes_exact_topic_matches() -> None:
    knowledge_base = KnowledgeBase()

    results = knowledge_base.search("21F 扫描文件指引")
    assert results, "应至少返回一个结果"
    assert results[0].document.title == "21F 扫描文件指引", results[0].document.title

    vpn_results = knowledge_base.search("VPN 远程办公连不上")
    assert vpn_results, "VPN 查询应至少返回一个结果"
    assert vpn_results[0].document.title == "内网 VPN 软件安装操作指引", vpn_results[0].document.title

    printer_results = knowledge_base.search("21楼打印机用不了怎么办")
    assert printer_results, "21楼打印机查询应至少返回一个结果"
    assert printer_results[0].document.title in {"21F 打印机连接指引", "打印机无法打印 SOP"}, printer_results[0].document.title

    video_join_results = knowledge_base.search("怎么加入视频会议")
    assert video_join_results, "视频会议加入查询应至少返回一个结果"
    assert video_join_results[0].document.title in {
        "通过网页加入飞书视频会议",
        "在导航栏视频会议界面预约、发起和加入会议",
    }, video_join_results[0].document.title

    bitable_create_results = knowledge_base.search("怎么创建多维表格")
    assert bitable_create_results, "多维表格创建查询应至少返回一个结果"
    assert bitable_create_results[0].document.title == "飞书多维表格使用与支持指引", bitable_create_results[0].document.title


def test_knowledge_search_returns_empty_for_gibberish_query() -> None:
    knowledge_base = KnowledgeBase()

    results = knowledge_base.search("zxqv1234 qwerty999")
    assert results == []
