"""3~4장 실습 코드의 정확성 조건을 토크나이저와 API 없이 검사한다(codex 개정판의 테스트를 이 판의 코드에 맞춰 옮김)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import learn_nb  # noqa: E402

SETUP_04 = (ROOT / '교재_템플릿' / '준비_04.py').read_text(encoding='utf-8')


def cell(chapter, tag):
    path = next((ROOT / '원고').glob(f'{chapter:02d}_*.md'))
    return next(code for cell_tag, _, code in learn_nb.code_cells(path.read_text(encoding='utf-8'))
                if cell_tag == tag)


class TokenizerStub:
    """글자 하나를 토큰 하나로 세고, 답 차례 표시는 글자 '>' 하나로 붙인다."""

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=False):
        assert not tokenize
        return ''.join(message['content'] for message in messages) + ('>' if add_generation_prompt else '')

    def encode(self, text):
        return list(text)


# 실습 3-1

def trim_functions():
    namespace = {'tokenizer': TokenizerStub()}
    exec(cell(3, '풀이:3-1:0').split('\nhistory = ')[0], namespace)
    return namespace['count'], namespace['trim_history']


def test_count_includes_generation_prompt():
    count, _ = trim_functions()
    assert count([{'role': 'user', 'content': '질문'}]) == 3   # 두 글자 + 답 차례 표시


def test_trim_history_keeps_longest_recent_suffix():
    count, trim = trim_functions()
    messages = [{'role': 'system', 'content': '규칙'},
                {'role': 'user', 'content': '과거 질문'},
                {'role': 'assistant', 'content': '과거 답변'},
                {'role': 'user', 'content': '새 질문'}]
    assert trim(messages, count(messages)) == messages
    assert trim(messages, count([messages[0], messages[-1]])) == [messages[0], messages[-1]]
    assert len(messages) == 4   # 입력 목록은 바꾸지 않는다


def test_trim_history_raises_when_required_messages_exceed_limit():
    count, trim = trim_functions()
    messages = [{'role': 'system', 'content': '규칙'}, {'role': 'user', 'content': '새 질문'}]
    with pytest.raises(ValueError):
        trim(messages, count(messages) - 1)


# 실습 4-1, 4-2

def run_cell(monkeypatch, tag, replies, **extra):
    """준비 셀과 실습 4-1 풀이의 변수를 만든 뒤 tag 셀을 실행하고, 보낸 프롬프트 목록을 돌려준다."""
    monkeypatch.chdir(ROOT / '노트북')
    calls = []
    replies = iter([('Q41: 설비 이상', 'end')] + list(replies))   # 첫 응답은 실습 4-1 풀이가 받는다

    def ask(prompt, **options):
        calls.append(prompt)
        text, stop_reason = next(replies)
        return SimpleNamespace(text=text if isinstance(text, str) else text(namespace),
                               stop_reason=stop_reason)

    namespace = {'DATA': 'data', 'llm': SimpleNamespace(ask=ask), **extra}
    exec(SETUP_04, namespace)
    exec(cell(4, '풀이:4-1:0'), namespace)
    calls.clear()
    exec(cell(4, tag), namespace)
    return calls, namespace


def all_labels(namespace, extra=''):
    return '\n'.join(f"{item['번호']}: {item['라벨']}" for item in namespace['hard']) + extra


def test_parse_labels_can_reject_duplicates():
    namespace = {'DATA': str(ROOT / '노트북' / 'data')}
    exec(SETUP_04, namespace)
    assert namespace['parse_labels']('Q41: 안전\nQ41: 품질') == {'Q41': '품질'}
    with pytest.raises(ValueError, match='Q41'):
        namespace['parse_labels']('Q41: 안전\nQ41: 품질', reject_duplicates=True)


def test_exercise_4_1_prompt_has_task_format_criteria_and_all_items(monkeypatch):
    calls, namespace = run_cell(monkeypatch, '풀이:4-1:0', [('Q41: 설비 이상', 'end')])
    prompt, = calls
    assert prompt.startswith(namespace['task'] + namespace['label_format'] + namespace['my_criteria'])
    assert prompt.endswith(namespace['numbered'](namespace['hard']))


def test_chain_once_prompt_has_single_format_instruction(monkeypatch):
    calls, namespace = run_cell(monkeypatch, '풀이:4-2:0', [
        (lambda ns: '\n'.join(f"{item['번호']}: {item['라벨']} / 아니오" for item in ns['hard']), 'end'),
        (all_labels, 'end'),
        (lambda ns: '\n'.join(f"{item['번호']}: 아니오" for item in ns['hard']), 'end')])
    once, step1, step2 = calls
    assert namespace['label_format'] not in once            # 형식 지시가 둘이 되지 않는다
    assert '번호: 라벨 / 예 또는 아니오' in once
    assert step1.startswith(namespace['task'] + namespace['label_format'] + namespace['my_criteria'])
    assert all(item['번호'] in step2 for item in namespace['hard'])


@pytest.mark.parametrize('step1_reply', [
    'Q41: 설비 이상',                                         # 번호가 빠짐
    lambda ns: all_labels(ns).replace(': 안전', ': 기타', 1),   # 허용 목록 밖의 라벨
])
def test_chain_stops_before_second_stage_when_step1_fails_check(monkeypatch, step1_reply):
    with pytest.raises(ValueError, match='1단계'):
        run_cell(monkeypatch, '풀이:4-2:0', [('Q41: 안전 / 예', 'end'), (step1_reply, 'end')])


def test_chain_rejects_duplicate_numbers_in_step1(monkeypatch):
    with pytest.raises(ValueError, match='두 번'):
        run_cell(monkeypatch, '풀이:4-2:0',
                 [('Q41: 안전 / 예', 'end'), (lambda ns: all_labels(ns, '\nQ41: 안전'), 'end')])


@pytest.mark.parametrize('stop_reason', ['max_tokens', 'refusal', 'other'])
def test_chain_does_not_use_unfinished_responses(monkeypatch, stop_reason):
    with pytest.raises(ValueError, match=stop_reason):
        run_cell(monkeypatch, '풀이:4-2:0', [('Q41: 안전 / 예', stop_reason)])
