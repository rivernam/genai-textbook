"""9~12장의 코드 수정(통합 개정에서 옮긴 것)을 API 없이 검사한다.

원고의 예제, 풀이 상자와 준비 코드(교재_템플릿/준비_NN.py)에서 필요한 함수만 꺼내 가짜 입력으로 실행한다.
- 9장: 토큰 수가 없는 응답의 요금, 채점 응답의 형식 검사, 실습 P4의 채점 보류와 요금 미집계
- 10장: 같은 트리플을 여러 번 뽑아도 한 번만 남기는지
- 12장: 값이 모두 0인 블록의 양자화, 학습 방법 이름 검사
"""
import ast
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import learn_nb  # noqa: E402


def manuscript(number):
    return next((ROOT / '원고').glob(f'{number}_*.md'))


def cell(number, tag):
    """원고에서 태그(예: '풀이:P4:0')가 붙은 코드 셀의 코드."""
    path = manuscript(number)
    for found, _, source in learn_nb.code_cells(path.read_text(encoding='utf-8')):
        if found == tag:
            return source
    raise KeyError(tag)


def definitions(source, names, scope, filename='<test>'):
    """source에서 이름이 names인 함수와 대입문만 골라 scope에서 실행한다."""
    body = [node for node in ast.parse(source).body
            if (isinstance(node, ast.FunctionDef) and node.name in names)
            or (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in names)]
    exec(compile(ast.Module(body=body, type_ignores=[]), filename, 'exec'), scope)
    return scope


def setup_code(number):
    return (ROOT / '교재_템플릿' / f'준비_{number}.py').read_text(encoding='utf-8')


# ---------- 9장 ----------

def test_cost_is_none_when_the_server_omits_token_counts():
    scope = definitions(setup_code('09'), {'PRICES', 'cost'}, {})
    assert scope['cost'](SimpleNamespace(input_tokens=None, output_tokens=10), '소형') is None
    assert scope['cost'](SimpleNamespace(input_tokens=10, output_tokens=None), '소형') is None
    assert scope['cost'](SimpleNamespace(input_tokens=1_000_000, output_tokens=0), '소형') == pytest.approx(0.10)


@pytest.mark.parametrize('text, stop, expected', [
    ('{"faithful": true, "correct": false, "reason": "기준 답과 다름"}', 'end',
     {'faithful': True, 'correct': False, 'reason': '기준 답과 다름'}),
    ('{"faithful": true, "correct": false, "reason": "잘림"}', 'max_tokens', None),
    ('{"faithful": true, "correct": ', 'end', None),
    ('{"faithful": "true", "correct": false, "reason": "문자열"}', 'end', None),
    ('{"faithful": true, "correct": false}', 'end', None),
    ('["faithful", "correct"]', 'end', None),
])
def test_parse_verdict_holds_unfinished_or_malformed_judgements(text, stop, expected):
    scope = definitions(setup_code('09'), {'parse_verdict'}, {'json': json})
    assert scope['parse_verdict'](SimpleNamespace(text=text, stop_reason=stop)) == expected


EVAL_IDS = ['E06', 'E13', 'E19', 'E23', 'E31', 'E37', 'E40', 'E41', 'E44', 'E53', 'E55', 'E58']


def p4_scope(results):
    """실습 P4 풀이를 가짜 3단계 결과로 실행할 scope. results: {질문 id: 3단계 결과 dict}"""
    questions = {qid: {'question': qid, 'docs': ['DOC-A'], 'key': ['정답']} for qid in EVAL_IDS}
    questions['E55'] = {'question': 'E55', 'docs': [], 'key': []}
    default = {'status': '완료', 'reason': 'end', 'answer': '정답 [DOC-A#1]', 'hits': ['DOC-A#1'], 'cost': 0.001}
    return {'questions': questions,
            'answer_with_documents': lambda question, k=4: dict(default, **results.get(question, {}))}


def test_p4_holds_unfinished_answers_and_reports_missing_costs():
    scope = p4_scope({
        'E13': {'status': '실패', 'reason': 'timeout', 'answer': '', 'cost': 0.0},           # 호출 실패: 틀린 답으로 세지 않음
        'E23': {'status': '확인 필요', 'reason': 'max_tokens', 'answer': '정답이 잘', 'cost': None},  # 잘림, 토큰 수 없음
        'E31': {'status': '확인 필요', 'reason': '빈 응답', 'answer': ''},                    # 빈 응답: 채점 보류
        'E37': {'status': '확인 필요', 'reason': '근거 없음 문구에 다른 내용을 덧붙임',
                'answer': '검색한 문서에서 찾지 못했습니다. 참고로 175℃입니다.'},            # 생성 실패: 채점함
        'E58': {'status': '확인 필요', 'reason': '출처 없음', 'answer': '정답입니다'},         # 출처만 없음: 채점함
        'E40': {'answer': '모르겠습니다', 'hits': ['DOC-B#2']},               # 못 찾고 틀림
        'E55': {'answer': '검색한 문서에서 찾지 못했습니다', 'reason': '근거 없음'},
    })
    output = io.StringIO()
    with redirect_stdout(output):
        exec(compile(cell('09', '풀이:P4:0'), '풀이 P4', 'exec'), scope)
    rows = scope['evaluate'](EVAL_IDS, 4)
    by_id = {row['id']: row for row in rows}
    assert by_id['E13']['correct'] is None and by_id['E23']['correct'] is None and by_id['E31']['correct'] is None
    assert by_id['E37']['correct'] is False and by_id['E58']['correct'] is True
    assert by_id['E40'] == {'id': 'E40', 'found': False, 'correct': False, 'cost': 0.001}
    assert by_id['E55']['found'] is None and by_id['E55']['correct'] is True
    grouped = scope['cells'](rows)
    assert grouped['채점 보류'] == ['E13', 'E23', 'E31']
    assert grouped['찾고 틀림(생성 실패)'] == ['E37']
    assert grouped['못 찾고 틀림(검색 실패)'] == ['E40']
    assert grouped['답 없음, 맞음'] == ['E55']
    assert sum(len(ids) for ids in grouped.values()) == len(EVAL_IDS)
    printed = output.getvalue()
    assert '요금을 계산하지 못한 요청 1건' in printed and '채점 보류 3건' in printed


def test_p4_exercise_cell_runs_its_print_loop_with_missing_costs():
    """실습 상자의 출력 코드도 cost가 None인 행에서 멈추지 않아야 한다."""
    source = cell('09', '실습:P4:0')
    rows = [{'id': 'E06', 'found': True, 'correct': True, 'cost': None}]
    scope = {}
    tree = ast.parse(source)
    loop = [node for node in tree.body if isinstance(node, ast.For)]
    scope['evaluate'] = lambda qids, k=4: rows
    scope['cells'] = lambda rows: {'찾고 맞음': ['E06']}
    scope['EVAL_IDS'] = ['E06']
    output = io.StringIO()
    with redirect_stdout(output):
        exec(compile(ast.Module(body=loop, type_ignores=[]), '실습 P4', 'exec'), scope)
    assert '요금을 계산하지 못한 요청 1건' in output.getvalue()


# ---------- 10장 ----------

def test_extract_triples_keeps_each_triple_once_and_records_failures():
    class CallError(Exception):
        pass

    replies = {
        'QIR-1': [('QIR-1', '상태', '진행 중'), ('QIR-1', '상태', '진행 중'), ('QIR-1', '제품', 'QX48')],
        'QIR-2': [('QIR-2', '상태', '종결')],
    }

    def extract(doc_id):
        if doc_id == 'QIR-3':
            raise ValueError('종료 이유 max_tokens')
        return list(replies[doc_id])

    scope = definitions(setup_code('10'), {'extract_triples'},
                        {'ThreadPoolExecutor': ThreadPoolExecutor, 'llm': SimpleNamespace(CallError=CallError)})
    scope['extract'] = extract
    triples, failed = scope['extract_triples'](['QIR-1', 'QIR-2', 'QIR-3'])
    assert triples == sorted({*replies['QIR-1'], *replies['QIR-2']})
    assert len(triples) == 3
    assert failed == [('QIR-3', '종료 이유 max_tokens')]


# ---------- 12장 ----------

def test_quantize_leaves_an_all_zero_block_at_zero():
    torch = pytest.importorskip('torch')
    scope = definitions(cell('12', '예제:12-2:0'), {'quantize'}, {'torch': torch})
    weight = torch.cat([torch.zeros(64), torch.linspace(-1, 1, 64)]).reshape(2, 64)
    for bits, block_size in [(8, None), (4, 64), (4, None)]:
        restored = scope['quantize'](weight, bits, block_size)
        assert not torch.isnan(restored).any()
        assert restored.shape == weight.shape
    assert torch.equal(scope['quantize'](torch.zeros(2, 64), 4, 64), torch.zeros(2, 64))
    restored = scope['quantize'](weight, 4, 64)
    assert torch.equal(restored[0], torch.zeros(64))
    assert (restored[1] - weight[1]).abs().max() <= 1 / 7 / 2 + 1e-6      # 반올림 오차는 간격의 절반 이하


def test_training_memory_checks_the_method_name():
    scope = definitions(cell('12', '풀이:12-1:0'), {'training_memory_gb'}, {})
    estimate = scope['training_memory_gb']
    assert estimate(7e9, 'full') == pytest.approx(112.0)
    assert estimate(7e9, 'lora') == pytest.approx(14.56)
    assert estimate(7e9, 'qlora') == pytest.approx(4.06)
    with pytest.raises(ValueError):
        estimate(7e9, 'QLoRA')
