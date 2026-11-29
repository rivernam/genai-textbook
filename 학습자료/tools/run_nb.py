"""노트북을 실행해 결과가 든 사본을 작업 폴더에 저장한다.

사용법: python tools/run_nb.py <노트북 이름> [--only 상자번호,셀태그 | --changed] [--output-dir 폴더]
예:     python tools/run_nb.py 01_LLM은_어떻게_글을_만드는가_풀이.ipynb
        python tools/run_nb.py 01_LLM은_어떻게_글을_만드는가_풀이.ipynb --only '예제:1-1:0'
교재에 싣는 결과는 풀이 노트북(작업/풀이/)을 실행해 얻는다. 풀이 노트북에는 예제와 풀이가 모두 들어 있다.
노트북은 작업/풀이/ 에서 먼저 찾고, 없으면 노트북/ 에서 찾는다. 실행은 노트북/ 폴더에서 한다.
결과는 기본적으로 작업/실행결과_개정/<노트북 이름>에 저장한다. 원래 노트북은 건드리지 않는다.
API를 호출하는 셀은 실제 제공사에 요청을 보내므로 실행할 셀과 주소를 먼저 확인한다.
--only는 지정한 상자 번호나 전체 셀 태그와 준비 셀만 실행한다. 필요한 선행 셀도 함께 지정한다.
--output-dir을 지정하면 새 실행 결과를 기존 기록과 별도의 폴더에 저장한다.
기본 저장 위치는 작업/실행결과_개정이다. 기존 작업/실행결과는 비교할 때 읽는다.

옵션 없이 실행하면 처음부터 끝까지 실행한다.
--changed 는 코드가 바뀐 예제 셀의 결과만 새로 만든다. 처음부터 마지막으로 바뀐 셀까지 실행하고,
바뀐 셀의 출력만 사본에 넣는다. 나머지 셀은 사본에 있던 출력을 그대로 둔다. 문구만 고친 셀 때문에
모든 예제의 숫자가 바뀌는 일을 피하려고 쓴다. --skip 은 그 과정에서 실행하지 않을 예제 번호다.
바뀐 셀이 쓰지 않는 예제(요금이 큰 모델 비교 등)를 건너뛴다. 건너뛴 예제의 변수는 만들어지지 않는다.
--also 는 코드가 바뀌지 않았어도 결과를 새로 넣을 예제 번호다. 같은 대화를 이어 가는 예제에서 셀 하나를
고치거나 더했을 때, 그 예제의 모든 셀을 한 번의 실행 결과로 맞추려고 쓴다.
"""
import argparse
import copy
import shutil
import sys
import tempfile
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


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
    new = {tag_of(cell): cell for cell in ran.cells if tag_of(cell)}
    old = {tag_of(cell): cell for cell in executed.cells if tag_of(cell)}
    setup = iter([cell for cell in ran.cells if cell.cell_type == 'code' and not tag_of(cell)])
    for cell in fresh.cells:
        if cell.cell_type != 'code':
            continue
        tag = tag_of(cell)
        recorded = next(setup, None) if tag is None else (new if tag in stale else old).get(tag)
        cell.outputs = recorded.outputs if recorded is not None else []
        cell.execution_count = recorded.execution_count if recorded is not None else None
    return fresh


def execute(notebook):
    client = NotebookClient(notebook, timeout=600, kernel_name='python3', allow_errors=True,
                            resources={'metadata': {'path': str(ROOT / '노트북')}})
    client.execute()
    # 예제가 만든 결과 파일(엑셀, DB)은 공유 폴더에 남기지 않는다
    shutil.rmtree(ROOT / '노트북' / 'out', ignore_errors=True)
    return notebook


def selected_cells(notebook, selectors):
    """준비 셀과 번호 또는 전체 태그로 지정한 셀을 원래 순서대로 선택한다."""
    return [cell for cell in notebook.cells
            if not tag_of(cell) or tag_of(cell) in selectors or tag_of(cell).split(':')[1] in selectors]


def main():
    parser = argparse.ArgumentParser(description='풀이 노트북을 실행해 결과 사본을 저장합니다.')
    parser.add_argument('name', help='풀이 노트북 파일 이름')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--changed', action='store_true')
    mode.add_argument('--only', help='실행할 상자 번호나 셀 태그를 쉼표로 구분')
    parser.add_argument('--skip', default='', help='--changed 실행에서 제외할 미변경 상자 번호')
    parser.add_argument('--also', default='', help='--changed 실행에 추가할 상자 번호')
    parser.add_argument('--output-dir', type=Path, help='실행 결과 사본을 저장할 폴더')
    args = parser.parse_args()
    if (args.skip or args.also) and not args.changed:
        parser.error('--skip과 --also는 --changed와 함께 사용합니다.')
    name = args.name
    if name != Path(name).name or Path(name).suffix != '.ipynb':
        parser.error('노트북 파일 이름(.ipynb)을 입력해 주세요.')

    source = ROOT / '작업' / '풀이' / name
    notebook = nbformat.read(source if source.exists() else ROOT / '노트북' / name, as_version=4)
    archive = ROOT / '작업' / '실행결과' / name
    out_dir = args.output_dir or ROOT / '작업' / '실행결과_개정'
    out_path = out_dir / name
    if out_dir.resolve() == archive.parent.resolve():
        parser.error('기존 실행결과 폴더는 읽기 전용입니다. 다른 출력 폴더를 지정해 주세요.')
    ran = notebook

    if args.only:
        selectors = {value.strip() for value in args.only.split(',')}
        tags = {tag_of(cell) for cell in notebook.cells if tag_of(cell)}
        available = tags | {tag.split(':')[1] for tag in tags}
        unknown = selectors - available
        if unknown:
            parser.error(f'노트북에 없는 상자 번호: {", ".join(sorted(unknown))}')
        ran = copy.deepcopy(notebook)
        ran.cells = selected_cells(ran, selectors)
        for cell in ran.cells:
            if cell.cell_type == 'code':
                cell.outputs, cell.execution_count = [], None
        execute(ran)
    elif args.changed and (out_path.exists() or archive.exists()):
        executed = nbformat.read(out_path if out_path.exists() else archive, as_version=4)
        stale = set(stale_tags(notebook, executed))
        also = set(args.also.split(','))
        stale.update(tag_of(cell) for cell in notebook.cells
                     if tag_of(cell) and tag_of(cell).split(':')[1] in also)
        if not stale:
            print(f'{name}: 코드가 바뀐 셀이 없습니다')
            return
        ran = copy.deepcopy(notebook)
        ran.cells = cells_to_run(ran, stale, set(args.skip.split(',')))
        execute(ran)
    else:
        execute(ran)

    errors = [(index, output.get('ename'), output.get('evalue', '')[:200])
              for index, cell in enumerate(ran.cells) if cell.cell_type == 'code'
              for output in cell.outputs if output.output_type == 'error']
    print(f'{name}: 코드 셀 {sum(cell.cell_type == "code" for cell in ran.cells)}개, 오류 {len(errors)}개')
    for error in errors:
        print('  오류', error)
    if errors:
        sys.exit(1)

    if args.only and out_path.exists():
        previous = nbformat.read(out_path, as_version=4)
        executed_by_tag = {tag_of(cell): cell for cell in previous.cells
                           if tag_of(cell) and (cell.execution_count is not None or cell.outputs)}
        executed_by_tag.update({tag_of(cell): cell for cell in ran.cells if tag_of(cell)})
        notebook.cells = [executed_by_tag[tag_of(cell)] for cell in notebook.cells
                          if tag_of(cell) in executed_by_tag]
    elif args.only:
        notebook.cells = [cell for cell in ran.cells if tag_of(cell)]
    elif args.changed and (out_path.exists() or archive.exists()):
        notebook = merge_outputs(notebook, ran, executed, stale)

    if args.only:
        for index, cell in enumerate(notebook.cells):
            cell.id = f'cell-{index:03d}'
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=out_dir, suffix='.ipynb', delete=False) as handle:
        temporary = Path(handle.name)
    try:
        nbformat.write(notebook, temporary)
        temporary.replace(out_path)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
