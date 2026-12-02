"""노트북을 실행해 결과가 든 사본을 작업 폴더에 저장한다.

사용법: python tools/run_nb.py <노트북 이름> [--changed] [--skip 예제번호,예제번호] [--also 예제번호]
예:     python tools/run_nb.py 01_LLM은_어떻게_글을_만드는가_풀이.ipynb
        python tools/run_nb.py 05_LLM_API_풀이.ipynb --changed --skip 5-3
교재에 싣는 결과는 풀이 노트북(작업/풀이/)을 실행해 얻는다. 풀이 노트북에는 예제와 풀이가 모두 들어 있다.
노트북은 작업/풀이/ 에서 먼저 찾고, 없으면 노트북/ 에서 찾는다. 실행은 노트북/ 폴더에서 한다.
결과는 작업/실행결과/<노트북 이름> 에 저장한다. 원래 노트북은 건드리지 않는다.
환경 변수의 키로 실제 API 를 부르므로 비용이 든다. 실행 전에 사용자 동의를 받는다.

옵션 없이 실행하면 처음부터 끝까지 실행한다.
--changed 는 코드가 바뀐 예제 셀의 결과만 새로 만든다. 처음부터 마지막으로 바뀐 셀까지 실행하고,
바뀐 셀의 출력만 사본에 넣는다. 나머지 셀은 사본에 있던 출력을 그대로 둔다. 문구만 고친 셀 때문에
모든 예제의 숫자가 바뀌는 일을 피하려고 쓴다. --skip 은 그 과정에서 실행하지 않을 예제 번호다.
바뀐 셀이 쓰지 않는 예제(요금이 큰 모델 비교 등)를 건너뛴다. 건너뛴 예제의 변수는 만들어지지 않는다.
--also 는 코드가 바뀌지 않았어도 결과를 새로 넣을 예제 번호다. 같은 대화를 이어 가는 예제에서 셀 하나를
고치거나 더했을 때, 그 예제의 모든 셀을 한 번의 실행 결과로 맞추려고 쓴다.

LLM_PROVIDER=openai(사내 OpenAI 호환 API)로 실행하면, 저장하기 전에 출력에서 사내 정보를 가린다.
OPENAI_BASE_URL(주소와 호스트), LLM_MODEL_SMALL/DEFAULT/LARGE(모델 이름), API 키 값, 그리고 LLM_MASK에
쉼표로 적은 값(서버가 응답에 돌려주는 실제 모델 이름처럼 환경 변수와 다른 값)을 자리 표시로 바꾼다.
가린 뒤에도 남은 값이 있으면 저장하지 않고 멈춘다. 이번 실행으로 결과가 바뀐 셀에는 metadata의 run_by에
'openai'를 적어, 교재가 그 결과 상자에 "사내 OpenAI 호환 API" 표시를 붙이게 한다.
"""
import copy
import os
import shutil
from urllib.parse import urlparse
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]

MASKS = {'OPENAI_BASE_URL': '<사내 API 주소>', 'LLM_MODEL_SMALL': '<사내 모델>', 'LLM_MODEL_DEFAULT': '<사내 모델>',
         'LLM_MODEL_LARGE': '<사내 모델>', 'OPENAI_API_KEY': '<API 키>', 'ANTHROPIC_API_KEY': '<API 키>'}


def secrets_from_env(env):
    """가릴 (값, 자리 표시) 목록. 긴 값부터 바꿔야 주소 안의 호스트가 먼저 바뀌지 않는다."""
    pairs = {}
    for name, placeholder in MASKS.items():
        value = env.get(name, '').strip()
        if value:
            pairs[value] = placeholder
            if name == 'OPENAI_BASE_URL' and urlparse(value).hostname:
                pairs[urlparse(value).hostname] = placeholder
    for value in env.get('LLM_MASK', '').split(','):
        if value.strip():
            pairs[value.strip()] = '<사내 정보>'
    return sorted(pairs.items(), key=lambda pair: -len(pair[0]))


def mask_text(text, secrets):
    for value, placeholder in secrets:
        text = text.replace(value, placeholder)
    return text


def _texts(output):
    """출력 하나에서 글이 든 칸의 (부모, 키) 목록."""
    places = []
    if 'text' in output:
        places.append((output, 'text'))
    if 'evalue' in output:
        places.append((output, 'evalue'))
    for index in range(len(output.get('traceback', []))):
        places.append((output['traceback'], index))
    for key in output.get('data', {}):
        if key.startswith('text/') or key == 'application/json':
            places.append((output['data'], key))
    return places


def mask_notebook(notebook, secrets):
    """모든 코드 셀의 출력에서 사내 정보를 가린다."""
    for cell in notebook.cells:
        for output in cell.get('outputs', []):
            for parent, key in _texts(output):
                value = parent[key]
                parent[key] = (mask_text(value, secrets) if isinstance(value, str)
                               else [mask_text(part, secrets) for part in value] if isinstance(value, list)
                               else value)
    return notebook


def leaks(notebook, secrets):
    """가린 뒤에도 출력에 남은 값의 자리 표시 목록(값 자체는 화면에 찍지 않는다)."""
    found = set()
    for cell in notebook.cells:
        for output in cell.get('outputs', []):
            for parent, key in _texts(output):
                value = parent[key]
                text = value if isinstance(value, str) else ''.join(map(str, value))
                found |= {placeholder for secret, placeholder in secrets if secret in text}
    return sorted(found)


def tag_of(cell):
    """예제 코드 셀의 태그('예제:1-7:2'). 준비 셀과 설명 셀은 None."""
    tags = cell.get('metadata', {}).get('tags', [])
    return tags[0] if cell.cell_type == 'code' and tags else None


def stale_tags(fresh, executed):
    """다시 실행해야 하는 셀의 태그. 실행한 사본에 없거나 코드가 다른 셀이다."""
    done = {tag_of(cell): cell.source.strip() for cell in executed.cells if tag_of(cell)}
    return [tag_of(cell) for cell in fresh.cells
            if tag_of(cell) and done.get(tag_of(cell)) != cell.source.strip()]


def cells_to_run(fresh, stale, skip=()):
    """처음부터 마지막으로 바뀐 셀까지의 셀. 바뀌지 않은 셀 가운데 skip에 든 예제는 뺀다."""
    last = max(index for index, cell in enumerate(fresh.cells) if tag_of(cell) in stale)
    return [cell for cell in fresh.cells[:last + 1]
            if tag_of(cell) in stale or not tag_of(cell) or tag_of(cell).split(':')[1] not in skip]


def merge_outputs(fresh, ran, executed, stale):
    """바뀐 셀과 준비 셀은 이번 실행의 출력을, 나머지 셀은 사본에 있던 출력을 넣는다."""
    new = {tag_of(cell): cell.outputs for cell in ran.cells if tag_of(cell)}
    old = {tag_of(cell): cell.outputs for cell in executed.cells if tag_of(cell)}
    setup = iter([cell.outputs for cell in ran.cells if cell.cell_type == 'code' and not tag_of(cell)])
    for cell in fresh.cells:
        if cell.cell_type != 'code':
            continue
        tag = tag_of(cell)
        cell.outputs = next(setup, []) if tag is None else (new if tag in stale else old).get(tag, [])
    return fresh


def execute(notebook):
    client = NotebookClient(notebook, timeout=600, kernel_name='python3', allow_errors=True,
                            resources={'metadata': {'path': str(ROOT / '노트북')}})
    client.execute()
    # 예제가 만든 결과 파일(엑셀, DB)은 공유 폴더에 남기지 않는다
    shutil.rmtree(ROOT / '노트북' / 'out', ignore_errors=True)
    return notebook


def main():
    args = sys.argv[1:]
    skip = set(args[args.index('--skip') + 1].split(',')) if '--skip' in args else set()
    name = args[0]
    source = ROOT / '작업' / '풀이' / name
    notebook = nbformat.read(source if source.exists() else ROOT / '노트북' / name, as_version=4)
    out_dir = ROOT / '작업' / '실행결과'
    out_dir.mkdir(parents=True, exist_ok=True)

    ran = notebook
    if '--changed' in args and (out_dir / name).exists():
        executed = nbformat.read(out_dir / name, as_version=4)
        stale = stale_tags(notebook, executed)
        if '--also' in args:
            # 한 예제 안에서 대화가 이어지면 셀 하나만 새로 실행한 결과를 넣을 수 없다. 그 예제의 셀을 모두 다시 넣는다
            also = set(args[args.index('--also') + 1].split(','))
            stale = [tag_of(cell) for cell in notebook.cells
                     if tag_of(cell) and (tag_of(cell) in stale or tag_of(cell).split(':')[1] in also)]
        if not stale:
            print(f'{name}: 코드가 바뀐 셀이 없습니다')
            return
        ran = copy.deepcopy(notebook)
        ran.cells = cells_to_run(ran, stale, skip)
        execute(ran)
        notebook = merge_outputs(notebook, ran, executed, stale)
        print(f'{name}: 바뀐 셀 {len(stale)}개의 결과를 새로 넣음 {stale}')
    else:
        execute(notebook)
    if os.environ.get('LLM_PROVIDER', 'anthropic').strip().lower() == 'openai':
        secrets = secrets_from_env(os.environ)
        mask_notebook(notebook, secrets)
        if leaks(notebook, secrets):
            print(f'{name}: 출력에 사내 정보가 남아 저장하지 않습니다: {leaks(notebook, secrets)}')
            sys.exit(1)
        ran_tags = {tag_of(cell) for cell in ran.cells if tag_of(cell)}
        for cell in notebook.cells:
            if tag_of(cell) in ran_tags:
                cell.metadata['run_by'] = 'openai'
    nbformat.write(notebook, out_dir / name)
    errors = [(index, output.get('ename'), output.get('evalue', '')[:200])
              for index, cell in enumerate(ran.cells) if cell.cell_type == 'code'
              for output in cell.outputs if output.output_type == 'error']
    print(f'{name}: 셀 {len(ran.cells)}개 실행, 오류 {len(errors)}개')
    for error in errors:
        print('  오류', error)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
