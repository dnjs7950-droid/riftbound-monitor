#!/usr/bin/env python3
"""리프트바운드 대회 감시 스크립트.

playriftbound.com 이벤트 페이지가 쓰는 공개 API(CompeteTournamentSearch)를 주기적으로
조회해서, 새로 등록된 대회를 알려줍니다.
신청 자체는 Riot 계정 로그인이 필요하므로, 알림의 링크를 눌러 직접 신청합니다.

사용 예:
  python3 riftbound_monitor.py                 # 한 번 조회
  python3 riftbound_monitor.py --loop 300      # 5분마다 감시
  python3 riftbound_monitor.py --keyword 넥서스 --type NEXUS_NIGHT --free
  python3 riftbound_monitor.py --kakao-login <REST_API_KEY> http://localhost   # 카카오 최초 설정
  python3 riftbound_monitor.py --loop 300 --kakao                             # 카카오톡 알림
"""
import argparse, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

API = "https://playriftbound.com/api/gql"
HASH = "868030f676276bec926c740aada7129713d4097f6e2dd7c3a0451c4fb43852eb"
HEADERS = {
    "content-type": "application/json",
    "accept": "application/graphql-response+json,application/json;q=0.9",
    "apollographql-client-name": "Esports Web",
    "apollographql-client-version": "89b9141",
    "accept-language": "ko-KR",
    "user-agent": "Mozilla/5.0 riftbound-monitor",
}
KST = timezone(timedelta(hours=9))


def search(lat, lng, km, pages):
    out, after = [], None
    start = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for _ in range(pages):
        v = {"sport": "rb", "first": 50,
             "filter": {"rb": {"coords": {"latitude": lat, "longitude": lng},
                               "startDate": start, "distanceMeters": int(km * 1000)}},
             "sortBy": {"rb": "DATE"}}
        if after:
            v["after"] = after
        q = urllib.parse.urlencode({
            "operationName": "CompeteTournamentSearch",
            "variables": json.dumps(v),
            "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": HASH}}),
        })
        req = urllib.request.Request(f"{API}?{q}", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        if "errors" in d:
            raise RuntimeError(d["errors"])
        conn = d["data"]["competeTournamentSearch"]
        out += [e["node"] for e in conn["edges"]]
        pi = conn.get("pageInfo") or {}
        if not conn["edges"] or not pi.get("hasNextPage", len(conn["edges"]) == 50):
            break
        after = conn["edges"][-1]["cursor"]
    return out


def summarize(n):
    t, cfg = n["tournament"], n["tournament"]["config"]
    reg = sum(c["count"] for c in t.get("registrantCounts") or [] if c["status"] == "REGISTERED")
    cap = cfg.get("participantCapacity") or 0
    fee = t.get("entryFee")
    return {
        "id": t["id"], "name": t["name"], "store": n["organizer"]["name"],
        "type": cfg.get("tournamentType"), "format": cfg.get("format"),
        "starts": datetime.fromisoformat(t["startsAt"].replace("Z", "+00:00")).astimezone(KST).strftime("%m/%d(%a) %H:%M"),
        "registered": reg, "capacity": cap, "open": cap == 0 or reg < cap,
        "fee": f'{fee["minorUnits"]:,}{fee["currency"]}' if fee else "무료",
        "km": round(n.get("distanceMeters", 0) / 1000, 1),
        "url": f'https://playriftbound.com/ko-KR/events/{t["id"]}',
    }


def matches(e, a):
    if a.keyword and not any(k in e["name"] or k in e["store"] for k in a.keyword):
        return False
    if a.type and e["type"] not in a.type:
        return False
    if a.free and e["fee"] != "무료":
        return False
    return True


KAKAO_FILE = os.environ.get("RIFTBOUND_KAKAO_FILE") or os.path.expanduser("~/.riftbound_kakao.json")
ERRORS = []      # 조회 실패, 토큰 오류 등 사람이 봐야 하는 문제
NET_FAILS = []   # 연결 시간 초과 같은 네트워크 문제 (서버를 바꾸면 해결되는 경우가 많음)


def _post_form(url, data, token=None):
    h = {"content-type": "application/x-www-form-urlencoded;charset=utf-8"}
    if token:
        h["authorization"] = f"Bearer {token}"
    body = urllib.parse.urlencode(data).encode()
    for attempt in range(3):  # 일시적인 네트워크 오류는 재시도
        try:
            req = urllib.request.Request(url, data=body, headers=h)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            raise
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def kakao_login(rest_key, redirect_uri, secret=None):
    """최초 1회: 브라우저에서 동의 후 받은 code로 토큰을 발급받아 저장."""
    print("아래 주소를 브라우저에서 열고 동의한 뒤, 이동된 주소의 code= 값을 붙여넣으세요:")
    print("https://kauth.kakao.com/oauth/authorize?" + urllib.parse.urlencode(
        {"client_id": rest_key, "redirect_uri": redirect_uri, "response_type": "code", "scope": "talk_message"}))
    code = input("code: ").strip()
    data = {"grant_type": "authorization_code", "client_id": rest_key,
            "redirect_uri": redirect_uri, "code": code}
    if secret:
        data["client_secret"] = secret
    tok = _post_form("https://kauth.kakao.com/oauth/token", data)
    tok.update(rest_key=rest_key, client_secret=secret, saved_at=time.time())
    json.dump(tok, open(KAKAO_FILE, "w"))
    os.chmod(KAKAO_FILE, 0o600)
    print(f"저장 완료: {KAKAO_FILE}")
    print("\nGitHub Actions에서 쓰려면 저장소 Secrets에 아래 값을 넣으세요 (남에게 보여주지 마세요):")
    print(f"  KAKAO_REST_KEY       = {rest_key}")
    print(f"  KAKAO_REFRESH_TOKEN  = {tok['refresh_token']}")


def kakao_setup_ci(code, redirect_uri):
    """GitHub Actions 설정용: code로 토큰을 받아 refresh token은 파일로만 넘기고 테스트 메시지를 보냄."""
    data = {"grant_type": "authorization_code", "client_id": os.environ["KAKAO_REST_KEY"],
            "redirect_uri": redirect_uri, "code": code}
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    try:
        tok = _post_form("https://kauth.kakao.com/oauth/token", data)
    except urllib.error.HTTPError as ex:
        sys.exit(f"토큰 발급 실패 ({ex.code}): {ex.read().decode(errors='replace')}")
    for k in ("access_token", "refresh_token"):
        print(f"::add-mask::{tok[k]}")
    with open(os.environ["RIFTBOUND_NEW_REFRESH_FILE"], "w") as f:
        f.write(tok["refresh_token"])
    template = {"object_type": "text", "text": "리프트바운드 대회 알림이 연결됐습니다.",
                "button_title": "이벤트 보기",
                "link": {"web_url": "https://playriftbound.com/ko-KR/events",
                         "mobile_web_url": "https://playriftbound.com/ko-KR/events"}}
    _post_form("https://kapi.kakao.com/v2/api/talk/memo/default/send",
               {"template_object": json.dumps(template, ensure_ascii=False)}, tok["access_token"])
    print("토큰 발급 및 테스트 메시지 전송 완료")


def kakao_enabled():
    return os.path.exists(KAKAO_FILE) or bool(os.environ.get("KAKAO_REFRESH_TOKEN"))


def _kakao_load():
    if os.path.exists(KAKAO_FILE):
        return json.load(open(KAKAO_FILE))
    if os.environ.get("KAKAO_REFRESH_TOKEN"):  # GitHub Actions: Secrets에서 읽고 매번 새로 발급
        return {"rest_key": os.environ["KAKAO_REST_KEY"],
                "refresh_token": os.environ["KAKAO_REFRESH_TOKEN"],
                "client_secret": os.environ.get("KAKAO_CLIENT_SECRET") or None, "saved_at": 0}
    raise RuntimeError("카카오 토큰이 없습니다. --kakao-login을 먼저 실행하세요.")


def kakao_send(text, url):
    tok = _kakao_load()
    # access token은 몇 시간이면 만료되므로 1시간 지나면 refresh token으로 갱신
    if time.time() - tok.get("saved_at", 0) > 3600:
        data = {"grant_type": "refresh_token", "client_id": tok["rest_key"],
                "refresh_token": tok["refresh_token"]}
        if tok.get("client_secret"):
            data["client_secret"] = tok["client_secret"]
        new = _post_form("https://kauth.kakao.com/oauth/token", data)
        # refresh token은 만료 1개월 전부터 새로 내려옴 -> Actions에서는 파일로 남겨 Secret을 갱신
        if new.get("refresh_token") and os.environ.get("RIFTBOUND_NEW_REFRESH_FILE"):
            with open(os.environ["RIFTBOUND_NEW_REFRESH_FILE"], "w") as f:
                f.write(new["refresh_token"])
        tok.update(new, saved_at=time.time())
        with open(KAKAO_FILE, "w") as f:
            json.dump(tok, f)
        os.chmod(KAKAO_FILE, 0o600)
    template = {"object_type": "text", "text": text[:200], "button_title": "신청하러 가기",
                "link": {"web_url": url, "mobile_web_url": url}}
    _post_form("https://kapi.kakao.com/v2/api/talk/memo/default/send",
               {"template_object": json.dumps(template, ensure_ascii=False)}, tok["access_token"])


def notify(msg, a, url=None):
    """하나 이상의 채널로 전송했으면 True (채널이 없으면 출력만 하고 True)."""
    print(msg, flush=True)
    tried = delivered = 0
    for name, on, fn in (
        ("카카오톡", a.kakao, lambda: kakao_send(msg, url or "https://playriftbound.com/ko-KR/events")),
        ("Discord", a.discord_webhook, lambda: urllib.request.urlopen(urllib.request.Request(
            a.discord_webhook, data=json.dumps({"content": msg[:1900]}).encode(),
            headers={"content-type": "application/json", "user-agent": "riftbound-monitor"}), timeout=15)),
        ("ntfy", a.ntfy_topic, lambda: urllib.request.urlopen(urllib.request.Request(
            f"https://ntfy.sh/{a.ntfy_topic}", data=msg.encode(), headers={"Title": "Riftbound"}), timeout=15)),
    ):
        if not on:
            continue
        tried += 1
        try:
            fn()
            delivered += 1
        except urllib.error.HTTPError as ex:
            ERRORS.append(f"{name} 전송 실패: {ex}")
            print(ERRORS[-1], file=sys.stderr)
        except Exception as ex:
            NET_FAILS.append(f"{name} 전송 실패: {ex}")
            print(NET_FAILS[-1], file=sys.stderr)
    return delivered > 0 or tried == 0


def fmt(e, tag):
    return (f'[{tag}] {e["starts"]} | {e["name"]}\n'
            f'  {e["store"]} ({e["km"]}km) · {e["type"]}/{e["format"]} · {e["fee"]} · '
            f'{e["registered"]}/{e["capacity"]}명\n  {e["url"]}')


def run_once(a, state):
    events = [summarize(n) for n in search(a.lat, a.lng, a.km, a.pages)]
    events = [e for e in events if matches(e, a)]
    first_run = not state
    if first_run:
        print(f"현재 조건에 맞는 대회 {len(events)}개 (다음 조회부터 새로 등록된 대회를 알림)")
        for e in events:
            print(fmt(e, "신청가능" if e["open"] else "마감"))
            state[e["id"]] = {"open": e["open"]}
        return state
    new = [e for e in events if e["id"] not in state]
    print(f"{datetime.now(KST):%m/%d %H:%M} 조회: {len(events)}개 중 새 대회 {len(new)}개", flush=True)
    for e in events:
        if e["id"] in state:
            state[e["id"]] = {"open": e["open"]}
    for e in new:
        # 전송에 실패한 대회는 저장하지 않아 다음 조회 때 다시 보냄
        if notify(fmt(e, "새 대회"), a, e["url"]):
            state[e["id"]] = {"open": e["open"]}
    return state


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lat", type=float, default=37.5665)
    p.add_argument("--lng", type=float, default=126.978)
    p.add_argument("--km", type=float, default=30)
    p.add_argument("--pages", type=int, default=4)
    p.add_argument("--keyword", action="append", help="대회명/매장명 포함 단어 (여러 번 지정 가능)")
    p.add_argument("--type", action="append", help="NEXUS_NIGHT, PRE_RIFT, ... (여러 번 지정 가능)")
    p.add_argument("--free", action="store_true")
    p.add_argument("--loop", type=int, default=0, help="N초마다 반복 (0이면 한 번)")
    p.add_argument("--duration", type=int, default=0, help="--loop와 함께: 이 시간(초)이 지나면 종료")
    p.add_argument("--state", default=os.path.expanduser("~/.riftbound_monitor.json"))
    p.add_argument("--discord-webhook", default=os.environ.get("DISCORD_WEBHOOK"))
    p.add_argument("--ntfy-topic", default=os.environ.get("NTFY_TOPIC"))
    p.add_argument("--kakao", action="store_true", default=None,
                   help="카카오톡 나에게 보내기로 알림 (토큰이 있으면 자동으로 켜짐)")
    p.add_argument("--kakao-login", nargs=2, metavar=("REST_API_KEY", "REDIRECT_URI"),
                   help="최초 1회 카카오 토큰 발급")
    p.add_argument("--kakao-secret", default=os.environ.get("KAKAO_CLIENT_SECRET"))
    p.add_argument("--kakao-test", action="store_true", help="카카오톡 테스트 메시지 전송")
    p.add_argument("--kakao-setup-ci", metavar="CODE", help="(Actions 설정용) 인가 코드로 토큰 발급")
    a = p.parse_args()

    if a.kakao_setup_ci:
        return kakao_setup_ci(a.kakao_setup_ci.strip(), "http://localhost")
    if a.kakao_login:
        return kakao_login(*a.kakao_login, secret=a.kakao_secret)
    if a.kakao is None:
        a.kakao = kakao_enabled()
    if a.kakao_test:
        return kakao_send("리프트바운드 대회 알림 테스트입니다.", "https://playriftbound.com/ko-KR/events")

    state = json.load(open(a.state)) if os.path.exists(a.state) else {}
    started = time.time()
    net_fail_rounds = 0
    while True:
        ERRORS.clear()
        NET_FAILS.clear()
        try:
            state = run_once(a, state)
            with open(a.state, "w") as f:
                json.dump(state, f)
        except Exception as ex:
            ERRORS.append(f"조회 실패: {ex}")
            print(ERRORS[-1], file=sys.stderr)
        net_fail_rounds = net_fail_rounds + 1 if NET_FAILS else 0
        if not a.loop:
            break
        if net_fail_rounds >= 2:
            # 같은 서버에서 계속 연결이 안 되면 일찍 끝내고 다른 서버가 이어받게 함
            print("::warning::알림 서버 연결이 계속 시간 초과되어 다른 실행 서버로 넘깁니다.", flush=True)
            break
        if a.duration and time.time() - started + a.loop > a.duration:
            break
        time.sleep(a.loop)
    if a.loop and os.environ.get("RIFTBOUND_HANDOFF_FILE") and time.time() - started > 240:
        open(os.environ["RIFTBOUND_HANDOFF_FILE"], "w").close()  # 워크플로가 다음 실행을 바로 시작
    if ERRORS:  # 마지막 조회가 실패하면 Actions에서 실패로 표시되어 GitHub가 메일로 알려줌
        sys.exit(1)


if __name__ == "__main__":
    main()
