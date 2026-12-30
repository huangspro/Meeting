# Issue-Driven Meeting Platform

[Open the visual documentation](docs/index.html)

[Open the data-model visualization](docs/data-model.html)

This project is a local Flask web application for meetings organized as an issue tree. A meeting has one root issue. Each issue has its own members, permissions, issue tree branch, messages, polls, conclusion, and lifecycle.

The browser interface provides registration, login, meeting creation, and a discussion workspace for every accessible issue. Browser pages and HTML forms perform all operations.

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
- Center: join requests, messages, the attachment review box, and the message composer.
- Right: issue controls, conclusion, polls, members, and meeting member forms.

Messages display the author, time, comment type, text, and links to uploaded files. Members can upload several images, documents, or other files with one message. Files are stored under `data/attachments/<issue_id>/` and listed in the issue's file review box. Messages from the current member use a different bubble style. The message list refreshes every eight seconds using another HTML page request.

Only the issue creator can add, remove, or change the permissions of issue members. Other members of the meeting can open an issue address or use the meeting dashboard to request access. Pending requests appear on the issue message board, where the issue creator can approve or reject them. A member can withdraw their own messages, and the issue creator can delete any message, poll, or non-creator member; deleting or withdrawing a message also removes its files.

Issue members can use only the actions allowed by their permissions. The server checks every form submission.

## Meeting Workflow

1. Register an account and log in.
2. Create a meeting. The system creates its root issue.
3. Open the root issue workspace from the meeting list.
4. Add registered users to the meeting.
5. Add meeting members to an issue and choose their permissions. Meeting members who do not have access can request to join.
6. Create sub-issues and select them in the issue tree.
7. Send typed messages and create or vote in polls.
8. Propose and confirm conclusions for child issues.
9. Close every child issue.
10. Propose and confirm the parent conclusion.
11. Close the parent issue.
12. Reopen an issue when needed and when its parent is open.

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
│       ├── auth_routes.py      # Login, registration, dashboard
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
- Issues can contain recursively nested sub-issues.
- Every issue has its own members and permission map; only its creator can manage issue membership.
- The issue tree shows only issues visible to the current member.
- Every message requires a valid `CommentType`.
- A member may withdraw their own message; the issue creator may delete any message, poll, or non-creator member.
- Uploaded files belong to one issue folder and can only be viewed by issue members.
- A poll accepts one vote per issue member for one valid option.
- A conclusion needs a different confirmer when the issue has multiple members. A sole member may confirm their own proposal.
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
python3 run.py
```

Open `http://127.0.0.1:5000` in a browser.

## Browser Pages

| Page | Address | Purpose |
| --- | --- | --- |
| Main page | `/` | View meetings and open an accessible root issue |
| Register | `/register` | Create a member account |
| Login | `/login` | Start a session |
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
- `issues.csv`
- `comments.csv`
- `polls.csv`
- `join_requests.csv`
- `attachments.csv`
- `conclusions.csv`
- `activities.csv`

Attachment bytes are stored in `data/attachments/<issue_id>/`; `attachments.csv` stores the original name, content type, size, and owning issue/message.

Each write creates a temporary file and then replaces the active CSV file. Repository interfaces allow the storage implementation to be replaced later.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover domain rules, application workflows, CSV persistence, browser pages, membership requests, owner-only controls, message withdrawal, polls, conclusions, permission forms, and issue-scoped attachments.
