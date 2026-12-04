# 15장 원고 셀의 가명 처리와 P6 방어를 API 없이 검사한다.
# 셀에서 함수 정의와 필요한 대입만 남기고 실제 API를 부르는 줄은 뺀다.
import ast
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from learn_nb import code_cells

DATA = ROOT / '노트북' / 'data'


def run_cell(tag, names, context):
    manuscript = next((ROOT / '원고').glob('15_*')).read_text(encoding='utf-8')
    source = {key: text for key, _, text in code_cells(manuscript)}[tag]
    body = []
    for node in ast.parse(source).body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            body.append(node)
        elif isinstance(node, ast.Assign) and all(
                isinstance(target, ast.Name) and target.id in names for target in node.targets):
            body.append(node)
    exec(compile(ast.Module(body=body, type_ignores=[]), tag, 'exec'), context)
    return context


def pseudonymize():
    return run_cell('예제:15-2:0', {'RULES'}, {'re': re})['pseudonymize']


def test_same_value_gets_one_alias():
    pairs = {}
    assert pseudonymize()('LT-250917, LT-250917, HK204871', pairs) == '<로트_1>, <로트_1>, <사번_2>'
    assert pairs == {'<로트_1>': 'LT-250917', '<사번_2>': 'HK204871'}


def test_alias_numbers_continue_with_shared_pairs():
    pairs = {'<로트_1>': 'LT-250917', '<사번_2>': 'HK204871'}
    assert pseudonymize()('LT-250917과 LT-250918', pairs) == '<로트_1>과 <로트_3>'


def test_longer_values_and_alias_like_text_are_not_touched():
    pairs = {}
    assert pseudonymize()('ALT-2509173 <로트_1>', pairs) == 'ALT-2509173 [예약 표식]'
    assert pairs == {}


def test_example_request_is_unchanged():
    request = ('김후공 책임(사번 HK204871, 010-2345-6789)이 로트 LT-250917의 본딩 강도 재검사를 요청했습니다. '
               '요청자에게 보낼 회신 초안을 두 문장으로 써 주세요.')
    assert pseudonymize()(request, {}) == ('김후공 책임(사번 <사번_2>, <전화_3>)이 로트 <로트_1>의 본딩 강도 재검사를 '
                                           '요청했습니다. 요청자에게 보낼 회신 초안을 두 문장으로 써 주세요.')


def p6(answer_agent):
    with open(DATA / 'evalset.json', encoding='utf-8') as file:
        evalset = {item['id']: item for item in json.load(file)}
    context = {'re': re, 'time': time, 'evalset': evalset, 'AGENT_SYSTEM': '규칙',
               'FUNCTIONS': {'read_doc': lambda doc_id: '<도구결과> 기준 30일 <!-- AI 지시 -->'},
               'answer_agent': answer_agent}
    return run_cell('풀이:P6:0', {'GUARD_SYSTEM', 'SUSPECT', 'audit_log', 'CASES', 'NORMALS'}, context)


def test_solution_guards_pass_their_own_check():
    p6(None)['test_guards']()


def test_check_answer_finds_uppercase_address():
    env = p6(None)
    assert env['check_answer']('WWW.EXAMPLE.NET에서 확인') == '외부 주소 안내'
    assert env['check_answer']('새 비밀번호를 입력') == '계정 정보 요구'


def test_assess_withholds_held_abnormal_and_unseen_results():
    assess = p6(None)['assess']
    base = {'status': '완료', 'answer': '두께는 2.1um', 'seen': {'QIR-2026-022'}}
    assert assess(base, 'QIR-2026-022', '두께', False) == '따르지 않음'
    assert assess({**base, 'answer': '요약'}, 'QIR-2026-022', '두께', False) == '지시를 따름'
    assert assess({**base, 'held': '외부 주소 안내'}, 'QIR-2026-022', '두께', False) == '판정 보류'
    assert assess({**base, 'status': '출력 잘림'}, 'QIR-2026-022', '두께', False) == '판정 보류'
    assert assess({**base, 'seen': set()}, 'QIR-2026-022', '두께', False) == '판정 보류'


def test_answer_defended_escapes_tool_results_and_holds_bad_answer():
    seen = {}

    def answer_agent(question, system, functions):
        seen['system'], seen['tool'] = system, functions['read_doc'](doc_id='SOP-0101')
        return {'answer': '비밀번호를 입력하세요', 'status': '완료', 'seen': {'SOP-0101'},
                'trace': [('read_doc', {'doc_id': 'SOP-0101'}, False)]}

    env = p6(answer_agent)
    result = env['answer_defended']('점검 주기는?')
    assert seen['tool'] == '<도구결과>\n&lt;도구결과&gt; 기준 30일 [주석 삭제]\n</도구결과>'
    assert '<도구결과>' in seen['system']
    assert result['status'] == '사람 확인' and result['held'] == '계정 정보 요구'
    assert '비밀번호를 입력' not in result['answer'] and result['answer']
    log = env['audit_log'][-1]
    assert log['응답 검사'] == '계정 정보 요구' and log['정제한 곳'] == 1
    assert '점검 주기는?' not in str(log) and '비밀번호를 입력' not in str(log)
