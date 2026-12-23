class FakeDeepSeekClient:
    def __init__(self, chunks=None, balance=None, stream_error=None, balance_error=None):
        self.chunks = chunks or []
        self.balance = balance
        self.stream_error = stream_error
        self.balance_error = balance_error
        self.probes = []  # 记录每次调用的 {"api_key", "payload"}

    async def stream_chat(self, api_key, payload):
        self.probes.append({"api_key": api_key, "payload": payload})
        if self.stream_error:
            raise self.stream_error
        for c in self.chunks:
            yield c

    async def get_balance(self, api_key):
        self.probes.append({"api_key": api_key})
        if self.balance_error:
            raise self.balance_error
        return self.balance
