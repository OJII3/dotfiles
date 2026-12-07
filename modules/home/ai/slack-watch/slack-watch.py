#!/usr/bin/env python3
"""Hourly lab-Slack watcher.

Reads the owner's Slack web session (xoxc token + xoxd cookie), picks out the
messages that actually matter, and posts a short digest (not a transcript) to
Discord. Covers public channels, private channels, group DMs and DMs. Only the
Python standard library is used.

  slack-watch init          set the cursors to now without reporting anything
  slack-watch check         print JSON of new messages since the cursors (read-only)
  slack-watch preview [h]   summarise the last h hours (default 24) without posting
  slack-watch doctor        verify the Slack web session is still valid
  slack-watch run           check, summarise, and post a digest when something matters
"""

from __future__ import annotations

import json
import re
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HOME = pathlib.Path.home()
STATE_DIR = HOME / ".local/state/slack-watch"
CREDENTIALS = STATE_DIR / "credentials.json"
STATE = STATE_DIR / "state.json"
CHANNELS = STATE_DIR / "channels.json"
USERS = STATE_DIR / "users.json"
LOG = STATE_DIR / "watch.log"
KLEIN_ENV = HOME / "src/github.com/OJII3/klein/.env"
BROWSER_LOCAL_STORAGE = (
    HOME
    / "src/github.com/OJII3/klein/.runtime/pi/users/883258849254072341/credentials/browser/Default/LocalStorage"
)
AUTH_ERRORS = {"invalid_auth", "not_authed", "token_revoked", "account_inactive"}
DISCORD_CHANNEL_ID = "1201131534044901376"
CHANNEL_CACHE_SECONDS = 6 * 3600
# Bump when the cached conversation set is built differently; a cache written
# before pagination only ever held public/private channels.
CACHE_VERSION = 2
# A conversation seen for the first time is scanned this far back once, so a
# DM that arrived before slack-watch knew about it is still reported.
BACKFILL_SECONDS = 24 * 3600
MAX_CONVERSATIONS = 1000
TIMEOUT = 25
DIRECT_LABEL_PREFIXES = ("DM:", "グループDM:")
# Slackbot は is_bot を立ててこないので id で弾く（通知と使い方しか来ない）
IGNORED_PEERS = {"USLACKBOT"}

LLM_URL = "https://opencode.ai/inference/go/openai/v1/chat/completions"
LLM_MODEL = "deepseek-v4.1-flash"
LLM_TIMEOUT = 90
MAX_ITEMS = 2
KEEP_REPORTED = 500
MAX_PENDING = 300
MAX_PROMPT_CHARS = 260

SYSTEM_PROMPT = """あなたは研究室Slackの監視役。新着メッセージを読み、持ち主に知らせる価値があるものだけを最大2件選び、日本語で自分の言葉に直して報告する。

選ぶ: 締切・提出物・日程や教室の変更・集合時間・役割や担当の割り当て・自分の研究や発表に影響する決定・返答や行動を求められている連絡・論文や実験に関する重要な連絡。
選ばない: 雑談、相づち、お礼、スタンプ、近況報告だけのもの、既に周知済みの内容、botの定期通知、内容のないメッセージ。

出力はJSONのみ。前後に文章を書かない。
{"items":[{"channel":"チャンネル名","gist":"何が起きたか(60字以内)","why":"なぜ重要か(30字以内、なければ空)","action":"必要な行動(25字以内、なければ空)"}],"other":選ばなかった件数}

規則:
- `DM:名前` と `グループDM:名前` は自分宛のダイレクトメッセージ。返信や行動を求められているものは必ず items に入れ、channel にはそのラベルをそのまま書く。
- 原文の文をそのまま写さない。要点を自分の文で書き直す。固有の言い回しを持ち込まない。
- 日時・人名・教室名・数値・締切は正確に残す。
- 推測で補わない。書かれていない意図を足さない。
- 重要度が低いと判断したら items を空配列にしてよい。無理に埋めない。"""


def log(message: str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    if LOG.exists() and LOG.stat().st_size > 200_000:
        LOG.write_text(LOG.read_text()[-50_000:])
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(f"{stamp} {message}\n")


def env_value(name: str) -> str | None:
    if not KLEIN_ENV.exists():
        return None
    for line in KLEIN_ENV.read_text().splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def credentials() -> dict[str, str]:
    return json.loads(CREDENTIALS.read_text())


def browser_token() -> str | None:
    """The web client rotates its xoxc token; pick the current one off disk."""
    try:
        data = BROWSER_LOCAL_STORAGE.read_bytes()
    except OSError:
        return None
    match = re.search(rb"xoxc-[0-9A-Za-z-]{20,}", data)
    return match.group().decode() if match else None


def refresh_token() -> bool:
    fresh = browser_token()
    if not fresh:
        return False
    creds = credentials()
    if fresh == creds["token"]:
        return False
    creds["token"] = fresh
    CREDENTIALS.write_text(json.dumps(creds))
    CREDENTIALS.chmod(0o600)
    log("refreshed xoxc token from the browser profile")
    return True


def api(path: str, **params: object) -> dict:
    result = _api_once(path, **params)
    if result.get("error") == "ratelimited":
        time.sleep(3)
        result = _api_once(path, **params)
    if not result.get("ok") and result.get("error") in AUTH_ERRORS and refresh_token():
        result = _api_once(path, **params)
    return result


def _api_once(path: str, **params: object) -> dict:
    creds = credentials()
    body = urllib.parse.urlencode({"token": creds["token"], **params}).encode()
    request = urllib.request.Request(
        f"https://{creds['domain']}.slack.com/api/{path}",
        data=body,
        headers={"Cookie": f"d={creds['d']}", "User-Agent": "klein-slack-watch/2.0"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


class SlackError(RuntimeError):
    pass


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"cursors": {}}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    STATE.chmod(0o600)


def is_direct_label(label: str) -> bool:
    return label.startswith(DIRECT_LABEL_PREFIXES)


def peer_profile(peer: str, users: dict[str, dict]) -> dict:
    if peer and peer not in users:
        try:
            user = api("users.info", user=peer).get("user") or {}
            profile = user.get("profile") or {}
            users[peer] = {
                "name": profile.get("display_name") or profile.get("real_name") or user.get("name") or peer,
                "bot": bool(user.get("is_bot")),
            }
        except Exception:
            users[peer] = {"name": peer or "unknown", "bot": False}
    return users.get(peer) or {"name": peer or "unknown", "bot": False}


def describe_conversation(item: dict, users: dict[str, dict]) -> dict | None:
    channel_id = item.get("id")
    if not channel_id:
        return None
    if item.get("is_im"):
        peer = item.get("user") or ""
        profile = peer_profile(peer, users)
        # Slackbot, Drive and other app DMs are notifications, not people.
        if peer in IGNORED_PEERS or profile["bot"]:
            return None
        return {"id": channel_id, "label": "DM:" + profile["name"], "kind": "dm"}
    if item.get("is_mpim"):
        return {"id": channel_id, "label": "グループDM:" + (item.get("name") or channel_id), "kind": "dm"}
    return {"id": channel_id, "label": item.get("name") or channel_id, "kind": "channel"}


def fetch_conversations() -> list[dict]:
    """Every conversation the user token can see.

    conversations.list answers one type group per page: public/private
    channels come first and DMs only appear once the cursor is followed, so a
    single unpaginated call silently drops every DM and group DM.
    """
    items: list[dict] = []
    cursor = ""
    while True:
        params = {
            "types": "public_channel,private_channel,mpim,im",
            "exclude_archived": "true",
            "limit": "200",
        }
        if cursor:
            params["cursor"] = cursor
        result = api("conversations.list", **params)
        if not result.get("ok"):
            raise SlackError(result.get("error") or "conversations.list failed")
        items.extend(result.get("channels") or [])
        cursor = (result.get("response_metadata") or {}).get("next_cursor") or ""
        if not cursor or len(items) >= MAX_CONVERSATIONS:
            break
    return items


def cached_conversations() -> list[dict] | None:
    if not CHANNELS.exists() or time.time() - CHANNELS.stat().st_mtime >= CHANNEL_CACHE_SECONDS:
        return None
    try:
        cached = json.loads(CHANNELS.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(cached, dict) or cached.get("version") != CACHE_VERSION:
        return None  # stale layout, e.g. a cache built before DM support
    return cached.get("conversations") or []


def conversation_list() -> list[dict]:
    cached = cached_conversations()
    if cached is not None:
        return cached
    users: dict[str, dict] = {}
    conversations = [
        described
        for described in (describe_conversation(item, users) for item in fetch_conversations())
        if described
    ]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CHANNELS.write_text(
        json.dumps({"version": CACHE_VERSION, "conversations": conversations}, ensure_ascii=False)
    )
    return conversations


def user_names() -> dict[str, str]:
    if USERS.exists():
        return json.loads(USERS.read_text())
    return {}


def remember_users(names: dict[str, str], ids: set[str]) -> dict[str, str]:
    for user_id in ids:
        if user_id in names or not user_id or not user_id[0] in {"U", "W"}:
            continue
        try:
            info = api("users.info", user=user_id)
            profile = (info.get("user") or {}).get("profile") or {}
            names[user_id] = (
                profile.get("display_name")
                or profile.get("real_name")
                or (info.get("user") or {}).get("name")
                or user_id
            )
        except Exception:
            names[user_id] = user_id
    USERS.write_text(json.dumps(names, ensure_ascii=False))
    return names


def flatten(text: str) -> str:
    text = re.sub(r"<@([UW][0-9A-Z]+)>", r"@\1", text)
    text = re.sub(r"<https?://[^|>]+\|([^>]+)>", r"\1", text)
    text = re.sub(r"<([^>]+)>", r"\1", text)
    text = text.replace("*", "").replace("`", "")
    return " ".join(text.split())


def collect(conversations: list[dict], cursors: dict[str, str], oldest: str | None = None):
    found: list[dict] = []
    updated = dict(cursors)
    for conversation in conversations:
        cursor = oldest or cursors.get(conversation["id"])
        if not cursor:
            if oldest:  # preview mode: every conversation uses the same window
                continue
            # First sight (a new DM, a newly joined channel): look back once
            # instead of skipping the conversation for the rest of its life.
            cursor = f"{time.time() - BACKFILL_SECONDS:.6f}"
            updated[conversation["id"]] = cursor
            log(
                f"bootstrap {conversation['kind']} {conversation['label']}: "
                f"scan the last {BACKFILL_SECONDS // 3600}h"
            )
        try:
            result = api(
                "conversations.history",
                channel=conversation["id"],
                oldest=cursor,
                limit="50",
                inclusive="false",
            )
        except Exception as error:  # keep the rest of the channels going
            log(f"history failed for {conversation['label']}: {error}")
            continue
        if not result.get("ok"):
            error = result.get("error")
            if error in {"not_in_channel", "channel_not_found", "missing_scope"}:
                continue
            raise SlackError(error or "conversations.history failed")
        messages = [
            message
            for message in result.get("messages", [])
            if message.get("ts") and float(message["ts"]) > float(cursor)
        ]
        for message in sorted(messages, key=lambda item: float(item["ts"])):
            text = flatten(message.get("text") or "")
            if message.get("subtype") in {"channel_join", "channel_leave", "channel_topic", "channel_purpose"}:
                continue
            if not text:
                continue
            found.append(
                {
                    "channel_id": conversation["id"],
                    "channel": conversation["label"],
                    "kind": conversation["kind"],
                    "ts": message["ts"],
                    "user": message.get("user") or message.get("bot_id") or "?",
                    "text": text,
                    "thread": bool(message.get("thread_ts") and message["thread_ts"] != message["ts"]),
                }
            )
        if messages:
            updated[conversation["id"]] = max(message["ts"] for message in messages)
    found.sort(key=lambda item: float(item["ts"]))
    return found, updated


def post_discord(content: str) -> None:
    token = env_value("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN not found in klein/.env")
    payload = json.dumps({"content": content[:1900], "allowed_mentions": {"parse": []}}).encode()
    request = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{DISCORD_CHANNEL_ID}/messages",
        data=payload,
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://github.com/OJII3/klein, 1.0)",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if response.status >= 300:
            raise RuntimeError(f"discord post failed: {response.status}")


# ---------------------------------------------------------------- summarising


def ask_llm(system: str, user: str) -> str:
    key = env_value("OPENCODE_API_KEY")
    if not key:
        raise RuntimeError("OPENCODE_API_KEY not found in klein/.env")
    payload = json.dumps(
        {
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": 3000,
            "reasoning_effort": "low",
        }
    ).encode()
    last: Exception | None = None
    for attempt in range(3):
        request = urllib.request.Request(
            LLM_URL,
            data=payload,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "User-Agent": "klein-slack-watch/2.0",
                "x-opencode-session": uuid.uuid4().hex,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=LLM_TIMEOUT) as response:
                data = json.load(response)
            choice = data["choices"][0]
            content = (choice["message"].get("content") or "").strip()
            if content:
                return content
            # the model spent its budget on reasoning and emitted nothing
            last = RuntimeError(f"empty reply (finish_reason={choice.get('finish_reason')})")
        except Exception as error:
            last = error
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"llm failed: {last}")


def parse_json(raw: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(f"no json in reply: {raw[:200]}")
    return json.loads(text[start : end + 1])


def shorten(text: object, limit: int) -> str:
    value = " ".join(str(text or "").replace("@everyone", "").replace("@here", "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def resolve_label(channel: str, labels: set[str]) -> str:
    if channel in labels:
        return channel
    if len(channel) >= 4:
        for label in labels:
            if label.startswith(channel):
                return label
    return ""


def build_digest(messages: list[dict]) -> dict:
    labels = {message["channel"] for message in messages}
    lines = []
    for message in messages:
        stamp = time.strftime("%m/%d %H:%M", time.localtime(float(message["ts"])))
        channel = message["channel"]
        head = channel if is_direct_label(channel) else f"#{channel}"
        body = message["text"]
        if len(body) > MAX_PROMPT_CHARS:
            body = body[:MAX_PROMPT_CHARS] + "…"
        thread = " (スレッド返信)" if message.get("thread") else ""
        lines.append(f"[{head}]{thread} {stamp} {message['user']}: {body}")
    # keep the prompt bounded; newest messages matter most
    while lines and sum(len(line) + 1 for line in lines) > 30_000:
        lines.pop(0)
    raw = ask_llm(SYSTEM_PROMPT, "\n".join(lines))
    digest = parse_json(raw)
    items = []
    for item in digest.get("items") or []:
        if not isinstance(item, dict):
            continue
        channel = shorten(item.get("channel"), 64).lstrip("#")
        gist = shorten(item.get("gist"), 90)
        if not gist:
            continue
        items.append(
            {
                "channel": resolve_label(channel, labels),
                "gist": gist,
                "why": shorten(item.get("why"), 40),
                "action": shorten(item.get("action"), 35),
            }
        )
        if len(items) >= MAX_ITEMS:
            break
    other = len(messages) - len(items)
    return {"items": items, "other": max(other, int(digest.get("other") or 0), 0)}


def format_report(digest: dict, total: int) -> str:
    items = digest["items"]
    lines = [f"研究室Slack、新着{total}件。要るのは{len(items)}件。", ""]
    for item in items:
        head = ""
        if item.get("channel"):
            label = item["channel"] if is_direct_label(item["channel"]) else f"#{item['channel']}"
            head = f"{label}　"
        lines.append(f"・{head}{item['gist']}")
        extra = "／".join(part for part in (item.get("why"), item.get("action")) if part)
        if extra:
            lines.append(f"　{extra}")
    rest = max(total - len(items), 0)
    if rest:
        lines.append("")
        lines.append(f"残り{rest}件は読み飛ばして構わない。")
    return "\n".join(lines)


# ---------------------------------------------------------------------- modes


def cmd_init() -> int:
    cursors = {}
    for conversation in conversation_list():
        result = api("conversations.history", channel=conversation["id"], limit="1")
        latest = (result.get("messages") or [{}])[0].get("ts")
        if latest:
            cursors[conversation["id"]] = latest
    save_state({"cursors": cursors, "bootstrapped": time.time()})
    log(f"init: cursors for {len(cursors)} conversations")
    print(json.dumps({"initialised": len(cursors)}))
    return 0


def cmd_check() -> int:
    state = load_state()
    found, _ = collect(conversation_list(), state.get("cursors", {}))
    print(json.dumps(found, ensure_ascii=False, indent=1))
    return 0


def cmd_preview(hours: float) -> int:
    oldest = f"{time.time() - hours * 3600:.6f}"
    found, _ = collect(conversation_list(), {}, oldest=oldest)
    names = remember_users(user_names(), {message["user"] for message in found})
    for message in found:
        message["user"] = names.get(message["user"], message["user"])
    if not found:
        print(f"no messages in the last {hours:g}h")
        return 0
    digest = build_digest(found)
    print(f"--- {len(found)} messages in the last {hours:g}h ---")
    print(format_report(digest, len(found)))
    return 0


def cmd_doctor() -> int:
    creds = credentials()
    result = api("auth.test")
    ok = bool(result.get("ok"))
    fresh = browser_token()
    print(
        json.dumps(
            {
                "slack_auth_ok": ok,
                "workspace": creds.get("domain"),
                "user": result.get("user"),
                "error": result.get("error"),
                "browser_token_matches": bool(fresh) and fresh == creds["token"],
            },
            ensure_ascii=False,
        )
    )
    return 0 if ok else 1


def cmd_run() -> int:
    state = load_state()
    pending = state.get("pending") or []
    reported = state.get("reported") or []
    reported_set = set(reported)
    try:
        found, cursors = collect(conversation_list(), state.get("cursors", {}))
    except SlackError as error:
        log(f"auth/API error: {error}")
        if not state.get("auth_failure_reported"):
            state["auth_failure_reported"] = True
            save_state(state)
            try:
                post_discord(
                    f"研究室Slackの監視が止まった（{error}）。ブラウザでSlackにログインし直す必要がある。"
                )
            except Exception as post_error:
                log(f"discord notify failed: {post_error}")
        return 1

    merged: dict[str, dict] = {}
    for message in pending + found:
        key = f"{message.get('channel_id', message['channel'])}:{message['ts']}"
        if key in reported_set or key in merged:
            continue
        merged[key] = message
    messages = sorted(merged.values(), key=lambda item: float(item["ts"]))[-MAX_PENDING:]

    state.pop("auth_failure_reported", None)
    if not messages:
        state["cursors"] = cursors
        state["pending"] = []
        save_state(state)
        log("run: no new messages")
        return 0

    names = remember_users(user_names(), {message["user"] for message in messages})
    for message in messages:
        message["user"] = names.get(message["user"], message["user"])

    try:
        digest = build_digest(messages)
    except Exception as error:
        state["pending"] = messages
        state["summarise_failures"] = int(state.get("summarise_failures") or 0) + 1
        log(f"run: summarise failed ({error}); {len(messages)} messages deferred")
        if state["summarise_failures"] >= 3 and not state.get("summarise_failure_reported"):
            state["summarise_failure_reported"] = True
            try:
                post_discord(
                    "研究室Slackの要約が3回続けて失敗している。監視自体は生きているが、"
                    "モデル側の応答が返っていない。手元で `slack-watch preview 24` を叩いて確認する。"
                )
            except Exception as post_error:
                log(f"discord notify failed: {post_error}")
        save_state(state)  # cursors stay put so nothing is lost
        return 1

    if digest["items"]:
        try:
            post_discord(format_report(digest, len(messages)))
            log(f"run: reported {len(digest['items'])} of {len(messages)} messages")
        except Exception as error:
            state["pending"] = messages
            save_state(state)
            log(f"run: discord post failed ({error}); {len(messages)} messages deferred")
            return 1
    else:
        log(f"run: {len(messages)} messages, nothing worth reporting")

    state.pop("summarise_failures", None)
    state.pop("summarise_failure_reported", None)
    keys = [f"{message.get('channel_id', message['channel'])}:{message['ts']}" for message in messages]
    state["cursors"] = cursors
    state["pending"] = []
    state["reported"] = (reported + keys)[-KEEP_REPORTED:]
    save_state(state)
    return 0


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "run"
    try:
        if command == "init":
            return cmd_init()
        if command == "check":
            return cmd_check()
        if command == "preview":
            return cmd_preview(float(argv[2]) if len(argv) > 2 else 24.0)
        if command == "doctor":
            return cmd_doctor()
        if command == "run":
            return cmd_run()
    except (SlackError, urllib.error.URLError, OSError) as error:
        log(f"fatal: {error}")
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
