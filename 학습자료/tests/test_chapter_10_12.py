"""키 없이 트리플 추출과 배포 실습에서 실패 및 사용량 누락을 검증한다."""
import ast
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '노트북'))
import llm


def chapter_scope(number, template_names, **values):
    source = (ROOT / '교재_템플릿' / f'준비_{number}.py').read_text(encoding='utf-8')
    declarations = [node for node in ast.parse(source).body
                    if ((isinstance(node, ast.FunctionDef) and node.name in template_names)
                        or (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                            and node.targets[0].id in template_names))]
    scope = {'json': json, 'jsonschema': jsonschema, 're': re, **values}
    exec(compile(ast.Module(body=declarations, type_ignores=[]), f'준비_{number}.py', 'exec'), scope)
    return scope


def load_exercise_function(chapter, section, name, scope):
    path = next((ROOT / '원고').glob(f'{chapter}_*.md'))
    content = path.read_text(encoding='utf-8').split(section, 1)[1]
    code = re.search(r'```python\n(.*?)\n```', content, re.S).group(1)
    function = next(node for node in ast.parse(code).body
                    if isinstance(node, ast.FunctionDef) and node.name == name)
    exec(compile(ast.Module(body=[function], type_ignores=[]), path.name, 'exec'), scope)
    return scope[name]


@pytest.mark.parametrize('text, stop, expected', [
    ('{"triples":[{"주어":"QIR-1","관계":"상태","대상":"종결"},{"주어":"QIR-1","관계":"상태","대상":"종결"}]}',
     'end', {('QIR-1', '상태', '종결')}),
    ('{"triples":[{"주어":"QIR-1","관계":"상태"}]}', 'end', set()),
    ('{"triples":[{"주어":"QIR-2","관계":"상태","대상":"종결"}]}', 'end', set()),
    ('{"triples":[{"주어":"QIR-1","관계":"그 외","대상":"종결"}]}', 'end', set()),
    ('{"triples":', 'end', set()),
    ('{"triples":[]}', 'length', set()),
    ('{"triples":[]}', 'refusal', set()),
])
def test_extract_distinguishes_valid_triples_from_failures(text, stop, expected):
    requests = []

    def ask(prompt, **kwargs):
        requests.append((prompt, kwargs))
        return SimpleNamespace(text=text, stop_reason=stop)

    scope = chapter_scope('10', {'TRIPLE_SCHEMA', 'RELATIONS', 'parse_triples', 'ONTOLOGY'},
                          llm=SimpleNamespace(ask=ask, CallError=llm.CallError), read_doc=lambda _: '본문')
    extract = load_exercise_function('10', ':::예제 10-3', 'extract', scope)
    triples, error = extract('QIR-1')
    assert triples == expected
    assert bool(error) == (not expected)
    assert '<원본 id="QIR-1">\n본문' in requests[0][0]
    assert requests[0][1]['schema'] == scope['TRIPLE_SCHEMA']


def test_request_cost_reports_missing_usage():
    scope = chapter_scope('12', {'request_usage', 'PRICES'})
    missing = [SimpleNamespace(input_tokens=1000, output_tokens=None)]
    assert scope['request_usage'](missing, scope['PRICES']) is None
    replies = [SimpleNamespace(input_tokens=2000, output_tokens=1000),
               SimpleNamespace(input_tokens=1000, output_tokens=0)]
    assert scope['request_usage'](replies, {'input': 2, 'output': 5}) == (1500, 500, 0.0055)


def test_training_memory_validates_method_and_uses_adapter_fraction():
    estimate = load_exercise_function('12', ':::풀이\n가중치의 바이트 수', 'training_memory_gb', {})
    assert estimate(7e9, 'full') == pytest.approx(112.0)
    assert estimate(7e9, 'lora') == pytest.approx(14.56)
    assert estimate(7e9, 'qlora') == pytest.approx(4.06)
    with pytest.raises(ValueError):
        estimate(7e9, 'incorrect')


def test_judge_keeps_its_score_separate_from_the_keyword_score():
    reply = SimpleNamespace(text='{"correct":false,"faithful":true,"reason":"표본"}', stop_reason='end')
    scope = chapter_scope('09', {'JUDGE_SCHEMA', 'judge_answer'},
                          llm=SimpleNamespace(ask=lambda *args, **kwargs: reply, CallError=llm.CallError))
    assert scope['judge_answer']('prompt') == {'judge_status': 'end', 'judge_correct': False,
                                               'judge_faithful': True, 'judge_reason': '표본'}
    reply.text = '{"correct":"false","faithful":true,"reason":"표본"}'
    assert scope['judge_answer']('prompt') == {'judge_status': 'invalid_schema'}
    reply.stop_reason = 'max_tokens'
    assert scope['judge_answer']('prompt') == {'judge_status': 'max_tokens'}


def test_alarm_format_checks_are_distinct_from_exact_accuracy():
    score = load_exercise_function('11', ':::풀이\n`answer()`의 결과를 표준 열과', 'score_alarm_outputs', {'re': re})
    rows = [{'표준': 'WB-03 | 품질 | 품질팀'}, {'표준': 'DB-06 | 안전 | 안전팀'},
            {'표준': 'MD-04 | 설비 | 보전팀'}]
    outputs = ['WB-03 | 품질 | 품질팀', 'DB-05 | 안전 | 안전팀', '확인 바랍니다.']
    assert score(rows, outputs) == pytest.approx((1 / 3, 2 / 3))
    with pytest.raises(ValueError):
        score(rows, outputs[:1])
