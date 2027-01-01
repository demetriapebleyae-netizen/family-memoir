"""Read-only lookup of explicitly linked people and facts in one timeline."""
import argparse
import json
import re
from pathlib import Path


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复字段或编号 {key}")
        result[key] = value
    return result


def load_plan(path):
    return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and value.strip()


def inspect(plan, find=None):
    check(isinstance(plan, dict), "时间线应为对象")
    people, facts, shots = (plan.get(k) for k in ("people", "facts", "shots"))
    check(isinstance(people, dict) and isinstance(facts, dict), "需要 people 和 facts 档案")
    check(isinstance(shots, list) and shots, "缺少镜头 shots")
    warnings, entries, seen = [], [], set()
    profiles = {}
    for pid, person in people.items():
        check(re.fullmatch(r"P[0-9]+", pid) and isinstance(person, dict), f"人物编号错误 {pid}")
        stages = person.get("stages")
        check(text(person.get("name")) and isinstance(stages, dict) and stages, f"{pid} 缺称谓或年龄阶段")
        for stage, profile in stages.items():
            key = f"{pid}/{stage}"
            check(text(stage) and "/" not in stage and isinstance(profile, dict), f"人物阶段错误 {key}")
            profiles[key] = profile
    for fid, fact in facts.items():
        check(re.fullmatch(r"F[0-9]+", fid) and isinstance(fact, dict) and text(fact.get("text")), f"事实编号或内容错误 {fid}")
    for key, item in {**profiles, **facts}.items():
        field = "reference" if key in profiles else "source"
        check(item.get("status") in ("已确认", "待核"), f"{key} 状态须为已确认或待核")
        if not text(item.get(field)):
            check(item["status"] != "已确认", f"{key} 缺依据，不能标已确认")
            warnings.append(f"{key} 缺来源或参考")
        if item["status"] == "待核":
            warnings.append(f"{key} 待核")
    for i, shot in enumerate(shots, 1):
        check(isinstance(shot, dict), f"第 {i} 镜格式错误")
        sid, cast, uses = (shot.get(k) for k in ("id", "cast", "uses"))
        check(text(sid) and re.fullmatch(r"S[0-9]+", sid) and sid not in seen, f"第 {i} 镜编号无效或重复 {sid}")
        seen.add(sid)
        check(isinstance(cast, list) and isinstance(uses, dict), f"{sid} 需填写 cast 和 uses")
        for key in cast:
            check(text(key) and key in profiles, f"{sid} 找不到人物阶段 {key}")
        for fid, parts in uses.items():
            check(fid in facts, f"{sid} 找不到事实 {fid}")
            check(isinstance(parts, list) and parts and all(text(p) for p in parts), f"{sid} 未写明 {fid} 影响部位")
        if not uses:
            warnings.append(f"{sid} 未关联事实，请核对是否为空镜")
        # 镜头可以只在字幕里提到某个事实，画面中没有人物。
        if find is None or find in uses or find in cast or any(k.split("/")[0] == find for k in cast):
            entries.append({"镜头": sid, "素材": shot.get("file"), "出镜": cast,
                            "复核": {find: uses[find]} if find in uses else uses})
    if find is not None:
        check(find in facts or find in people or find in profiles, f"未登记编号 {find}")
    return {"查询": find or "全部", "档案": facts.get(find) or profiles.get(find) or people.get(find),
            "命中": entries, "全表提醒": warnings}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timeline", type=Path)
    cli.add_argument("--find", help="人物、人物阶段或事实编号，例如 P01、P01/青年、F01")
    args = cli.parse_args()
    try:
        print(json.dumps(inspect(load_plan(args.timeline), args.find), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
