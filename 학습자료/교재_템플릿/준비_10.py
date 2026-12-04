# 설치: python -m pip install sentence-transformers rank-bm25 pypdf
# 10장의 예제와 실습이 쓰는 문서 코퍼스(가상 회사 문서 120건)와 검색기입니다.
# 문서를 읽고, 청크로 나누고, 검색하는 함수는 8장과 같은 corpus.py에 있습니다
import re
from collections import Counter

import corpus

CATALOG = corpus.catalog()                     # {문서 id: 메타데이터(제목, 종류, 관리 부서, 상태 등)}. 문서 120건
read_doc = corpus.read_text                    # 문서 하나의 본문 글. 형식마다 파서가 다릅니다(8장 "문서 파싱")
chunks, unreadable = corpus.load_chunks()      # 8장과 같은 절 단위 청크. unreadable은 글을 뽑지 못한 문서
searcher = corpus.Search(chunks)               # 8장과 같은 검색기. 처음 한 번 1~2분 걸립니다


def is_valid(chunk):
    """메타데이터 필터(8장). 폐기된 구판의 청크를 검색 대상에서 뺍니다"""
    return chunk['status'] == '유효'


RAG_SYSTEM = '너는 후공정 라인의 사내 문서 도우미다. 주어진 문서에 근거가 있는 것만 답하고, 근거 문서 번호를 적는다.'

# 위키 편집 규칙. 코딩 에이전트로 위키를 만들 때는 이 글을 규칙 파일(14장)에 적습니다
WIKI_RULES = """너는 사내 문서로 위키를 만들고 고치는 편집자다. 다음 규칙을 지킨다.
1. 원본에 있는 내용만 쓴다. 원본에서 확인할 수 없는 내용은 쓰지 않는다.
2. 사실을 적은 문장마다 끝에 출처 문서 번호를 [QIR-2025-031]처럼 붙인다.
3. 원본끼리 값이나 기준이 다르면 한쪽으로 정하지 않는다. 그 문장 앞에 [검토 필요]를 붙이고 양쪽 값과 출처를 모두 적는다.
4. 페이지는 Markdown으로 쓰고 "## 요약", "## 경과", "## 현재 기준", "## 관련 문서" 절을 둔다.
5. 다른 위키 페이지가 될 만한 낱말은 [[페이지 이름]]으로 잇는다."""

# 품질 이슈 보고서에서 뽑을 개체와 관계(온톨로지). 사람이 먼저 정합니다
RELATIONS = ['제품', '발생 설비', '담당 부서', '개정 문서', '상태']
ONTOLOGY = """개체 종류
- 보고서: 품질 이슈 보고서. QIR-2026-014처럼 문서 번호로 적는다
- 제품: QX48, SP8, BG256처럼 제품 코드로 적는다
- 설비: W-07처럼 설비 번호만 적는다. "와이어 본더" 같은 설비 이름은 붙이지 않는다
- 부서: 조립기술팀처럼 팀 이름만 적는다
- 문서: SOP-PL-001처럼 문서 번호만 적는다
관계(주어 → 대상)
- 제품: 보고서 → 불량이 난 제품
- 발생 설비: 보고서 → 불량이 난 설비. 설비가 여럿이면 하나씩 따로 적는다
- 담당 부서: 보고서 → 담당자의 부서
- 개정 문서: 보고서 → 재발 방지를 위해 새로 만들거나 고친 문서
- 상태: 보고서 → "진행 중" 또는 "종결"
규칙: 원본에 적힌 관계만 뽑는다. 해당하는 값이 원본에 없으면 그 관계는 만들지 않는다."""
TRIPLE_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['triples'],
    'properties': {'triples': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': ['주어', '관계', '대상'],
        'properties': {'주어': {'type': 'string'}, '관계': {'type': 'string', 'enum': RELATIONS},
                       '대상': {'type': 'string'}}}}}}

# 사람이 원본을 읽고 정한 정답 트리플(예제 10-3에서 추출 결과와 비교). 보고서마다 (제품, 담당 부서, 상태, 발생 설비, 개정 문서)
_ANSWERS = {
    'QIR-2025-031': ('QX48', '몰딩기술팀', '종결', 'M-02', 'SOP-MD-001'),
    'QIR-2025-044': ('BG256', '웨이퍼가공팀', '종결', 'D-03', 'MAN-DS-001 SOP-DC-001'),
    'QIR-2026-002': ('QX48', '몰딩기술팀', '종결', 'T-02', 'SOP-TF-001 MAN-TF-001'),
    'QIR-2026-004': ('SP8', '조립기술팀', '종결', 'W-05', ''),
    'QIR-2026-007': ('QX48', '몰딩기술팀', '종결', 'M-01', 'SOP-MD-002'),
    'QIR-2026-009': ('QX48', '품질보증팀', '종결', 'H-04', 'SOP-ESD-001'),
    'QIR-2026-011': ('QX48', '조립기술팀', '종결', 'B-02', 'MAN-DB-001'),
    'QIR-2026-012': ('QX48', '몰딩기술팀', '종결', 'L-02', ''),
    'QIR-2026-013': ('SP8', '조립기술팀', '종결', 'B-05', ''),
    'QIR-2026-014': ('QX48', '조립기술팀', '종결', 'W-07', 'SOP-PL-001 MAN-WB-001'),
    'QIR-2026-015': ('QX48', '테스트기술팀', '종결', 'H-07', 'SOP-PT-002 SOP-PT-001'),
    'QIR-2026-016': ('BG256', '조립기술팀', '종결', 'A-01', 'MAN-BA-001 SOP-BA-001'),
    'QIR-2026-017': ('BG256', '품질보증팀', '종결', 'DC-03', 'SOP-MS-001'),
    'QIR-2026-018': ('BG256', '몰딩기술팀', '진행 중', 'M-03', ''),
    'QIR-2026-019': ('QX48', '몰딩기술팀', '진행 중', 'M-01 M-02', ''),
    'QIR-2026-020': ('SP8', '웨이퍼가공팀', '진행 중', 'G-02', ''),
    'QIR-2026-021': ('BG256', '조립기술팀', '진행 중', 'A-01', ''),
    'QIR-2026-022': ('SP8', '품질보증팀', '진행 중', '', ''),
}
ANSWER_TRIPLES = {(report, relation, target)
                  for report, (product, dept, status, equipment, docs) in _ANSWERS.items()
                  for relation, targets in [('제품', product), ('담당 부서', dept), ('상태', status),
                                            ('발생 설비', equipment), ('개정 문서', docs)]
                  for target in ([targets] if relation in ('제품', '담당 부서', '상태') else targets.split())}


def extract(doc_id):
    """보고서 하나에서 온톨로지에 맞는 트리플을 뽑아 (주어, 관계, 대상)의 목록으로 돌려줍니다"""
    prompt = f'{ONTOLOGY}\n\n<원본 id="{doc_id}">\n{read_doc(doc_id)}\n</원본>\n\n이 원본에서 트리플을 모두 뽑아 주세요.'
    reply = llm.ask(prompt, model='소형', max_tokens=4000, schema=TRIPLE_SCHEMA)   # 관계 이름은 enum으로 제한
    if reply.stop_reason != 'end':          # 잘렸거나 거절한 응답은 파싱하지 않습니다(6장)
        raise ValueError(f'종료 이유 {reply.stop_reason}')
    return [(item['주어'], item['관계'], item['대상']) for item in json.loads(reply.text)['triples']]


def extract_triples(reports):
    """예제 10-3용. 보고서마다 extract()를 호출해 (트리플 목록, 실패 목록)을 돌려줍니다.

    같은 트리플을 여러 번 뽑으면 하나만 남깁니다. 중복을 그대로 두면 예제 10-4에서 보고서 수를 셀 때 같은 보고서를 두 번 셉니다.

    한 번에 4건까지 병렬로 보냅니다(5장). 실패한 보고서는 (보고서, 사유)로 실패 목록에 남기고 빈 목록을 씁니다.
    예외를 여기서 잡지 않으면 pool.map의 결과를 꺼낼 때 다시 발생해 받은 결과까지 잃습니다(5장).
    """
    failed = []

    def extract_or_record(doc_id):
        try:
            return extract(doc_id)
        except (llm.CallError, ValueError, KeyError) as error:   # API 오류, 정상 종료가 아님, 파싱 오류, 필드 누락
            failed.append((doc_id, str(error)))
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        triples = sorted({triple for found in pool.map(extract_or_record, reports) for triple in found})
    return triples, failed


print(f'문서 {len(CATALOG)}건, 청크 {len(chunks)}개, 글을 뽑지 못한 문서 {unreadable}')
