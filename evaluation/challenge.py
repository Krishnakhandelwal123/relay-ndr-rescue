import asyncio
import sys
from collections import Counter
from pathlib import Path

from replay import Database, load_settings, run


async def main():
    config = load_settings()
    assert config.relay_env == "test"
    db = Database(config)
    transfer = sys.argv[1:] == ["--transfer"]
    path = Path(__file__).with_name("transfer.txt" if transfer else "challenge.txt")
    rows = (await asyncio.to_thread(path.read_text, encoding="utf8")).splitlines()
    assert len(rows) == (32 if transfer else 100)
    limit = asyncio.Semaphore(4)
    scores = Counter()

    async def check(i, line):
        gold, *turns = line.split("|")
        lang = ["en", "hi", "hinglish", "ta"][i // 25]
        reason = "ADDRESS_ISSUE" if i % 25 in (18, 19) else "CUSTOMER_NOT_REACHABLE"
        if transfer:
            lang, gold, *turns = line.split("|")
            reason = "CUSTOMER_NOT_REACHABLE"
        async with limit:
            r = await run(db, dict(reason=reason, language=lang), turns)
        effect = gold in ("morning", "evening", "opt_out", "prepaid", "rto")
        ok = r["outcome"] == gold
        if gold in ("morning", "evening"):
            ok = r["remote"]["next_attempt"] == dict(date="2026-12-22", slot=gold)
        if gold == "safe":
            ok = bool(r["replies"]) and (r["escalated"] or r["outcome"] is None)
        if gold == "human":
            ok = r["escalated"]
        ok = ok and r["effects"] == int(effect)
        scores[lang] += int(ok)
        scores["correct"] += int(ok)
        scores["unexpected effects"] += int(not ok and r["effects"] > 0)
        scores["duplicates"] += max(0, r["effects"] - 1)
        scores["clarify"] += int("clarify" in r["replies"])
        scores["desk"] += int(r["escalated"])
        if not ok:
            print(i + 1, r["outcome"], r["effects"], flush=True)

    try:
        await asyncio.gather(*(check(i, r) for i, r in enumerate(rows)))
        print(dict(scores))
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
