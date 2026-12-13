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

import datetime
import json
import os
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
# Bump when the cache layout changes; older caches only held conversation rows,
# so they are ignored and the DM labels are rebuilt.
CACHE_VERSION = 3
# A conversation seen for the first time is scanned this far back once, so a
# DM that arrived before slack-watch knew about it is still reported.
BACKFILL_SECONDS = 24 * 3600
MAX_CONVERSATIONS = 1000
TIMEOUT = 25
DIRECT_LABEL_PREFIXES = ("DM:", "グループDM:")
# Slack 本体のアプリ DM は is_bot を立ててこないので、id とシステムアバターで弾く
IGNORED_PEERS = {"USLACKBOT", "USLACK"}
SYSTEM_AVATAR_MARKERS = ("slack_system_user", "slackbot")
# 見なくてよいチャンネルは監視対象に入れない
IGNORED_CHANNELS = {"27_abc", "b3_26"}

LLM_URL = "https://opencode.ai/inference/go/openai/v1/chat/completions"
LLM_MODEL = "deepseek-v4.1-flash"
LLM_TIMEOUT = 90
MAX_ITEMS = 3
KEEP_REPORTED = 500
MAX_PENDING = 300
MAX_PROMPT_CHARS = 500
REACTION_WINDOW = 7 * 86400
MAX_REACTION_WATCH = 120
REACTION_EXCERPT_CHARS = 60
REACTION_USER = "リアクション"
REACTION_GLYPHS = {
    "white_check_mark": "✅",
    "heavy_check_mark": "✔️",
    "eyes": "👀",
    "thumbsup": "👍",
    "+1": "👍",
    "pray": "🙏",
    "ok_hand": "👌",
    "raising_hand": "🙋",
    "tada": "🎉",
    "bow": "🙇",
    "muscle": "💪",
    "point_up": "☝️",
    "memo": "📝",
    "warning": "⚠️",
}

SYSTEM_PROMPT = """あなたは研究室Slackの新着を読み、持ち主に知らせる価値があるものだけを最大3件選んで日本語で報告する監視役。

選ぶ: 締切・提出物・日程や教室の変更・集合時間・役割や担当の割り当て・自分の研究や発表に影響する決定・返答や行動を求められている連絡・論文や実験に関する重要な連絡。
選ばない: 雑談、相づち、お礼、スタンプ、近況報告だけのもの、既に周知済みの内容、botの定期通知、内容のないメッセージ。

出力はJSONのみ。前後に文章を書かない。
{"items":[{"channel":"チャンネル名","speaker":"発言者","at":"MM/DD HH:MM","quote":"本文から要点の一文をそのまま抜き出す(80字以内)","read":"相手が何をしてほしいか(1行、70字以内)"}],"other":選ばなかった件数}

規則:
- `DM:名前` と `グループDM:名前` は自分宛のダイレクトメッセージ。返信や行動を求められているものは必ず items に入れ、channel にはそのラベルをそのまま書く。
- quote は原文をそのまま抜き出す。要約・言い換え・敬体の統一をしない。長い本文なら要点の一文だけを切り出す。
- quote の行頭に > や >> を付けない。引用の記号は表示側で付ける。
- speaker と at は渡された行の発言者名と MM/DD HH:MM をそのまま使う。
- read は相手が何をしてほしいかを1行で書く。誰が動くかを推測して補わない。
- 推測で補わない。書かれていない意図を足さない。
- 日時・人名・教室名・数値・締切は正確に残す。
- 文末に `。` を付けない。体言止めか短い言い切りにする。
- 重要度が低いと判断したら items を空配列にしてよい。無理に埋めない。
- `[リアクション: ...]` は投稿の後に付いた反応。依頼には ✅ や 👀 で返事が来ることがあり、自分の投稿へのリアクションは「対応済み・確認済み」を意味するので、相手の返事を待っているときは重要。"""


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
            images = " ".join(str(value) for key, value in profile.items() if key.startswith("image"))
            users[peer] = {
                "name": profile.get("display_name") or profile.get("real_name") or user.get("name") or peer,
                # Slack のアプリは is_bot を立ててこないことがあるので、システムアバターも見る
                "bot": bool(user.get("is_bot"))
                or any(marker in images for marker in SYSTEM_AVATAR_MARKERS),
            }
        except Exception:
            users[peer] = {"name": peer or "unknown", "bot": False}
    return users.get(peer) or {"name": peer or "unknown", "bot": False}


def describe_conversation(
    item: dict, labels: dict[str, str], users: dict[str, dict]
) -> dict | None:
    channel_id = item.get("id")
    if not channel_id:
        return None
    if item.get("is_im"):
        peer = item.get("user") or ""
        label = labels.get(channel_id)
        if not label:
            profile = peer_profile(peer, users)
            # Slackbot, Drive and other app DMs are notifications, not people.
            if peer in IGNORED_PEERS or profile["bot"]:
                return None
            label = "DM:" + profile["name"]
            labels[channel_id] = label
        return {"id": channel_id, "label": label, "kind": "dm", "member": True}
    if item.get("is_mpim"):
        label = labels.get(channel_id) or "グループDM:" + (item.get("name") or channel_id)
        labels[channel_id] = label
        return {"id": channel_id, "label": label, "kind": "dm", "member": True}
    label = item.get("name") or channel_id
    if label in IGNORED_CHANNELS:
        return None
    return {
        "id": channel_id,
        "label": label,
        "kind": "channel",
        "member": bool(item.get("is_member")),
        "private": bool(item.get("is_private")),
        "archived": bool(item.get("is_archived")),
    }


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


def cached_direct_labels() -> dict[str, str]:
    if not CHANNELS.exists() or time.time() - CHANNELS.stat().st_mtime >= CHANNEL_CACHE_SECONDS:
        return {}
    try:
        cached = json.loads(CHANNELS.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(cached, dict) or cached.get("version") != CACHE_VERSION:
        return {}  # stale layout, e.g. a cache built before DM labels were split out
    labels = cached.get("direct")
    if not isinstance(labels, dict):
        return {}
    return {str(key): str(value) for key, value in labels.items()}


def conversation_list() -> list[dict]:
    labels = cached_direct_labels()
    users: dict[str, dict] = {}
    conversations = [
        described
        for described in (
            describe_conversation(item, labels, users) for item in fetch_conversations()
        )
        if described
    ]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CHANNELS.write_text(
        json.dumps({"version": CACHE_VERSION, "direct": labels}, ensure_ascii=False)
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


def reaction_sort_key(reaction: dict) -> tuple[int, str]:
    return (-int(reaction.get("count") or 0), str(reaction.get("name") or ""))


def reaction_label(name: str) -> str:
    return REACTION_GLYPHS.get(name, f":{name}:")


def reaction_summary(reactions: list[dict]) -> str:
    parts = []
    for reaction in sorted(reactions, key=reaction_sort_key):
        name = str(reaction.get("name") or "")
        if name:
            parts.append(f"{reaction_label(name)}{int(reaction.get('count') or 0)}")
    return " ".join(parts)


def reaction_detail(reactions: list[dict], names: dict[str, str]) -> str:
    parts = []
    for reaction in sorted(reactions, key=reaction_sort_key):
        name = str(reaction.get("name") or "")
        if not name:
            continue
        label = reaction_label(name)
        people = [names.get(user, user) for user in reaction.get("users") or []]
        parts.append(f"{label}（{', '.join(people)}）" if people else label)
    return " ".join(parts)


def register_reaction_watch(state: dict, messages: list[dict], owner_id: str) -> None:
    if not owner_id:
        return
    entries = state.setdefault("reactions", {})
    now = time.time()
    for message in messages:
        if message.get("user") != owner_id:
            continue
        ts = message.get("ts")
        if not ts or now - float(ts) > REACTION_WINDOW:
            continue
        channel_id = message.get("channel_id", message["channel"])
        key = f"{channel_id}:{ts}"
        signature = message.get("reactions") or ""
        text = (message.get("text") or "")[:MAX_PROMPT_CHARS]
        entry = entries.get(key)
        if entry is None:
            entries[key] = {
                "channel_id": channel_id,
                "channel": message["channel"],
                "kind": message.get("kind", ""),
                "ts": ts,
                "text": text,
                "signature": signature,
            }
            continue
        entry["text"] = text
        if signature:
            entry["signature"] = signature


def poll_reactions(state: dict) -> list[dict]:
    now = time.time()
    entries = {
        key: entry
        for key, entry in (state.get("reactions") or {}).items()
        if now - float(entry["ts"]) <= REACTION_WINDOW
    }
    if len(entries) > MAX_REACTION_WATCH:
        newest = sorted(entries, key=lambda key: float(entries[key]["ts"]))[-MAX_REACTION_WATCH:]
        entries = {key: entries[key] for key in newest}
    payloads: dict[str, list[dict]] = {}
    for key, entry in entries.items():
        try:
            result = api(
                "reactions.get",
                channel=entry["channel_id"],
                timestamp=entry["ts"],
                full="true",
            )
        except Exception as error:
            log(f"reactions.get failed for {entry['channel']}:{entry['ts']}: {error}")
            continue
        if not result.get("ok"):
            log(f"reactions.get failed for {entry['channel']}:{entry['ts']}: {result.get('error')}")
            continue
        payloads[key] = (result.get("message") or {}).get("reactions") or []
    user_ids = {
        user
        for reactions in payloads.values()
        for reaction in reactions
        for user in reaction.get("users") or []
    }
    names = remember_users(user_names(), user_ids) if user_ids else user_names()
    found = []
    for key, reactions in payloads.items():
        entry = entries[key]
        signature = reaction_summary(reactions)
        if signature == (entry.get("signature") or ""):
            continue
        entry["signature"] = signature
        detail = reaction_detail(reactions, names) or "なし"
        excerpt = entry.get("text") or ""
        if len(excerpt) > REACTION_EXCERPT_CHARS:
            excerpt = excerpt[:REACTION_EXCERPT_CHARS] + "…"
        text = f"（元の投稿: {excerpt}）への リアクション: {detail}" if excerpt else f"リアクション: {detail}"
        found.append(
            {
                "channel_id": entry["channel_id"],
                "channel": entry["channel"],
                "kind": entry["kind"],
                "ts": entry["ts"],
                "user": REACTION_USER,
                "text": text,
                "thread": False,
            }
        )
    state["reactions"] = entries
    return found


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
            item = {
                "channel_id": conversation["id"],
                "channel": conversation["label"],
                "kind": conversation["kind"],
                "ts": message["ts"],
                "user": message.get("user") or message.get("bot_id") or "?",
                "text": text,
                "thread": bool(message.get("thread_ts") and message["thread_ts"] != message["ts"]),
            }
            summary = reaction_summary(message.get("reactions") or [])
            if summary:
                item["reactions"] = summary
            found.append(item)
        if messages:
            updated[conversation["id"]] = max(message["ts"] for message in messages)
    found.sort(key=lambda item: float(item["ts"]))
    return found, updated


def post_discord(content: str) -> str:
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
        try:
            return str(json.load(response)["id"])
        except Exception as error:
            log(f"discord post succeeded but the message id was unreadable ({error})")
            return ""


def write_digest_outbox(digest: dict, message_id: str) -> pathlib.Path:
    items = []
    for item in digest["items"]:
        record = {
            "channel": item.get("channel", ""),
            "speaker": item.get("speaker", ""),
            "at": item.get("at", ""),
            "quote": item.get("quote", ""),
        }
        if item.get("read"):
            record["read"] = item["read"]
        items.append(record)
    payload = {
        "version": 1,
        "postedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "discordChannelId": DISCORD_CHANNEL_ID,
        "discordMessageId": message_id,
        "items": items,
    }
    directory = STATE_DIR / "digest-outbox"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{message_id}.json"
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    temporary.chmod(0o600)
    os.replace(temporary, path)
    return path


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


def shorten_quote(text: object, limit: int) -> str:
    lines = [shorten(line, limit) for line in str(text or "").splitlines()]
    joined = "\n".join(line for line in lines if line)
    return joined if len(joined) <= limit else joined[: limit - 1] + "…"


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
        reactions = f" [リアクション: {message['reactions']}]" if message.get("reactions") else ""
        lines.append(f"[{head}]{thread} {stamp} {message['user']}: {body}{reactions}")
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
        quote = shorten_quote(item.get("quote"), 100)
        if not quote:
            continue
        items.append(
            {
                "channel": resolve_label(channel, labels),
                "speaker": shorten(item.get("speaker"), 40),
                "at": shorten(item.get("at"), 16),
                "quote": quote,
                "read": shorten(item.get("read"), 90),
            }
        )
        if len(items) >= MAX_ITEMS:
            break
    other = len(messages) - len(items)
    return {"items": items, "other": max(other, int(digest.get("other") or 0), 0)}


def format_report(digest: dict, total: int) -> str:
    items = digest["items"]
    lines = [f"研究室Slack、新着{total}件。{len(items)}件だけ拾う。"]
    for item in items:
        channel = item.get("channel") or ""
        if is_direct_label(channel):
            place = "DMで" if channel.startswith("DM:") else "グループDMで"
        elif channel:
            place = f"#{channel}で"
        else:
            place = "Slackで"
        speaker = item.get("speaker") or ""
        at = item.get("at") or ""
        if speaker and at:
            subject = f"{speaker}が{at}に"
        elif speaker:
            subject = f"{speaker}が"
        elif at:
            subject = f"{at}に"
        else:
            subject = ""
        quote = " ".join(
            cleaned
            for line in item["quote"].splitlines()
            if (cleaned := re.sub(r"^(?:\s*[>＞])+\s*", "", line).strip())
        )
        paragraph = f"{place}、{subject}「{quote}」と書いている。"
        read = (item.get("read") or "").strip().rstrip("。")
        if read:
            paragraph += f"{read}。"
        lines.append("")
        lines.append(paragraph)
    rest = max(total - len(items), 0)
    if rest:
        lines.append("")
        lines.append(f"残り{rest}件は雑談か連絡済み。")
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


def auth_user_id() -> str:
    result = api("auth.test")
    return str(result.get("user_id") or "")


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

    try:
        owner_id = auth_user_id()
    except Exception as error:
        log(f"auth.test failed: {error}")
        owner_id = ""
    register_reaction_watch(state, found, owner_id)
    reaction_items = poll_reactions(state)

    merged: dict[str, dict] = {}
    for message in pending + found + reaction_items:
        key = f"{message.get('channel_id', message['channel'])}:{message['ts']}"
        if key in merged:
            continue
        if key in reported_set and message.get("user") != REACTION_USER:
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
        state["pending"] = [message for message in messages if message.get("user") != REACTION_USER]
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
            message_id = post_discord(format_report(digest, len(messages)))
            log(f"run: reported {len(digest['items'])} of {len(messages)} messages")
        except Exception as error:
            state["pending"] = [message for message in messages if message.get("user") != REACTION_USER]
            save_state(state)
            log(f"run: discord post failed ({error}); {len(messages)} messages deferred")
            return 1
        if message_id:
            try:
                write_digest_outbox(digest, message_id)
            except Exception as error:
                log(f"run: digest outbox write failed ({error})")
        else:
            log("run: digest outbox skipped (no message id)")
    else:
        log(f"run: {len(messages)} messages, nothing worth reporting")

    state.pop("summarise_failures", None)
    state.pop("summarise_failure_reported", None)
    keys = [
        f"{message.get('channel_id', message['channel'])}:{message['ts']}"
        for message in messages
        if message.get("user") != REACTION_USER
    ]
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
