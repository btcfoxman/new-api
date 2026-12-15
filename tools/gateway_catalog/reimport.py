#!/usr/bin/env python3
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


ENV_PRESETS = {'dev': {'database_url': 'sqlite:///fixture.db', 'base_url': 'http://localhost:3000', 'server_address': 'http://localhost:3000', 'website_url': 'http://localhost:3000', 'admin_password': '', 'litellm_config': 'litellm-config.dev.yaml'}, 'prod': {'database_url': 'sqlite:///fixture.db', 'base_url': 'http://localhost:3000', 'server_address': 'http://localhost:3000', 'website_url': 'http://localhost:3000', 'admin_password': '', 'litellm_config': 'litellm-config.prod.yaml'}}


def command_for_log(cmd):
    sensitive_flags = {"--database-url", "--password"}
    redacted = []
    redact_next = False
    for arg in cmd:
        value = str(arg)
        if redact_next:
            redacted.append("<redacted>")
            redact_next = False
        elif value in sensitive_flags:
            redacted.append(value)
            redact_next = True
        elif any(value.startswith(flag + "=") for flag in sensitive_flags):
            redacted.append(value.split("=", 1)[0] + "=<redacted>")
        else:
            redacted.append(value)
    return " ".join(redacted)


def run_cmd(cmd, cwd=None):
    print(f"\n>> 运行命令: {command_for_log(cmd)}")
    if cwd:
        print(f">> 工作目录: {cwd}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        print(f"命令失败，退出码: {result.returncode}")
        sys.exit(result.returncode)


def find_root_dir() -> Path:
    curr = Path(__file__).resolve().parent
    for _ in range(5):
        if (curr / "litellm-config.dev.yaml").exists():
            return curr
        curr = curr.parent
    script_dir = Path(__file__).resolve().parent
    if script_dir.name == "tools":
        return script_dir.parent
    return Path(os.getcwd()).resolve()


def parse_args():
    parser = argparse.ArgumentParser(description="Reimport models and pricing into new-api.")
    parser.add_argument(
        "--env",
        choices=("dev", "prod"),
        default="dev",
        help="Target environment preset. Default: dev",
    )
    parser.add_argument(
        "--with-admin-seed",
        action="store_true",
        help="Also run admin/base config seed step before importer update.",
    )
    parser.add_argument(
        "--only-price-model", action="append", default=[], metavar="MODEL",
        help="Only update existing explicit default-group per-second prices; repeat for multiple models.",
    )
    parser.add_argument("--public-descriptions", action="store_true", help="Refresh display names and video duration/reference descriptions only.")
    parser.add_argument("--gateway-models", action="store_true",
                        help="Sync only Nano Banana 2.1 / 2 Lite / 3 and Muse Spark metadata, channel bindings and approved prices.")
    parser.add_argument("--gateway-model", action="append", default=[], metavar="MODEL",
                        help="Import only selected approved gateway models; repeat to bind video and image models to separate channels.")
    parser.add_argument("--reviewed-video-prices", action="store_true",
                        help="Apply only the reviewed video tariff list, reference policies and missing catalog bindings.")
    parser.add_argument("--only-metadata-model", action="append", default=[], metavar="MODEL",
                        help="Only refresh existing model descriptions and supported endpoints; preserve all prices and routing.")
    parser.add_argument("--channel-id", action="append", type=int, default=[],
                        help="Default-group channel for the scoped reviewed video rollout.")
    parser.add_argument("--dry-run", action="store_true", help="Preview the reviewed video rollout without database writes.")
    return parser.parse_args()


def resolve_runtime_config(env_name: str) -> dict:
    preset = dict(ENV_PRESETS[env_name])
    env_upper = env_name.upper()
    preset["database_url"] = (
        os.getenv("DATABASE_URL")
        or os.getenv("SQL_DSN")
        or os.getenv(f"DATABASE_URL_{env_upper}")
        or os.getenv(f"SQL_DSN_{env_upper}")
        or preset["database_url"]
    )
    preset["base_url"] = os.getenv(f"REIMPORT_BASE_URL_{env_upper}") or preset["base_url"]
    preset["server_address"] = os.getenv(f"REIMPORT_SERVER_ADDRESS_{env_upper}") or preset["server_address"]
    preset["website_url"] = os.getenv(f"REIMPORT_WEBSITE_URL_{env_upper}") or preset["website_url"]
    preset["admin_password"] = os.getenv(f"REIMPORT_ADMIN_PASSWORD_{env_upper}") or preset["admin_password"]
    return preset


def main():
    args = parse_args()
    root_dir = find_root_dir()
    tools_dir = root_dir / "tools"
    runtime = resolve_runtime_config(args.env)

    if args.public_descriptions:
        if args.with_admin_seed or args.only_price_model or args.reviewed_video_prices or args.only_metadata_model or args.gateway_models or args.gateway_model or args.channel_id:
            raise SystemExit("Description-only refresh cannot be combined with other import modes")
        import json
        importer_dir = tools_dir / "litellm_newapi_importer"
        sys.path.insert(0, str(importer_dir))
        from description_only import apply_descriptions
        print(json.dumps(apply_descriptions(runtime["database_url"], importer_dir / "config.yaml",
            importer_dir / "out" / "public-descriptions", dry_run=args.dry_run),ensure_ascii=False))
        return

    if args.gateway_models or args.gateway_model:
        if args.with_admin_seed or args.only_price_model or args.reviewed_video_prices or args.only_metadata_model:
            raise SystemExit("Gateway catalog import cannot be combined with other import modes")
        if not args.channel_id:
            raise SystemExit("Gateway catalog import requires explicit --channel-id")
        import json
        import tempfile
        import yaml
        importer_dir = tools_dir / "litellm_newapi_importer"
        sys.path.insert(0, str(importer_dir))
        import importer
        config = yaml.safe_load((importer_dir / "config.yaml").read_text(encoding="utf-8-sig"))
        config["database_url"] = runtime["database_url"]
        config["litellm_config_path"] = str((root_dir / runtime["litellm_config"]).resolve())
        config["announcements_apply"] = False
        models = sorted(set(args.gateway_model) or {'nano-banana-2.1', 'nano-banana-2-lite', 'nano-banana-3', 'muse-spark'})
        if set(models) - set(importer._GATEWAY_MODEL_DESCRIPTIONS):
            raise SystemExit('Selected gateway model has no approved public tariff')
        config.setdefault('model_description_overrides', {}).update({name:importer._GATEWAY_MODEL_DESCRIPTIONS[name] for name in models})
        connection = importer.Database(runtime["database_url"])
        try:
            marks = ",".join([connection.placeholder] * len(args.channel_id))
            channels = connection.query_all(f"SELECT id,base_url FROM channels WHERE id IN ({marks})", args.channel_id)
            if {row["id"] for row in channels} != set(args.channel_id) or any(not row.get("base_url") for row in channels):
                raise ValueError("Every selected channel must exist with a configured base URL")
            config["litellm_base_urls"] = sorted({row["base_url"] for row in channels})
        finally:
            connection.close()
        # Keep the config beside its source so relative price lookup paths retain their meaning.
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", prefix=".gateway-", dir=importer_dir,
                                         encoding="utf-8", delete=False) as handle:
            yaml.safe_dump(config, handle, allow_unicode=True, sort_keys=False)
            temporary = Path(handle.name)
        try:
            plan = importer.build_plan(temporary, only_models=models, only_channel_ids=args.channel_id)
            if plan["billing"]["blockers"]:
                raise ValueError("Scoped pricing blockers remain")
            result = importer.apply_plan(plan, temporary, dry_run=args.dry_run)
            print(json.dumps({"models": models, "dry_run": args.dry_run, "result": result}, ensure_ascii=False))
        finally:
            temporary.unlink(missing_ok=True)
        return

    if args.only_metadata_model:
        if args.with_admin_seed or args.only_price_model or args.reviewed_video_prices or args.channel_id:
            raise SystemExit("Metadata-only import cannot be combined with seed, pricing or channel modes")
        importer_dir = tools_dir / "litellm_newapi_importer"
        sys.path.insert(0, str(importer_dir))
        import json
        from metadata_only import apply_metadata
        try:
            result = apply_metadata(runtime["database_url"], importer_dir / "config.yaml",
                                    args.only_metadata_model, importer_dir / "out", dry_run=args.dry_run)
        except Exception as error:
            print(json.dumps({"applied": False, "error_type": type(error).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result, ensure_ascii=False))
        return

    if args.reviewed_video_prices:
        if args.with_admin_seed or args.only_price_model or not args.channel_id:
            raise SystemExit("Reviewed video pricing needs --channel-id and cannot be combined with seed or price-only mode")
        importer_dir = tools_dir / "litellm_newapi_importer"
        sys.path.insert(0, str(importer_dir))
        import json
        from reviewed_video_prices import run
        try:
            result = run(importer_dir / "config.yaml", runtime["database_url"],
                         root_dir / runtime["litellm_config"], args.channel_id,
                         importer_dir / "out", dry_run=args.dry_run)
        except Exception as error:
            print(json.dumps({"applied": False, "error_type": type(error).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result, ensure_ascii=False))
        return
    if args.channel_id or args.dry_run:
        raise SystemExit("--channel-id and --dry-run require --reviewed-video-prices")

    only_price_models = getattr(args, "only_price_model", None)
    if only_price_models:
        if args.with_admin_seed:
            raise SystemExit("Price-only import cannot be combined with admin seed")
        importer_dir = tools_dir / "litellm_newapi_importer"
        sys.path.insert(0, str(importer_dir))
        import json
        from price_only import apply_prices
        from importer import _is_unsupported_kling_public_model
        if any(_is_unsupported_kling_public_model(model) for model in only_price_models):
            raise SystemExit("Only kling-4.0 and kling-4.0-1080p are supported Kling price models")
        try:
            result = apply_prices(runtime["database_url"], importer_dir / "config.yaml",
                                  only_price_models, importer_dir / "out")
        except Exception as error:
            print(json.dumps({"applied": False, "error_type": type(error).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result, ensure_ascii=False))
        return

    print(f"检测到项目根目录: {root_dir}")
    print(f"当前环境: {args.env}")
    print("目标数据库: <已配置，连接凭据不输出>")
    print(f"站点地址: {runtime['website_url']}")

    ratio_go_path = root_dir / "new-api" / "setting" / "ratio_setting" / "model_ratio.go"
    litellm_config_abs = (root_dir / runtime["litellm_config"]).resolve()
    seed_script_path = tools_dir / "newapi_admin_seed" / "seed_newapi_admin.py"

    if not seed_script_path.exists():
        print(f"错误: 找不到 Seed 脚本 {seed_script_path}")
        sys.exit(1)
    if not litellm_config_abs.exists():
        print(f"错误: 找不到 LiteLLM 配置 {litellm_config_abs}")
        sys.exit(1)

    if args.with_admin_seed:
        print("\n=== 步骤 1: 基础信息与管理员 Seed ===")
        seed_cmd = [
            "python",
            str(seed_script_path),
            "--database-url",
            runtime["database_url"],
            "--password",
            runtime["admin_password"],
            "--base-url",
            runtime["base_url"],
            "--server-address",
            runtime["server_address"],
            "--website-url",
            runtime["website_url"],
            "--ratio-go",
            str(ratio_go_path),
        ]
        run_cmd(seed_cmd)
    else:
        print("\n=== 步骤 1: 跳过管理配置 Seed（默认维护模式） ===")
        print("如需导入基础信息、控制台配置、管理员相关 Seed，请加 --with-admin-seed")

    print("\n=== 步骤 2: LiteLLM Importer 数据导入 ===")
    importer_dir = tools_dir / "litellm_newapi_importer"
    out_dir = importer_dir / "out"
    expected_out = root_dir.resolve() / "tools" / "litellm_newapi_importer" / "out"
    for path in (root_dir / "tools", importer_dir, out_dir):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise RuntimeError("Refusing to clear an importer path that is a symlink or junction")
    if out_dir.resolve() != expected_out:
        raise RuntimeError("Refusing to clear importer output outside the intended workspace")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    tmp_config_rel = "out/tmp_reimport_cfg.yaml"
    tmp_plan_rel = "out/reimport_plan.json"

    print("--- 2.1 生成 Importer 配置 ---")
    gen_cfg_cmd = [
        "python",
        "importer.py",
        "generate-config",
        "--output",
        tmp_config_rel,
        "--litellm-config-path",
        str(litellm_config_abs),
        "--database-url",
        runtime["database_url"],
    ]
    run_cmd(gen_cfg_cmd, cwd=str(importer_dir))

    print("--- 2.2 构建导入计划 ---")
    build_plan_cmd = [
        "python",
        "importer.py",
        "build-plan",
        "--config",
        tmp_config_rel,
        "--output",
        tmp_plan_rel,
    ]
    run_cmd(build_plan_cmd, cwd=str(importer_dir))

    print("--- 2.3 应用导入到数据库 ---")
    apply_cmd = [
        "python",
        "importer.py",
        "apply",
        "--config",
        tmp_config_rel,
        "--plan",
        tmp_plan_rel,
    ]
    run_cmd(apply_cmd, cwd=str(importer_dir))

    print("\n=== 重导完成！ ===")
    print(f"环境: {args.env}")
    print(f"管理后台: {runtime['base_url']}")
    print("管理员: admin（密码不输出）")
    print(f"LiteLLM 配置: {litellm_config_abs}")
    print(f"临时文件已存放在: {out_dir}")


if __name__ == "__main__":
    main()
