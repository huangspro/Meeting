# Features: Maps stored domain values to Chinese interface labels.

"""Chinese labels for domain enum values."""

COMMENT_TYPE_LABELS: dict[str, str] = {
    "proposal": "提案",
    "error_report": "错误报告",
    "data_supplement": "数据补充",
    "help_request": "请求帮助",
    "clarification_request": "请求澄清",
    "question": "提问",
    "objection": "异议",
    "risk_alert": "风险提醒",
    "alternative_proposal": "替代方案",
}

ISSUE_STATUS_LABELS: dict[str, str] = {
    "open": "开放中",
    "concluded": "已形成结论",
    "closed": "已关闭",
}

POLL_STATUS_LABELS: dict[str, str] = {
    "open": "进行中",
    "closed": "已结束",
}

CONCLUSION_STATUS_LABELS: dict[str, str] = {
    "proposed": "待确认",
    "confirmed": "已确认",
}

ISSUE_PERMISSION_LABELS: dict[str, str] = {
    "view": "查看",
    "edit": "编辑",
    "comment": "发送消息",
    "create_sub_issue": "创建子议题",
    "manage_members": "管理成员",
    "vote": "投票",
    "manage_polls": "管理投票",
    "propose_conclusion": "提议结论",
    "confirm_conclusion": "确认结论",
    "close": "关闭议题",
    "reopen": "重新打开",
}
