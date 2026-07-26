"""Minimal stand-in for the Gmail API client.

Mirrors the shape the watcher uses: svc.users().messages().list(...).execute()
and .get(...).execute(), including nextPageToken paging.
"""


class _Request:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class _Messages:
    def __init__(self, fake):
        self.fake = fake

    def list(self, *, userId, q, maxResults, pageToken=None):
        self.fake.list_calls += 1
        start = int(pageToken or 0)
        page = self.fake.msgs[start:start + maxResults]
        result = {"messages": [{"id": m["id"]} for m in page]}
        if start + maxResults < len(self.fake.msgs):
            result["nextPageToken"] = str(start + maxResults)
        return _Request(result)

    def get(self, *, userId, id, format, metadataHeaders):
        self.fake.get_calls += 1
        msg = next(m for m in self.fake.msgs if m["id"] == id)
        return _Request(msg["full"])


class FakeGmail:
    def __init__(self, msgs):
        self.msgs = msgs
        self.list_calls = 0
        self.get_calls = 0

    def users(self):
        return self

    def messages(self):
        return _Messages(self)


def message(msg_id, *, sender="Client <c@example.com>", subject="Hello",
            snippet="body text", headers=None):
    """One fake message. `headers=[]` simulates a payload with no headers."""
    if headers is None:
        headers = [{"name": "From", "value": sender},
                   {"name": "Subject", "value": subject}]
    return {"id": msg_id,
            "full": {"payload": {"headers": headers}, "snippet": snippet}}
