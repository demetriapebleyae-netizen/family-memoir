"""Build a local, read-only interview brief. The current AI session asks questions."""
import argparse
import json
from pathlib import Path

from fact_review import prepare, verify
from memoir_trace import check, inspect, load_plan, text


def brief(log, plan=None, review=None):
    check(isinstance(log, dict) and isinstance(log.get("轮次"), list), "访谈记录缺少轮次列表")
    state = log.get("状态")
    check(state in ("进行中", "暂停", "结束"), "访谈状态无效")
    check(review is None or plan is not None, "评审需要对应时间线")
    queue, editorial, closed, candidates = {}, [], set(), []
    version = None
    if log.get("版本"):
        check(plan is not None, "续访请提供对应时间线")
    if plan is not None:
        packet = prepare(plan)
        version = packet["版本"]
        if log["轮次"] or log.get("版本"):
            check(log.get("版本") == packet["版本"], "访谈记录与时间线版本不匹配，先核对编号并另存新版记录")
        for fid, (_, status) in packet["事实"].items():
            if status == "待核":
                queue[fid] = "事实待核"
        editorial.extend(packet["未覆盖"])
        if review is not None:
            for row in verify(packet, review)["文本审查"]:
                verdict, pos = row["判断"], row["位置"]
                if verdict == "疑似错配":
                    editorial.append(f"{pos} 先核标注，候选 {row['候选'] or '未知'}")
                elif verdict == "疑似冲突" and len(row["关联"]) == 1:
                    queue[row["关联"][0]] = "说法冲突"
                elif verdict in ("疑似冲突", "证据不足"):
                    queue[pos] = verdict

    outstanding = None
    for i, turn in enumerate(log["轮次"], 1):
        check(isinstance(turn, dict), f"第 {i} 轮格式错误")
        key, action = turn.get("主题"), turn.get("处理")
        check(text(key) and key not in closed, f"第 {i} 轮主题为空或已处理")
        check(key in queue or (key.startswith("故事/") and key[3:].isdigit()) or
              (plan is not None and key in plan["facts"]), f"第 {i} 轮主题未登记，请核对版本及评审稿")
        check(action in ("待答", "已答", "跳过", "记不清"), f"第 {i} 轮处理方式无效")
        if action == "待答":
            check(i == len(log["轮次"]) and text(turn.get("问题")), "只保留末尾一个待答问题")
            outstanding = turn["问题"]
        else:
            if action == "已答":
                check(all(text(turn.get(k)) for k in ("讲述人", "原话", "摘要")), f"第 {i} 轮缺讲述人、原话或摘要")
                linked = []
                if plan is not None and key in plan["facts"]:
                    linked = [e["镜头"] for e in inspect(plan, key)["命中"]]
                candidates.append({"主题": key, "text": turn["摘要"], "status": "待核",
                                   "source": f"访谈第{i}轮 · {turn['讲述人']}", "复核线索": linked})
            else:
                check(set(turn) == {"主题", "处理"}, "跳过或记不清只记录主题编号和处理方式")
            closed.add(key)

    remaining = [key for key in queue if key not in closed]
    remaining.sort(key=lambda k: {"说法冲突": 0, "疑似冲突": 0, "事实待核": 1, "证据不足": 2}[queue[k]])
    next_step = "停止提问"
    if state == "进行中":
        if outstanding:
            next_step = outstanding
        elif remaining:
            k = remaining[0]
            next_step = f"先查已有依据，仍有缺口再中性询问 {k}（{queue[k]}）"
        else:
            next_step = "从已有故事自然追问或收束" if log["轮次"] else "从愿意分享的场景开场"
    return {"状态": state, "版本": version,
            "下一步": next_step, "尚未询问": remaining, "编辑先处理": editorial,
            "已问仍待核": [c["主题"] for c in candidates],
            "已处理主题": sorted(closed), "候选事实": candidates}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--timeline", type=Path)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    try:
        result = brief(load_plan(args.log), load_plan(args.timeline) if args.timeline else None,
                       load_plan(args.review) if args.review else None)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
