"""Prepare text for the current AI session, then validate its review locally."""
import argparse
import hashlib
import json
from pathlib import Path

from memoir_trace import check, inspect, load_plan, text


def fingerprint(data):
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def prepare(plan):
    warnings = inspect(plan)["全表提醒"]
    items, gaps = {}, []
    for shot in plan["shots"]:
        sid = shot["id"]
        captions = shot.get("captions", [])
        check(isinstance(captions, list), f"{sid} 字幕应为列表")
        lines = []
        for cue in captions:
            check(isinstance(cue, list) and len(cue) == 3 and text(cue[2]), f"{sid} 字幕格式错误")
            lines.append(cue[2])
        narration = shot.get("narration")
        check(narration is None or text(narration), f"{sid} 旁白稿应为非空文本")
        for part, texts in (("字幕", lines), ("旁白", [narration] if narration else [])):
            linked = [fid for fid, parts in shot["uses"].items() if part in parts]
            if not texts and (linked or (part == "旁白" and shot.get("voice"))):
                gaps.append(f"{sid} 缺{part}文本，未检查")
            for n, content in enumerate(texts, 1):
                items[f"{sid}/{part}/{n}"] = {"原文": content, "关联": linked}
    # Do not include reference paths, raw source descriptions or family media.
    facts = {fid: [f["text"], f["status"]] for fid, f in plan["facts"].items()}
    return {"版本": fingerprint(plan), "事实": facts, "逐句": items,
            "未覆盖": gaps, "档案提醒": warnings}


def verify(packet, review):
    check(isinstance(review, dict) and review.get("版本") == packet["版本"], "时间线版本不同，请重新审查")
    results = review.get("逐句")
    items, facts = packet["逐句"], packet["事实"]
    check(items, "没有可审查文本")
    check(isinstance(results, dict) and results.keys() == items.keys(), "逐句编号不全或多出未提供的编号")
    lines = []
    for key, item in items.items():
        row = results[key]
        check(isinstance(row, dict) and text(row.get("理由")), f"{key} 缺判断理由")
        verdict, candidate = row.get("判断"), row.get("候选")
        check(verdict in ("相符", "疑似错配", "疑似冲突", "证据不足"), f"{key} 判断不符合约定")
        if candidate is not None:
            check(text(candidate) and candidate in facts and candidate not in item["关联"]
                  and verdict == "疑似错配", f"{key} 无效候选")
        if verdict == "相符":
            check(item["关联"], f"{key} 无关联不能判相符")
        pending = [fid for fid in item["关联"] if facts[fid][1] == "待核"]
        lines.append({"位置": key, **item, "判断": verdict, "理由": row["理由"],
                      "候选": candidate, "关联待核": pending})
    return {"版本": packet["版本"], "文本审查": lines, "未覆盖": packet["未覆盖"],
            "档案提醒": packet["档案提醒"]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timeline", type=Path)
    cli.add_argument("--review", type=Path, help="校验当前会话生成的 JSON 评审稿")
    args = cli.parse_args()
    try:
        packet = prepare(load_plan(args.timeline))
        result = verify(packet, load_plan(args.review)) if args.review else packet
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
