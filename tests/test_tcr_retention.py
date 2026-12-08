import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location(
    "tcr_retention", Path(__file__).parents[1] / "scripts/tcr_retention.py"
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def tag(number, prefix="litellm-gateway-"):
    return {
        "TagName": prefix + ("%040x" % number),
        "Id": number,
        "TagId": "sha256:" + str(number),
    }


def test_keep_current_previous_other_project_and_unknown_tags():
    rows = [tag(n) for n in range(1, 101)] + [tag(200, "other-"), {"TagName": "latest"}]
    p = m.plan(
        rows, prefix="litellm-gateway-", sha_length=40, current=tag(100)["TagName"]
    )
    assert len(p["delete"]) == 98
    assert p["preserve"] == [tag(99)["TagName"], tag(100)["TagName"]]
    assert p["unmanaged_count"] == 2


def test_pre_push_frees_room_and_protects_older_running_revision():
    p = m.plan(
        [tag(n) for n in range(1, 101)],
        prefix="litellm-gateway-",
        sha_length=40,
        current=tag(101)["TagName"],
        protected=[tag(90)["TagName"]],
    )
    assert p["preserve"] == [
        tag(90)["TagName"],
        tag(100)["TagName"],
        tag(101)["TagName"],
    ]
    assert len(p["delete"]) == 98


def test_push_time_orders_tags_instead_of_commit_hash_or_build_creation():
    old, new = tag(100), tag(1)
    old["PushTime"] = "2026-12-07 12:00:00 +0800 CST"
    new["PushTime"] = "2026-12-08 12:00:00 +0800 CST"
    p = m.plan(
        [old, new],
        prefix="litellm-gateway-",
        sha_length=40,
        current=tag(101)["TagName"],
    )
    assert p["delete"] == [old["TagName"]]


def test_concurrent_inventory_change_prevents_all_deletions():
    class API:
        calls = 0

        def inventory(self, _):
            self.calls += 1
            return [tag(n) for n in range(1, 4 + self.calls)]

        def call(self, *_):
            raise AssertionError("must not delete")

    with pytest.raises(RuntimeError, match="changed"):
        m.prune(
            API(),
            "owned/repo",
            prefix="litellm-gateway-",
            sha_length=40,
            current=tag(3)["TagName"],
            protected=[],
            apply=True,
        )


def test_dry_run_never_deletes_and_apply_uses_only_tag_deletion():
    class API:
        rows = [tag(n) for n in range(1, 6)]

        def inventory(self, _):
            return list(self.rows)

        def call(self, action, body):
            assert action == "DeleteImagePersonal"
            assert body["RepoName"] == "owned/repo"
            self.rows = [r for r in self.rows if r["TagName"] != body["Tag"]]
            return {"RequestId": "fixture"}

    api = API()
    p = m.prune(
        api,
        "owned/repo",
        prefix="litellm-gateway-",
        sha_length=40,
        current=tag(5)["TagName"],
        protected=[],
    )
    assert len(api.rows) == 5 and p["deleted"] == []
    p = m.prune(
        api,
        "owned/repo",
        prefix="litellm-gateway-",
        sha_length=40,
        current=tag(5)["TagName"],
        protected=[],
        apply=True,
    )
    assert len(api.rows) == 2 and len(p["deleted"]) == 3 and p["applied"]
