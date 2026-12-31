# 以议题驱动的会议平台

[打开可视化文档](docs/index.html)

[打开数据模型可视化](docs/data-model.html)

本项目是一个本地 Flask Web 应用，用于组织以议题树形式进行的会议。每个会议都有一个根议题。每个议题都有各自的成员、权限、议题树分支、消息、投票、结论和生命周期。

浏览器界面提供邮箱验证注册、登录、密码找回、密码修改、会议创建功能，并为每个可访问的议题提供讨论工作区。所有操作均由浏览器页面和 HTML 表单完成。

## 会议工作流

1. 注册账户并登录。
2. 创建会议。系统会创建其根问题。
3. 通过名称或 ID 搜索会议，并在需要时申请访问权限。
4. 会议创建者可以批准或拒绝请求，也可以逐个或批量添加用户。
5. 从会议列表打开根问题工作区。
6. 将会议成员添加到问题中，并选择其权限。没有访问权限的会议成员可以申请加入。
7. 创建子问题，并在问题树中选择它们。
8. 发送文字消息，创建投票或参与投票。
9. 提出并确认有关儿童问题的结论。
10. 解决所有儿童相关问题。
11. 提出并确认父结论。
12. 关闭父级问题。
13. 在需要且其父问题处于打开状态时，重新打开问题。

## 浏览器页面

| 页面 | 地址 | 用途 |
| --- | --- | --- |
| 首页 | `/` | 搜索会议、查看议题加入请求，以及查看可访问的根议题 |
| 注册 | `/register` | 创建会员账户 |
| 验证邮箱 | `/register/verify` | 验证注册码 |
| 登录 | `/login` | 开始会话 |
| 忘记密码 | `/forgot-password` | 请求重置密码码 |
| 重置密码 | `/reset-password` | 验证密码码并设置新密码 |
| 更改密码 | `/account/password` | 更改已登录会员的密码 |
| 创建会议 | `/meetings/new` | 创建会议及其根议题 |
| 议题工作区 | `/issues/<issue_id>` | 查看议题树、消息、投票、结论和成员 |
| 加入请求 | `/issues/<issue_id>/join` | 向议题所有者申请访问该议题 |

## 核心规则

- 每个会议恰好有一个根议题。
- 注册和重置密码都需要 6 位邮箱验证码。验证码 10 分钟后失效，1 分钟后可重新发送。
- 议题可以包含递归嵌套的子议题。
- 每个议题都有各自的成员和权限映射；只有创建者可以管理议题成员。
- 只有会议创建者可以批准会议请求或添加会议成员。
- 问题树仅显示当前成员可见的问题。
- 每条消息都需要有效的 `CommentType`。
- 成员可以撤回自己的消息；问题创建者可以删除任何消息、投票，或任何非创建者成员发布的消息、投票。
- 上传的文件属于一个问题文件夹，且只有问题成员才能查看。
- 投票中，每位问题成员只能为一个有效选项投一票。
- 只有问题创建者可以提出结论。当问题有多个成员时，结论需要不同的确认者；若只有单一成员，该成员可以确认自己的提议。
- 在子问题全部关闭之前，问题不能得出结论或关闭。
- 已关闭和已得出结论的问题无法编辑。
- 当父问题已得出结论或已关闭时，子问题不能更改或重新开启。

### 使用问题工作区

1. 选择会议，然后选择“打开根问题”。
2. 在左侧树形结构中选择一个节点。
3. 选择评论类型，撰写消息，可选地选择多个文件，然后发送。
4. 使用 **创建子问题** 添加另一个问题分支。
5. 使用投票面板来创建、参与投票或关闭投票。
6. 使用结论面板提出并确认文本结论。
7. 使用成员面板为每位议题成员选择权限。
8. 在消息板上使用“加入请求”卡片来批准或拒绝访问请求。
9. 先处理子问题，然后结束并关闭其父问题。

## 工作原理

该应用使用四层结构：

| 层 | 职责 | 主要位置 |
| --- | --- | --- |
| 领域 | 实体、权限、层级规则、生命周期规则和事件 | `meeting_platform/domain` |
| 应用 | 用例、授权检查和事件分发 | `meeting_platform/application` |
| 基础设施 | CSV 存储库和密码哈希 | `meeting_platform/infrastructure` |
| Web | Flask 页面、HTML 表单、模板、样式和脚本 | `meeting_platform/api` |

浏览器请求遵循以下路径：

1. Flask 接收页面或表单请求。
2. 该路由会检查登录会话和已提交的表单值。
3. 应用服务通过仓储接口加载记录。
4. 领域方法用于检查业务规则并创建领域事件。
5. 应用程序服务已保存更改。
6. 事件调度器会记录活动。
7. 该路由会重定向回问题页面，并显示结果消息。
## 项目结构

```text
Meeting/
├── README.md
├── requirements.txt
├── run.py
├── docs/
│   └── index.html
├── meeting_platform/
│   ├── domain/                 # 实体、规则、事件、仓储接口
│   ├── application/            # 业务工作流与事件分发
│   ├── infrastructure/         # CSV 仓储与密码哈希
│   └── api/                    # Flask Web 层
│       ├── app.py
│       ├── auth_routes.py      # 登录、退出登录、仪表盘
│       ├── account_routes.py   # 一次性密码、密码重置、修改密码
│       ├── meeting_pages.py    # 会议表单与会议成员
│       ├── issue_pages.py      # 议题工作区视图
│       ├── issue_actions.py    # 议题与讨论表单操作
│       ├── web_helpers.py      # 会话、权限与重定向辅助函数
│       ├── static/
│       │   ├── css/app.css
│       │   └── js/issue.js
│       └── templates/
│           ├── base.html
│           ├── auth.html
│           ├── account_action.html
│           ├── index.html
│           ├── meeting_new.html
│           ├── issue.html
│           ├── _issue_tree.html
│           └── error.html
└── tests/
├── test_domain.py
├── test_web.py
└── test_workflows.py
```

## 设置与运行

前提条件：Python 3.10 或更高版本、`pip` 以及 `venv` 模块。

```bash
cd /home/hhy/hhy-data/Python/Meeting
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export MEETING_SECRET_KEY="development-secret"
export MEETING_SMTP_HOST="smtp.example.com"
export MEETING_SMTP_PORT="587"
export MEETING_SMTP_USERNAME="your-smtp-username"
export MEETING_SMTP_PASSWORD="your-smtp-password"
export MEETING_SMTP_FROM="no-reply@example.com"
export MEETING_SMTP_SECURITY="starttls"
python3 run.py
```


在浏览器中打开 `http://127.0.0.1:5000`。

`MEETING_SMTP_SECURITY` 可接受 `starttls`、`ssl` 或 `none`。使用 `ssl` 表示通过 SSL 进行 SMTP，使用 `starttls` 表示通过 TLS 升级，仅当信任本地邮件服务时使用 `none`。

## 数据存储

CSV 文件默认存储在 `data/` 目录中：

- `members.csv`
- `meetings.csv`
- `meeting_join_requests.csv`
- `issues.csv`
- `comments.csv`
- `polls.csv`
- `join_requests.csv`
- `attachments.csv`
- `conclusions.csv`
- `activities.csv`
- `verification_codes.csv`

应用启动时，会自动创建缺失的 CSV 文件及其表头行。

`verification_codes.csv` 存储经过哈希处理的验证码、对应的电子邮件地址、用途、过期时间和使用时间。不存储明文验证码值。

附件字节数据存储在 `data/attachments/<issue_id>/` 目录中；`attachments.csv` 存储原始文件名、内容类型、大小以及所属议题/消息。

每次写入都会创建一个临时文件，然后替换当前活动的 CSV 文件。通过存储库接口，后续可以替换存储实现。

## 测试

```bash
python3 -m unittest discover -s tests -v
```