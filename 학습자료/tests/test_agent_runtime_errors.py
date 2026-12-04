"""run_tool_loop의 오류 처리: API 오류에도 앞 단계의 토큰을 지키고, ValueError의 메시지만 모델에 돌려준다."""
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '노트북'))
import llm  # noqa: E402
from agent_runtime import run_tool_loop  # noqa: E402

TOOLS = [{'name': 'read', 'input_schema': {'type': 'object', 'properties': {'doc_id': {'type': 'string'}},
                                           'required': ['doc_id']}}]


def tool_reply(call_id):
    return llm.Reply(text='', input_tokens=10, output_tokens=2, stop_reason='tool_use', model='stub', seconds=0,
                     tool_calls=[llm.ToolCall(call_id, 'read', {'doc_id': 'X-1'})])


def run(function, responses):
    results = []
    loop = run_tool_loop('질문', system='규칙', tools=TOOLS, functions={'read': function},
                         ask=Mock(side_effect=responses),
                         on_tool_result=lambda call, output, failed: results.append((output, failed)))
    return loop, results


def test_api_error_keeps_tokens_counted_so_far():
    loop, _ = run(Mock(return_value='본문'), [tool_reply('call_1'), llm.CallError('timeout', None, '상세')])
    assert loop['status'] == '오류' and loop['error'] == 'timeout'
    assert loop['tokens'] == 12


def test_value_error_message_reaches_the_model_but_other_exceptions_do_not():
    def read(doc_id):
        raise ValueError('search_docs 결과에 나온 번호만 쓸 수 있습니다')

    def broken(doc_id):
        raise OSError('/srv/내부/경로 없음')

    end = llm.Reply('답', 1, 1, 'end', 'stub', 0, [])
    _, results = run(read, [tool_reply('call_1'), end])
    assert results == [('search_docs 결과에 나온 번호만 쓸 수 있습니다', True)]
    _, results = run(broken, [tool_reply('call_1'), end])
    assert '/srv' not in results[0][0] and results[0][1] is True
