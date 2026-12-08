"""Build self-hosted profile cards from public GitHub REST API data."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://api.github.com"
USER = "muhammadjon-merzaqulov"
METRICS = [
    ("repositories", "Public repositories"),
    ("stars", "Stars received"),
    ("forks", "Forks received"),
    ("pull_requests", "Pull requests opened"),
    ("issues", "Issues opened"),
    ("reviewed_prs", "Pull requests reviewed"),
]


def api_get(path):
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "github-profile-stats"}
    token = os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    for attempt in range(3):
        try:
            with urlopen(Request(API + path, headers=headers), timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise RuntimeError(f"GitHub API request failed: HTTP {error.code}") from None
        except (URLError, TimeoutError):
            if attempt == 2:
                raise RuntimeError("GitHub API request failed after retries") from None
        time.sleep(2 ** attempt)
    raise RuntimeError("GitHub API request did not finish")


def collect(username, get=api_get):
    repos = []
    page = 1
    while True:
        batch = get(f"/users/{username}/repos?per_page=100&type=owner&page={page}")
        if not isinstance(batch, list):
            raise ValueError("Invalid repository response")
        repos.extend(repo for repo in batch
                     if not repo["private"] and not repo["fork"]
                     and repo["owner"]["login"].lower() == username.lower())
        if len(batch) < 100:
            break
        page += 1
    counts = {}
    for key, query in [
        ("pull_requests", f"is:pr is:public author:{username}"),
        ("issues", f"is:issue is:public author:{username}"),
        ("reviewed_prs", f"is:pr is:public reviewed-by:{username}"),
    ]:
        result = get("/search/issues?" + urlencode({"q": query, "per_page": 1}))
        if result.get("incomplete_results") is not False:
            raise ValueError(f"Incomplete GitHub search: {key}")
        count = result.get("total_count")
        if type(count) is not int or count < 0:
            raise ValueError(f"Invalid GitHub count: {key}")
        counts[key] = count
    return {
        "username": username,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "metrics": {"repositories": len(repos),
                    "stars": sum(repo["stargazers_count"] for repo in repos),
                    "forks": sum(repo["forks_count"] for repo in repos), **counts},
        "languages": dict(Counter(repo["language"] for repo in repos if repo["language"])),
    }


def validate(data):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", data["username"]):
        raise ValueError("Invalid GitHub username")
    datetime.strptime(data["updated_at"], "%Y-%m-%dT%H:%M:%SZ")
    for key, _ in METRICS:
        if type(data["metrics"][key]) is not int or data["metrics"][key] < 0:
            raise ValueError(f"Invalid metric: {key}")
    if not isinstance(data["languages"], dict):
        raise ValueError("Invalid language counts")
    for name, count in data["languages"].items():
        if not isinstance(name, str) or not name or type(count) is not int or count <= 0:
            raise ValueError("Invalid language count")
    if sum(data["languages"].values()) > data["metrics"]["repositories"]:
        raise ValueError("Language repository counts exceed total repositories")


def text(x, y, value, size=18, color="#a8b7ca", weight=400):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}">{escape(str(value))}</text>')


def frame(title, description, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" '
        f'viewBox="0 0 760 {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        '<style>text{font-family:Arial,Helvetica,sans-serif}</style>',
        f'<rect x="1" y="1" width="758" height="{height - 2}" rx="16" '
        'fill="#0b1220" stroke="#26384c"/>',
    ]


def stats_svg(data):
    metrics = data["metrics"]
    summary = "; ".join(f"{label}: {metrics[key]}" for key, label in METRICS)
    parts = frame("GitHub public activity", summary + ". All-time public data.", 466)
    parts += [text(30, 43, "GitHub public activity", 25, "#f1f5f9", 700),
              text(30, 72, "All-time activity  /  github.com/" + data["username"], 16)]
    for index, (key, label) in enumerate(METRICS):
        x = 30 + (index % 2) * 365
        y = 123 + (index // 2) * 95
        parts += [text(x, y, f"{metrics[key]:,}", 39, "#38bdf8", 700),
                  text(x, y + 30, label, 20)]
    parts += [text(30, 389, "Repos, stars and forks: owned public repositories; forks excluded.", 14),
              text(30, 411, "PRs reviewed counts distinct PRs, not individual review submissions.", 14),
              text(30, 440, "Updated: " + data["updated_at"].replace("T", " ").replace("Z", " UTC"), 14),
              "</svg>"]
    return "\n".join(parts) + "\n"


def languages_svg(data):
    languages = sorted(data["languages"].items(), key=lambda pair: (-pair[1], pair[0]))
    if not languages:
        return None
    shown = languages[:6] if len(languages) <= 6 else languages[:5]
    if len(languages) > 6:
        shown.append(("Other", sum(count for _, count in languages[5:])))
    total = sum(data["languages"].values())
    height = 178 + len(shown) * 51
    parts = frame("Repositories by primary language",
                  f"Primary language counts across {total} public repositories with a detected language.", height)
    parts += [text(30, 43, "Repositories by primary language", 25, "#f1f5f9", 700),
              text(30, 72, "Repository counts, not code bytes or proficiency", 17)]
    for index, (name, count) in enumerate(shown):
        y = 112 + index * 51
        percent = count / total * 100
        parts += [text(30, y, name, 20, "#e2e8f0"),
                  text(575, y, f"{count}  /  {percent:.1f}%", 19),
                  f'<rect x="30" y="{y + 10}" width="700" height="9" rx="4" fill="#1d2b3d"/>',
                  f'<rect x="30" y="{y + 10}" width="{700 * count / total:.2f}" '
                  'height="9" rx="4" fill="#34d399"/>']
    parts += [text(30, height - 42, f"Share of {total} owned public repos with a GitHub-detected primary language.", 14),
              text(30, height - 20, "Forks and repositories without a detected language are excluded.", 14),
              "</svg>"]
    return "\n".join(parts) + "\n"


def write_assets(data, output):
    validate(data)
    # Finish collection and rendering before replacing any existing good snapshot.
    overview = stats_svg(data)
    languages = languages_svg(data)
    output.mkdir(parents=True, exist_ok=True)
    files = {"github-stats.svg": overview,
             "github-stats.json": json.dumps(data, indent=2, ensure_ascii=False) + "\n"}
    if languages:
        files["language-overview.svg"] = languages
    for name, content in files.items():
        temporary = output / (name + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(output / name)
    if not languages:
        (output / "language-overview.svg").unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default=USER)
    parser.add_argument("--input", type=Path, help="Render a previously collected JSON snapshot offline")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "assets")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", args.username):
        parser.error("Invalid GitHub username")
    data = json.loads(args.input.read_text()) if args.input else collect(args.username)
    write_assets(data, args.output_dir)
    print(f"Updated public profile cards: {data['updated_at']}")


if __name__ == "__main__":
    main()
