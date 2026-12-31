"""Pull Facebook Page + Instagram stats for an analysis (run by hand from insights.yml).

Writes one JSON file (path given as the only argument, default /tmp/insights.json) holding:
  page fields, Page daily insights, every Page post / Reel / story with its own insights and
  comments (text only, no names), and the linked Instagram account's media + insights.
Each metric is asked for on its own, so a metric Meta has retired just shows up under "errors".
Nothing here is committed: the workflow encrypts the file before it leaves the runner, because
this repo is public and these numbers are private.
Needs FB_PAGE_TOKEN (and optionally FB_PAGE_ID). The token is sent in a header and never printed.
"""
import json, os, sys, time
from datetime import datetime, timedelta, timezone

import requests

FB = "https://graph.facebook.com/v26.0"
SYD = timezone(timedelta(hours=11))
SINCE = datetime(2026, 11, 25, tzinfo=SYD)
PAGE = os.environ.get("FB_PAGE_ID", "").strip() or "1455302057670675"
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
S = requests.Session()
S.headers["Authorization"] = f"Bearer {TOKEN}"
ERR = []


def get(path, **params):
    for attempt in range(3):
        try:
            r = S.get(f"{FB}/{path}" if not path.startswith("http") else path, params=params, timeout=60)
            j = r.json()
        except (requests.RequestException, ValueError) as exc:
            j = {"error": {"message": type(exc).__name__}}
        if "error" in j and j["error"].get("code") in (4, 17, 32, 613) and attempt < 2:
            time.sleep(20)
            continue
        if "error" in j:
            ERR.append({"path": path.split("?")[0] if not path.startswith("http") else "next-page",
                        "params": {k: v for k, v in params.items() if k != "access_token"},
                        "error": (j["error"].get("message") or "")[:200]})
        return j
    return j


def pages(path, limit=100, cap=20, **params):
    out, j = [], get(path, limit=limit, **params)
    for _ in range(cap):
        out += j.get("data", [])
        nxt = (j.get("paging") or {}).get("next")
        if not nxt or "error" in j:
            break
        nxt = nxt.replace(f"access_token={TOKEN}", "")   # tokens in paging links go through the header instead
        j = get(nxt)
    return out


def metrics(obj, names, **params):
    out = {}
    for m in names:
        j = get(f"{obj}/insights", metric=m, **params)
        if j.get("data"):
            out[m] = j["data"]
    return out


def video_metrics(vid, names):
    out = {}
    for m in names:
        j = get(f"{vid}/video_insights", metric=m)
        if j.get("data"):
            out[m] = j["data"]
    return out


def comments(obj):
    rows = pages(f"{obj}/comments", fields="message,created_time,like_count,comment_count,from{id}", filter="stream")
    return [{"t": c.get("created_time"), "text": c.get("message", ""), "likes": c.get("like_count", 0),
             "replies": c.get("comment_count", 0), "by_page": (c.get("from") or {}).get("id") == PAGE} for c in rows]


def main(out_path):
    if not TOKEN:
        sys.exit("FB_PAGE_TOKEN not available")
    now = datetime.now(SYD)
    res = {"pulled_at": now.isoformat(), "since": SINCE.isoformat()}
    res["page"] = get(PAGE, fields="name,followers_count,fan_count,talking_about_count,were_here_count,link,category")
    since, until = int(SINCE.timestamp()), int(now.timestamp())
    page_m = ["page_follows", "page_daily_follows", "page_daily_follows_unique", "page_daily_unfollows_unique",
              "page_fan_adds", "page_fan_adds_unique", "page_fan_removes", "page_fans",
              "page_impressions", "page_impressions_unique", "page_impressions_organic_unique_v2",
              "page_impressions_paid", "page_media_view", "page_total_media_view_unique",
              "page_post_engagements", "page_engaged_users", "page_views_total", "page_video_views",
              "page_video_views_unique", "page_video_complete_views_30s", "page_actions_post_reactions_total",
              "page_fans_city", "page_fans_gender_age", "page_follows_city", "page_follows_country"]
    res["page_insights_day"] = metrics(PAGE, page_m, period="day", since=since, until=until)
    res["page_insights_lifetime"] = metrics(PAGE, ["page_fans_city", "page_follows_city", "page_fans_gender_age",
                                                   "page_follows_country"], period="lifetime")

    post_m = ["post_impressions", "post_impressions_unique", "post_impressions_organic_unique",
              "post_media_view", "post_total_media_view_unique", "post_clicks", "post_clicks_by_type",
              "post_reactions_by_type_total", "post_engaged_users", "post_video_views",
              "post_video_views_unique", "post_video_avg_time_watched", "post_video_complete_views_organic"]
    posts = pages(f"{PAGE}/published_posts", since=since,
                  fields="id,created_time,message,permalink_url,status_type,is_published,shares,"
                         "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0),"
                         "attachments{media_type,type}")
    for p in posts:
        p["insights"] = metrics(p["id"], post_m, period="lifetime")
        p["comment_list"] = comments(p["id"])
    res["posts"] = posts

    reel_m = ["blue_reels_play_count", "fb_reels_total_plays", "fb_reels_replay_count", "post_impressions_unique",
              "post_video_avg_time_watched", "post_video_view_time", "post_video_social_actions",
              "post_video_followers", "post_video_likes_by_reaction_type", "post_video_retention_graph"]
    reels = pages(f"{PAGE}/video_reels", since=since, fields="id,created_time,description,length,permalink_url,post_id")
    for v in reels:
        v["insights"] = video_metrics(v["id"], reel_m)
    res["reels"] = reels
    vids = pages(f"{PAGE}/videos", since=since, fields="id,created_time,description,length,permalink_url,views,post_id")
    res["videos"] = vids
    res["stories"] = pages(f"{PAGE}/stories", fields="post_id,status,creation_time,media_type,url")

    ig = (get(PAGE, fields="instagram_business_account").get("instagram_business_account") or {}).get("id")
    if ig:
        res["ig"] = get(ig, fields="username,followers_count,follows_count,media_count")
        res["ig_insights_day"] = metrics(ig, ["reach", "follower_count", "profile_views", "website_clicks"],
                                         period="day", since=since, until=until)
        res["ig_insights_total"] = metrics(ig, ["reach", "views", "accounts_engaged", "total_interactions", "likes",
                                                "comments", "shares", "saves", "profile_links_taps", "follows_and_unfollows"],
                                           period="day", metric_type="total_value",
                                           since=max(since, until - 29 * 86400), until=until)
        media = pages(f"{ig}/media", fields="id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink")
        media = [m for m in media if m.get("timestamp", "") >= SINCE.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")]
        for m in media:
            m["insights"] = metrics(m["id"], ["reach", "views", "likes", "comments", "shares", "saved",
                                              "total_interactions", "ig_reels_avg_watch_time",
                                              "ig_reels_video_view_total_time", "follows", "profile_visits"])
        res["ig_media"] = media
        res["ig_stories"] = pages(f"{ig}/stories", fields="id,timestamp,media_type")
    res["errors"] = ERR
    with open(out_path, "w") as fh:
        json.dump(res, fh)
    from collections import Counter   # error text only (which metric/edge Meta refused and why), no figures
    for (path, msg), n in Counter((e["path"].rsplit("/", 1)[-1], e["error"][:110]) for e in ERR).most_common(25):
        print(f"  {n:3} x {path}: {msg}")
    print(f"posts {len(posts)}, reels {len(reels)}, videos {len(vids)}, ig media {len(res.get('ig_media', []))}, "
          f"page metrics {len(res['page_insights_day'])}, errors {len(ERR)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/insights.json")
