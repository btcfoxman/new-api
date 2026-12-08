"""Keep current and previous TCR Personal release tags within one project.

Uses tag deletion, never manifest/blob deletion or a global account policy.
API: https://cloud.tencent.com/document/api/1141/41586
     https://cloud.tencent.com/document/api/1141/41593
Credentials remain in runner environment; plans and errors contain no secrets.
"""

from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

HOST = "tcr.tencentcloudapi.com"


def tag_order(row):
    raw = str(
        row.get("PushTime") or row.get("UpdateTime") or row.get("CreationTime") or ""
    )
    raw = re.sub(r" ([+-][0-9]{4}) [A-Z]+$", r" \1", raw)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).timestamp(), int(
            row.get("Id") or 0
        )
    except (ValueError, TypeError):
        if int(row.get("Id") or 0) > 0:
            return 0, int(row["Id"])
        raise ValueError("A release tag has no reliable ordering metadata") from None


def plan(tags, *, prefix, sha_length, current, protected=()):
    pattern = re.compile(re.escape(prefix) + r"[0-9a-f]{" + str(sha_length) + r"}")
    if not pattern.fullmatch(current):
        raise ValueError("Current release tag does not match project scope")
    owned = {
        r["TagName"]: r for r in tags if pattern.fullmatch(str(r.get("TagName", "")))
    }
    if len({r.get("TagName") for r in tags}) != len(tags):
        raise ValueError("Duplicate tags in registry inventory")
    keep = set(protected) & set(owned)
    keep.add(current)
    # Reserve one previous published release even before this push creates current.
    previous = sorted(
        (r for n, r in owned.items() if n != current), key=tag_order, reverse=True
    )
    if previous:
        keep.add(previous[0]["TagName"])
    delete = sorted(set(owned) - keep)
    return {
        "current": current,
        "preserve": sorted(keep),
        "delete": delete,
        "unmanaged_count": len(tags) - len(owned),
        "keep_previous_releases": 1,
    }


class TencentAPI:
    def __init__(self, region):
        self.secret_id = os.environ.get("TENCENTCLOUD_SECRET_ID", "")
        self.secret_key = os.environ.get("TENCENTCLOUD_SECRET_KEY", "")
        if not self.secret_id or not self.secret_key:
            raise ValueError(
                "TENCENTCLOUD_SECRET_ID and TENCENTCLOUD_SECRET_KEY are required"
            )
        self.region = region

    def call(self, action, body):
        payload = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()
        timestamp = int(time.time())
        date = datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")
        content_type = "application/json; charset=utf-8"
        canonical_headers = (
            f"content-type:{content_type}\nhost:{HOST}\nx-tc-action:{action.lower()}\n"
        )
        signed_headers = "content-type;host;x-tc-action"
        canonical = "\n".join(
            [
                "POST",
                "/",
                "",
                canonical_headers,
                signed_headers,
                hashlib.sha256(payload).hexdigest(),
            ]
        )
        scope = f"{date}/tcr/tc3_request"
        to_sign = "\n".join(
            [
                "TC3-HMAC-SHA256",
                str(timestamp),
                scope,
                hashlib.sha256(canonical.encode()).hexdigest(),
            ]
        )

        def sign(key, message):
            return hmac.new(key, message.encode(), hashlib.sha256).digest()

        key = sign(
            sign(sign(("TC3" + self.secret_key).encode(), date), "tcr"), "tc3_request"
        )
        signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": content_type,
            "X-TC-Action": action,
            "X-TC-Version": "2019-09-24",
            "X-TC-Region": self.region,
            "X-TC-Timestamp": str(timestamp),
            "Authorization": f"TC3-HMAC-SHA256 Credential={self.secret_id}/{scope}, SignedHeaders={signed_headers}, Signature={signature}",
        }
        if os.environ.get("TENCENTCLOUD_SESSION_TOKEN"):
            headers["X-TC-Token"] = os.environ["TENCENTCLOUD_SESSION_TOKEN"]
        request = urllib.request.Request(
            "https://" + HOST + "/", data=payload, headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                value = json.load(response)["Response"]
        except (urllib.error.URLError, ValueError, KeyError):
            raise RuntimeError("TCR API transport or response error") from None
        if value.get("Error"):
            raise RuntimeError("TCR API " + str(value["Error"].get("Code", "failed")))
        return value

    def inventory(self, repository):
        rows = []
        for offset in range(0, 10000, 100):
            data = self.call(
                "DescribeImagePersonal",
                {"RepoName": repository, "Offset": offset, "Limit": 100},
            )["Data"]
            page = data.get("TagInfo") or []
            rows.extend(page)
            if len(rows) >= int(data["TagCount"]):
                return rows
            if not page:
                raise RuntimeError("TCR inventory pagination ended early")
        raise RuntimeError("TCR inventory exceeds bounded pagination")


def fingerprint(rows):
    return sorted(
        (
            r["TagName"],
            str(r.get("TagId", "")),
            str(r.get("Id", "")),
            str(r.get("PushTime", "")),
        )
        for r in rows
    )


def prune(
    api, repository, *, prefix, sha_length, current, protected, apply=False, report=None
):
    rows = api.inventory(repository)
    result = plan(
        rows, prefix=prefix, sha_length=sha_length, current=current, protected=protected
    )
    result.update(repository=repository, applied=False, deleted=[])
    if report:
        Path(report).write_text(json.dumps(result, indent=2), encoding="utf-8")
    if apply and result["delete"]:
        # A concurrent publisher changes the inventory: fail closed and re-plan.
        if fingerprint(api.inventory(repository)) != fingerprint(rows):
            raise RuntimeError("Registry changed after planning; no tags were deleted")
        for tag in result["delete"]:
            api.call("DeleteImagePersonal", {"RepoName": repository, "Tag": tag})
            result["deleted"].append(tag)
            if report:
                Path(report).write_text(json.dumps(result, indent=2), encoding="utf-8")
        after = api.inventory(repository)
        remaining = {r["TagName"] for r in after}
        original_names = {r["TagName"] for r in rows}
        if set(result["delete"]) & remaining or not (
            (original_names - set(result["delete"])) <= remaining
        ):
            raise RuntimeError("TCR deletion verification failed")
        result["applied"] = True
        result["remaining_project_tags"] = sorted(remaining & set(result["preserve"]))
    if report:
        Path(report).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repository", required=True)
    p.add_argument("--prefix", default="")
    p.add_argument("--sha-length", type=int, choices=[12, 40], default=40)
    p.add_argument("--current", required=True)
    p.add_argument("--protect", action="append", default=[])
    p.add_argument("--region", default=os.getenv("TENCENTCLOUD_REGION", "ap-guangzhou"))
    p.add_argument("--report")
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]*/[a-z0-9][a-z0-9_.-]*", args.repository):
        p.error("repository must be an exact namespace/repository")
    result = prune(
        TencentAPI(args.region),
        args.repository,
        prefix=args.prefix,
        sha_length=args.sha_length,
        current=args.current,
        protected=args.protect,
        apply=args.apply,
        report=args.report,
    )
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
