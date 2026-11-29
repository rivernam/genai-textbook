"""프로젝트 P1/P2의 원고 코드를 네트워크 없이 검증합니다."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '노트북'))
sys.path.insert(0, str(ROOT / 'tools'))

import learn_nb
import llm


@pytest.fixture
def project(monkeypatch):
    def offline_only(*args, **kwargs):
        raise AssertionError("API 호출 없이 준비 코드를 실행할 수 있어야 합니다")

    monkeypatch.setattr(llm, "send", offline_only)
    context = {'llm': llm, 'json': json, 'time': time, 'ThreadPoolExecutor': ThreadPoolExecutor,
               'DATA': ROOT / '노트북' / 'data'}
    exec((ROOT / '교재_템플릿' / '준비_05.py').read_text(), context)
    for chapter, tags in [('05', ['풀이:P1:0']), ('06', ['풀이:P2:0', '풀이:P2:2'])]:
        path = next((ROOT / '원고').glob(f'{chapter}_*'))
        cells = {tag: source for tag, _, source in learn_nb.code_cells(path.read_text())}
        for tag in tags:
            exec(cells[tag], context)
    return SimpleNamespace(**context)


def reply(text, reason='end', input_tokens=50, output_tokens=20):
    return llm.Reply(text=text, input_tokens=input_tokens, output_tokens=output_tokens,
                     stop_reason=reason, model='mock', seconds=0.1)


def test_p1_retry_and_request_arguments(project, monkeypatch):
    monkeypatch.setattr(llm, 'retry_delay', lambda error, attempt: 3.5, raising=False)
    calls, delays = [], []
    busy = llm.CallError('rate_limit', 429, '대기')
    queue = [busy, reply('완료')]

    def send(messages, **options):
        calls.append((messages, options))
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    result = project.answer('질문', send=send, sleep=delays.append)
    assert result['status'] == '완료'
    assert result['cost'] == pytest.approx(0.000015)
    assert calls == [([{'role': 'user', 'content': '질문'}],
                      {'system': project.SYSTEM, 'model': '소형', 'max_tokens': 2000})] * 2
    assert delays == [3.5]


@pytest.mark.parametrize('text, reason', [('', 'end'), ('부분 응답', 'max_tokens'), ('', 'refusal'), ('', 'other')])
def test_p1_needs_review_and_missing_usage(project, text, reason):
    result = project.answer('질문', send=lambda *args, **kwargs: reply(text, reason, None, None))
    assert result['status'] == '확인 필요'
    assert result['cost'] is None
    assert result['model'] == 'mock'


@pytest.mark.parametrize(('text', 'reason', 'expected'), [
    ('`코드 블록`', 'end', '실패'),
    ('{"category":"품질"}', 'end', '실패'),
    ('{"category":"안전","urgent":false,"needs_document":false,"answer":"a"}', 'end', '사람 확인'),
    ('{"category":"문서와 데이터 요청","urgent":false,"needs_document":false,"answer":"a"}', 'end', '사람 확인'),
    ('{"category":"품질","urgent":false,"needs_document":false,"answer":"a"}', 'end', '자동 처리'),
    ('{"category":"품질","urgent":false,"needs_document":false,"answer":"a"}', 'max_tokens', '사람 확인'),
    ('거절', 'refusal', '사람 확인'),
])
def test_p2_checks_status_json_schema_and_business_rules(project, text, reason, expected):
    def send(messages, **options):
        assert options['schema'] == project.ANSWER_SCHEMA
        return reply(text, reason)

    result = project.answer_structured('질문', send=send)
    assert result['status'] == expected
    assert bool(result['reason']) == (expected != '자동 처리')


def test_p2_upsert_resume_and_preserve_row_count(project, tmp_path):
    def respond(question):
        return {'data': {'category': '품질', 'urgent': False}, 'model': 'mock', 'status': '자동 처리',
                'reason': '', 'input_tokens': None, 'output_tokens': None, 'cost': None}

    db = project.open_db(tmp_path / 'p2.db')
    items = project.inquiries[:3]
    try:
        assert project.run_batch(db, [items[0], *items[:2]], '1회', respond=respond)[0] == 2
        db.execute("UPDATE 결과 SET 상태 = '실패' WHERE 번호 = ?", (items[0]['번호'],))
        db.commit()
        assert project.run_batch(db, items, '2회', respond=respond)[0] == 2
        assert project.run_batch(db, items, '3회', respond=respond)[0] == 0
        assert db.execute('SELECT 실행, 요금 FROM 결과 ORDER BY 번호').fetchall() == [
            ('2회', None), ('1회', None), ('2회', None)]
    finally:
        db.close()


@pytest.mark.parametrize(('answer_text', 'expected'), [
    ('규정입니다. [SOP-WB-001#3]', '완료'),
    ('검색한 문서에서 찾지 못했습니다', '완료'),
    ('검색한 문서에서 찾지 못했습니다. 관련 수치는 100입니다.', '확인 필요'),
    ('근거 없는 답 [SOP-WB-999#1]', '확인 필요'),
    ('번호만 SOP-WB-001#3', '확인 필요'),
])
def test_p3_checks_exact_abstention_and_cited_ids(answer_text, expected):
    import re

    path = next((ROOT / '원고').glob('08_*'))
    context = {'re': re, 'is_valid': lambda chunk: chunk['status'] == '유효',
               'RAG_ABSTAIN': '검색한 문서에서 찾지 못했습니다',
               'rag_prompt': lambda question, hits: f"근거: {hits[0]['chunk_id']}\n질문: {question}"}
    source = next(source for tag, _, source in learn_nb.code_cells(path.read_text()) if tag == '풀이:P3:0')
    exec(source, context)

    def search(question, k, where):
        assert question == '기준은 무엇인가요?' and k == 4
        assert where({'status': '유효'}) and not where({'status': '폐기'})
        return [{'chunk_id': 'SOP-WB-001#3'}]

    def respond(prompt):
        assert 'SOP-WB-001#3' in prompt
        return {'answer': answer_text, 'status': '완료', 'reason': 'end'}

    result = context['answer_with_documents']('기준은 무엇인가요?', search=search, respond=respond)
    assert result['status'] == expected
    assert result['hits'] == ['SOP-WB-001#3']
