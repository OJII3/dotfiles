#!/usr/bin/env python3
"""Offline tests for slack-watch.py (no Slack or Discord traffic).

Run with: python3 modules/home/ai/slack-watch/slack-watch_test.py
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib
import tempfile
import time
import unittest
from unittest import mock

SCRIPT = pathlib.Path(__file__).with_name("slack-watch.py")


def load_slack_watch():
    spec = importlib.util.spec_from_file_location("slack_watch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeSlack:
    """Stand-in for the Slack web API: one list page per entry, opaque cursors."""

    def __init__(
        self,
        pages,
        users=None,
        history=None,
        bots=(),
        system_users=(),
        owner="UOWNER",
        reactions=None,
        failing_reactions=(),
    ):
        self.pages = pages
        self.users = users or {}
        self.history = history or {}
        self.bots = set(bots)
        self.system_users = set(system_users)
        self.owner = owner
        self.reactions = reactions or {}
        self.failing_reactions = set(failing_reactions)
        self.calls = []

    def __call__(self, path: str, **params):
        self.calls.append((path, params))
        if path == "conversations.list":
            cursor = params.get("cursor") or ""
            index = int(cursor.split("-")[1]) if cursor else 0
            page = self.pages[index] if index < len(self.pages) else []
            next_cursor = f"page-{index + 1}" if index + 1 < len(self.pages) else ""
            return {"ok": True, "channels": list(page), "response_metadata": {"next_cursor": next_cursor}}
        if path == "users.info":
            user = str(params.get("user"))
            image = (
                "https://a.slack-edge.com/80588/img/avatars/slack_system_user/slack_logo_mark.svg"
                if user in self.system_users
                else "https://avatars.slack-edge.com/example.png"
            )
            return {
                "ok": True,
                "user": {
                    "is_bot": user in self.bots,
                    "profile": {"display_name": self.users.get(user, user), "image_48": image},
                },
            }
        if path == "conversations.history":
            channel = str(params.get("channel"))
            return {"ok": True, "messages": list(self.history.get(channel, []))}
        if path == "auth.test":
            return {"ok": True, "user_id": self.owner, "user": "owner"}
        if path == "reactions.get":
            key = (str(params.get("channel")), str(params.get("timestamp")))
            if key in self.failing_reactions:
                raise RuntimeError("reactions.get failed")
            return {"ok": True, "message": {"reactions": list(self.reactions.get(key, []))}}
        raise AssertionError(f"unexpected slack api call: {path}")

    def paths(self) -> list[str]:
        return [path for path, _ in self.calls]


class FakeDiscordResponse:
    def __init__(self, body, status=200):
        self.status = status
        self._body = body

    def read(self, *args):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class SlackWatchTest(unittest.TestCase):
    def setUp(self):
        self.module = load_slack_watch()
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.module.STATE_DIR = root
        self.module.STATE = root / "state.json"
        self.module.CHANNELS = root / "channels.json"
        self.module.USERS = root / "users.json"
        self.module.LOG = root / "watch.log"

    def tearDown(self):
        self.tmp.cleanup()

    # -------------------------------------------------- finding conversations

    def test_follows_cursor_to_reach_direct_messages(self):
        fake = FakeSlack(
            [
                [{"id": "C1", "name": "general23", "is_member": True}],
                [{"id": "G1", "name": "mpdm-a--b-1", "is_mpim": True}],
                [{"id": "D1", "user": "U1", "is_im": True}],
            ],
            users={"U1": "Kirari Goto"},
        )
        self.module.api = fake

        conversations = self.module.conversation_list()

        self.assertEqual([item["id"] for item in conversations], ["C1", "G1", "D1"])
        self.assertEqual(
            conversations[0],
            {
                "id": "C1",
                "label": "general23",
                "kind": "channel",
                "member": True,
                "private": False,
                "archived": False,
            },
        )
        self.assertEqual(
            conversations[1],
            {"id": "G1", "label": "グループDM:mpdm-a--b-1", "kind": "dm", "member": True},
        )
        self.assertEqual(
            conversations[2],
            {"id": "D1", "label": "DM:Kirari Goto", "kind": "dm", "member": True},
        )
        self.assertEqual(fake.paths().count("conversations.list"), 3)

    def test_app_dms_are_not_treated_as_people_to_watch(self):
        # Slackbot / Slack never report is_bot, Drive does, so all paths are covered.
        fake = FakeSlack(
            [
                [],
                [],
                [
                    {"id": "DSLACKBOT", "user": "USLACKBOT", "is_im": True},
                    {"id": "DSLACK", "user": "USLACK", "is_im": True},
                    {"id": "DDRIVE", "user": "UDRIVE", "is_im": True},
                    {"id": "DOTHERAPP", "user": "UOTHERAPP", "is_im": True},
                ],
            ],
            users={
                "USLACKBOT": "Slackbot",
                "USLACK": "Slack",
                "UDRIVE": "Google Drive",
                "UOTHERAPP": "Some App",
            },
            bots={"UDRIVE"},
            system_users={"USLACK", "UOTHERAPP"},
        )
        self.module.api = fake

        self.assertEqual(self.module.conversation_list(), [])

    def test_ignored_channels_are_not_watched(self):
        fake = FakeSlack(
            [
                [
                    {"id": "C27ABC", "name": "27_abc", "is_member": True},
                    {"id": "C1", "name": "general23", "is_member": True},
                ],
                [],
                [{"id": "D1", "user": "U1", "is_im": True}],
            ],
            users={"U1": "Kirari Goto"},
        )
        self.module.api = fake

        conversations = self.module.conversation_list()

        self.assertEqual([item["id"] for item in conversations], ["C1", "D1"])
        self.assertEqual(conversations[0]["label"], "general23")

    def test_b3_26_channel_is_not_watched(self):
        fake = FakeSlack(
            [
                [
                    {"id": "CB3", "name": "b3_26", "is_member": True},
                    {"id": "C1", "name": "general23", "is_member": True},
                ],
            ],
        )
        self.module.api = fake

        conversations = self.module.conversation_list()

        self.assertEqual([item["id"] for item in conversations], ["C1"])
        self.assertEqual(conversations[0]["label"], "general23")

    def test_broken_conversations_list_surfaces_the_error(self):
        def failing(path, **params):
            return {"ok": False, "error": "invalid_auth"}

        self.module.api = failing
        with self.assertRaises(self.module.SlackError):
            self.module.conversation_list()

    def test_cache_without_direct_messages_is_rebuilt(self):
        # Cache written by the previous version: a bare list of channels.
        self.module.CHANNELS.write_text(
            json.dumps([{"id": "C1", "label": "general23", "kind": "channel"}])
        )
        fake = FakeSlack(
            [
                [{"id": "C1", "name": "general23", "is_member": False}],
                [],
                [{"id": "D1", "user": "U1", "is_im": True}],
            ],
            users={"U1": "Kirari Goto"},
        )
        self.module.api = fake

        conversations = {item["id"]: item for item in self.module.conversation_list()}

        self.assertEqual(set(conversations), {"C1", "D1"})
        self.assertEqual(conversations["D1"]["label"], "DM:Kirari Goto")
        self.assertEqual(json.loads(self.module.CHANNELS.read_text())["version"], self.module.CACHE_VERSION)
        self.assertEqual(fake.paths().count("users.info"), 1)

        fake.pages[0] = [
            {"id": "C1", "name": "general23", "is_member": True},
            {"id": "C2", "name": "new-channel", "is_member": False},
        ]
        fake.calls.clear()
        refreshed = {item["id"]: item for item in self.module.conversation_list()}

        self.assertEqual(set(refreshed), {"C1", "C2", "D1"})
        self.assertTrue(refreshed["C1"]["member"])
        self.assertFalse(refreshed["C2"]["member"])
        self.assertEqual(refreshed["D1"]["label"], "DM:Kirari Goto")
        self.assertNotIn("users.info", fake.paths())
        self.assertIn("conversations.list", fake.paths())

    # ------------------------------------------------------------- collecting

    def conversation(self, channel_id="D1", label="DM:Kirari Goto", kind="dm"):
        return {"id": channel_id, "label": label, "kind": kind}

    def test_first_sight_of_a_direct_message_backfills_the_last_day(self):
        fresh = f"{time.time() - 600:.6f}"
        stale = f"{time.time() - 3 * 86400:.6f}"
        fake = FakeSlack(
            [],
            history={
                "D1": [
                    {"ts": fresh, "user": "U1", "text": "輪講は15時からです"},
                    {"ts": stale, "user": "U1", "text": "古い連絡"},
                ]
            },
        )
        self.module.api = fake

        found, cursors = self.module.collect([self.conversation()], {})

        self.assertEqual([message["text"] for message in found], ["輪講は15時からです"])
        self.assertEqual(found[0]["channel"], "DM:Kirari Goto")
        self.assertEqual(found[0]["kind"], "dm")
        self.assertEqual(cursors["D1"], fresh)

    def test_known_conversation_keeps_its_cursor(self):
        old = f"{time.time() - 3600:.6f}"
        fake = FakeSlack([], history={"D1": [{"ts": f"{time.time() - 60:.6f}", "text": "新着"}]})
        self.module.api = fake

        _, cursors = self.module.collect([self.conversation()], {"D1": old})

        self.assertEqual(fake.calls[-1][1], {"channel": "D1", "oldest": old, "limit": "50", "inclusive": "false"})
        self.assertNotEqual(cursors["D1"], old)

    def test_preview_window_is_shared_by_every_conversation(self):
        fake = FakeSlack([], history={"D1": []})
        self.module.api = fake

        _, cursors = self.module.collect([self.conversation()], {}, oldest="1700000000.000000")

        self.assertEqual(cursors, {})
        self.assertEqual(fake.calls[-1][1]["oldest"], "1700000000.000000")

    # ---------------------------------------------------------------- reports

    def test_digest_labels_a_direct_message_without_a_channel_hash(self):
        messages = [
            {
                "channel_id": "D1",
                "channel": "DM:Kirari Goto",
                "kind": "dm",
                "ts": "1700000000.000100",
                "user": "Kirari Goto",
                "text": "資料を送りました。確認してください。",
                "thread": False,
            }
        ]
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "DM:Kirari Goto",
                        "speaker": "Kirari Goto",
                        "at": "11/15 06:13",
                        "quote": "資料を送りました。確認してください。",
                        "read": "送った資料の確認を求めている",
                    }
                ],
                "other": 0,
            }
        )

        digest = self.module.build_digest(messages)
        report = self.module.format_report(digest, len(messages))

        self.assertEqual(digest["items"][0]["channel"], "DM:Kirari Goto")
        self.assertNotIn("action", digest["items"][0])
        self.assertIn("DMで、Kirari Gotoが11/15 06:13に", report)
        self.assertNotIn("#DM:", report)

    def message(self, **overrides):
        message = {
            "channel_id": "C1",
            "channel": "lab",
            "kind": "channel",
            "ts": "1700000000.000100",
            "user": "藤波 香織",
            "text": "明日の集合は9時です。遅れないでください。",
            "thread": False,
        }
        message.update(overrides)
        return message

    def test_report_shows_speaker_verbatim_quote_and_what_the_sender_wants(self):
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "lab",
                        "speaker": "藤波 香織",
                        "at": "11/15 06:13",
                        "quote": "明日の集合は9時です。\n遅れないでください。",
                        "read": "明日9時に集合してほしい",
                    }
                ],
                "other": 0,
            }
        )

        digest = self.module.build_digest([self.message()])
        report = self.module.format_report(digest, 1)

        self.assertNotIn("action", digest["items"][0])
        self.assertEqual(
            report,
            "\n".join(
                [
                    "研究室Slack、新着1件。1件だけ拾う。",
                    "",
                    "#labで、藤波 香織が11/15 06:13に「明日の集合は9時です。 遅れないでください。」と書いている。明日9時に集合してほしい。",
                ]
            ),
        )
        self.assertNotIn("■", report)
        self.assertNotIn("対応:", report)
        for line in report.splitlines():
            self.assertFalse(line.startswith(">"))

    def test_report_flattens_nested_quote_markers(self):
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "lab",
                        "speaker": "藤波 香織",
                        "at": "11/15 06:13",
                        "quote": "> 元の連絡\n>> さらに引用\n> > 三重引用\n＞ 全角引用",
                        "read": "内容の確認を求めている",
                    }
                ],
                "other": 0,
            }
        )

        report = self.module.format_report(self.module.build_digest([self.message()]), 1)

        self.assertNotIn(">", report)
        self.assertNotIn("＞", report)
        self.assertIn(
            "「元の連絡 さらに引用 三重引用 全角引用」と書いている。内容の確認を求めている。",
            report,
        )

    def test_report_without_a_read_line_ends_after_the_quote(self):
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "lab",
                        "speaker": "藤波 香織",
                        "at": "11/15 06:13",
                        "quote": "明日の集合は9時です。",
                    }
                ],
                "other": 0,
            }
        )

        report = self.module.format_report(self.module.build_digest([self.message()]), 1)

        self.assertEqual(
            report.splitlines()[-1],
            "#labで、藤波 香織が11/15 06:13に「明日の集合は9時です。」と書いている。",
        )

    def test_digest_keeps_at_most_three_items(self):
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "lab",
                        "speaker": "藤波 香織",
                        "at": "11/15 06:13",
                        "quote": f"{index}件目の連絡",
                        "read": "確認を求めている",
                    }
                    for index in range(4)
                ],
                "other": 0,
            }
        )

        digest = self.module.build_digest([self.message()])

        self.assertEqual(len(digest["items"]), 3)
        self.assertEqual([item["quote"] for item in digest["items"]], ["0件目の連絡", "1件目の連絡", "2件目の連絡"])

    def test_prompt_marks_direct_messages_and_keeps_them_in_scope(self):
        captured = {}

        def ask_llm(system, user):
            captured["system"] = system
            captured["user"] = user
            return json.dumps({"items": [], "other": 0})

        self.module.ask_llm = ask_llm
        self.module.build_digest(
            [
                {
                    "channel_id": "D1",
                    "channel": "DM:Kirari Goto",
                    "kind": "dm",
                    "ts": "1700000000.000100",
                    "user": "Kirari Goto",
                    "text": "明日の集合は9時です",
                    "thread": False,
                }
            ]
        )

        self.assertIn("[DM:Kirari Goto]", captured["user"])
        self.assertIn("DM:名前", captured["system"])

    # --------------------------------------------------------------- reactions

    def test_collect_attaches_a_compact_reaction_summary(self):
        now = time.time()
        fake = FakeSlack(
            [],
            history={
                "C1": [
                    {
                        "ts": f"{now - 120:.6f}",
                        "user": "U1",
                        "text": "資料を確認してください",
                        "reactions": [
                            {"name": "eyes", "count": 1, "users": ["U2"]},
                            {"name": "white_check_mark", "count": 2, "users": ["U2", "U3"]},
                        ],
                    },
                    {"ts": f"{now - 60:.6f}", "user": "U1", "text": "反応なし"},
                ]
            },
        )
        self.module.api = fake

        found, _ = self.module.collect(
            [{"id": "C1", "label": "lab", "kind": "channel"}],
            {"C1": f"{now - 3600:.6f}"},
        )

        self.assertEqual(found[0]["reactions"], "✅2 👀1")
        self.assertNotIn("reactions", found[1])

    def test_reaction_summary_uses_glyphs_and_falls_back_to_codes(self):
        reactions = [
            {"name": "white_check_mark", "count": 2},
            {"name": "unknown_thing", "count": 1},
        ]

        self.assertEqual(self.module.reaction_summary(reactions), "✅2 :unknown_thing:1")
        self.assertEqual(self.module.reaction_detail(reactions, {}), "✅ :unknown_thing:")

    def test_prompt_shows_reactions_after_the_body(self):
        captured = {}

        def ask_llm(system, user):
            captured["system"] = system
            captured["user"] = user
            return json.dumps({"items": [], "other": 0})

        self.module.ask_llm = ask_llm
        self.module.build_digest(
            [
                {
                    "channel_id": "C1",
                    "channel": "lab",
                    "kind": "channel",
                    "ts": "1700000000.000100",
                    "user": "U1",
                    "text": "資料を確認してください",
                    "thread": False,
                    "reactions": "✅2 👀1",
                }
            ]
        )

        self.assertIn("資料を確認してください [リアクション: ✅2 👀1]", captured["user"])
        self.assertIn("自分の投稿へのリアクション", captured["system"])

    def test_run_registers_the_owners_own_posts(self):
        now = time.time()
        ts = f"{now - 60:.6f}"
        fake = FakeSlack(
            [[{"id": "C1", "name": "lab"}]],
            history={
                "C1": [
                    {"ts": ts, "user": "UOWNER", "text": "締切は明日"},
                    {"ts": f"{now - 30:.6f}", "user": "U2", "text": "了解"},
                ]
            },
        )
        self.module.api = fake
        self.module.ask_llm = lambda system, user: json.dumps({"items": [], "other": 0})

        self.assertEqual(self.module.cmd_run(), 0)

        state = json.loads(self.module.STATE.read_text())
        self.assertEqual(list(state["reactions"]), [f"C1:{ts}"])
        self.assertEqual(
            state["reactions"][f"C1:{ts}"],
            {
                "channel_id": "C1",
                "channel": "lab",
                "kind": "channel",
                "ts": ts,
                "text": "締切は明日",
                "signature": "",
            },
        )

    def test_changed_reaction_signature_is_reported_once(self):
        now = time.time()
        ts = f"{now - 60:.6f}"
        key = f"C1:{ts}"
        self.module.save_state(
            {
                "cursors": {"C1": f"{now:.6f}"},
                "reactions": {
                    key: {
                        "channel_id": "C1",
                        "channel": "lab",
                        "kind": "channel",
                        "ts": ts,
                        "text": "資料を確認してください",
                        "signature": "",
                    }
                },
            }
        )
        fake = FakeSlack(
            [[{"id": "C1", "name": "lab"}]],
            users={"U2": "藤波 香織"},
            history={"C1": []},
            reactions={("C1", ts): [{"name": "white_check_mark", "count": 1, "users": ["U2"]}]},
        )
        self.module.api = fake
        prompts = []

        def ask_llm(system, user):
            prompts.append(user)
            return json.dumps({"items": [], "other": 0})

        self.module.ask_llm = ask_llm

        self.assertEqual(self.module.cmd_run(), 0)
        self.assertEqual(len(prompts), 1)
        self.assertIn("（元の投稿: 資料を確認してください）への リアクション: ✅（藤波 香織）", prompts[0])
        state = json.loads(self.module.STATE.read_text())
        self.assertEqual(state["reactions"][key]["signature"], "✅1")
        self.assertNotIn(key, state["reported"])

        self.assertEqual(self.module.cmd_run(), 0)
        self.assertEqual(len(prompts), 1)

    def test_reaction_watch_drops_entries_outside_the_window(self):
        now = time.time()
        fresh = f"{now - 60:.6f}"
        stale = f"{now - self.module.REACTION_WINDOW - 60:.6f}"
        state = {
            "reactions": {
                f"C1:{fresh}": {
                    "channel_id": "C1",
                    "channel": "lab",
                    "kind": "channel",
                    "ts": fresh,
                    "text": "新しい投稿",
                    "signature": "",
                },
                f"C1:{stale}": {
                    "channel_id": "C1",
                    "channel": "lab",
                    "kind": "channel",
                    "ts": stale,
                    "text": "古い投稿",
                    "signature": "",
                },
            }
        }
        fake = FakeSlack([], reactions={("C1", fresh): []})
        self.module.api = fake

        self.assertEqual(self.module.poll_reactions(state), [])

        self.assertEqual(list(state["reactions"]), [f"C1:{fresh}"])
        self.assertEqual(fake.paths(), ["reactions.get"])
        self.assertEqual(fake.calls[0][1], {"channel": "C1", "timestamp": fresh, "full": "true"})

    def test_reaction_watch_tracks_a_three_day_old_post_but_not_an_eight_day_old_one(self):
        now = time.time()
        three_days = f"{now - 3 * 86400:.6f}"
        eight_days = f"{now - 8 * 86400:.6f}"
        state = {
            "reactions": {
                f"C1:{three_days}": {
                    "channel_id": "C1",
                    "channel": "lab",
                    "kind": "channel",
                    "ts": three_days,
                    "text": "3日前の投稿",
                    "signature": "",
                },
                f"C1:{eight_days}": {
                    "channel_id": "C1",
                    "channel": "lab",
                    "kind": "channel",
                    "ts": eight_days,
                    "text": "8日前の投稿",
                    "signature": "",
                },
            }
        }
        fake = FakeSlack([], reactions={("C1", three_days): []})
        self.module.api = fake

        self.assertEqual(self.module.poll_reactions(state), [])

        self.assertEqual(list(state["reactions"]), [f"C1:{three_days}"])
        self.assertEqual(fake.paths(), ["reactions.get"])
        self.assertEqual(fake.calls[0][1]["timestamp"], three_days)

    def test_reaction_watch_keeps_only_the_newest_entries(self):
        now = time.time()
        entries = {
            f"C{index}": {
                "channel_id": f"C{index}",
                "channel": "lab",
                "kind": "channel",
                "ts": f"{now - 1000 + index:.6f}",
                "text": "投稿",
                "signature": "",
            }
            for index in range(self.module.MAX_REACTION_WATCH + 1)
        }
        state = {"reactions": entries}
        self.module.api = FakeSlack([])

        self.module.poll_reactions(state)

        self.assertEqual(len(state["reactions"]), self.module.MAX_REACTION_WATCH)
        self.assertNotIn("C0", state["reactions"])

    def test_failing_reactions_get_does_not_kill_the_run(self):
        now = time.time()
        ts = f"{now - 60:.6f}"
        key = f"C1:{ts}"
        self.module.save_state(
            {
                "cursors": {"C1": f"{now:.6f}"},
                "reactions": {
                    key: {
                        "channel_id": "C1",
                        "channel": "lab",
                        "kind": "channel",
                        "ts": ts,
                        "text": "資料を確認してください",
                        "signature": "",
                    }
                },
            }
        )
        fake = FakeSlack(
            [[{"id": "C1", "name": "lab"}]],
            history={"C1": []},
            failing_reactions={("C1", ts)},
        )
        self.module.api = fake
        self.module.ask_llm = lambda system, user: json.dumps({"items": [], "other": 0})

        self.assertEqual(self.module.cmd_run(), 0)

        state = json.loads(self.module.STATE.read_text())
        self.assertIn(key, state["reactions"])
        self.assertIn("reactions.get failed", self.module.LOG.read_text())

    # ----------------------------------------------------------- digest outbox

    def run_a_posted_digest(self):
        now = time.time()
        fake = FakeSlack(
            [[{"id": "C1", "name": "lab"}]],
            users={"U2": "藤波 香織"},
            history={
                "C1": [
                    {
                        "ts": f"{now - 60:.6f}",
                        "user": "U2",
                        "text": "明日の集合は9時です。",
                    }
                ]
            },
        )
        self.module.api = fake
        self.module.ask_llm = lambda system, user: json.dumps(
            {
                "items": [
                    {
                        "channel": "lab",
                        "speaker": "藤波 香織",
                        "at": "11/15 06:13",
                        "quote": "明日の集合は9時です。",
                        "read": "明日9時に集合するよう連絡している",
                    }
                ],
                "other": 0,
            }
        )

    def test_run_writes_the_digest_record_with_the_posted_message_id(self):
        self.run_a_posted_digest()
        self.module.post_discord = lambda content: "123456789012345678"

        self.assertEqual(self.module.cmd_run(), 0)

        path = self.module.STATE_DIR / "digest-outbox" / "123456789012345678.json"
        self.assertTrue(path.exists())
        record = json.loads(path.read_text())
        self.assertEqual(record["version"], 1)
        self.assertEqual(record["discordChannelId"], self.module.DISCORD_CHANNEL_ID)
        self.assertEqual(record["discordMessageId"], "123456789012345678")
        self.assertEqual(
            record["items"],
            [
                {
                    "channel": "lab",
                    "speaker": "藤波 香織",
                    "at": "11/15 06:13",
                    "quote": "明日の集合は9時です。",
                    "read": "明日9時に集合するよう連絡している",
                }
            ],
        )
        self.assertIsInstance(
            datetime.datetime.fromisoformat(record["postedAt"]), datetime.datetime
        )
        self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_digest_outbox_failure_keeps_the_run_and_does_not_repost(self):
        self.run_a_posted_digest()
        posts = []

        def post_discord(content):
            posts.append(content)
            return "123456789012345678"

        self.module.post_discord = post_discord
        (self.module.STATE_DIR / "digest-outbox").write_text("not a directory")

        self.assertEqual(self.module.cmd_run(), 0)

        self.assertEqual(len(posts), 1)
        self.assertIn("digest outbox write failed", self.module.LOG.read_text())
        state = json.loads(self.module.STATE.read_text())
        self.assertTrue(state["cursors"]["C1"])
        self.assertEqual(len(state["reported"]), 1)

    def test_post_discord_returns_the_message_id(self):
        self.module.env_value = lambda name: "test-token"
        requests = []

        def urlopen(request, timeout=None):
            requests.append(request)
            return FakeDiscordResponse(b'{"id": "123456789012345678"}')

        with mock.patch("urllib.request.urlopen", urlopen):
            message_id = self.module.post_discord("hello")

        self.assertEqual(message_id, "123456789012345678")
        self.assertEqual(
            requests[0].full_url,
            f"https://discord.com/api/v10/channels/{self.module.DISCORD_CHANNEL_ID}/messages",
        )

    def test_post_discord_without_a_readable_id_returns_empty(self):
        self.module.env_value = lambda name: "test-token"

        for body in (b"", b"{}", b"not json"):
            with self.subTest(body=body):
                with mock.patch(
                    "urllib.request.urlopen", lambda request, timeout=None: FakeDiscordResponse(body)
                ):
                    self.assertEqual(self.module.post_discord("hello"), "")

        self.assertIn("message id was unreadable", self.module.LOG.read_text())

    def test_run_without_a_message_id_keeps_the_run_and_writes_no_outbox(self):
        self.run_a_posted_digest()
        posts = []

        def post_discord(content):
            posts.append(content)
            return ""

        self.module.post_discord = post_discord

        self.assertEqual(self.module.cmd_run(), 0)

        self.assertEqual(len(posts), 1)
        self.assertFalse((self.module.STATE_DIR / "digest-outbox").exists())
        self.assertIn("digest outbox skipped (no message id)", self.module.LOG.read_text())
        state = json.loads(self.module.STATE.read_text())
        self.assertTrue(state["cursors"]["C1"])
        self.assertEqual(len(state["reported"]), 1)


if __name__ == "__main__":
    unittest.main()
