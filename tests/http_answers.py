import httpx


class AnsweringTransport(httpx.MockTransport):
    """Transport that answers the requests with the given responses or exceptions, in order, and records them"""

    def __init__(self, *answers: httpx.Response | Exception):
        super().__init__(self._answer)
        self.sent_requests: list[httpx.Request] = []
        self._remaining_answers = iter(answers)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.sent_requests.append(request)
        answer = next(self._remaining_answers)
        if isinstance(answer, Exception):
            raise answer
        return answer
