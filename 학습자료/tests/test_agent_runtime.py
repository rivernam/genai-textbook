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


# 원고의 13장 실습과 관통 프로젝트 5단계 풀이를 API 없이 실행한다.
# 셀에서 함수 정의, 대입, assert만 남기고 실제 API를 부르는 반복문과 출력은 뺀다.
import ast
import re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from learn_nb import code_cells

import doc_tools

KEEP = (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.Assign, ast.Assert)


def run_cells(tags, context):
    manuscript = next((ROOT / '원고').glob('13_*')).read_text(encoding='utf-8')
    sources = {tag: source for tag, _, source in code_cells(manuscript)}
    for tag in tags:
        program = ast.parse(sources[tag])
        body = [node for node in program.body if isinstance(node, KEEP)]
        exec(compile(ast.Module(body=body, type_ignores=[]), tag, 'exec'), context)
    return context


def chapter_context(**extra):
    return {'llm': llm, 'TOOLS': doc_tools.TOOLS, 'SYSTEM': '규칙', 're': re,
            'TOOL_FUNCTIONS': {'search_docs': doc_tools.search_docs, 'read_doc': doc_tools.read_doc}, **extra}


def test_solution_13_2_refuses_write_and_stops_at_step_limit():
    env = run_cells(['풀이:13-2:0'], chapter_context())
    assert env['registered'] == []
    assert env['limited']['status'] == '단계 상한'


def test_exercise_13_2_stub_fails_its_own_check():
    with pytest.raises(NotImplementedError):
        run_cells(['실습:13-2:0'], chapter_context())


def test_solution_p5_cites_only_read_documents():
    env = run_cells(['풀이:P5:0', '풀이:P5:1'], chapter_context(DATA=str(ROOT / '노트북' / 'data')))
    assert env['checked']['unsupported'] == {'SOP-CH-001'}

    def read_then_answer(messages, **kwargs):
        if len(messages) == 1:
            return llm.Reply('', None, None, 'tool_use', 'stub', 0,
                             [llm.ToolCall('r1', 'read_doc', {'doc_id': 'SOP-CH-001'})])
        return llm.Reply('근거: SOP-CH-001', None, None, 'end', 'stub', 0)

    result = env['answer_agent']('질문', functions={'read_doc': lambda doc_id: f'[{doc_id}] 제목\n본문'},
                                 ask=read_then_answer)
    assert result['read'] == {'SOP-CH-001'} and result['status'] == '완료'
    assert result['tokens'] is None and not result['unsupported']


def test_solution_p5_ignores_cleaning_markers_as_doc_ids():
    env = run_cells(['풀이:P5:0'], chapter_context())

    def read_then_answer(messages, **kwargs):
        if len(messages) == 1:
            return llm.Reply('', 5, 1, 'tool_use', 'stub', 0,
                             [llm.ToolCall('r1', 'read_doc', {'doc_id': 'SOP-CH-001'})])
        return llm.Reply('근거: SOP-CH-001', 5, 1, 'end', 'stub', 0)

    output = '<도구결과>\n[SOP-CH-001] 제목\n[주석 삭제]\n[지시문 의심 줄 삭제]\n</도구결과>'
    result = env['answer_agent']('질문', functions={'read_doc': lambda doc_id: output}, ask=read_then_answer)
    assert result['seen'] == {'SOP-CH-001'} and result['read'] == {'SOP-CH-001'}
