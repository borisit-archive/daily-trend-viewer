"""내장 브라우저(세컨계정 로그인)로 읽은 릴스 → seed/reels.json + seed/img 썸네일.
사용: python3 tools/save_browser_reels.py 읽은결과.json
입력: [{"account":..,"code":..,"views":..,"thumb":..,"title":..}, ...]
imginn 미러가 Cloudflare로 막혀서(2026-11-27) 쏘랑컴퍼니가 이 방식으로 갱신함."""
import hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server

base = server.BASE_DIR
items = json.load(open(sys.argv[1], encoding="utf-8"))
accounts = server.load_accounts(server.ACCOUNTS_FILE, server.DEFAULT_IG_ACCOUNTS)
reels = []
for it in items:
    thumb = it.get("thumb") or ""
    local = ""
    if thumb:
        try:
            ctype, body = server.http_get(thumb, timeout=15)
            name = hashlib.sha1(it["code"].encode()).hexdigest()[:16] + (".webp" if "webp" in ctype else ".jpg")
            open(os.path.join(base, "seed", "img", name), "wb").write(body)
            local = "img/" + name
        except Exception:
            pass
    reels.append({"account": it["account"], "title": (it.get("title") or "").split("\n")[0][:120] or "(설명 없음)",
                  "views": int(it.get("views") or 0), "likes": 0, "comments": 0, "thumbnail": local,
                  "url": "https://www.instagram.com/reel/%s/" % it["code"], "takenAt": 0})
reels.sort(key=lambda r: r["views"], reverse=True)
json.dump({"reels": reels, "accounts": accounts, "fetchedAt": time.time(), "source": "browser"},
          open(os.path.join(base, "seed", "reels.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("저장: 릴스 %d개 · 썸네일 %d개" % (len(reels), sum(1 for r in reels if r["thumbnail"])))
