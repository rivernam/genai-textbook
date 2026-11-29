from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '노트북'))
import llm
from agent_runtime import run_tool_loop


TOOLS = [{'name': 'register', 'input_schema': {'type': 'object',
          'properties': {'item': {'type': 'string', 'minLength': 1}},
          'required': ['item'], 'additionalProperties': False}}]


def reply(reason, *calls, tokens=5):
    return llm.Reply('응답', tokens, 2, reason, 'stub', 0, list(calls))


def run(responses, register=None, **kwargs):
    if register is None:
        register = Mock(return_value='등록 완료')
    return run_tool_loop('질문', system='규칙', tools=TOOLS, functions={'register': register},
                         ask=Mock(side_effect=responses), **kwargs)


@pytest.mark.parametrize(('reason', 'status'), [
    ('end', '완료'), ('max_tokens', '출력 잘림'), ('refusal', '거절'), ('other', '오류'),
    ('tool_use', '오류'),
])
def test_only_normal_stop_is_an_answer(reason, status):
    result = run([reply(reason)])
    assert result['status'] == status
    assert result['answer'] == ('응답' if reason == 'end' else '')
    assert result['steps'] == 1


def test_api_failure_keeps_status_and_discards_error_detail():
    result = run([llm.CallError('timeout', None, 'private details')])
    assert result['status'] == '오류'
    assert result['answer'] == ''
    assert result['error'] == 'timeout'


def test_refused_write_is_returned_to_model_with_call_id():
    register = Mock()
    approval = Mock(return_value=False)
    call = llm.ToolCall('call-1', 'register', {'item': '설비'})
    requests = []

    def ask(messages, **kwargs):
        requests.append(list(messages))
        assert kwargs['system'] == '규칙'
        assert kwargs['tools'] == TOOLS
        return reply('tool_use', call) if len(requests) == 1 else reply('end', tokens=None)

    result = run_tool_loop('질문', system='규칙', tools=TOOLS, functions={'register': register},
                           write_tools={'register'}, approve=approval, ask=ask)
    register.assert_not_called()
    approval.assert_called_once_with(call)
    assert requests[-1][-1]['tool_call_id'] == 'call-1'
    assert requests[-1][-1]['is_error'] is True
    assert result['status'] == '완료'
    assert result['tokens'] is None
    assert result['trace'][0][2] is True


@pytest.mark.parametrize('arguments', [{'item': 3}, {}, {'item': '설비', 'extra': '값'}, {'_파싱_오류': '{'}])
def test_schema_checked_before_approval_or_execution(arguments):
    register = Mock()
    approval = Mock(return_value=True)
    call = llm.ToolCall('call-1', 'register', arguments)
    result = run([reply('tool_use', call), reply('end')], register, write_tools={'register'}, approve=approval)
    register.assert_not_called()
    approval.assert_not_called()
    assert result['trace'] == [('register', arguments, True)]


def test_last_model_step_does_not_execute_any_tool():
    register = Mock()
    call = llm.ToolCall('call-1', 'register', {'item': '설비'})
    result = run([reply('tool_use', call)], register, max_steps=1)
    register.assert_not_called()
    assert result['status'] == '단계 상한'
    assert result['trace'] == []


def test_duplicate_call_id_cannot_execute_twice():
    register = Mock(return_value='등록 완료')
    call = llm.ToolCall('call-1', 'register', {'item': '설비'})
    result = run([reply('tool_use', call), reply('tool_use', call)], register,
                 write_tools={'register'}, approve=lambda call: True)
    register.assert_called_once_with(item='설비')
    assert result['status'] == '오류'


def test_tool_exception_and_authorization_do_not_leak_detail():
    register = Mock(side_effect=RuntimeError('private details'))
    call = llm.ToolCall('call-1', 'register', {'item': '설비'})
    answer = run([reply('tool_use', call), reply('end')], register)
    assert answer['status'] == '완료'
    assert answer['trace'][0][2]
    assert 'private details' not in str(answer)
    register.reset_mock()
    answer = run([reply('tool_use', call), reply('end')], register, authorize=lambda call: False)
    register.assert_not_called()
    assert answer['trace'][0][2]


def test_normal_stop_with_blank_text_has_no_final_answer():
    response = reply('end')
    response.text = '  '
    result = run([response])
    assert result['status'] == '오류'
    assert result['answer'] == ''
