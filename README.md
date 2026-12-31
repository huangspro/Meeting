# Issue-Driven Meeting Platform

[Open the visual documentation](docs/index.html)

[Open the data-model visualization](docs/data-model.html)

This project is a local Flask web application for meetings organized as an issue tree. A meeting has one root issue. Each issue has its own members, permissions, issue tree branch, messages, polls, conclusion, and lifecycle.

The browser interface provides email-verified registration, login, password recovery, password changes, meeting creation, and a discussion workspace for every accessible issue. Browser pages and HTML forms perform all operations.

## How It Works

The application uses four layers:

| Layer | Responsibility | Main Location |
| --- | --- | --- |
| Domain | Entities, permissions, hierarchy rules, lifecycle rules, and events | `meeting_platform/domain` |
| Application | Use cases, authorization checks, and event dispatch | `meeting_platform/application` |
| Infrastructure | CSV repositories and password hashing | `meeting_platform/infrastructure` |
| Web | Flask pages, HTML forms, templates, styles, and scripts | `meeting_platform/api` |

A browser request follows this path:

1. Flask receives a page or form request.
2. The route checks the login session and submitted form values.
3. The application service loads records through repository interfaces.
4. Domain methods check business rules and create domain events.
5. The application service saves changes.
6. The event dispatcher records activity.
7. The route redirects back to the issue page with a result message.

## Issue Workspace

The main working page is `/issues/<issue_id>`. It has three areas:

- Left: the visible issue tree and selected issue.
- Center: join requests, messages, and the message composer.
- Right: the attachment review box, issue controls, conclusion, polls, members, and meeting member forms.

Messages display the author, time, comment type, text, and links to uploaded files. Each comment type has a distinct bubble color. Members can upload several images, documents, or other files with one message. Files are stored under `data/attachments/<issue_id>/` and listed in the right-side file review box. Messages from the current member use a different bubble alignment. The message board, poll results, and attachment review refresh every five seconds with a cache-free web request.

Pending meeting-entry requests appear on the message board of every issue in that meeting. The meeting creator sees approve and reject buttons on each board.

Only the issue creator can add, remove, or change the permissions of issue members. Other members of the meeting can open an issue address or use the meeting dashboard to request access. Pending requests appear on the issue message board, where the issue creator can approve or reject them. A member can withdraw their own messages, and the issue creator can delete any message, poll, or non-creator member; deleting or withdrawing a message also removes its files.

Issue members can use only the actions allowed by their permissions. The server checks every form submission.

## Meeting Workflow

1. Register an account and log in.
2. Create a meeting. The system creates its root issue.
3. Search for a meeting by name or ID and request access when needed.
4. The meeting creator approves or rejects requests, or adds users one by one or in a batch.
5. Open the root issue workspace from the meeting list.
6. Add meeting members to an issue and choose their permissions. Meeting members who do not have access can request to join.
7. Create sub-issues and select them in the issue tree.
8. Send typed messages and create or vote in polls.
9. Propose and confirm conclusions for child issues.
10. Close every child issue.
11. Propose and confirm the parent conclusion.
12. Close the parent issue.
13. Reopen an issue when needed and when its parent is open.

## Project Structure

```text
Meeting/
├── README.md
├── requirements.txt
├── run.py
├── docs/
│   └── index.html
├── meeting_platform/
│   ├── domain/                 # Entities, rules, events, repository interfaces
│   ├── application/            # Business workflows and event dispatch
│   ├── infrastructure/         # CSV repositories and password hashing
│   └── api/                    # Flask web layer
│       ├── app.py
│       ├── auth_routes.py      # Login, logout, dashboard
│       ├── account_routes.py   # OTP, password reset, password change
│       ├── meeting_pages.py    # Meeting forms and meeting members
│       ├── issue_pages.py      # Issue workspace view
│       ├── issue_actions.py    # Issue and discussion form actions
│       ├── web_helpers.py      # Session, permission, and redirect helpers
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

## Core Rules

- Every meeting has exactly one root issue.
- Registration and password reset require a 6-digit email code. Codes expire after 10 minutes and can be resent after 1 minute.
- Issues can contain recursively nested sub-issues.
- Every issue has its own members and permission map; only its creator can manage issue membership.
- Only the meeting creator can approve meeting requests or add meeting members.
- The issue tree shows only issues visible to the current member.
- Every message requires a valid `CommentType`.
- A member may withdraw their own message; the issue creator may delete any message, poll, or non-creator member.
- Uploaded files belong to one issue folder and can only be viewed by issue members.
- A poll accepts one vote per issue member for one valid option.
- Only the issue creator can propose a conclusion. A conclusion needs a different confirmer when the issue has multiple members; a sole member may confirm their own proposal.
- An issue cannot be concluded or closed until all child issues are closed.
- Closed and concluded issues cannot be edited.
- A child issue cannot change or reopen while its parent is concluded or closed.

## Setup and Run

Prerequisites: Python 3.10 or newer, `pip`, and the `venv` module.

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

Open `http://127.0.0.1:5000` in a browser.

`MEETING_SMTP_SECURITY` accepts `starttls`, `ssl`, or `none`. Use `ssl` for SMTP over SSL, `starttls` for TLS upgrade, and `none` only for trusted local mail services.

## Browser Pages

| Page | Address | Purpose |
| --- | --- | --- |
| Main page | `/` | Search meetings, review entry requests, and open accessible root issues |
| Register | `/register` | Create a member account |
| Verify email | `/register/verify` | Verify the registration code |
| Login | `/login` | Start a session |
| Forgot password | `/forgot-password` | Request a password reset code |
| Reset password | `/reset-password` | Verify the code and set a new password |
| Change password | `/account/password` | Change the signed-in member password |
| Create meeting | `/meetings/new` | Create a meeting and its root issue |
| Issue workspace | `/issues/<issue_id>` | View the tree, messages, polls, conclusion, and members |
| Join request | `/issues/<issue_id>/join` | Request access to an issue from its owner |

### Using the Issue Workspace

1. Select a meeting and choose **Open root issue**.
2. Select an issue in the left tree.
3. Choose a comment type, write a message, optionally select several files, and send it.
4. Use **Create sub-issue** to add another issue branch.
5. Use the poll panel to create, vote in, or close a poll.
6. Use the conclusion panel to propose and confirm a text conclusion.
7. Use the member panel to choose permissions for each issue member.
8. Use the join-request cards on the message board to approve or reject access requests.
9. Close child issues first, then conclude and close their parent.

No JSON endpoint is required.

## Data Storage

CSV files are stored in `data/` by default:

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

Missing CSV files are created automatically with their header rows when the application initializes.

`verification_codes.csv` stores hashed codes, their email address, purpose, expiry time, and use time. Plain code values are not stored.

Attachment bytes are stored in `data/attachments/<issue_id>/`; `attachments.csv` stores the original name, content type, size, and owning issue/message.

Each write creates a temporary file and then replaces the active CSV file. Repository interfaces allow the storage implementation to be replaced later.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover domain rules, application workflows, CSV persistence, email verification timing, password management, browser pages, membership requests, owner-only controls, message withdrawal, polls, conclusions, permission forms, and issue-scoped attachments.
