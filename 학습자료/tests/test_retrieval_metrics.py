"""9장 검색 평가에서 문서 포함과 근거 포함을 구분한다."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '노트북'))
import corpus


def test_document_metrics_score_partial_and_full_retrieval_separately():
    gold = ['A', 'B']
    ranking = ['irrelevant', 'A', 'A', 'B']
    assert corpus.document_metrics(ranking, gold, 2) == {
        'recall': 0.5, 'hit': True, 'all_documents': False, 'reciprocal_rank': 0.5,
    }
    assert corpus.document_metrics(ranking, gold, 3) == {
        'recall': 1.0, 'hit': True, 'all_documents': True, 'reciprocal_rank': 0.5,
    }


def test_document_metrics_keep_answerless_questions_out_of_means():
    assert corpus.document_metrics(['A'], [], 1) is None
    assert corpus.document_metrics([], ['A'], 1) == {
        'recall': 0, 'hit': False, 'all_documents': False, 'reciprocal_rank': 0,
    }
    with pytest.raises(ValueError):
        corpus.document_metrics(['A'], ['A'], 0)


def test_delivered_evidence_checks_exact_document_and_need_all():
    item = {'docs': ['A', 'B'], 'need_all': True, 'evidence': [
        {'doc': 'A', 'text': '400W, 60초'}, {'doc': 'B', 'text': '4시간 안에'}]}
    chunks = [{'doc_id': 'A', 'text': '조건 400W,\n 60초'},
              {'doc_id': 'B', 'text': '본문에 근거가 없음'},
              {'doc_id': 'C', 'text': '4시간 안에'}]
    assert corpus.evidence_in_context(item, chunks) is False
    chunks[1]['text'] = '세정 후 4시간 안에 작업'
    assert corpus.evidence_in_context(item, chunks) is True
    assert corpus.evidence_in_context(dict(item, need_all=False), chunks[:1]) is True
    assert corpus.evidence_in_context(dict(item, docs=[], evidence=[]), chunks) is None
    assert corpus.evidence_in_context(dict(item, evidence=[]), chunks) is None


def test_project_diagnoses_partial_retrieval_and_missing_usage():
    import ast
    import re

    path = next((Path(__file__).resolve().parents[1] / '원고').glob('09_*.md'))
    project = path.read_text(encoding='utf-8').split(':::실습 P4', 1)[1]
    solution = project.split(':::풀이', 1)[1]
    code = re.search(r'```python\n(.*?)\n```', solution, re.S).group(1)
    functions = [node for node in ast.parse(code).body if isinstance(node, ast.FunctionDef)]
    question = {'question': 'example', 'docs': ['A', 'B'], 'need_all': True, 'key': ['yes'],
                'evidence': [{'doc': 'A', 'text': 'one'}, {'doc': 'B', 'text': 'two'}]}
    chunk = {'chunk_id': 'A#1', 'doc_id': 'A', 'text': 'one'}
    response = {'hits': ['A#1'], 'answer': 'yes', 'status': '완료', 'cost': None}
    scope = {'corpus': corpus, 'questions': {'Q': question}, 'chunks_by_id': {'A#1': chunk},
             'answer_with_documents': lambda *args, **kwargs: response}
    setup = path.parents[1] / '교재_템플릿' / '준비_09.py'
    functions += [node for node in ast.parse(setup.read_text(encoding='utf-8')).body
                  if isinstance(node, ast.FunctionDef) and node.name == 'assess_answer']
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), scope)
    [row] = scope['evaluate'](['Q'], 4)
    assert row['doc_recall'] == 0.5 and row['all_documents'] is False
    assert row['evidence'] is False and row['correct'] is True and row['cost'] is None
    assert scope['cells']([row])['근거 부족, 맞음'] == ['Q']


def test_keyword_score_and_rank_fusion_match_manual_calculations():
    import math

    search = corpus.KeywordIndex(['alpha', 'beta', 'gamma'])
    assert search.scores('alpha') == pytest.approx([math.log(2.5 / 1.5), 0, 0])
    assert corpus.rrf([['A', 'C', 'B'], ['B', 'A']]) == ['A', 'B', 'C']
