"""run_nb.py의 --changed 옵션: 코드가 바뀐 셀만 결과를 새로 넣는다."""
import sys
from pathlib import Path

from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook, new_output

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import run_nb  # noqa: E402


def cell(source, tag=None, output=None):
    made = new_code_cell(source)
    if tag:
        made.metadata['tags'] = [tag]
    if output is not None:
        made.outputs = [new_output('stream', name='stdout', text=output)]
    return made


def notebooks():
    fresh = new_notebook(cells=[
        new_markdown_cell('설명'), cell('setup = 1'),
        cell('a = 1', '예제:1-1:0'), cell('b = 2  # 고침', '예제:1-2:0'),
        cell('c = 3', '예제:1-3:0'), cell('d = 4', '예제:1-4:0')])
    executed = new_notebook(cells=[
        cell('setup = 1', output='준비 옛 출력'),
        cell('a = 1', '예제:1-1:0', '1-1 옛 출력'), cell('b = 2', '예제:1-2:0', '1-2 옛 출력'),
        cell('c = 3', '예제:1-3:0', '1-3 옛 출력')])
    return fresh, executed


def test_stale_tags_are_changed_or_missing_cells():
    fresh, executed = notebooks()
    assert run_nb.stale_tags(fresh, executed) == ['예제:1-2:0', '예제:1-4:0']


def test_cells_to_run_stops_at_last_stale_cell_and_skips_examples():
    fresh, _ = notebooks()
    sources = [made.source for made in run_nb.cells_to_run(fresh, ['예제:1-2:0'])]
    assert sources == ['설명', 'setup = 1', 'a = 1', 'b = 2  # 고침']
    skipped = [made.source for made in run_nb.cells_to_run(fresh, ['예제:1-4:0'], skip={'1-3', '1-4'})]
    assert skipped == ['설명', 'setup = 1', 'a = 1', 'b = 2  # 고침', 'd = 4']      # 바뀐 셀은 skip에 있어도 실행한다


def test_merge_keeps_old_outputs_of_unchanged_cells():
    fresh, executed = notebooks()
    stale = ['예제:1-2:0']
    ran = new_notebook(cells=[cell('setup = 1', output='준비 새 출력'), cell('a = 1', '예제:1-1:0', '1-1 새 출력'),
                              cell('b = 2  # 고침', '예제:1-2:0', '1-2 새 출력')])
    merged = run_nb.merge_outputs(fresh, ran, executed, stale)
    texts = [made.outputs[0]['text'] if made.outputs else None for made in merged.cells if made.cell_type == 'code']
    assert texts == ['준비 새 출력', '1-1 옛 출력', '1-2 새 출력', '1-3 옛 출력', None]


ENV = {'OPENAI_BASE_URL': 'https://llm.inside.example/v1', 'LLM_MODEL_SMALL': 'corp-small-7b',
       'OPENAI_API_KEY': 'sk-secret', 'LLM_MASK': 'corp-small-7b-20261101'}


def test_secrets_cover_url_host_model_key_and_extra_values():
    secrets = dict(run_nb.secrets_from_env(ENV))
    assert secrets['https://llm.inside.example/v1'] == secrets['llm.inside.example'] == '<사내 API 주소>'
    assert secrets['corp-small-7b'] == '<사내 모델>' and secrets['sk-secret'] == '<API 키>'
    assert secrets['corp-small-7b-20261101'] == '<사내 정보>'


def test_mask_notebook_hides_values_in_stream_error_and_data():
    made = cell('x', '예제:1-1:0', '모델: corp-small-7b-20261101, 주소 https://llm.inside.example/v1\n')
    made.outputs.append(new_output('error', ename='APIError', evalue='llm.inside.example 응답 없음',
                                   traceback=['Connect to https://llm.inside.example/v1 failed']))
    made.outputs.append(new_output('execute_result', data={'text/plain': "'corp-small-7b'"}))
    notebook = new_notebook(cells=[made])
    secrets = run_nb.secrets_from_env(ENV)
    run_nb.mask_notebook(notebook, secrets)
    assert run_nb.leaks(notebook, secrets) == []
    stream, error, result = notebook.cells[0].outputs
    assert stream.text == '모델: <사내 정보>, 주소 <사내 API 주소>\n'
    assert error.evalue == '<사내 API 주소> 응답 없음'
    assert error.traceback == ['Connect to <사내 API 주소> failed']
    assert result.data['text/plain'] == "'<사내 모델>'"


def test_no_secrets_when_env_is_empty():
    assert run_nb.secrets_from_env({}) == []


def test_only_runs_selected_boxes_and_untagged_setup():
    fresh, _ = notebooks()
    selected = run_nb.selected_cells(fresh, {'1-2', '예제:1-4:0'})
    assert [made.source for made in selected] == ['설명', 'setup = 1', 'b = 2  # 고침', 'd = 4']


def test_merge_takes_run_by_and_count_from_the_run_that_made_the_output():
    fresh, executed = notebooks()
    executed.cells[1].metadata['run_by'] = 'openai'           # 1-1은 이전에 사내 API로 실행
    executed.cells[1].execution_count = 7
    ran = new_notebook(cells=[cell('setup = 1', output='준비 새 출력'), cell('a = 1', '예제:1-1:0', '1-1 새 출력'),
                              cell('b = 2  # 고침', '예제:1-2:0', '1-2 새 출력')])
    ran.cells[2].execution_count = 3
    merged = run_nb.merge_outputs(fresh, ran, executed, ['예제:1-2:0'])
    by_tag = {run_nb.tag_of(made): made for made in merged.cells if run_nb.tag_of(made)}
    assert by_tag['예제:1-1:0'].metadata['run_by'] == 'openai'      # 다시 넣지 않은 셀은 표시를 지킨다
    assert by_tag['예제:1-1:0'].execution_count == 7
    assert 'run_by' not in by_tag['예제:1-2:0'].metadata
    assert by_tag['예제:1-2:0'].execution_count == 3
