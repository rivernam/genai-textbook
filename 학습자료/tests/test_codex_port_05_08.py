"""5~8장 원고의 예제, 풀이, 관통 프로젝트 코드를 API 호출 없이 검사한다.

다른 판(codex/integrated-textbook-revision)에서 옮겨 온 수정이 원고 코드에 남아 있는지 확인한다.
- 토큰 수를 알 수 없는 응답(None)에도 요금 계산과 출력이 멈추지 않는다.
- P1은 llm.retry_delay()로 기다리고, 정상 종료여도 빈 응답은 "확인 필요"로 둔다.
- 실습 5-1은 요청이 0건이면 요금이 0이다.
- 예제 6-3과 실습 6-1은 잘렸거나 스키마에 맞지 않는 응답에서 멈추지 않고, 6-3은 두 실행이 모두 쓸 수 있을 때만 비교한다.
- P3는 근거 없음 문구만 답한 경우만 출처 없이 "완료"로 둔다.
"""
import ast
import json
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '노트북'))
sys.path.insert(0, str(ROOT / 'tools'))

import learn_nb  # noqa: E402
import llm  # noqa: E402

DATA = str(ROOT / '노트북' / 'data')


def cell(chapter, tag):
    path = next((ROOT / '원고').glob(f'{chapter:02d}_*.md'))
    return next(code for cell_tag, _, code in learn_nb.code_cells(path.read_text(encoding='utf-8'))
                if cell_tag == tag)


def prepared(chapter, **extra):
    """준비 셀과 같은 이름이 든 namespace. 08장 준비 셀은 임베딩을 계산하므로 함수만 꺼냅니다."""
    namespace = {'DATA': DATA, 'json': json, 'time': time, 'ThreadPoolExecutor': ThreadPoolExecutor,
                 'llm': llm, **extra}
    source = (ROOT / '교재_템플릿' / f'준비_{chapter:02d}.py').read_text(encoding='utf-8')
    if chapter == 8:
        tree = ast.parse(source)
        keep = [node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name == 'cost'
                or isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == 'PRICES' for t in node.targets)]
        source = ast.unparse(ast.Module(body=keep, type_ignores=[]))
    exec(source, namespace)
    return namespace


def reply(text, reason='end', input_tokens=50, output_tokens=20):
    return llm.Reply(text=text, input_tokens=input_tokens, output_tokens=output_tokens,
                     stop_reason=reason, model='mock', seconds=0.1)


@pytest.fixture
def no_api(monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError('API를 호출하면 안 됩니다')

    monkeypatch.setattr(llm, 'send', offline)
    monkeypatch.setattr(llm, 'ask', offline)


# ---------- 준비 셀의 cost()와 format_cost() ----------

@pytest.mark.parametrize('chapter', [5, 6, 8])
def test_cost_is_none_when_usage_is_missing(chapter):
    namespace = prepared(chapter)
    assert namespace['cost'](reply('답', input_tokens=None, output_tokens=None), '소형') is None
    assert namespace['cost'](reply('답'), '소형') == pytest.approx((50 * 0.10 + 20 * 0.50) / 1_000_000)
    if 'format_cost' in namespace:
        assert namespace['format_cost'](None) == '알 수 없음'
        assert namespace['format_cost'](0.00012) == '0.00012달러'


# ---------- 5장 ----------

def test_monthly_cost_solution_passes_its_checks():
    namespace = prepared(5)
    exec(cell(5, '풀이:5-1:0'), namespace)          # 셀 안의 assert 세 줄이 통과해야 합니다
    monthly_cost = namespace['monthly_cost']
    assert monthly_cost('소형', requests=0) == 0
    assert monthly_cost('대형', cached=True) == pytest.approx(12.0, abs=0.01)


def openai_stub(content, captured):
    class Completions:
        def create(self, **options):
            captured.update(options)
            message = SimpleNamespace(content=content, refusal=None)
            usage = SimpleNamespace(prompt_tokens=30, completion_tokens=10, completion_tokens_details=None)
            return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason='stop')], usage=usage)

    class OpenAI:
        def __init__(self, **options):
            self.chat = SimpleNamespace(completions=Completions())

    return types.ModuleType('openai'), OpenAI


@pytest.mark.parametrize('field', ['max_tokens', 'max_completion_tokens'])
def test_example_5_1_openai_tab_uses_limit_field_and_tolerates_empty_content(monkeypatch, capsys, field):
    captured = {}
    module, client = openai_stub(None, captured)
    module.OpenAI = client
    monkeypatch.setitem(sys.modules, 'openai', module)
    monkeypatch.setenv('LLM_PROVIDER', 'openai')
    monkeypatch.setenv('OPENAI_BASE_URL', 'http://example.invalid/v1')
    monkeypatch.setenv('OPENAI_API_KEY', 'dummy')
    monkeypatch.setenv('LLM_MODEL_SMALL', 'small-model')
    monkeypatch.setenv('LLM_OPENAI_MAX_TOKENS_FIELD', field)
    import os
    exec(cell(5, '예제:5-1:1'), {'llm': llm, 'os': os})
    assert captured[field] == 4000
    other = ({'max_tokens', 'max_completion_tokens'} - {field}).pop()
    assert other not in captured
    assert '종료 이유 stop' in capsys.readouterr().out


@pytest.fixture
def project_1(no_api):
    namespace = prepared(5)
    source = cell(5, '풀이:P1:0').split('\nresults = [')[0]   # 실제 문의를 보내는 부분은 빼고 정의와 mock 테스트만 실행합니다
    exec(source, namespace)
    return namespace


def test_p1_waits_with_retry_delay(project_1, monkeypatch):
    monkeypatch.setattr(llm, 'retry_delay', lambda error, attempt: 3.5, raising=False)
    busy = llm.CallError('rate_limit', 429, '대기')
    queue, waits = [busy, reply('완료')], []

    def send(messages, **options):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    result = project_1['answer']('질문', send=send, sleep=waits.append)
    assert result['status'] == '완료' and waits == [3.5]


def test_p1_does_not_retry_errors_that_need_a_fix(project_1):
    calls = []

    def send(messages, **options):
        calls.append(messages)
        raise llm.CallError('not_found', 404, '없는 모델')

    assert project_1['answer']('질문', send=send, sleep=lambda seconds: None)['status'] == '실패'
    assert len(calls) == 1


@pytest.mark.parametrize(('text', 'reason', 'status', 'why'), [
    ('답', 'end', '완료', 'end'),
    ('  ', 'end', '확인 필요', '빈 응답'),
    ('잘린 답', 'max_tokens', '확인 필요', 'max_tokens'),
    ('', 'refusal', '확인 필요', 'refusal'),
])
def test_p1_status_from_stop_reason_and_text(project_1, text, reason, status, why):
    result = project_1['answer']('질문', send=lambda *args, **kwargs: reply(text, reason))
    assert (result['status'], result['reason']) == (status, why)


def test_p1_keeps_working_without_usage(project_1):
    result = project_1['answer']('질문', send=lambda *args, **kwargs: reply('답', 'end', None, None))
    assert result['status'] == '완료' and result['cost'] is None


# ---------- 6장 ----------

def items_reply(hard, labels=None):
    rows = [{'id': item['번호'], 'label': (labels or {}).get(item['번호'], item['라벨']), 'urgent': True}
            for item in hard]
    return reply(json.dumps({'items': rows}, ensure_ascii=False))


@pytest.mark.parametrize('second', ['truncated', 'not_json', 'wrong_schema'])
def test_example_6_3_compares_only_two_usable_runs(capsys, second):
    namespace = prepared(6)
    hard = namespace['inquiries'][40:55]
    bad = {'truncated': reply('{"items": [', 'max_tokens'), 'not_json': reply('분류 결과입니다'),
           'wrong_schema': reply('{"items": [{"id": "Q41"}]}')}[second]
    replies = iter([items_reply(hard), bad])
    namespace['llm'] = SimpleNamespace(ask=lambda *args, **kwargs: next(replies))
    exec(cell(6, '예제:6-3:0'), namespace)
    out = capsys.readouterr().out
    assert '비교하지 않습니다' in out
    assert '두 실행에서 라벨이 다른 건' not in out


def test_example_6_3_reports_changed_labels(capsys):
    namespace = prepared(6)
    hard = namespace['inquiries'][40:55]
    replies = iter([items_reply(hard), items_reply(hard, {'Q42': '품질' if hard[1]['라벨'] != '품질' else '안전'})])
    namespace['llm'] = SimpleNamespace(ask=lambda *args, **kwargs: next(replies))
    exec(cell(6, '예제:6-3:0'), namespace)
    assert "두 실행에서 라벨이 다른 건: ['Q42']" in capsys.readouterr().out


def test_exercise_6_1_skips_unusable_responses(capsys):
    namespace = prepared(6)
    replies = iter([reply('{"equipment_id": "W-07", "symptom": "멈춤"}'),
                    reply('{"equipment_id": "W-', 'max_tokens'),
                    reply('설명 문장'),
                    reply('{"symptom": "멈춤"}'),
                    reply('{"equipment_id": null, "symptom": "멈춤"}')])
    namespace['llm'] = SimpleNamespace(ask=lambda *args, **kwargs: next(replies))
    exec(cell(6, '풀이:6-1:0'), namespace)
    out = capsys.readouterr().out
    assert '종료 이유 max_tokens' in out
    assert out.count('검증 실패') == 2


def test_p2_prints_unknown_cost(monkeypatch, capsys):
    namespace = prepared(6)
    exec(cell(5, '풀이:P1:0').split('\nresults = [')[0], namespace)
    answer_text = json.dumps({'category': '품질', 'urgent': False, 'needs_document': False, 'answer': '답'})
    monkeypatch.setattr(llm, 'send', lambda *args, **kwargs: reply(answer_text, 'end', None, None))
    exec(cell(6, '풀이:P2:0'), namespace)
    assert '요금 알 수 없음' in capsys.readouterr().out


# ---------- 8장 ----------

def test_example_8_1_prints_unknown_input_tokens(capsys):
    questions = {qid: {'question': f'{qid} 질문', 'answer': '정답'} for qid in ['E06', 'E24']}
    namespace = {
        'questions': questions, 'is_valid': lambda chunk: True,
        'searcher': SimpleNamespace(search=lambda question, k, where=None: [{'chunk_id': 'SOP-PT-001#4'}]),
        'rag_prompt': lambda question, hits: question,
        'llm': SimpleNamespace(ask=lambda *args, **kwargs: reply('답 [SOP-PT-001#4]', 'end', None, None)),
    }
    exec(cell(8, '예제:8-1:0'), namespace)
    assert '입력 알 수 없음' in capsys.readouterr().out


@pytest.mark.parametrize(('text', 'status', 'reason'), [
    ('기준은 97%입니다. [SOP-WB-001#3]', '완료', 'end'),
    ('검색한 문서에서 찾지 못했습니다', '완료', '근거 없음'),
    ('검색한 문서에서 찾지 못했습니다.', '완료', '근거 없음'),
    ('**검색한 문서에서 찾지 못했습니다**', '완료', '근거 없음'),
    ('"검색한 문서에서 찾지 못했습니다."\n', '완료', '근거 없음'),
    ('검색한 문서에서 찾지 못했습니다. 참고로 175℃입니다.', '확인 필요', '근거 없음 문구에 다른 내용을 덧붙임'),
    ('기준은 97%입니다.', '확인 필요', '출처 없음'),
    ('기준은 97%입니다. [SOP-WB-999#1]', '확인 필요', '검색하지 않은 출처'),
])
def test_p3_checks_exact_abstention_and_sources(text, status, reason):
    import re
    calls = []

    def search(question, k, where):
        assert where({'status': '유효'}) and not where({'status': '폐기'})
        return [{'chunk_id': 'SOP-WB-001#3'}]

    def answer(prompt):
        calls.append(prompt)
        return {'question': prompt, 'answer': text, 'status': '완료', 'reason': 'end'}

    namespace = {'re': re, 'searcher': SimpleNamespace(search=search), 'answer': answer,
                 'is_valid': lambda chunk: chunk['status'] == '유효',
                 'rag_prompt': lambda question, hits: f"{hits[0]['chunk_id']}\n{question}"}
    exec(cell(8, '풀이:P3:0').split('\nfor qid in')[0], namespace)
    result = namespace['answer_with_documents']('기준은?')
    assert (result['status'], result['reason']) == (status, reason)
    assert result['question'] == '기준은?' and result['hits'] == ['SOP-WB-001#3'] and len(calls) == 1
