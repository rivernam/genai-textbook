"""3~4장의 결정적 실습 조건을 토크나이저/API 없이 검증한다."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import learn_nb  # noqa: E402


def exercise(chapter, tag):
    path = next((ROOT / '원고').glob(f'{chapter:02d}_*.md'))
    return next(code for cell_tag, _, code in learn_nb.code_cells(path.read_text(encoding='utf-8'))
                if cell_tag == tag)


class TokenizerStub:
    def apply_chat_template(self, messages, **options):
        text = ''.join(message['content'] for message in messages)
        return list(text) if options.get('tokenize') else text

    def encode(self, text):
        return list(text)


def test_history_trim_reports_impossible_budget():
    namespace = {'tokenizer': TokenizerStub()}
    source = exercise(3, '풀이:3-1:0').split("\nhistory = ")[0]
    exec(source, namespace)
    messages = [{'role': 'system', 'content': '규칙'},
                {'role': 'user', 'content': '과거 질문'},
                {'role': 'assistant', 'content': '과거 답변'},
                {'role': 'user', 'content': '새 질문'}]
    trim = namespace['trim_history']
    count = namespace['count']
    assert trim(messages, count(messages)) == messages
    assert trim(messages, 6) == [messages[0], messages[-1]]
    with pytest.raises(ValueError):
        trim(messages, 5)
    assert len(messages) == 4


def test_prompt_comparison_uses_same_input(monkeypatch):
    monkeypatch.chdir(ROOT / '노트북')
    calls = []

    def ask(prompt, **options):
        calls.append(prompt)
        return SimpleNamespace(text='Q41: 설비 이상', stop_reason='end')

    namespace = {'DATA': 'data', 'llm': SimpleNamespace(ask=ask)}
    exec((ROOT / '교재_템플릿' / '준비_04.py').read_text(encoding='utf-8'), namespace)
    exec(exercise(4, '풀이:4-1:0'), namespace)
    baseline, revised = calls
    assert baseline.endswith(namespace['numbered'](namespace['hard']))
    assert revised.endswith(namespace['numbered'](namespace['hard']))
    assert '판정 기준' not in baseline
    assert '판정 기준' in revised


def test_chain_rejects_missing_evidence_before_second_stage(monkeypatch):
    monkeypatch.chdir(ROOT / '노트북')
    calls = []

    def ask(prompt, **options):
        calls.append(prompt)
        return SimpleNamespace(text='Q41: 설비 이상', stop_reason='end')

    namespace = {'DATA': 'data', 'llm': SimpleNamespace(ask=ask),
                 'my_prompt': '문의의 판정 기준'}
    exec((ROOT / '교재_템플릿' / '준비_04.py').read_text(encoding='utf-8'), namespace)
    with pytest.raises(ValueError, match='1단계'):
        exec(exercise(4, '풀이:4-2:0'), namespace)
    assert len(calls) == 2
    assert calls[0].count('번호:') == 1


@pytest.mark.parametrize('stop_reason', ['max_tokens', 'refusal', 'other'])
def test_chain_does_not_use_nonfinal_responses(monkeypatch, stop_reason):
    monkeypatch.chdir(ROOT / '노트북')
    calls = []

    def ask(prompt, **options):
        calls.append(prompt)
        return SimpleNamespace(text='Q41: 설비 이상', stop_reason=stop_reason)

    namespace = {'DATA': 'data', 'llm': SimpleNamespace(ask=ask), 'my_prompt': '분류 기준'}
    exec((ROOT / '교재_템플릿' / '준비_04.py').read_text(encoding='utf-8'), namespace)
    with pytest.raises(ValueError, match=stop_reason):
        exec(exercise(4, '풀이:4-2:0'), namespace)
    assert len(calls) == 1


def test_chain_rejects_duplicate_response_even_if_all_ids_are_present(monkeypatch):
    monkeypatch.chdir(ROOT / '노트북')
    responses = iter(['Q41: 설비 이상', ''])
    calls = []

    def ask(prompt, **options):
        calls.append(prompt)
        reply = next(responses)
        if not reply:
            rows = '\n'.join(f"{item['번호']}: {item['라벨']}" for item in namespace['hard'])
            reply = rows + '\nQ41: 안전'
        return SimpleNamespace(text=reply, stop_reason='end')

    namespace = {'DATA': 'data', 'llm': SimpleNamespace(ask=ask), 'my_prompt': '분류 기준'}
    exec((ROOT / '교재_템플릿' / '준비_04.py').read_text(encoding='utf-8'), namespace)
    with pytest.raises(ValueError, match='중복'):
        exec(exercise(4, '풀이:4-2:0'), namespace)
    assert len(calls) == 2
