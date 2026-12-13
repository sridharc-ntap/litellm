import os
import sys
import json
import urllib.request
import urllib.error

def get_api_base(repo):
    # repo format: owner/repo
    return f"https://api.github.com/repos/{repo}"

def github_request(url, method="GET", data=None, token=None):
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "Jenkins-LiteLLM-CI"
    }
    if token:
        headers["Authorization"] = f"token {token}"

    req_data = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"GitHub API Error {e.code} for {url}: {err_body}", file=sys.stderr)
        sys.exit(1)

def set_status(repo, sha, state, description, context):
    token = os.environ.get("GITHUB_STATUS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Error: GITHUB_STATUS_TOKEN or GITHUB_TOKEN environment variable is required", file=sys.stderr)
        sys.exit(1)

    url = f"{get_api_base(repo)}/statuses/{sha}"
    data = {
        "state": state, # pending, success, error, failure
        "description": description,
        "context": context
    }
    github_request(url, method="POST", data=data, token=token)
    print(f"Successfully set commit {sha[:7]} status to '{state}' ({context})")

def open_pr(repo, head, base, title, body):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN environment variable is required", file=sys.stderr)
        sys.exit(1)

    url = f"{get_api_base(repo)}/pulls"
    data = {
        "title": title,
        "head": head,
        "base": base,
        "body": body
    }
    res = github_request(url, method="POST", data=data, token=token)
    pr_number = res.get("number")
    print(pr_number)

def approve_merge(repo, pr_number):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_APPROVER_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN or GITHUB_APPROVER_TOKEN is required", file=sys.stderr)
        sys.exit(1)

    base_url = f"{get_api_base(repo)}/pulls/{pr_number}"

    # 1. Approve PR
    approval_url = f"{base_url}/reviews"
    github_request(approval_url, method="POST", data={"event": "APPROVE", "body": "Approved by Jenkins automated GitOps staging promotion pipeline."}, token=token)
    print(f"Approved PR #{pr_number}")

    # 2. Merge PR
    merge_url = f"{base_url}/merge"
    github_request(merge_url, method="PUT", data={"commit_title": f"Auto-merging staging promotion PR #{pr_number}"}, token=token)
    print(f"Successfully merged PR #{pr_number}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 github_pr.py [status|open|approve-merge] ...", file=sys.stderr)
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "status":
        # python3 github_pr.py status <repo> <sha> <state> <description> <context>
        if len(sys.argv) < 7:
            print("Usage: python3 github_pr.py status <repo> <sha> <state> <description> <context>", file=sys.stderr)
            sys.exit(1)
        set_status(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
    elif cmd == "open":
        # python3 github_pr.py open <repo> <head> <base> <title> <body>
        if len(sys.argv) < 7:
            print("Usage: python3 github_pr.py open <repo> <head> <base> <title> <body>", file=sys.stderr)
            sys.exit(1)
        open_pr(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
    elif cmd == "approve-merge":
        # python3 github_pr.py approve-merge <repo> <pr_number>
        if len(sys.argv) < 4:
            print("Usage: python3 github_pr.py approve-merge <repo> <pr_number>", file=sys.stderr)
            sys.exit(1)
        approve_merge(sys.argv[2], sys.argv[3])
    else:
        print(f"Unknown command: {cmd}", file=sys.stderr)
        sys.exit(1)
