import asyncio

import pytest

from atlas.comms.email_adapter import Email
from atlas.comms.email_watcher import EmailWatcher
from atlas.executors.approvals import ApprovalQueue


class FakeAdapter:
    def __init__(self):
        self.sent = []
        self._drafts = {}

    def fetch_unread_from(self, sender_filter):
        return [
            Email(
                id="1",
                sender="afs140330@utdallas.edu",
                subject="Onboarding",
                body=(
                    "Welcome!\nYour first task will be a local installation "
                    "of stream diffusion.\nSee you Tuesday."
                ),
            )
        ]

    def create_draft(self, to, subject, body):
        self._drafts["d1"] = (to, subject, body)
        return "d1"

    def send(self, draft_id):
        self.sent.append(draft_id)


@pytest.mark.asyncio
async def test_action_item_extraction():
    watcher = EmailWatcher(FakeAdapter(), ApprovalQueue(), ["utdallas.edu"])
    items = watcher.poll()
    assert any("stream diffusion" in i.text.lower() for i in items)


@pytest.mark.asyncio
async def test_email_never_sent_without_approval():
    adapter = FakeAdapter()
    queue = ApprovalQueue()
    watcher = EmailWatcher(adapter, queue, ["utdallas.edu"])

    async def deny():
        await asyncio.sleep(0.05)
        queue.resolve(queue.pending()[0].id, approved=False)

    asyncio.get_event_loop().create_task(deny())
    result = await watcher.send_reply("prof@utd.edu", "Re: Task", "On it.")
    assert "HELD" in result and adapter.sent == []


@pytest.mark.asyncio
async def test_email_sent_after_human_approval():
    adapter = FakeAdapter()
    queue = ApprovalQueue()
    watcher = EmailWatcher(adapter, queue, ["utdallas.edu"])

    async def approve():
        await asyncio.sleep(0.05)
        queue.resolve(queue.pending()[0].id, approved=True)

    asyncio.get_event_loop().create_task(approve())
    result = await watcher.send_reply("prof@utd.edu", "Re: Task", "On it.")
    assert "SENT" in result and adapter.sent == ["d1"]


class _MultiAdapter:
    """Returns a different inbox per watched contact."""

    def __init__(self, inboxes):
        self._inboxes = inboxes
        self.asked = []

    def fetch_unread_from(self, sender_filter):
        self.asked.append(sender_filter)
        return self._inboxes.get(sender_filter, [])


def _mail(mail_id, body, sender="prof@utdallas.edu"):
    return Email(id=mail_id, sender=sender, subject="s", body=body)


def test_poll_asks_every_watched_contact_and_merges_results():
    adapter = _MultiAdapter(
        {
            "a.edu": [_mail("1", "Please review the onboarding document")],
            "b.edu": [_mail("2", "The deadline is next Friday afternoon")],
        }
    )
    watcher = EmailWatcher(adapter, ApprovalQueue(), ["a.edu", "b.edu", "c.edu"])
    items = watcher.poll()
    assert adapter.asked == ["a.edu", "b.edu", "c.edu"]
    assert {i.email_id for i in items} == {"1", "2"}


def test_poll_with_no_contacts_returns_nothing():
    watcher = EmailWatcher(_MultiAdapter({}), ApprovalQueue(), [])
    assert watcher.poll() == []


def test_short_lines_and_plain_chatter_are_not_action_items():
    body = "Please\nThanks again for your time yesterday\nbuild it\n"
    watcher = EmailWatcher(_MultiAdapter({"a.edu": [_mail("1", body)]}), ApprovalQueue(), ["a.edu"])
    # "Please" and "build it" carry a hint but are 15 characters or fewer;
    # the middle line is long enough but has no hint.
    assert watcher.poll() == []


def test_action_item_keeps_sender_and_trims_the_line():
    mail = _mail("7", "   Please install the toolkit before Monday   ", sender="ta@utdallas.edu")
    watcher = EmailWatcher(_MultiAdapter({"a.edu": [mail]}), ApprovalQueue(), ["a.edu"])
    (item,) = watcher.poll()
    assert item.sender == "ta@utdallas.edu"
    assert item.text == "Please install the toolkit before Monday"
