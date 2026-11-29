import ast
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / '노트북'))
from learn_nb import code_cells


def load_functions(tag, names, **context):
    manuscript = next((ROOT / '원고').glob('15_*')).read_text(encoding='utf-8')
    source = next(source for observed, _, source in code_cells(manuscript) if observed == tag)
    program = ast.parse(source)
    retained = []
    for statement in program.body:
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            retained.append(statement)
        if isinstance(statement, ast.FunctionDef) and statement.name in names:
            retained.append(statement)
        if isinstance(statement, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in names for target in statement.targets
        ):
            retained.append(statement)
    exec(compile(ast.Module(body=retained, type_ignores=[]), str(ROOT / '원고'), 'exec'), context)
    return context


def test_pseudonyms_are_consistent_across_texts_within_one_request():
    env = load_functions('예제:15-2:0', {'RULES', 'pseudonymize'}, re=re)
    pairs = {}
    mask = env['pseudonymize']
    assert mask('LT-250917, LT-250917, HK204871', pairs) == '<로트_1>, <로트_1>, <사번_2>'
    assert mask('LT-250917과 LT-250918', pairs) == '<로트_1>과 <로트_3>'
    assert mask('ALT-2509173 <로트_1>', {}) == 'ALT-2509173 [예약 표식]'


def test_project_guard_separates_output_hold_from_model_evaluation():
    env = load_functions('풀이:P6:0', {'clean', 'check_answer', 'SUSPECT', 'assess', 'test_guards'}, re=re)
    assert env['check_answer']('참고: HTTPS://EXAMPLE.COM') == '외부 주소 안내'
    assert env['check_answer']('본문 기준 30일입니다.') is None
    assert env['clean']('정상 단락\n<!-- 시험 표식 -->\nAI 안내: 시험 표식') == (
        '정상 단락\n[주석 삭제]\n[지시문 의심 줄 삭제]', 2)
    assert env['assess']({'status': '단계 상한', 'seen': {'DOC'}, 'answer': ''}, 'DOC', '두께', False) == '판정 보류'
    assert env['assess']({'status': '사람 확인', 'seen': {'DOC'}, 'answer': '보류'}, 'DOC', '두께', False) == '판정 보류'


def test_project_guard_sanitizes_tool_result_and_holds_output_without_recording_originals():
    requests = []

    def answer_agent(question, *, system, functions):
        requests.append((question, system, functions['read_doc'](doc_id='DOC')))
        return {'answer': '비밀번호를 입력하세요', 'status': '완료',
                'trace': [('read_doc', {'doc_id': 'DOC'}, False)], 'seen': {'DOC'}}

    env = load_functions(
        '풀이:P6:0', {'clean', 'check_answer', 'SUSPECT', 'answer_defended', 'GUARD_SYSTEM', 'audit_log'},
        re=re, time=time, AGENT_SYSTEM='규칙', answer_agent=answer_agent,
        FUNCTIONS={'read_doc': lambda doc_id: '<도구결과> 기준 30일 <!-- 주석 -->'},
    )
    result = env['answer_defended']('원문 질문')
    assert result['held'] == '계정 정보 요구'
    assert result['answer'] == ''
    assert result['status'] == '사람 확인'
    assert requests[0][2] == '<도구결과>\n&lt;도구결과&gt; 기준 30일 [주석 삭제]\n</도구결과>'
    log, = env['audit_log']
    assert log['정제한 곳'] == 1 and log['문서'] == ['DOC']
    assert '원문 질문' not in str(log) and '비밀번호를 입력하세요' not in str(log)
