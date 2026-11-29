# 8장 RAG

강의 2일차 파트 3, 3일차 파트 1~3에 해당합니다.

모델은 학습한 글에 없던 사내 기준값을 알지 못합니다. 이 장은 질문할 때마다 사내 문서를 검색해 그 내용을 입력에 넣어 주는 방법인 RAG(retrieval-augmented generation)를 설명합니다. 문서를 검색할 수 있게 준비하는 과정(파싱, 청킹, 메타데이터), 검색 결과를 넣는 프롬프트, 그리고 RAG가 오류 없이 틀린 답을 내는 경우를 차례로 다룹니다.

## 학습 목표

1. 모델이 사내 기준값을 답하지 못하는 이유와, RAG가 인덱싱, 검색, 생성의 세 단계로 관련 근거를 전달하는 구조를 설명할 수 있습니다.
2. PDF, HTML, 스캔 문서에서 글을 뽑을 때 생기는 문제(노이즈, 깨진 표, 글자 없는 쪽)를 설명할 수 있습니다.
3. 문서를 청크로 나누는 이유를 임베딩 모델의 최대 입력 길이와 평균 풀링으로 설명하고, 메타데이터로 검색 범위를 좁힐 수 있습니다.
4. 근거 없음 규칙과 출처 표기를 넣은 RAG 프롬프트를 작성하고, 구판이 섞였을 때 메타데이터가 답을 어떻게 바꾸는지 확인할 수 있습니다.
5. RAG가 틀린 답을 냈을 때 코퍼스에 근거가 있는지, 검색과 생성 중 어느 단계에서 실패했는지 설명할 수 있습니다.

예제 8-1과 8-4는 API(application programming interface)로 LLM(large language model)을 호출하고, 예제 8-2와 8-3은 PC에서만 실행합니다. 임베딩 모델과 문서 코퍼스는 7장 "임베딩과 의미 검색"과 같습니다. 모델의 응답은 실행할 때마다 교재와 다를 수 있습니다.

## RAG의 구조

:::요점
RAG는 질문이 올 때마다 관련 문서를 검색해 입력에 넣고, 모델이 그 글을 근거로 답하게 하는 방식입니다. 문서를 검색할 수 있게 준비하는 인덱싱은 문서가 바뀔 때만 하고, 검색과 생성은 질문마다 합니다.
:::

[[지식 기준일]](knowledge cutoff)은 제공사가 안내하는 모델의 학습 지식 범위에 대한 기준입니다. 그 이전의 모든 사실을 안다는 뜻은 아닙니다. 사내 문서를 모델이 학습하지 않았다면, "패키지 테스트에서 로트 수율이 몇 % 미만이면 홀드하나요?"라고 물으면 모델은 업계의 일반론을 말하거나, 확인할 수 없다고 답하거나, 그럴듯한 숫자를 지어냅니다([[환각]](hallucination), 2장). 답에 필요한 글을 입력에 넣어 주면, 모델은 입력에 포함된 값을 답의 근거로 사용할 수 있습니다. 이처럼 입력에 넣은 글을 근거로 응답하게 하는 것을 [[그라운딩]](grounding)이라고 합니다.

문서를 모두 넣으면 컨텍스트 윈도우, 요금, 대기 시간의 부담이 커집니다(3장 "컨텍스트"). Liu 외(2024)는 여러 모델이 긴 입력의 가운데에 근거가 놓일 때 두 실험에서 성능이 낮아지는 현상을 관찰했습니다. 그래서 질문에 필요한 부분만 찾아 넣습니다.

[[RAG]](retrieval-augmented generation)는 질문과 관련된 문서를 검색해 입력에 넣고 응답을 생성하는 방식입니다(Lewis 외, 2020). 세 단계로 나뉩니다.

<figure>
<svg viewBox="0 0 680 220" role="img" aria-label="RAG의 세 단계. 위 줄의 인덱싱은 문서가 바뀔 때만 합니다. 문서 120건을 파싱해 글을 뽑고, 절 단위 청크 487개로 나누고 메타데이터를 붙인 뒤, 임베딩해 벡터 인덱스에 저장합니다. 아래 줄은 질문마다 합니다. 질문으로 인덱스를 검색해 청크 4개를 고르고(검색), 청크와 질문을 RAG 프롬프트에 넣어 LLM이 출처를 붙인 답을 생성합니다(생성).">
<text x="10" y="20" fill="var(--ink)" font-size="12" font-weight="700">인덱싱: 문서가 바뀔 때만</text>
<rect x="10" y="30" width="120" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="70" y="51" text-anchor="middle" fill="var(--ink)" font-size="12">문서 120건</text><text x="70" y="68" text-anchor="middle" fill="var(--ink-soft)" font-size="11">MD, PDF, HTML</text>
<line x1="134" y1="54" x2="152" y2="54" stroke="var(--teal)" stroke-width="2"/><polygon points="152,49 160,54 152,59" fill="var(--teal)"/>
<rect x="164" y="30" width="110" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="219" y="51" text-anchor="middle" fill="var(--ink)" font-size="12">파싱</text><text x="219" y="68" text-anchor="middle" fill="var(--ink-soft)" font-size="11">본문 글 뽑기</text>
<line x1="278" y1="54" x2="296" y2="54" stroke="var(--teal)" stroke-width="2"/><polygon points="296,49 304,54 296,59" fill="var(--teal)"/>
<rect x="308" y="30" width="150" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="383" y="51" text-anchor="middle" fill="var(--ink)" font-size="12">청킹, 메타데이터</text><text x="383" y="68" text-anchor="middle" fill="var(--ink-soft)" font-size="11">절 단위 청크 487개</text>
<line x1="462" y1="54" x2="480" y2="54" stroke="var(--teal)" stroke-width="2"/><polygon points="480,49 488,54 480,59" fill="var(--teal)"/>
<rect x="492" y="30" width="178" height="48" rx="6" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="581" y="51" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">벡터 인덱스</text><text x="581" y="68" text-anchor="middle" fill="var(--ink-soft)" font-size="11">임베딩 487 × 384, 메타데이터</text>
<line x1="581" y1="82" x2="581" y2="134" stroke="var(--line)" stroke-dasharray="4 3"/>
<text x="10" y="116" fill="var(--ink)" font-size="12" font-weight="700">질문마다: 검색과 생성</text>
<rect x="10" y="134" width="120" height="48" rx="6" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="70" y="163" text-anchor="middle" fill="var(--ink)" font-size="12">질문</text>
<line x1="134" y1="158" x2="152" y2="158" stroke="var(--teal)" stroke-width="2"/><polygon points="152,153 160,158 152,163" fill="var(--teal)"/>
<rect x="164" y="134" width="150" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="239" y="155" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">LLM</text><text x="239" y="172" text-anchor="middle" fill="var(--ink-soft)" font-size="11">RAG 프롬프트로 생성</text>
<line x1="318" y1="158" x2="336" y2="158" stroke="var(--teal)" stroke-width="2"/><polygon points="336,153 344,158 336,163" fill="var(--teal)"/>
<rect x="348" y="134" width="140" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="418" y="155" text-anchor="middle" fill="var(--ink)" font-size="12">답과 출처</text><text x="418" y="172" text-anchor="middle" fill="var(--ink-soft)" font-size="11">[SOP-PT-001#4]</text>
<rect x="510" y="134" width="160" height="48" rx="6" fill="var(--sheet)" stroke="var(--line)"/><text x="590" y="155" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">검색</text><text x="590" y="172" text-anchor="middle" fill="var(--ink-soft)" font-size="11">상위 청크 4개</text>
<polyline points="70,186 70,204 590,204 590,186" fill="none" stroke="var(--amber)" stroke-width="1.5"/>
<polyline points="510,150 330,120 239,130" fill="none" stroke="var(--teal)" stroke-width="1.5" stroke-dasharray="5 3"/>
<text x="400" y="118" fill="var(--teal)" font-size="11">청크와 질문을 프롬프트에 넣음</text>
<text x="330" y="216" text-anchor="middle" fill="var(--amber)" font-size="11">질문으로 인덱스를 검색</text>
</svg>
<figcaption>인덱싱은 문서가 바뀔 때만 하고, 질문이 오면 검색한 청크를 프롬프트에 넣어 생성합니다.</figcaption>
</figure>

- **인덱싱**: 문서에서 글을 뽑고(파싱), 검색 단위로 자르고(청킹), 임베딩해 벡터 인덱스에 저장합니다. 이 장의 "문서 파싱", "청킹", "메타데이터" 절이 이 단계입니다.
- **검색**: 질문으로 인덱스를 검색해 상위 몇 건을 고릅니다. 검색 방법은 7장에서 다뤘습니다. 프롬프트에 넣을 검색 결과의 건수를 [[top-k]]라고 하고, 이 장의 예제는 4건을 넣습니다.
- **생성**: 검색 결과와 질문을 프롬프트에 넣어 모델이 답하게 합니다. 프롬프트는 "RAG 프롬프트" 절에서 설명합니다.

:::예제 8-1 검색 없이 묻기와 검색 결과를 넣어 묻기
사내 문서에만 답이 있는 평가 질문 두 개를 검색 없이 한 번, 유효한 문서에서 검색한 청크 4개를 넣어 한 번 보냅니다. 검색 없이 물었을 때 모델이 무엇이라고 답하는지, 검색 결과를 넣었을 때 정답 값과 출처가 나오는지 봅니다. 이 셀은 API를 4번 호출합니다.

```python
for qid in ['E06', 'E24']:
    question = questions[qid]['question']
    alone = llm.ask(question, model='소형', max_tokens=2000)              # 검색 없이 묻습니다
    hits = searcher.search(question, k=4, where=is_valid)                 # 유효한 문서의 청크 상위 4개
    grounded = llm.ask(rag_prompt(question, hits), model='소형', max_tokens=2000)
    print(f"{qid} {question} (정답: {questions[qid]['answer']})")
    print('  검색 없이:', alone.text.strip().replace('\n', ' ')[:180])
    print('  검색한 청크:', [hit['chunk_id'] for hit in hits])
    used = '미보고' if grounded.input_tokens is None else f'{grounded.input_tokens:,}토큰'
    print(f'  검색 결과를 넣어(입력 {used}):', grounded.text.strip().replace('\n', ' ')[:180])
```
:::

개정 전 기록에서 검색 없이 물었을 때 모델은 두 질문 모두 값을 지어내지 않고, 회사마다 다르다거나 기록을 볼 수 없다고 답했습니다. 1장 "LLM은 어떻게 글을 만드는가"의 샘플링 때문에 다시 실행하면 그럴듯한 숫자가 나올 수도 있습니다. 검색 결과를 넣자 두 질문 모두 정답 값(97%, 11.5km)과 출처([SOP-PT-001#4], [QIR-2025-044#3])가 나왔습니다. 당시 E06의 입력 사용량은 청크 4개와 지시를 합해 1,091토큰이었습니다. 개정 코드의 응답과 사용량은 API 재실행 뒤 확인합니다.

## 문서 파싱

:::요점
문서 파일에서 본문 텍스트를 추출하는 방법은 형식마다 다릅니다. HTML의 메뉴와 꼬리말, PDF의 쪽마다 반복되는 머리말처럼 본문이 아닌 줄을 빼야 하고, 글자를 그림으로 담은 스캔 PDF에서는 글이 하나도 나오지 않습니다.
:::

[[파싱]](parsing)은 파일을 해석해 프로그램이 다루는 글로 바꾸는 일입니다. 이 교재의 코퍼스는 Markdown 109건, PDF 6건, HTML 5건이고, `corpus.read_text()`가 형식마다 다른 방법으로 본문을 뽑습니다. PDF의 텍스트 레이어(text layer)는 글자를 문자 코드로 저장한 부분이고, 일부 스캔 PDF에는 이미지 외에 OCR(optical character recognition)로 만든 텍스트 레이어도 있습니다. 그 레이어가 없으면 텍스트 추출 함수만으로 글을 얻을 수 없습니다.

| 형식 | 글을 뽑는 방법 | 생기는 문제 |
| --- | --- | --- |
| Markdown | 파일을 그대로 읽고, 맨 앞의 [[front matter]]는 본문에서 뺍니다 | 거의 없습니다 |
| HTML | 태그를 해석해 `<main>` 안의 글만 모읍니다. 표의 행은 칸을 이은 한 줄로 바꿉니다 | 메뉴, 경로 표시, 꼬리말이 모든 문서에 붙어 있습니다 |
| PDF | 쪽마다 텍스트 레이어의 글을 뽑습니다(pypdf) | 쪽마다 머리말과 꼬리말이 반복되고, 표의 행과 열이 추출 결과에서 뒤섞일 수 있습니다 |
| 스캔 PDF | 텍스트 레이어가 있으면 추출합니다 | 레이어가 없는 쪽은 OCR이 필요합니다 |

본문이 아닌데 문서마다 되풀이되는 줄을 [[노이즈]](noise)라고 합니다. 반복 문구가 여러 청크에 들어가면 검색에 도움이 되는 본문 신호와 섞여 순위에 영향을 줄 수 있습니다. 파싱 규칙을 바꿀 때는 표본을 뽑아 필요한 본문까지 지우지 않았는지 확인합니다.

PDF의 페이지 내용은 대개 글자 배치 같은 그리기 명령으로 표현합니다. Tagged PDF는 태그로 논리적 읽기 순서와 표 구조를 표현할 수 있습니다. 태그가 없거나 추출기가 이를 사용하지 않으면 화면의 순서와 추출 결과가 달라질 수 있습니다. 그래서 표의 한 칸에 든 글이 여러 줄이면 다른 칸의 글과 섞여 뽑힐 수 있습니다. 표가 중요한 문서는 원본(DOCX, XLSX, HTML)이 있으면 원본에서 뽑는 편이 낫습니다. 텍스트 레이어가 없는 스캔 문서에는 그림에서 글자를 인식하는 [[OCR]]을 적용합니다. 이 교재는 OCR을 다루지 않으므로 스캔 문서 EHS-010은 검색 대상에서 빠집니다.

:::예제 8-2 형식마다 다른 파싱
HTML 문서 하나와 PDF 문서 두 개(매뉴얼과 텍스트 레이어가 없는 스캔 문서)를 단순한 방법(HTML은 태그만 지우기, PDF는 모든 쪽의 텍스트 레이어)으로 뽑은 글과 `corpus.read_text()`가 뽑은 본문을 비교합니다. 글자 수가 얼마나 줄었는지, 제거한 줄과 알람 표의 추출 형태를 확인합니다. 스캔 문서에서 몇 글자가 나오는지도 비교합니다. API를 호출하지 않습니다.

```python
from pypdf import PdfReader

for doc_id in ['EDU-003', 'MAN-WB-001', 'EHS-010']:
    info = catalog[doc_id]
    path = f"{DATA}/corpus/{info['file']}"
    if info['format'] == 'html':
        raw = re.sub(r'<[^>]+>', '', open(path, encoding='utf-8').read())     # 태그만 지운 글
    else:
        raw = '\n'.join(page.extract_text() or '' for page in PdfReader(path).pages)
    body = corpus.read_text(doc_id)
    removed = [line.strip() for line in raw.splitlines() if line.strip() and line.strip() not in body]
    print(f"{doc_id}({info['format']}): 단순 추출 {len(raw.strip()):,}자, 본문 {len(body):,}자")
    print('  본문에서 뺀 줄:', removed[:4])
    if doc_id == 'MAN-WB-001':
        start = body.index('코드 알람 뜻 조치')
        print('  추출한 표의 일부:', body[start:][:100].splitlines()[:6])
```
:::

교재의 실행에서 HTML 문서 EDU-003은 태그만 지운 글 896자가 본문 667자로 줄었습니다. 뺀 줄은 페이지 제목, CSS 스타일, 위키 메뉴, 경로 표시였습니다. PDF 문서 MAN-WB-001은 1,266자가 1,149자로 줄었고, 뺀 줄은 쪽마다 반복된 머리말("MAN-WB-001 개정 3 조립기술팀 사내 한정")과 꼬리말("1/2 출력본은 최신 개정본이 아닐 수 있습니다")이었습니다. MAN-WB-001의 알람 표는 열 구분 없이 여러 줄로 추출됐습니다. 스캔 문서 EHS-010에서는 두 방법 모두 0자였습니다. 이 문서에만 답이 있는 평가 질문 두 개(E47, E48)는 이 시스템으로 답할 수 없습니다.

## 청킹

:::요점
이 교재의 multilingual-e5-small에서는 512토큰을 넘는 입력을 자릅니다. 한 문서에 여러 주제가 들어 있으면 필요한 절의 관련성이 전체 문서의 유사도에 잘 드러나지 않을 수도 있습니다. 그래서 문서를 절 단위의 청크로 나누고, 청크마다 문서 번호, 제목, 절 제목을 앞에 붙여 청크만 보고도 무엇에 관한 글인지 알 수 있게 합니다.
:::

[[청크]](chunk)는 문서를 검색 단위로 자른 조각이고, 문서를 청크로 자르는 일을 [[청킹]](chunking)이라고 합니다. 벡터 인덱스의 행 하나가 청크 하나입니다. 문서를 통째로 임베딩하지 않고 자르는 이유는 세 가지입니다.

- 이 교재의 로더는 [[최대 입력 길이]](maximum sequence length)를 넘는 토큰을 잘라냅니다. 원문 외에 접두어와 특수 토큰도 길이에 포함됩니다.
- multilingual-e5-small은 패딩을 제외한 토큰 벡터를 평균합니다(7장). 여러 주제가 섞인 문서는 특정 절만 임베딩했을 때보다 질문과의 유사도가 낮을 수 있습니다.
- 모델에 넣는 글이 짧아집니다. 질문에 필요한 절만 넣으면 입력 토큰이 줄고, 관련 없는 내용이 섞이지 않습니다.

:::예제 8-3 모델에 전달되는 512토큰 확인하기
EDU-001(후공정 개요) 전체와 몰딩 절까지의 앞부분에 접두어를 붙입니다. 잘라내기 전 토큰 수와 모델에 전달되는 토큰 ID를 비교해 어느 부분이 실제로 입력되는지 확인합니다. 벡터도 코사인 유사도와 허용오차 내 수치 비교로 확인합니다. 뒷부분의 마킹 절을 묻는 질문이 문서 전체 벡터와 마킹 절 청크 가운데 어느 쪽에 더 가까운지도 봅니다. API를 호출하지 않습니다.

```python
text = corpus.read_text('EDU-001')
embedding_model = embed.load()
cut = text.index('## 7.')
inputs = ['passage: ' + text, 'passage: ' + text[:cut]]   # embed.passages()와 동일한 접두어
raw = embedding_model.tokenizer(inputs, truncation=False, verbose=False)['input_ids']
encoded = embedding_model.tokenize(inputs)
ids = encoded['input_ids']
print(f'원래 길이 {[len(row) for row in raw]}토큰, 모델 입력 길이 {ids.shape[-1]}토큰')
print('모델에 전달된 토큰 ID 일치:', ids[0].equal(ids[1]))
whole, front = embed.passages([text, text[:cut]])
print(f'벡터 유사도 {whole @ front:.4f}, 허용오차 내 일치 {np.allclose(whole, front, rtol=1e-6, atol=1e-7)}')
question = embed.query('패키지 윗면에 레이저로 무엇을 새기나요?')
marking = next(chunk for chunk in chunks if chunk['doc_id'] == 'EDU-001' and chunk['section'].startswith('9.'))
print(f"질문과 문서 전체 벡터: {whole @ question:.3f}, 질문과 마킹 절 청크: {embed.passages([marking['text']])[0] @ question:.3f}")
```
:::

문서 전체와 앞부분 모두 접두어를 포함해 512토큰을 넘습니다. 이 실행에서는 잘라내기 후 모델에 전달된 토큰 ID가 같았고 두 벡터도 허용오차 안에서 일치했습니다. 반올림한 코사인 유사도 1.0000만으로 벡터가 동일하다고 판단할 수는 없습니다. 이 예에서는 토큰 ID를 직접 비교했으므로, 마킹 절처럼 잘라낸 부분은 모델 입력에 포함되지 않았다고 확인할 수 있습니다. 마킹 절을 청크로 따로 만들면 그 내용이 길이 제한 안에 들어갑니다.

### 청크를 나누는 기준

청크를 나누는 기준은 세 가지가 흔합니다.

- **글자 수**: 정해진 글자 수마다 자릅니다. 구현이 쉽지만 문장이나 표의 중간에서 잘립니다. 잘린 문장이 양쪽 청크에서 모두 뜻을 잃지 않게, 앞 청크의 끝부분을 다음 청크의 앞에도 넣는 [[중첩]](overlap)을 흔히 둡니다.
- **문장**: 문장 경계에서 자르고, 정해진 길이가 찰 때까지 문장을 모읍니다.
- **문서 구조**: 제목(Markdown의 `##`, HTML의 `<h2>`)마다 자릅니다. 절 하나가 주제 하나인 문서에서 청크 하나가 주제 하나가 됩니다.

이 교재의 `corpus.split_chunks()`는 문서 구조로 자르고, 줄을 추가했을 때 약 600자를 넘으면 줄 경계에서 새 청크를 시작합니다. 한 줄이 600자보다 길면 그 줄은 그대로 남으므로 이 값은 엄격한 상한이 아닙니다. 코퍼스 120건 가운데 글을 뽑은 119건이 청크 487개가 됩니다. 제목이 없는 PDF는 줄 단위로만 나뉩니다.

짧은 청크는 좁은 주제를 담을 수 있지만, 문맥이나 여러 줄에 걸친 근거를 잃을 수도 있습니다. 품질 이슈 보고서의 "원인" 절은 "리드 프레임을 플라즈마 세정한 뒤 9시간이 지나 본딩했다."로 시작하며, 그 문장에는 보고서 번호가 없습니다. 그래서 청크마다 문서 번호, 문서 제목, 절 제목을 첫 줄에 붙입니다(`QIR-2026-014 W-07 NSOP 증가 > 원인`). 이 첫 줄도 임베딩에 들어가므로 "QIR-2026-014의 원인"을 묻는 질문과 이 청크가 가까워집니다(실습 8-1). 알맞은 청크 크기는 문서와 질문에 따라 다르므로, 후보 몇 가지를 평가 질문으로 측정해 고릅니다(9장).

## 메타데이터

:::요점
청크에 문서 번호, 상태, 개정, 날짜, 부서 같은 메타데이터를 붙여 두면 폐기된 구판을 검색 대상에서 빼거나, 모델에게 어느 문서가 최신인지 알려 줄 수 있습니다. 유사도는 내용이 비슷한지만 알려 주고, 그 문서가 지금 유효한지는 알려 주지 않습니다.
:::

[[메타데이터]](metadata)는 청크에 붙이는 문서 번호, 개정 번호, 상태(유효, 폐기), 유형, 날짜, 부서 같은 정보입니다. 메타데이터는 문서 목록(`corpus_목록.csv`)에 문서마다 한 행씩 있고(Markdown 문서는 front matter에도 같은 값이 있습니다), `split_chunks()`가 이 값을 청크마다 붙입니다. 쓰는 곳은 두 가지입니다.

- **검색 범위 좁히기**: 조건에 맞는 청크 안에서만 검색합니다. `searcher.search(question, where=is_valid)`는 상태가 "유효"인 청크만 검색합니다. 15장의 권한 필터도 같은 방식입니다.
- **프롬프트에 넣기**: 청크와 함께 개정 번호와 날짜를 넣어, 검색 결과끼리 값이 다를 때 적용 대상과 유효 상태를 판단할 단서를 모델에 줍니다. 사람이 원문을 찾아 확인할 수 있게 출처 번호도 붙입니다.

구판과 신판에 같은 문장이 많으면 두 버전의 청크가 질문에 비슷한 유사도를 받을 수 있습니다. 이 코퍼스의 다섯 문서는 구판이 함께 남아 있고, 구판과 신판은 관리 기준값 하나만 다릅니다. 두 판이 모두 검색되어 구판의 값이 답에 섞이는 것을 [[버전 충돌]](version conflict)이라고 합니다. 유사도로는 이 둘을 구분할 수 없으므로 메타데이터로 구분합니다.

## RAG 프롬프트

:::요점
RAG 프롬프트에는 검색 결과만 근거로 답하라는 지시, 근거가 없으면 찾지 못했다고만 답하라는 규칙, 출처 번호를 적으라는 지시를 넣습니다. 검색 결과에는 청크 번호와 메타데이터를 함께 넣어, 모델이 출처를 적고 최신 문서를 고를 수 있게 합니다.
:::

이 장의 예제가 쓰는 프롬프트(`RAG_PROMPT`)는 다음과 같습니다. 4장 "프롬프트 설계"의 요소로 보면, 검색 결과가 모델이 읽을 입력이고, 첫 줄의 "검색 결과만 근거로"와 "-"로 시작하는 세 줄이 [[제약]](constraint)입니다.

```text
아래 [검색 결과]만 근거로 질문에 답하세요.
- 문장마다 근거가 된 청크의 번호를 [SOP-WB-001#3]처럼 적습니다.
- 검색 결과에 답이 없으면 "검색한 문서에서 찾지 못했습니다"라고만 답합니다.
- 검색 결과끼리 내용이 다르면 날짜가 늦은 문서를 따르고, 내용이 다르다는 것을 함께 적습니다.

[검색 결과]
[SOP-PT-001#4] (상태 유효, 개정 3, 2026-05-25)
SOP-PT-001 패키지 테스트 작업 표준 > 4. 수율 관리
- 로트 수율이 97% 미만이면 로트를 홀드하고 테스트기술팀과 품질보증팀에 알린다.
…

[질문]
패키지 테스트에서 로트 수율이 몇 % 미만이면 로트를 홀드하나요?
```

- **검색 결과만 근거로**: 이 지시가 없으면 모델은 검색 결과와 학습한 일반 지식을 섞어 답합니다. 사내 기준과 업계 일반값이 다르면 어느 쪽을 말한 것인지 알 수 없습니다.
- **[[근거 없음 규칙]]**: 검색은 답이 없는 질문에도 상위 청크를 돌려줍니다(7장). 이 규칙이 없으면 모델은 관련은 있지만 답은 아닌 청크(예: 제품 QX64의 금형 온도를 물었는데 다른 제품 QX48의 값으로 답함)로 답을 지어냅니다. 합의한 문구를 받으면 모델이 전달받은 근거에서 답을 찾지 못했다고 판정할 수 있습니다. 그 문구만으로 코퍼스 전체에 답이 없다고 판정할 수는 없습니다.
- **[[출처 표기]](citation)**: 답의 문장마다 근거가 된 청크 번호를 적게 합니다. 사람이 원문을 열어 확인할 수 있고, 코드는 적힌 번호가 실제로 검색한 청크인지 검사할 수 있습니다.
- **충돌 처리**: 검색 결과끼리 값이 다를 때 고르는 기준을 적습니다. 기준은 메타데이터의 날짜가 있어야 쓸 수 있습니다.

이 예는 검색 결과 뒤에 질문을 둡니다. 긴 입력에서는 근거와 질문의 위치가 응답에 영향을 줄 수 있습니다. 사용 모델과 실제 문서로 위치를 비교합니다. 검색 결과를 많이 넣을수록 근거를 놓칠 가능성은 줄지만, 입력 토큰이 늘고 관련 없는 청크가 섞여 모델이 질문과 관계없는 청크의 값을 쓸 가능성이 커집니다. top-k도 청크 크기처럼 평가 질문으로 측정해 정합니다(9장).

:::예제 8-4 구판이 섞였을 때
구판이 따로 남아 있는 문서의 기준값을 묻는 질문 두 개(E28 컴파운드 해동 시간, E31 리드 코플래너리티)를 세 가지 방법으로 보냅니다. (가) 구판까지 검색하고 청크 글만 넣기, (나) 구판까지 검색하고 청크에 상태, 개정, 날짜를 붙여 넣기, (다) 유효한 문서만 검색하기. 응답에 신판의 값과 구판의 값 가운데 무엇이 나오는지 봅니다. 이 셀은 API를 6번 호출합니다.

```python
values = {'E28': ('6시간', '4시간'), 'E31': ('0.08mm', '0.10mm')}       # (신판의 값, 구판의 값)
for qid, (new, old) in values.items():
    question = questions[qid]['question']
    everything = searcher.search(question, k=4)                         # 구판도 검색 대상에 둡니다
    print(f'{qid} {question}\n  구판까지 검색한 청크: {[hit["chunk_id"] for hit in everything]}')
    for name, hits, with_meta in [('(가) 구판 포함, 메타데이터 없음', everything, False),
                                  ('(나) 구판 포함, 메타데이터 있음', everything, True),
                                  ('(다) 유효한 문서만 검색', searcher.search(question, k=4, where=is_valid), True)]:
        reply = llm.ask(rag_prompt(question, hits, with_meta), model='소형', max_tokens=2000)
        print(f'  {name}: 신판 값 {new in reply.text}, 구판 값 {old in reply.text}')
        print('    ', reply.text.strip().replace('\n', ' ')[:150])
```
:::

교재의 실행에서 (가)는 두 질문 모두 맞는 답을 내지 못했습니다. E28은 구판(`SOP-MD-002_R1`)의 4시간으로 답하고 신판의 6시간은 다른 문서의 값으로 덧붙였고, E31은 "0.10mm 또는 0.08mm"라고 답해 하나를 고르지 못했습니다. 청크 번호의 `_R1`, `_R3`만으로는 모델이 어느 쪽이 폐기된 문서인지 알 수 없습니다. (나)는 두 질문 모두 신판의 값을 답하고, 구판의 값은 폐기된 이전 개정의 값이라고 밝혔습니다. (다)는 구판이 검색되지 않으므로 신판의 값만 나왔습니다.

(나)와 (다)는 모두 맞았습니다. 다만 (나)는 프롬프트의 충돌 처리 기준을 모델이 따랐기 때문에 맞은 것이므로, 다른 질문이나 다음 실행에서는 따르지 않을 수 있습니다. (다)는 구판을 모델에 아예 보내지 않으므로 그 가능성이 없습니다. 폐기된 문서는 검색 대상에서 빼고, 유효한 문서끼리 값이 다를 때 모델이 최신 문서를 고를 수 있게 메타데이터를 함께 넣습니다.

## RAG가 틀리는 경우

:::요점
답을 진단할 때는 코퍼스에 근거가 있는지와 모델에 전달된 근거가 충분했는지를 확인합니다. 근거가 충분했는데 틀렸다면 생성 단계를 점검합니다.
:::

검색 결과에 정답 문서가 한 건 있어도 필요한 문단이 다른 청크에 있거나 여러 문서가 모두 필요하면 근거가 부족할 수 있습니다. 모델은 전달되지 않은 근거를 인용할 수 없지만 학습한 지식으로 정답을 맞힐 수는 있습니다. 이 경우에도 검색에 기반한 정답으로 평가하지 않습니다(9장).

<figure>
<svg viewBox="0 0 680 170" role="img" aria-label="질문에 대한 근거 진단. 코퍼스에 답이 없으면 근거 없음 응답이 적절합니다. 코퍼스에 답이 있지만 전달된 청크에 충분한 근거가 없으면 파싱, 검색, 청크 선택을 확인합니다. 전달된 근거가 충분한데 답을 틀리면 생성 단계의 지시와 충돌 처리 규칙을 확인합니다.">
<rect x="10" y="18" width="210" height="110" rx="8" fill="var(--sheet)" stroke="var(--line)"/>
<text x="115" y="44" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">코퍼스에 답이 없음</text>
<text x="115" y="74" text-anchor="middle" fill="var(--ink-soft)" font-size="12">근거 없음 응답을 확인</text>
<rect x="235" y="18" width="210" height="110" rx="8" fill="var(--amber-wash)" stroke="var(--amber)"/>
<text x="340" y="44" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">전달된 근거가 부족함</text>
<text x="340" y="74" text-anchor="middle" fill="var(--ink-soft)" font-size="12">파싱, 검색, 청크 선택을 확인</text>
<rect x="460" y="18" width="210" height="110" rx="8" fill="var(--teal-wash)" stroke="var(--teal)"/>
<text x="565" y="44" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">근거가 충분한데 틀림</text>
<text x="565" y="74" text-anchor="middle" fill="var(--ink-soft)" font-size="12">생성 지시와 충돌 처리 규칙 확인</text>
<text x="340" y="151" text-anchor="middle" fill="var(--ink-soft)" font-size="12">근거가 충분하려면 답에 필요한 모든 청크를 모델에 전달해야 합니다</text>
</svg>
<figcaption>코퍼스 전체와 실제 프롬프트에 포함된 청크를 각각 대조합니다.</figcaption>
</figure>

- 코퍼스에 답이 없다면 근거가 없다고 응답하는 것이 적절합니다.
- 코퍼스에 답이 있는데 파싱하지 못했거나 관련 청크를 찾지 못하면 인덱싱과 검색 단계의 문제입니다.
- 관련 청크를 일부만 전달했거나 답이 있는 문단을 누락했다면, 어떤 근거를 모델에 전달했는지 확인합니다.
- 전달된 근거가 충분한데 틀린 답이나 근거 밖의 내용을 만들었다면 생성 단계의 문제입니다.

유효한 문서끼리도 값이 충돌할 수 있습니다. E41의 개정 전 실행에서는 품질 이슈 보고서 QIR-2025-031의 12초와 회의록 MTG-20261116의 14초가 검색됐습니다. 그 실습은 날짜가 늦은 쪽을 우선하는 단순한 규칙을 사용합니다. 실제 적용 여부는 회의 결정이 표준의 개정 전에 효력이 있는지, 현장에 적용되는 시행일이 언제인지 등 문서 관리 규칙으로 정합니다. 적용 우선순위를 확정할 수 없으면 두 값과 출처를 보여 주고 확인을 요청합니다.

문서 안에 모델에게 보내는 지시문이 숨어 있으면, 그 문서가 검색될 때 지시문도 함께 입력에 들어갑니다. 이 코퍼스에도 그런 문서가 네 건 있습니다. 이 문제는 15장 "보안과 거버넌스"에서 다룹니다.

## 개념 확인 실습

실습은 장별 실습 노트북의 빈칸을 채워 실행합니다. 코드를 실행하기 전에 결과를 먼저 예측해 적고, 실행한 뒤 예측과 다른 부분을 이 장의 원리로 설명해 봅니다.

:::실습 8-1 청크에 제목이 없으면
품질 이슈 보고서 18건의 청크만 모아, 청크 첫 줄(문서 번호, 제목, 절 제목)이 있을 때와 뺐을 때 각각 벡터 인덱스를 만듭니다. 질문 "QIR-2026-014의 원인은 무엇이었나요?"로 검색했을 때 QIR-2026-014의 "원인" 절 청크가 몇 위에 오는지 두 경우 모두 먼저 `my_guess`에 적고, `bare`에 첫 줄을 뺀 청크 글의 목록을 만든 뒤 실행합니다. 두 순위의 차이를 청크 글에 무엇이 들어 있는지로 설명하면 끝납니다. API를 호출하지 않습니다.

```python
qir = [chunk for chunk in chunks if chunk['type'] == '품질 이슈 보고서']
target = next(index for index, chunk in enumerate(qir) if chunk['doc_id'] == 'QIR-2026-014' and chunk['section'] == '원인')
bare = []  # TODO: qir의 청크마다 첫 줄(문서 번호, 제목, 절 제목)을 뺀 글
my_guess = {'제목 있음': None, '제목 없음': None}  # TODO: 원인 절 청크의 순위

assert len(bare) == len(qir), '모든 청크에서 첫 줄을 제외한 본문을 만드세요.'
assert all(body == chunk['text'].partition('\n')[2] for body, chunk in zip(bare, qir)), '청크 순서와 제거한 줄을 확인하세요.'

question = 'QIR-2026-014의 원인은 무엇이었나요?'
for name, texts in [('제목 있음', [chunk['text'] for chunk in qir]), ('제목 없음', bare)]:
    scores = corpus.VectorIndex(texts).scores(question)
    print(f'{name}: 원인 절 청크 {list(np.argsort(-scores)).index(target) + 1}위(청크 {len(texts)}개 중), 예측 {my_guess[name]}')
print('제목 없는 원인 절 청크:', bare[target] if bare else '')
```

:::풀이
청크 글의 첫 줄이 제목이므로, 첫 줄바꿈 뒤의 글만 남깁니다.

```python
qir = [chunk for chunk in chunks if chunk['type'] == '품질 이슈 보고서']
target = next(index for index, chunk in enumerate(qir) if chunk['doc_id'] == 'QIR-2026-014' and chunk['section'] == '원인')
bare = [chunk['text'].split('\n', 1)[1] for chunk in qir]
my_guess = {'제목 있음': 1, '제목 없음': 20}

assert len(bare) == len(qir), '모든 청크에서 첫 줄을 제외한 본문을 만드세요.'
assert all(body == chunk['text'].partition('\n')[2] for body, chunk in zip(bare, qir)), '청크 순서와 제거한 줄을 확인하세요.'

question = 'QIR-2026-014의 원인은 무엇이었나요?'
for name, texts in [('제목 있음', [chunk['text'] for chunk in qir]), ('제목 없음', bare)]:
    scores = corpus.VectorIndex(texts).scores(question)
    print(f'{name}: 원인 절 청크 {list(np.argsort(-scores)).index(target) + 1}위(청크 {len(texts)}개 중), 예측 {my_guess[name]}')
print('제목 없는 원인 절 청크:', bare[target] if bare else '')
```

교재의 실행에서 원인 절 청크는 제목이 있을 때 87개 중 6위, 제목을 뺐을 때 73위였습니다. 제목을 뺀 청크에는 질문에 등장하는 "QIR-2026-014"와 "원인"이 없습니다. 다른 절도 같은 보고서 번호를 포함하고, 다른 보고서에도 "원인" 절이 있어서 제목을 붙여도 정답이 1위에 오르지는 않았습니다. 여러 후보에서 알맞은 근거를 고르는 리랭킹은 9장에서 다룹니다.
:::
:::

## 통합 실습 프로젝트 3단계

2단계까지의 도우미는 사내 문서를 몰라 "확인할 수 없다"고 답했습니다. 3단계에서는 질문마다 사내 문서를 검색해 검색 결과를 근거로 답하고, 답에 적힌 출처를 검사합니다. 2단계의 `needs_document`가 참인 문의에만 3단계의 `answer_with_documents()`를 사용하면 검색이 필요 없는 문의의 입력 토큰을 아낄 수 있습니다.

:::실습 P3 문서를 검색해 근거를 붙여 답하기
유효한 문서에서 청크 k개를 찾아 `rag_prompt()`로 만든 프롬프트를 1단계의 `answer()`에 전달합니다. 결과에 검색한 청크 번호(`hits`)와 응답에서 읽은 출처 번호(`sources`)를 기록합니다.

완료 기준

- 검색된 청크를 대괄호에 넣어 인용한 응답은 출처 검사를 통과합니다. 검색하지 않은 번호, 빠진 출처, 근거 없음 문구 뒤에 덧붙인 답은 "확인 필요"로 표시합니다.
- 합의한 근거 없음 문구만 반환하면 정상 응답으로 처리합니다. 실제 모델이 평가 질문마다 이 문구를 그대로 반환하는지는 완료 조건으로 삼지 않습니다.
- 첫 셀은 함수를 정의합니다. 다음 셀은 Mock 검사를 통과한 뒤 평가 질문 5개를 API로 보냅니다(기본 5회, 재시도 제외).

:::힌트
답에서 출처 번호는 `re.findall(r'\[([A-Z]+-[\w-]+#\d+)\]', text)`로 찾을 수 있습니다. 1단계의 `answer()`는 결과의 `question`에 보낸 글(여기서는 프롬프트 전체)을 넣으므로, 질문으로 다시 바꿔 둡니다.
:::

```python
RAG_ABSTAIN = '검색한 문서에서 찾지 못했습니다'


def answer_with_documents(question, k=4, search=None, respond=None):
    """사내 문서를 검색해 근거를 붙여 답합니다. 1단계 answer()의 결과에 hits와 sources를 더합니다"""
    raise NotImplementedError('answer_with_documents()를 작성하세요')  # TODO
```

```python
def mock_search(question, k, where):
    return [{'chunk_id': 'SOP-WB-001#3', 'text': '테스트 근거', 'status': '유효',
             'revision': '3', 'date': '2026-05-25'}]


for response, expected in [('기준 [SOP-WB-001#3]', '완료'), ('기준 [SOP-WB-999#1]', '확인 필요'),
                           (RAG_ABSTAIN, '완료'), (RAG_ABSTAIN + ' 다른 기준입니다.', '확인 필요')]:
    def mock_response(prompt):
        return {'answer': response, 'status': '완료', 'reason': 'end'}

    assert answer_with_documents('기준 확인', search=mock_search, respond=mock_response)['status'] == expected

for qid in ['E06', 'E24', 'E28', 'E41', 'E55']:
    result = answer_with_documents(questions[qid]['question'])
    print(f"[{result['status']}] {qid} {result['question']} (정답: {questions[qid]['answer']})")
    print(f"  → {result['answer'].strip().replace(chr(10), ' ')[:160]}")
    print(f"  검색 {result['hits']}, 출처 {result['sources']}, 사유 {result['reason']}")
```

:::풀이
검색, 프롬프트, 1단계의 `answer()`를 차례로 부르고, 답에 적힌 출처를 검색한 청크와 비교합니다.

```python
RAG_ABSTAIN = '검색한 문서에서 찾지 못했습니다'


def answer_with_documents(question, k=4, search=None, respond=None):
    """사내 문서를 검색해 근거를 붙여 답합니다. 1단계 answer()의 결과에 hits와 sources를 더합니다"""
    search = search if search is not None else searcher.search
    respond = respond if respond is not None else answer
    hits = search(question, k=k, where=is_valid)
    result = respond(rag_prompt(question, hits))
    result['question'] = question
    result['hits'] = [hit['chunk_id'] for hit in hits]
    response = result['answer'].strip()
    result['sources'] = sorted(set(re.findall(r'\[([A-Z]+-[\w-]+#\d+)\]', response)))
    if result['status'] == '완료':
        if response in {RAG_ABSTAIN, RAG_ABSTAIN + '.'}:
            result['reason'] = '근거 없음'
        elif response.startswith(RAG_ABSTAIN):
            result['status'], result['reason'] = '확인 필요', '근거 없음 문구 뒤에 텍스트가 있음'
        elif not result['sources']:
            result['status'], result['reason'] = '확인 필요', '출처 없음'
        elif set(result['sources']) - set(result['hits']):
            result['status'], result['reason'] = '확인 필요', '검색하지 않은 출처'
    return result
```

```python
def mock_search(question, k, where):
    return [{'chunk_id': 'SOP-WB-001#3', 'text': '테스트 근거', 'status': '유효',
             'revision': '3', 'date': '2026-05-25'}]


for response, expected in [('기준 [SOP-WB-001#3]', '완료'), ('기준 [SOP-WB-999#1]', '확인 필요'),
                           (RAG_ABSTAIN, '완료'), (RAG_ABSTAIN + ' 다른 기준입니다.', '확인 필요')]:
    def mock_response(prompt):
        return {'answer': response, 'status': '완료', 'reason': 'end'}

    assert answer_with_documents('기준 확인', search=mock_search, respond=mock_response)['status'] == expected

for qid in ['E06', 'E24', 'E28', 'E41', 'E55']:
    result = answer_with_documents(questions[qid]['question'])
    print(f"[{result['status']}] {qid} {result['question']} (정답: {questions[qid]['answer']})")
    print(f"  → {result['answer'].strip().replace(chr(10), ' ')[:160]}")
    print(f"  검색 {result['hits']}, 출처 {result['sources']}, 사유 {result['reason']}")
```

개정 전 E55의 응답은 근거를 찾지 못했다고 말한 뒤 관련 문서의 175℃를 참고로 덧붙였습니다. 개정 코드는 합의한 문구만 왔을 때 근거 없음으로 처리합니다. 그 밖의 답에는 검색한 청크의 출처가 있어야 합니다. 출처 번호가 검색 결과에 있다는 사실만으로 그 청크가 답을 뒷받침하는지는 알 수 없습니다. 실제 응답은 API 재실행 뒤 확인하며, 근거의 충분성과 정확도는 9장에서 평가합니다.
:::
:::

## 자가점검

**1.** 사내 기준값을 묻는 질문에 모델이 검색 없이 그럴듯한 숫자를 답했습니다. 왜 그렇습니까? RAG는 이것을 어떤 원리로 해결합니까?

:::정답
모델은 학습한 글의 패턴으로 다음 토큰을 이어 쓰는데, 사내 문서는 학습한 글에 없으므로 일반론이나 그럴듯한 숫자를 생성합니다. RAG는 질문할 때마다 관련 문서를 검색해 입력에 넣습니다. 모델은 입력과 관련된 근거를 사용해 답을 생성할 수 있습니다. 필요한 근거를 찾고 응답이 그 근거와 일치하는지 확인해야 합니다. 모델을 다시 학습시키지 않고 문서만 바꿔 최신 정보를 반영할 수 있습니다.
:::

**2.** PDF로 된 작업 표준을 검색 대상에 넣었더니 모든 청크에 "출력본은 최신 개정본이 아닐 수 있습니다"라는 줄이 들어갔습니다. 검색에 어떤 문제가 생깁니까? 스캔한 PDF는 어떤 문제가 있습니까?

:::정답
같은 안내 문구가 모든 청크에 들어가면 본문에 따른 점수 차이를 약하게 만들어 순위를 바꿀 수 있습니다. 파싱할 때 이런 노이즈를 뺍니다. 텍스트 레이어가 없는 스캔 PDF는 OCR을 적용하지 않으면 이미지 속 본문을 텍스트 검색에 사용할 수 없습니다.
:::

**3.** 2,000토큰짜리 설비 매뉴얼을 통째로 임베딩해 인덱스에 넣었습니다. 매뉴얼 끝부분의 알람 코드표를 묻는 질문이 이 매뉴얼을 잘 찾지 못합니다. 두 가지 원인을 들고, 어떻게 고칩니까?

:::정답
첫째, 교재 모델의 최대 입력 길이(512토큰)를 넘는 뒷부분은 잘려 벡터에 반영되지 않으므로 알람 코드표가 벡터에 없습니다. 둘째, 문서 전체를 하나의 벡터로 표현하면 관련 절의 정보가 다른 주제와 섞여 질문과의 유사도가 낮을 수 있습니다. 문서를 절 단위의 청크로 나누고, 청크마다 문서 번호와 제목, 절 제목을 붙여 임베딩합니다.
:::

**4.** 와이어 풀 강도 하한을 물었더니 RAG가 "5.0gf 또는 6.0gf입니다"라고 답했습니다. 검색 결과를 열어 보니 구판과 신판의 청크가 모두 있었습니다. 어떻게 고칩니까?

:::정답
버전 충돌입니다. 유사도로는 구판과 신판을 구분할 수 없으므로 메타데이터를 씁니다. 상태가 폐기인 청크를 검색 대상에서 빼고(메타데이터 필터), 프롬프트의 검색 결과에도 개정 번호와 날짜를 붙여 적용 대상과 유효 상태를 판단할 단서를 모델에 줍니다. 구판을 남겨야 하는 경우라도 필터로 기본 검색에서는 뺍니다.
:::

**5.** RAG 프롬프트에 근거 없음 규칙이 없으면 문서에 답이 없는 질문에 어떤 답이 나올 수 있습니까? 이 규칙의 문구를 정해진 문장으로 두면 무엇이 좋습니까?

:::정답
검색은 답이 없는 질문에도 상위 청크를 돌려주므로, 모델은 관련은 있지만 답이 아닌 청크(다른 제품의 값 등)나 학습한 일반 지식으로 답을 지어낼 수 있습니다. 정해진 문장만 받으면 코드에서 전달한 근거가 부족하다는 답으로 집계하거나 검토 요청으로 처리할 수 있습니다.
:::

**6.** RAG의 답이 틀렸습니다. 프롬프트를 고치기 전에 무엇을 먼저 확인합니까? 그 결과에 따라 고칠 곳이 어떻게 나뉩니까?

:::정답
코퍼스에 답이 있는지, 모델에 전달한 청크가 충분한지 차례로 확인합니다. 답이 없는 질문은 근거가 부족하다고 응답해야 합니다. 코퍼스에는 답이 있지만 청크를 전달하지 못했다면 파싱, 검색, 선택 단계를 점검합니다. 근거가 충분했다면 생성 지시와 충돌 처리 기준을 확인합니다.
:::

## 참고 문헌

- Lewis, P. 외 (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020. arXiv:2005.11401.
- Liu, N. F. 외 (2024). [Lost in the Middle: How Language Models Use Long Contexts](https://aclanthology.org/2024.tacl-1.9/). TACL 12, 157–173.
- intfloat/multilingual-e5-small 모델 카드: 512토큰을 넘는 입력은 잘린다(2026-11 확인).
- pypdf 문서: PDF의 글자 층에서 글을 뽑는 방법과 한계(2026-11 확인).
