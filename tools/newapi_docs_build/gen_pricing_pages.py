#!/usr/bin/env python3
import argparse
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from common import write_json, write_text


def _parse_group_mode_from_desc(desc: str, group: str) -> str:
    marker = "计费来源："
    idx = desc.find(marker)
    if idx < 0:
        return "按次"
    tail = desc[idx + len(marker) :]
    parts = [x.strip() for x in tail.split("；") if x.strip()]
    hit = next((p for p in parts if p.startswith(f"{group}=")), "")
    if "按秒" in hit:
        return "按秒"
    if "固定按次" in hit or "按次" in hit:
        return "按次"
    return "按次"


def _load_from_db(db_path: Path) -> Dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT `key`, value FROM options WHERE `key` IN ('ModelPriceByGroup','GroupRatio')")
    options = {str(r["key"]): str(r["value"]) for r in cur.fetchall()}
    group_ratio = json.loads(options.get("GroupRatio", "{}"))
    model_price_by_group = json.loads(options.get("ModelPriceByGroup", "{}"))
    cur.execute(
        "SELECT model_name, description, tags, status FROM models WHERE deleted_at IS NULL"
    )
    models = [
        {
            "model_name": str(r["model_name"]),
            "description": str(r["description"] or ""),
            "tags": str(r["tags"] or ""),
            "status": int(r["status"] or 0),
        }
        for r in cur.fetchall()
    ]
    conn.close()
    return {
        "group_ratio": group_ratio,
        "model_price_by_group": model_price_by_group,
        "models": models,
    }


def generate(db_path: Path, output_dir: Path, generated_dir: Optional[Path] = None) -> Dict[str, Any]:
    data = _load_from_db(db_path)
    group_ratio = {str(k): float(v) for k, v in (data["group_ratio"] or {}).items() if isinstance(v, (int, float))}
    by_group = data["model_price_by_group"] or {}
    model_meta = {m["model_name"]: m for m in data["models"]}
    supported_models = {m["model_name"] for m in data["models"] if int(m.get("status", 0)) == 1}

    rows: List[Dict[str, Any]] = []
    for model_name in sorted(by_group.keys()):
        if model_name not in supported_models:
            continue
        groups = by_group.get(model_name) or {}
        desc = model_meta.get(model_name, {}).get("description", "")
        for group_name, base_price in sorted(groups.items()):
            try:
                base = float(base_price)
            except Exception:
                continue
            ratio = float(group_ratio.get(group_name, 1))
            final_price = base * ratio
            mode = _parse_group_mode_from_desc(desc, group_name)
            rows.append(
                {
                    "model": model_name,
                    "group": group_name,
                    "billing_mode": mode,
                    "base_price": round(base, 10),
                    "group_ratio": ratio,
                    "final_price": round(final_price, 10),
                }
            )

    rows.sort(key=lambda x: (x["model"], {"default": 0, "stable": 1, "official": 2}.get(x["group"], 99), x["group"]))

    pricing_lines = [
        "# 模型计费",
        "",
        "本页由脚本自动生成。价格计算规则：`最终价 = 入库基础价 × 分组倍率`。",
        "",
        "| 模型 | 分组 | 计费类型 | 入库基础价 | 分组倍率 | 最终展示价 |",
        "|---|---|---|---:|---:|---:|",
    ]
    for r in rows:
        unit = "/秒" if r["billing_mode"] == "按秒" else "/次"
        pricing_lines.append(
            f"| {r['model']} | {r['group']} | {r['billing_mode']} | {r['base_price']:.6g}{unit} | {r['group_ratio']:.3g}x | {r['final_price']:.6g}{unit} |"
        )
    pricing_lines.append("")
    write_text(output_dir / "models" / "pricing.mdx", "\n".join(pricing_lines))

    model_rows: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        item = model_rows.setdefault(r["model"], {"model": r["model"], "groups": []})
        item["groups"].append(f"{r['group']}({r['billing_mode']})")
    catalog_lines = [
        "# 模型目录",
        "",
        "本页由脚本自动生成。",
        "",
        "| 模型 | 分组能力 |",
        "|---|---|",
    ]
    for model_name in sorted(model_rows.keys()):
        catalog_lines.append(f"| {model_name} | {', '.join(model_rows[model_name]['groups'])} |")
    catalog_lines.append("")
    write_text(output_dir / "models" / "catalog.mdx", "\n".join(catalog_lines))

    out_data = {
        "generated_at": "",
        "rows": rows,
    }
    target_generated_dir = generated_dir or (output_dir / ".generated")
    write_json(target_generated_dir / "docs_data.json", out_data)
    return {"generated_count": len(rows), "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate model/pricing docs from new-api db.")
    parser.add_argument("--db", required=True, help="new-api sqlite db path")
    parser.add_argument("--output", required=True, help="new-api-docs dir")
    parser.add_argument(
        "--generated-dir",
        default="",
        help="Directory for generated metadata json files. Default: <output>/.generated",
    )
    args = parser.parse_args()
    generated_dir = Path(args.generated_dir).resolve() if args.generated_dir else None
    generate(Path(args.db).resolve(), Path(args.output).resolve(), generated_dir=generated_dir)


if __name__ == "__main__":
    main()
