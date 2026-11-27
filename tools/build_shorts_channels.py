"""쏘랑컴퍼니: 쇼츠 채널 목록 자동 만들기 (여행 / 바이럴·밈).
검색으로 쇼츠(3분 이하) 조회수 30만+를 낸 한국어 채널을 모아 shorts_channels.json 에 저장.
사용: python3 tools/build_shorts_channels.py  (사람이 json을 직접 고쳐도 됨)"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server

CTX = {"client": {"clientName": "WEB", "clientVersion": "2.20250624.01.00", "hl": "ko", "gl": "KR"}}
QUERIES = {
    "travel": ["여행", "여행 브이로그", "국내여행", "해외여행", "일본 여행", "오사카 여행", "도쿄 여행", "후쿠오카 여행",
               "제주 여행", "부산 여행", "강릉 여행", "호캉스", "숙소 추천", "여행 꿀팁", "당일치기", "서울 근교",
               "경기도 가볼만한곳", "대만 여행", "베트남 여행", "태국 여행", "여행 코스", "여행 경비", "캠핑", "온천"],
    "viral": ["밈", "요즘 유행", "챌린지", "유행하는 춤", "웃긴 영상", "직장인 공감", "회사 공감", "MZ", "릴스 유행",
              "요즘 애들", "현실 고증", "상황극", "숏폼 유행", "유행어", "편의점 신상", "먹방 숏츠", "커플 공감", "자취 꿀팁"],
}
MIN_VIEWS, MAX_PER_GROUP = 300000, 45
# 브랜드·기관·방송 채널 빼기 (광고 쇼츠가 조회수 상위를 차지함)
BRAND = re.compile(r"트립닷컴|Trip\.com|NOL|놀유니버스|여기어때|야놀자|모두투어|하나투어|노랑풍선|롯데관광|참좋은|인터파크|스냅스|제약|타이어|코리아|OFFICIAL|Official|공식|관광국|관광공사|관광재단|문화관광|군청|시청|도청|[시군구]$|경제TV|뉴스|방송|TV조선|KBS|MBC|SBS|JTBC|EBS|BYD|자동차|은행|카드|보험|항공$|Air|에어", re.I)


def walk(node, out):
    if isinstance(node, dict):
        v = node.get("videoRenderer")
        if v:
            runs = v.get("ownerText", {}).get("runs", [{}])
            cid = runs[0].get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", "")
            title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
            out.append({"cid": cid, "name": runs[0].get("text", ""), "title": title,
                        "views": server.parse_view_count(v.get("viewCountText", {}).get("simpleText", "")),
                        "len": v.get("lengthText", {}).get("simpleText", "")})
        for x in node.values():
            walk(x, out)
    elif isinstance(node, list):
        for x in node:
            walk(x, out)


def search(q, shorts=True):
    out = []
    for period in ("month", "week"):
        try:
            d = server.http_json("https://www.youtube.com/youtubei/v1/search",
                                 {"context": CTX, "query": q, "params": server.build_search_params(period, shorts)})
            walk(d, out)
            for _ in range(2):
                m = re.search(r'"continuationCommand":\s*\{"token":\s*"([^"]+)"', json.dumps(d))
                if not m:
                    break
                d = server.http_json("https://www.youtube.com/youtubei/v1/search", {"context": CTX, "continuation": m.group(1)})
                walk(d, out)
        except Exception:
            pass
    return out


def main():
    result = {}
    for group, qs in QUERIES.items():
        # 여행은 롱폼에서 터지는 크리에이터를 찾아 그 채널의 쇼츠를 봄 (쇼츠 검색 상위는 광고가 많음)
        shorts = group != "travel"
        with ThreadPoolExecutor(max_workers=6) as pool:
            items = [i for chunk in pool.map(lambda q: search(q, shorts), qs) for i in chunk]
        score = {}
        for i in items:
            ok_len = (0 < server._len_sec(i["len"]) <= 180) if shorts else server._len_sec(i["len"]) > 180
            if (i["cid"].startswith("UC") and ok_len and not BRAND.search(i["name"])
                    and i["views"] >= MIN_VIEWS and re.search(r"[가-힣]", i["title"] + i["name"])
                    and not server.HOT_EXCLUDE.search(i["title"] + " " + i["name"])):
                s = score.setdefault(i["cid"], {"id": i["cid"], "name": i["name"], "hits": 0, "best": 0})
                s["hits"] += 1
                s["best"] = max(s["best"], i["views"])
        ranked = sorted(score.values(), key=lambda s: (s["hits"], s["best"]), reverse=True)[:MAX_PER_GROUP]
        result[group] = ranked
        print(group, len(ranked), [r["name"] for r in ranked[:15]])
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shorts_channels.json")
    json.dump(result, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
