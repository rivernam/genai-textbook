"""비전공자용 세미나 페이지(세미나/생성형AI_입문.html)를 만든다.

핵심원리 페이지(세미나/생성형AI_핵심원리.html)의 스타일, 조작 코드, 일부 그림 코드를 가져다 쓴다.
핵심원리 페이지를 고친 뒤에는 이 스크립트를 다시 실행한다: python 학습자료/tools/make_seminar_intro.py
입문 페이지만의 장면과 문장은 이 파일에서 고친다."""
import re, sys
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / '세미나'
SRC = DIR / '생성형AI_핵심원리.html'
OUT = DIR / '생성형AI_입문.html'
src = SRC.read_text(encoding='utf-8')

css = src[src.index('<style>') + 7:src.index('</style>')]
css = css.replace('/* VOICE work: 사내 엔지니어 대상 1시간 세미나, 교재와 같은 말투', '/* VOICE work: 원리를 처음 듣는 사내 직원 대상 50분 세미나, 쉬운 말')
js = src[src.index('<script>') + 8:src.index('</script>')]
head_js = js[:js.index('/* 0 표지')]
nav_js = js[js.index('/* 공통: 이동'):]


def block(marker):
    i = js.index(marker)
    j = js.index('\n/* ', i + 3)
    return js[i:j] + '\n'


def sub(text, a, b):
    assert text.count(a) == 1, a[:60]
    return text.replace(a, b)


cover_js = block('/* 0 표지')
temp_js = block('/* 3 temperature */')
temp_js = sub(temp_js, "const presets = [{T: 1, p: false}, {T: 0.3, p: false}, {T: 1.8, p: false}, {T: 1, p: true}];",
              "const presets = [{T: 1, p: false}, {T: 0.3, p: false}, {T: 1.8, p: false}];")
temp_js = sub(temp_js, 'scenes.temp = {steps: 3,', 'scenes.temp = {steps: 2,')
branch_js = block('/* 4 갈라지는 응답 */')
hal_js = block('/* 5b 환각 */')
ctx_js = block('/* 6 컨텍스트 */')
embed_js = block('/* 8 임베딩 지도 */')
wiki_js = block('/* 12 LLM Wiki */')
wiki_data = wiki_js[:wiki_js.index("  const Q = 'QX48")]
agent_js = block('/* 14 에이전트 루프 */')
inject_js = block('/* 15 인젝션 */')
summary_js = block('/* 16 정리 */')
summary_js = sub(summary_js, """    ['사실을 찾아보지 않는다', '환각, 지식 기준일', 'RAG와 출처 표기, 정답성과 충실도 평가'],
    ['모든 입력을 토큰 한 줄로 받는다', '요금과 컨텍스트 윈도우의 한계, 이력을 매번 다시 보내는 비용, 지시와 데이터를 확실히 구분 못함', '이력을 짧게 유지(요약, 오래된 이력 빼기), 청크, 코드로 막는 보안'],
    ['확률로 뽑는다', '응답이 매번 다름, 형식 어긋남', '구조화 출력, 평가셋, 코드로 하는 검사'],""",
"""    ['① 모든 입력을 토큰 한 줄로 받는다', '대화가 길면 요금이 늘고 앞 내용을 놓침, 문서 속 문장이 명령처럼 작동', '주제가 바뀌면 새 대화로 시작, 출처를 모르는 문서와 기밀은 넣지 않기'],
    ['② 확률로 뽑는다', '같은 질문에도 답이 매번 다름, 지시를 어길 수 있음', '원하는 형식과 예시를 적어 주기, 중요한 답은 다시 물어 비교'],
    ['③ 사실을 찾아보지 않는다', '그럴듯한 거짓(환각), 학습 뒤의 일을 모름', '숫자와 기준은 원문으로 확인, 출처를 함께 달라고 요청'],""")

P1, P2, P3 = '② 확률로 뽑는다', '① 토큰 한 줄로 받는다', '③ 사실을 찾아보지 않는다'

new_css = r"""
/* 입문판 추가 */
.props{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.prop{border-top:6px solid var(--teal);background:var(--sheet);border-radius:8px;padding:12px 14px;opacity:.18;transform:translateY(10px);transition:opacity .6s,transform .6s}
.prop.on{opacity:1;transform:none}
.prop svg{height:110px}
.prop h3{margin:6px 0 6px;font-size:1.05em;word-break:keep-all}
.prop ul{margin:0;padding-left:1.1em;font-size:.8em;color:var(--soft)}
.wob{animation:wob 1.3s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 100%}
@keyframes wob{from{transform:scaleY(.35)}to{transform:scaleY(1)}}
.slin{animation:slin 3s ease-in-out infinite}
@keyframes slin{0%{transform:translateY(-34px);opacity:0}35%{opacity:1}55%,100%{transform:none;opacity:1}}
.params{display:grid;grid-template-columns:repeat(24,minmax(0,1fr));gap:3px;margin:4px 0 10px}
.params i{aspect-ratio:1;background:var(--teal);opacity:.25;border-radius:2px;animation:tw 1.4s ease-in-out infinite alternate}
@keyframes tw{to{opacity:.95}}
.tline{font-size:clamp(22px,2.2vw,34px);min-height:2.6em;display:flex;flex-wrap:wrap;gap:6px;align-items:flex-start}
.tk{display:inline-flex;flex-direction:column;align-items:center;gap:4px}
.tk small{font-family:var(--mono);font-size:.5em;color:var(--soft)}
.tcount{font-size:.85em;color:var(--soft);margin:4px 0 0}
.fly{animation:flyin 1.1s ease-in-out both}
@keyframes flyin{from{transform:translate(var(--dx),var(--dy));opacity:.2}to{transform:none;opacity:1}}
.grow{animation:grow 1.4s ease-out both;transform-box:fill-box;transform-origin:50% 0}
@keyframes grow{from{transform:scale(.02,.02)}}
.prline{font-family:var(--mono);font-size:.82em;line-height:1.7}
.prline div.add{background:var(--amberw);border-left:3px solid var(--amber);padding-left:6px;animation:fadein .5s both}
.outside{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.summ h3{word-break:keep-all}
@media (max-width:900px){.props{grid-template-columns:minmax(0,1fr)}}
"""

slides = []


def slide(scene, minutes, part, title, text, fig, notes, h1=False):
    tag = 'h1' if h1 else 'h2'
    slides.append(f"""<!-- {len(slides) + 1} {scene} -->
<section class="slide" data-scene="{scene}" data-min="{minutes}">
 <header><p class="part">{part}</p><{tag}>{title}</{tag}></header>
 <div class="text">
{text}
 </div>
 {fig}
 <aside class="notes">{notes}</aside>
</section>
""")


slide('cover', 1, '사내 세미나, 약 45분', '생성형 AI는<br>어떻게 글을 쓰는가',
      '  <p>대규모 언어 모델(LLM, large language model)은 지금까지의 글 뒤에 올 조각 하나를 확률로 고르고, 그 조각을 붙여 다시 다음 조각을 고릅니다.</p>\n  <p class="key">오늘은 이 한 문장에서 나오는 세 가지 성질을 봅니다.</p>',
      '<div class="fig">\n  <div class="panel"><div class="gen-line" id="genLine"></div></div>\n  <div class="cands" id="genCands"></div>\n  <p class="cap">후보의 확률은 설명을 위해 정한 값입니다.</p>\n </div>',
      '1분. 오른쪽 그림에서 모델이 매번 후보 전체에 확률을 매기고 하나를 고르는 것만 짚습니다. 조작: → 키나 스페이스로 넘기고, N으로 발표자 노트를 엽니다.', h1=True)

slide('three', 2, '오늘의 순서', '오늘 볼 것은 세 가지 성질입니다',
      '  <p data-s="0">모델은 지시, 질문, 문서를 모두 글 조각(토큰) 한 줄로 받습니다. 누가 쓴 글인지 확실히 가리지 못합니다.</p>\n  <p data-s="1">모델은 다음 조각을 확률로 뽑습니다. 그래서 답이 매번 다르고, 지시를 어길 수도 있습니다.</p>\n  <p data-s="2">모델은 사실을 찾아보지 않습니다. 그럴듯한 글을 만들 뿐입니다.</p>',
      '<div class="fig"><div class="props" id="props"></div><p class="cap">이 순서로 봅니다. 화면마다 맨 위에 해당하는 번호를 붙였습니다.</p></div>',
      '2분. 카드를 하나씩 켜며 세 성질을 소개하고, 오늘의 화면이 셋 중 어디에 걸리는지 아래 목록으로 보여 줍니다. 마지막 화면에서 이 셋으로 다시 정리합니다.')

slide('tok', 3, P2 + ': 토큰', '모델은 글을 조각(토큰)으로 나눠 읽습니다',
      '  <p data-s="0">토큰은 모델이 읽고 쓰는 글의 조각입니다. 낱말보다 작은 경우가 많습니다.</p>\n  <p data-s="1">조각마다 번호가 붙고, 모델은 글자가 아니라 이 번호를 받습니다.</p>\n  <p data-s="2" class="key">요금과 입력 한도는 글자 수가 아니라 토큰 수로 셉니다. 한국어는 같은 뜻이라도 토큰이 더 많이 나오기 쉽습니다.</p>',
      '<div class="fig"><div class="panel"><div class="tline" id="tokLine"></div><p class="tcount" id="tokCount"></p></div><div class="panel" id="tokCmp" style="min-height:5em"></div><p class="cap">나뉘는 위치와 번호는 설명용입니다. 실제로는 모델마다 다릅니다.</p></div>',
      '3분. 문장이 조각으로 쪼개지는 모습, 조각이 번호로 바뀌는 모습, 영어 문장과 조각 수를 비교하는 모습을 차례로 보입니다. 어휘는 자주 붙어 나오는 조각을 묶어 만듭니다(BPE, byte pair encoding). 영어가 많은 글로 만든 어휘에는 한국어 조각이 적게 묶여, 한국어가 더 잘게 나뉩니다.')

slide('ctx', 3, P2 + ': 대화', '모델은 대화를 기억하지 않습니다. 매번 처음부터 다시 받습니다',
      '  <p data-s="0">대화를 이어 가려면 앞의 질문과 답을 매번 다시 보냅니다. 맨 앞에는 서비스를 만든 개발자가 미리 넣어 둔 지시문(시스템 프롬프트)이 붙습니다.</p>\n  <p data-s="1">모델은 누가 한 말인지 표시만 붙여 그 전부를 한 줄의 글로 이어 받고, 그 끝에 이어질 조각을 씁니다.</p>\n  <p data-s="2" class="key">대화가 길어질수록 요청 하나가 커지고, 요금이 빨리 늘고, 한 번에 넣을 수 있는 양(컨텍스트 윈도우)의 한도에 가까워집니다.</p>',
      '<div class="fig" id="ctxFig"></div>',
      '3분. 첫 그림은 우리가 보내는 메시지 목록, 두 번째는 모델이 실제로 받는 글 한 줄입니다. 세 번째 그래프의 수치는 예시입니다(지시문 400, 질문 60, 답 300토큰). 6번 보낸 입력의 합은 8,160토큰입니다.')

slide('temp', 4, P1 + ': 다음 조각 뽑기', '모델은 다음 조각의 확률을 매기고, 그중 하나를 뽑습니다',
      '  <p data-s="0">후보마다 확률을 매기고, 주사위를 굴리듯 하나를 뽑습니다. 같은 문장에서도 매번 다른 조각이 뽑힐 수 있습니다.</p>\n  <p data-s="1">온도(temperature)는 뽑기를 얼마나 들쭉날쭉하게 할지 정하는 설정의 이름입니다. 온도를 낮추면 1위가 거의 늘 뽑힙니다.</p>\n  <p data-s="2">온도를 높이면 확률이 고르게 퍼져 낮은 후보도 자주 뽑힙니다.</p>',
      '<div class="fig">\n  <div class="panel mono" style="font-size:.95em">와이어 본딩이 끝나면 칩을 보호하려고 <span class="cursor"></span></div>\n  <div class="ctrls">\n   <label for="tRange">온도(들쭉날쭉한 정도) <b id="tVal" class="mono">1.00</b></label>\n   <input id="tRange" type="range" min="0" max="2" step="0.05" value="1">\n   <label hidden><input id="topP" type="checkbox"> top-p</label>\n   <button class="btn" id="drawBtn">10번 뽑기</button>\n  </div>\n  <div class="cands" id="tCands"></div>\n  <div class="panel"><span class="cap">뽑힌 조각</span><div id="tDraws" style="min-height:2.2em"></div></div>\n  <p class="cap">막대 옆 ×n은 10번 중 뽑힌 횟수입니다. 확률은 설명용 값이고, 뽑기는 이 화면에서 실제로 확률대로 뽑습니다.</p>\n </div>',
      '4분. 화면에 들어오면 자동으로 10번 뽑습니다. "10번 뽑기"를 다시 눌러 매번 결과가 다른 것을 보입니다. → 키로 온도를 0.3, 1.8로 바꾸며 막대 높이와 뽑기 결과를 비교합니다. 온도를 0으로 해도 서버 사정으로 답이 완전히 같지 않을 수 있습니다(교재 1장).')

slide('branch', 2, P1 + ': 갈라지는 답', '조각 하나가 달라지면 뒤의 글 전체가 달라집니다',
      '  <p>뽑힌 조각이 다음 입력이 됩니다. 앞에서 한 조각만 달라도 그 뒤가 모두 바뀝니다.</p>\n  <p class="key" data-s="3">같은 질문에도 답이 매번 다를 수 있습니다. 업무에 쓸 때는 이것을 전제로 만듭니다.</p>',
      '<div class="fig">\n  <div class="panel mono">와이어 본딩이 끝나면 칩을 보호하려고</div>\n  <div id="branchRows"></div>\n  <p class="cap">같은 질문을 세 번 보낸 모습을 그린 예시입니다. 노란 칸은 1회 답과 처음 달라진 조각입니다.</p>\n </div>',
      '2분. → 키로 1회, 2회, 3회 답을 차례로 보입니다. 같은 문의를 다시 분류하면 결과가 바뀔 수 있다는 것으로 연결합니다.')

slide('prompt', 4, P1 + ': 프롬프트와 구조화 출력', '지시는 확률을 옮길 뿐, 보장하지 않습니다',
      '  <p data-s="0">모델에 보내는 지시문(프롬프트)을 바꾸면 후보의 확률이 바뀝니다.</p>\n  <p data-s="1">답의 목록과 예시를 적을수록 원하는 답 쪽으로 확률이 옮겨 갑니다.</p>\n  <p data-s="2" class="key warn">그래도 지시만으로는 목록 밖의 답이 나올 확률이 0이 되지 않습니다.</p>\n  <p data-s="3">그래서 만드는 쪽에서는 지시문과 별도로 "구조화 출력" 설정을 켜, 목록 밖의 후보를 아예 뽑지 못하게 막습니다. 다만 고른 값이 맞는지는 따로 확인합니다.</p>',
      '<div class="fig"><div class="panel prline" id="prLine"></div><div id="prSet"></div><div class="cands" id="prC"></div><div class="panel outside"><span class="cap">목록(설비, 품질, 기타) 밖의 답이 나올 확률</span><span class="big" id="prOut"></span></div></div>',
      '4분. → 키마다 지시문에 한 줄씩 더해지고(노란 줄), 확률이 옮겨 가는 것을 봅니다. 확률은 설명용 값입니다. 마지막 단계의 구조화 출력은 모델이 조각을 고를 때마다 정해진 형식(스키마)에 어긋나는 후보를 지웁니다. "멈춘 설비"가 긴급인지 같은 판단은 여전히 모델의 확률이 정하므로, 정답을 아는 문의로 따로 채점합니다.')

slide('train', 3, P3 + ': 학습', '모델은 글을 이어 쓰는 데서 시작해 답하는 법을 배웁니다',
      '  <p data-s="0">학습은 모델 속 수십억 개의 숫자(파라미터)를 조금씩 고치는 일입니다. 처음에는 엄청난 양의 글로 다음 조각 맞히기만 배웁니다.</p>\n  <p data-s="1">질문과 모범 답으로 다시 배우면 질문에 답하는 법을 익힙니다.</p>\n  <p data-s="2">사람이 더 낫다고 고른 답 쪽으로 다듬습니다.</p>\n  <p data-s="2" class="key">배운 내용은 숫자 속에 녹아 있을 뿐, 답할 때 원래 글을 찾아보지 않습니다.</p>',
      '<div class="fig"><div class="panel"><span class="cap">모델 속 숫자(파라미터)를 조금씩 고치는 모습</span><div class="params" id="params"></div><div class="stages" id="stages" style="grid-template-columns:repeat(3,minmax(0,1fr))"></div></div><div class="panel" id="trainPanel" style="flex:1"></div></div>',
      '3분. 핵심은 첫 단계입니다. 글 이어 쓰기만 배운 모델은 질문을 받아도 답하지 않고 비슷한 질문을 이어 씁니다. 답하는 법은 뒤 단계에서 배웁니다. 둘째 단계는 SFT(supervised fine-tuning), 셋째 단계는 RLHF(reinforcement learning from human feedback) 같은 방법입니다. 정답을 확인할 수 있는 문제로 더 학습해 풀이를 먼저 쓰는 모델(thinking 모델)도 있습니다(교재 2장).')

slide('hal', 3, P3 + ': 환각', '그럴듯한 것과 사실인 것은 다릅니다',
      '  <p data-s="0">모델은 사실을 확인하지 않고, 그럴듯한 다음 조각을 고릅니다.</p>\n  <p data-s="1">학습하지 않은 회사 문서의 내용도 그럴듯하게 만들어 냅니다(환각).</p>\n  <p data-s="2">학습한 글이 끝난 날(지식 기준일) 뒤의 일도 모릅니다.</p>\n  <p data-s="2" class="key">그래서 필요한 문서를 찾아 입력에 넣어 줍니다. 이것이 RAG(retrieval-augmented generation, 검색 증강 생성)입니다.</p>',
      '<div class="fig"><div class="panel mono" id="halLine" style="font-size:.95em"></div><div class="cands" id="halC"></div><div id="halMore"></div></div>',
      '3분. 모델은 이 회사의 문서를 학습하지 않았지만 50μm 같은 그럴듯한 숫자의 확률이 높습니다(설명용 값). 가상 회사 문서의 실제 기준은 40μm입니다. 마지막 그림은 모델이 모르는 기간이 출시 뒤에도 계속 길어진다는 뜻입니다.')

slide('book', 4, P3 + ': RAG', 'RAG는 오픈북 시험입니다',
      '  <p data-s="0">모델은 학습한 기억만으로 답합니다. 책을 덮고 보는 시험과 같습니다.</p>\n  <p data-s="1">RAG는 질문마다 회사 문서함에서 관련 문서를 찾아 입력에 붙여 줍니다.</p>\n  <p data-s="2">"찾은 문서만 근거로 답하고 출처를 적으라"고 지시합니다.</p>\n  <p data-s="3" class="key warn">찾은 문서가 지금도 유효한 최신 버전인지는 검색이 알려 주지 않습니다. 문서의 상태 정보로 폐기된 이전 버전을 따로 뺍니다.</p>',
      '<div class="fig"><div style="position:relative;flex:1;min-height:260px"><svg id="bkSvg" viewBox="0 0 900 400" preserveAspectRatio="xMidYMid meet"></svg></div><div id="bkPanel"></div></div>',
      '4분. 첫 장면은 문서 없이 답하는 모델입니다(앞 화면의 50μm). 다음 장면에서 돋보기가 문서함을 훑고, 관련 문서 세 건이 입력으로 날아옵니다. 셋째 장면에서 문서에 근거한 답과 출처가 나옵니다. 마지막은 문서가 개정될 때 생기는 문제입니다. 옛 규정과 새 규정은 문장이 거의 같아 검색으로는 구분되지 않으므로, 문서마다 붙여 둔 상태 정보로 옛 규정을 뺍니다.')

slide('embed', 4, P3 + ': 뜻으로 찾기', '검색은 낱말이 같은 문서가 아니라 뜻이 가까운 문서를 찾습니다',
      '  <p data-s="0">검색 시스템은 문서마다 "뜻 지도" 위의 자리를 정해 둡니다. 전문 용어로 임베딩이라고 합니다.</p>\n  <p data-s="1">자리를 정하는 모델은 뜻이 비슷한 글이 가까이 놓이도록 학습됩니다.</p>\n  <p data-s="2">질문도 점으로 바꾸고, 가장 가까운 문서를 찾습니다.</p>\n  <p data-s="3" class="key">낱말이 달라도 뜻으로 찾습니다. 다만 검색이 문서를 못 찾으면 모델도 답할 수 없습니다.</p>',
      '<div class="fig">\n  <div class="ctrls" id="embBtns"></div>\n  <div style="position:relative;flex:1;min-height:300px"><svg id="embSvg" viewBox="0 0 800 470" preserveAspectRatio="xMidYMid meet"></svg></div>\n  <div class="grid2" id="embLists"></div>\n  <p class="cap"><b style="color:var(--teal)">●</b> 다이싱 <b style="color:var(--amber)">●</b> 와이어 본딩 <b style="color:var(--green)">●</b> 몰딩 <b style="color:var(--soft)">●</b> 설비. 설명용 배치입니다. 거리가 가까울수록 검색 순위가 높습니다.</p>\n </div>',
      '4분. 첫 그림은 학습 전이라 뜻과 무관하게 흩어져 있습니다. → 키로 학습 뒤 모습(공정별로 모임)을 보입니다. 질문 1은 문서의 "칩핑"이라는 낱말을 쓰지 않아도 가까운 문서를 찾습니다. 질문 2는 알람 코드가 매뉴얼에 그대로 나오므로 키워드 검색은 1위로 찾고, 임베딩 검색은 3위로 찾습니다. 실제 시스템은 두 검색을 함께 씁니다. 키워드 검색은 낱말이 그대로 든 문서를 찾는 검색입니다. 검색이 정답 문서를 몇 위 안에 가져오는지 미리 확인해 두는 것도 만드는 쪽의 일입니다.')

slide('wiki', 3, P3 + ': LLM Wiki', '흩어진 내용은 미리 정리해 두면 한 번에 찾습니다',
      '  <p data-s="0">RAG는 찾은 몇 조각만 봅니다. 여러 문서에 흩어진 진행 과정은 빠지기 쉽습니다.</p>\n  <p data-s="1">LLM Wiki는 문서가 들어올 때마다 LLM이 주제별 요약 페이지를 고쳐 둡니다. 질문하면 그 페이지를 읽습니다.</p>\n  <p data-s="2" class="key warn">틀린 정리도 페이지에 남으므로, 문장마다 출처를 붙이고 사람이 검토합니다.</p>',
      '<div class="fig" id="wikiFig"></div>',
      '3분. 첫 장면은 RAG에 진행 과정을 묻는 장면입니다. 검색된 조각이 2026년 보고서에 모여 있어 2025년의 첫 발생과 11월의 결정이 빠집니다(설명용 검색 결과). 다음 장면에서 원본 다섯 건이 날짜 순으로 들어오며 페이지가 저절로 채워집니다. [검토 필요]는 원본끼리 값이 달라 사람이 정해야 하는 곳입니다. Karpathy가 공개한 방식이고, 교재 10장에 예제가 있습니다.')

slide('model', 2, P3 + ': 모델 바꾸기', '모르는 사실은 문서로 넣고, 말투와 형식은 학습으로 바꿉니다',
      '  <p>모르는 사실이 필요하면 문서로 넣습니다(RAG). 문서는 바뀌면 바로 반영됩니다.</p>\n  <p>지시해도 답하는 형식이나 판단 기준을 못 지키면, 모델을 더 학습시키는 방법(파인튜닝)을 검토합니다. 데이터와 장비, 시간이 듭니다.</p>\n  <p class="key">바뀌는 사실은 문서로, 말투와 형식은 학습으로.</p>',
      '<div class="fig" id="modelFig"></div>',
      '2분. 바뀌는 사실(기준값)을 학습으로 넣으려 하지 말고 문서로 넣는다는 점을 강조합니다. 학습 비용을 줄이는 방법(LoRA, 양자화)은 엔지니어용 세미나와 교재 11~12장에 있습니다.')

slide('agent', 3, P1 + ': 에이전트', '에이전트: 모델이 다음 할 일을 정하고, 코드가 실행합니다',
      '  <p data-s="0">AI가 문서를 찾아보거나 시스템을 다루게 만든 것을 에이전트라고 합니다.</p>\n  <p data-s="1">모델은 글만 쓸 수 있어서, "이 문서를 찾아 달라"는 요청을 글로 씁니다.</p>\n  <p data-s="2">모델을 감싼 프로그램이 요청을 확인해 대신 실행하고, 결과를 붙여 다시 묻습니다.</p>\n  <p data-s="4" class="key warn">위험한 일(문서 고치기, 메일 보내기)은 지시문이 아니라 프로그램의 검사와 사람 승인으로 막습니다.</p>',
      '<div class="fig">\n  <div style="position:relative;min-height:240px;flex:1"><svg id="agSvg" viewBox="0 0 820 360" preserveAspectRatio="xMidYMid meet"></svg></div>\n  <div class="panel ag" id="agLog"></div>\n </div>',
      '3분. → 키로 한 단계씩: 모델이 문서 검색을 요청 → 프로그램이 확인하고 실행 → 결과를 붙여 다시 물음 → 문서 읽기 → 답과 출처. 왼쪽 막대는 요청 하나의 크기(예시 수치)로, 결과를 붙일수록 커집니다. 프로그램의 확인 칸 가운데 마지막 "사람 승인"은 문서를 고치는 것처럼 되돌리기 어려운 요청에만 켜집니다. 지시문에 "고치지 마"라고 적는 것은 확률을 낮출 뿐이라는 점을 지시문 화면과 연결합니다.')

slide('inject', 3, P2 + ': 보안', '모델은 지시와 데이터를 확실히 구분하지 못합니다',
      '  <p data-s="0">개발자의 지시, 사용자의 질문, 검색해 온 문서는 출처가 다릅니다.</p>\n  <p data-s="1">하지만 모델은 모두 한 줄의 토큰으로 받습니다. 그래서 문서에 숨은 문장이 지시처럼 작동할 수 있습니다(프롬프트 인젝션).</p>\n  <p data-s="2" class="key">모델이 구분해 주길 기대하지 말고, 넣는 문서와 도구 권한을 코드로 막습니다.</p>',
      '<div class="fig" id="injFig"></div>',
      '3분. 첫 그림에서 세 출처를 색으로 구분해 보이고, 다음 단계에서 색이 사라진 한 줄로 합칩니다. 셋째 단계는 두 가지 피해(지시처럼 작동, 틀린 값이 근거가 됨)입니다. 막는 방법(검색할 문서의 출처 제한, 권한, 사람 승인)은 말로만 짚습니다.')

slide('summary', 2, '정리', '세 가지 성질이 오늘의 모든 주의점을 만듭니다',
      '  <p>LLM은 모든 입력을 토큰 한 줄로 받고, 확률로 뽑고, 사실을 찾아보지 않습니다.</p>\n  <p data-s="3" class="key">AI의 답은 초안입니다. 숫자와 기준은 원문으로 확인하는 것이 사람의 몫입니다.</p>\n  <p class="cap">원리를 더 알고 싶다면 사내 생성형 AI 교재 1~3장을 보세요.</p>',
      '<div class="fig"><div class="summ" id="summ"></div></div>',
      '2분. → 키로 세 열을 차례로 켜며 오늘 본 장면을 다시 짚습니다. 질문을 받습니다.')

summary_js = sub(summary_js, 'scenes.summary = {steps: 4,', 'scenes.summary = {steps: 3,')
summary_js = sub(summary_js, '<p>생기는 일: ${a}</p><p class="to">→ ${b}</p>', '<p>생기는 일: ${a}</p><p class="to">내가 쓸 때: ${b}</p>')
summary_js = sub(summary_js, "opacity:${n > i ? 1 : .25}", "opacity:${n >= i ? 1 : .25}")

new_js = r"""
/* 세 가지 성질 */
{
  const P = [
    ['① 토큰 한 줄로 받는다', `<svg viewBox="0 0 200 110">${['지시','질문','문서'].map((t,i)=>`<g class="slin" style="animation-delay:${i*.4}s"><rect x="${8+i*64}" y="40" width="58" height="34" rx="5" fill="${['var(--wash)','var(--amberw)','var(--sheet)'][i]}" stroke="${['var(--teal)','var(--amber)','var(--soft)'][i]}" stroke-width="2"/><text x="${37+i*64}" y="63" text-anchor="middle" font-size="15" fill="var(--ink)">${t}</text></g>`).join('')}<line x1="8" x2="194" y1="88" y2="88" stroke="var(--ink)" stroke-width="3"/></svg>`, ['글을 조각으로 나눠 읽기', '대화를 기억하지 않음', '문서 속 숨은 명령(보안)']],
    ['② 확률로 뽑는다', `<svg viewBox="0 0 200 110">${[[30,.5],[75,.9],[120,.35],[165,.2]].map(([x,h],i)=>`<rect class="wob" style="animation-delay:${i*.3}s" x="${x-16}" y="${100-h*90}" width="32" height="${h*90}" rx="4" fill="var(--teal)" opacity=".7"/>`).join('')}<line x1="5" x2="195" y1="100" y2="100" stroke="var(--line)" stroke-width="2"/></svg>`, ['다음 조각 뽑기', '매번 달라지는 답', '지시문의 힘과 한계', 'AI가 도구를 쓰는 방식(에이전트)']],
    ['③ 사실을 찾아보지 않는다', `<svg viewBox="0 0 200 110"><rect x="12" y="14" width="120" height="50" rx="12" fill="var(--wash)" stroke="var(--teal)" stroke-width="2"/><text x="72" y="46" text-anchor="middle" font-size="18" fill="var(--ink)">50μm?</text><rect x="140" y="40" width="44" height="60" rx="4" fill="var(--sheet)" stroke="var(--soft)" stroke-width="2"/><line x1="138" y1="38" x2="186" y2="102" stroke="var(--red)" stroke-width="4"/><text x="72" y="96" text-anchor="middle" font-size="13" fill="var(--soft)">문서를 보지 않고 답함</text></svg>`, ['학습과 그럴듯한 거짓(환각)', '문서를 찾아 붙이기(RAG)', '뜻으로 찾는 검색', '미리 정리해 두는 위키', '모델을 더 학습시키기']],
  ];
  scenes.three = {steps: 2, render(n) {
    $('#props').innerHTML = P.map(([h, svg, L], i) => `<div class="prop ${i <= n ? 'on' : ''}">${svg}<h3>${h}</h3><ul>${L.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>`).join('');
  }};
}

/* 토큰 */
{
  const KO = [['와이어', 48213], [' 본딩', 91027], ['이', 12], [' 끝나', 30554], ['면', 377], [' 칩', 66120], ['을', 18], [' 보호', 70031], ['합니다', 2140]];
  const EN = ['Protect', ' the', ' chip', ' after', ' wire', ' bonding'];
  scenes.tok = {steps: 2, render(n) {
    const L = $('#tokLine');
    if (n === 0) {
      L.innerHTML = '<span class="fadein">와이어 본딩이 끝나면 칩을 보호합니다</span>'; $('#tokCount').textContent = '';
      setTimeout(() => { if (sub === 0 && slides[cur].dataset.scene === 'tok') { L.innerHTML = KO.map(([t], i) => `<span class="tok pop" style="animation-delay:${i * .15}s">${esc(t.trim())}</span>`).join(''); $('#tokCount').textContent = `조각 ${KO.length}개`; } }, 900);
    } else {
      L.innerHTML = KO.map(([t, id], i) => `<span class="tk"><span class="tok">${esc(t.trim())}</span><small class="${n === 1 ? 'pop' : ''}" style="animation-delay:${i * .12}s">${id}</small></span>`).join('');
      $('#tokCount').textContent = `조각 ${KO.length}개 → 모델이 받는 것: ${KO.map(x => x[1]).join(', ')}`;
    }
    $('#tokCmp').innerHTML = n < 2 ? '<span class="cap">→ 키를 누르면 같은 뜻의 영어 문장과 비교합니다.</span>' :
      `<b>같은 뜻의 영어 문장</b><div class="tline" style="font-size:1.2em;margin-top:6px">${EN.map((t, i) => `<span class="tok pop" style="animation-delay:${i * .15}s">${esc(t.trim())}</span>`).join('')}</div><p class="tcount">조각 ${EN.length}개 (한국어 문장은 ${KO.length}개)</p>`;
  }};
}

/* 학습(입문) */
{
  const ST = [['1. 글 이어 쓰기', '엄청난 양의 글로 다음 조각 맞히기'], ['2. 답하는 법', '질문과 모범 답의 쌍'], ['3. 더 나은 답', '두 답 중 사람이 고른 쪽']];
  const Q = '다이싱 공정에서 칩핑은 무엇인가요?';
  const A = [
    [['a', '다이싱 공정에서 칩핑은 무엇인가요?\n다이 어태치 공정에서 보이드는 무엇인가요?\n와이어 본딩 공정에서 와이어 스윕은 무엇인가요?'], ['cap', '글 이어 쓰기만 배운 모델: 질문에 답하지 않고, 비슷한 질문을 이어 씁니다.']],
    [['a', '칩핑은 다이싱할 때 칩의 가장자리가 깨져 떨어져 나가는 불량입니다.'], ['cap', '질문 다음에 답이 오는 형식을 익혔습니다.']],
    [['a', '칩핑은 웨이퍼를 자를 때 칩 가장자리가 깨져 나가는 불량입니다. 회사의 허용 기준은 사내 작업 표준을 확인하세요.'], ['cap', '사람이 더 낫다고 고른 쪽(정확하고, 쓸모 있고, 모르는 것을 단정하지 않는 답)으로 다듬었습니다.']],
  ];
  scenes.train = {steps: 2, render(n) {
    if (!$('#params').children.length) $('#params').innerHTML = Array.from({length: 72}, (_, i) => `<i style="animation-delay:${(i * 37 % 17) / 10}s"></i>`).join('');
    $('#stages').innerHTML = ST.map(([h, p], i) => `<div class="stage ${i === n ? 'on' : ''}"><h4>${esc(h)}</h4><p>${esc(p)}</p></div>`).join('');
    $('#trainPanel').innerHTML = `<div class="chat"><div class="bub q fadein">${esc(Q)}</div>` + A[n].map(([k, t], i) =>
      k === 'cap' ? `<p class="cap fadein" style="animation-delay:${i * .3 + .3}s">${esc(t)}</p>` : `<div class="bub a fadein" style="animation-delay:${i * .3 + .3}s">${esc(t)}</div>`).join('') + '</div><p class="cap">답은 단계의 차이를 보이려고 쓴 예시입니다.</p>';
  }};
}

/* 프롬프트와 구조화 출력 */
{
  const W = ['설비 고장 같아요', '설비', '장비 문제', '품질', '기타', '긴급!'];
  const OK = [0, 1, 0, 1, 1, 0];
  const D = [[.30, .24, .16, .12, .06, .12], [.10, .58, .08, .14, .06, .04], [.04, .82, .03, .07, .03, .01]];
  const LINES = ['다음 문의를 분류해 줘.', '문의: 3호기 와이어 본더가 멈췄어요'];
  const ADD = ['설비, 품질, 기타 중 하나로만 답해.', '예) "몰딩 기포가 늘었어요" → 품질 / "회의실 예약" → 기타'];
  scenes.prompt = {steps: 3, render(n) {
    const k = Math.min(n, 2), lines = LINES.concat(ADD.slice(0, k));
    $('#prLine').innerHTML = lines.map((t, i) => `<div class="${i >= 2 ? 'add' : ''}" style="${i >= 2 && i - 2 < k - 1 ? 'animation:none' : ''}">${esc(t)}</div>`).join('') + '';
    $('#prSet').innerHTML = n === 3 ? '<div class="panel fadein" style="border:2px solid var(--green)"><b>설정: 구조화 출력 켬</b> <span class="cap">지시문이 아니라 모델을 부르는 쪽의 설정</span><br>답은 설비, 품질, 기타 중 하나만 가능</div>' : '';
    let p = D[k].slice(), cls = W.map(() => '');
    if (n === 3) { const s = p.reduce((a, x, i) => a + (OK[i] ? x : 0), 0); p = p.map((x, i) => OK[i] ? x / s : 0); cls = OK.map(o => o ? '' : 'cut'); }
    const best = p.indexOf(Math.max(...p)); cls[best] = cls[best] || 'pick';
    if ($('#prC').children.length !== W.length) candRows($('#prC'), W.map(w => ({w, p: 0})));
    updateCands($('#prC'), W.map((w, i) => ({w, p: p[i], cls: cls[i]})));
    const out = p.reduce((a, x, i) => a + (OK[i] ? 0 : x), 0);
    $('#prOut').innerHTML = `<span class="${out > 0 ? 'bad' : 'ok'}">${Math.round(out * 100)}%</span>`;
  }};
}

/* RAG: 오픈북 */
{
  const BOOKS = ['다이싱 작업 표준', '다이싱 소 운용 매뉴얼', '몰딩 작업 표준', '와이어 본딩 작업 표준', '설비 정기 점검표', 'BG256 뒷면 칩핑 불량', '와이어 본더 운용 매뉴얼', '몰딩 컴파운드 보관 기준'];
  const HIT = [0, 1, 5];
  const by = i => 62 + i * 40;
  function shelf(n) {
    let s = `<g opacity="${n === 0 ? .35 : 1}"><rect x="620" y="14" width="270" height="372" rx="10" fill="var(--sheet)" stroke="var(--line)" stroke-width="2"/><text x="755" y="42" text-anchor="middle" font-size="16" font-weight="700" fill="var(--ink)">회사 문서함</text>`;
    BOOKS.forEach((b, i) => { const hit = n >= 1 && HIT.includes(i); s += `<rect x="635" y="${by(i)}" width="240" height="32" rx="4" fill="${hit ? 'var(--wash)' : 'var(--bg)'}" stroke="${hit ? 'var(--teal)' : 'var(--line)'}" stroke-width="${hit ? 3 : 1.5}" ${hit && n === 1 ? `class="fadein" style="animation-delay:${.4 + HIT.indexOf(i) * .5}s"` : ''}/><text x="647" y="${by(i) + 21}" font-size="14" fill="var(--ink)">${b}</text>`; });
    s += '</g>';
    if (n === 0) s += '<rect x="640" y="188" width="230" height="40" rx="8" fill="var(--bg)" stroke="var(--red)" stroke-width="2"/><text x="755" y="214" text-anchor="middle" font-size="17" font-weight="700" fill="var(--red)">모델은 이 문서함을 못 봄</text>';
    if (n === 1) s += `<g><circle r="18" fill="none" stroke="var(--red)" stroke-width="4"/><line x1="13" y1="13" x2="26" y2="26" stroke="var(--red)" stroke-width="5"/><animateMotion dur="1.6s" fill="freeze" path="M860 60 V 290"/></g>`;
    return s;
  }
  scenes.book = {steps: 3, render(n) {
    let s = `<rect x="20" y="20" width="300" height="60" rx="14" fill="var(--sheet)" stroke="var(--line)" stroke-width="2"/><text x="170" y="57" text-anchor="middle" font-size="18" fill="var(--ink)">뒷면 칩핑 허용 기준은?</text>`;
    s += `<rect x="385" y="30" width="150" height="70" rx="12" fill="var(--bg)" stroke="var(--teal)" stroke-width="3"/><text x="460" y="72" text-anchor="middle" font-size="22" font-weight="700" fill="var(--ink)">LLM</text>`;
    s += `<line x1="320" y1="50" x2="383" y2="62" stroke="var(--soft)" stroke-width="3"/>`;
    s += shelf(n);
    if (n >= 1) {
      s += `<rect x="335" y="140" width="250" height="160" rx="8" fill="var(--bg)" stroke="var(--amber)" stroke-width="2" stroke-dasharray="6 4"/><text x="460" y="162" text-anchor="middle" font-size="14" fill="var(--amber)">모델에 보내는 입력에 붙임</text>`;
      if (n >= 2) s += `<text x="460" y="184" text-anchor="middle" font-size="13" fill="var(--teal)" class="fadein">찾은 문서만 근거로, 출처를 적어 답할 것</text>`;
      HIT.forEach((i, j) => { const y = 196 + j * 34; s += `<g class="${n === 1 ? 'fly' : ''}" style="--dx:${635 - 345}px;--dy:${by(i) - y}px;animation-delay:${1.2 + j * .45}s"><rect x="345" y="${y}" width="230" height="28" rx="4" fill="var(--wash)" stroke="var(--teal)" stroke-width="2"/><text x="355" y="${y + 19}" font-size="13" fill="var(--ink)">[${j + 1}] ${BOOKS[i]}</text></g>`; });
      s += `<line x1="460" y1="138" x2="460" y2="102" stroke="var(--amber)" stroke-width="3"/>`;
    }
    const ans = n === 0 ? ['50μm 이하입니다.', '✗ 실제 기준은 40μm', 'var(--red)'] : n === 1 ? ['…', '', 'var(--soft)'] : ['뒷면 칩핑은 40μm 이하입니다. [1]', '✓ 문서에 근거한 답과 출처', 'var(--green)'];
    s += `<path d="M386 92 Q 200 110 170 318" fill="none" stroke="var(--soft)" stroke-width="3"/><rect x="20" y="318" width="300" height="72" rx="14" fill="var(--sheet)" stroke="${ans[2]}" stroke-width="2"/><text x="170" y="349" text-anchor="middle" font-size="17" fill="var(--ink)" class="fadein">${ans[0]}</text><text x="170" y="375" text-anchor="middle" font-size="15" font-weight="700" fill="${ans[2]}" class="fadein" style="animation-delay:.3s">${ans[1]}</text>`;
    $('#bkSvg').innerHTML = s;
    $('#bkPanel').innerHTML = n === 3 ? '<div class="panel"><b>질문</b> 출장 숙박비는 하루 얼마까지인가요?<div class="grid2" style="margin-top:8px"><div class="src d fadein"><b>출장비 규정 2024년 개정</b>, <span class="bad">폐기</span><br>숙박비 하루 10만 원까지<div class="cap">새 규정과 문장이 거의 같음</div></div><div class="src s fadein" style="animation-delay:.3s"><b>출장비 규정 2026년 개정</b>, <span class="ok">유효</span><br>숙박비 하루 12만 원까지<div class="cap">새 규정과 문장이 거의 같음</div></div></div><p class="fadein" style="animation-delay:.8s;margin:.4em 0 0">→ 문서마다 붙여 둔 <b>상태 = 유효</b> 정보로 폐기된 이전 버전을 검색 대상에서 뺍니다. 문장이 비슷한 두 문서는 검색만으로는 가려지지 않습니다.</p></div>' : '';
  }};
}

/* LLM Wiki(입문) */
{
""" + wiki_data.split('{', 1)[1] + r"""
  const Q = 'QX48 와이어 스윕은 지금까지 어떻게 진행됐나요?';
  let run = 0;
  async function play(id) {
    for (let k = 1; k <= 5; k++) {
      $('#wikiFig').innerHTML = srcRow(k) + `<div class="panel">${page(k)}</div><p class="cap">QX48은 제품, 와이어 스윕은 불량 이름입니다. 원본이 들어올 때마다 LLM이 페이지를 고칩니다(노란 줄). 밑줄은 다른 위키 페이지로 가는 링크, [검토 필요]는 원본끼리 값이 달라 사람이 정할 곳입니다. 문장은 줄여 썼습니다.</p>`;
      await sleep(2300); if (run !== id) return;
    }
  }
  scenes.wiki = {steps: 2, leave() { run++; }, render(n) {
    run++;
    const f = $('#wikiFig');
    if (n === 0) {
      f.innerHTML = `<div class="panel"><b>질문</b> ${esc(Q)}</div>
        <div class="panel fadein"><b>RAG가 찾은 조각 3개</b><div style="margin-top:6px"><span class="chip">2026년 재발 보고서 §현상</span><span class="chip">2026년 재발 보고서 §조치</span><span class="chip">와이어 본딩 기초</span></div></div>
        <div class="bub a fadein" style="animation-delay:.6s">9월부터 와이어 스윕이 1.5% 안팎으로 나와, 트랜스퍼 시간 14초를 평가하고 있습니다.</div>
        <div class="panel fadein" style="animation-delay:1.2s"><b class="bad">빠진 것</b> 2025년의 첫 발생과 조치, 11월에 14초로 바꾸기로 한 결정. 이 문서들은 검색되지 않아서 모델은 있는 줄도 모릅니다.</div>
        <p class="cap">검색 결과와 답은 설명용 예시입니다.</p>`;
      return;
    }
    if (n === 1) { play(run); return; }
    f.innerHTML = `<div class="panel"><b>질문</b> ${esc(Q)}</div>
      <div class="panel fadein"><b>QX48 와이어 스윕</b> 페이지 하나를 읽고 답합니다.</div>
      <div class="bub a fadein" style="animation-delay:.5s">2025년 6월 4.2%가 나와 트랜스퍼 시간을 10초에서 12초로 늘렸습니다. 2026년 9월 컴파운드를 바꾼 뒤 재발했고, 14초 평가에서 0.4%로 줄어 11월 23일부터 14초로 바꾸기로 했습니다. 작업 표준은 아직 12초이므로 확인이 필요합니다. [출처 5건]</div>
      <div class="panel fadein" style="animation-delay:1s"><table class="wtab"><tr><th></th><th>RAG</th><th>LLM Wiki</th></tr><tr><th>정리하는 때</th><td>질문이 올 때 찾음</td><td>문서가 들어올 때 페이지를 고침</td></tr><tr><th>잘 답하는 질문</th><td>한두 문서에 적힌 사실과 수치</td><td>여러 문서를 모은 진행 과정, 요약</td></tr></table></div>`;
  }};
}

/* 모델 바꾸기 */
{
  scenes.model = {steps: 0, render(n) {
    const f = $('#modelFig');
    if (n === 0) {
      f.innerHTML = `<div class="grid2"><div class="panel fadein"><b>입력을 바꾼다</b> <span class="cap">요청마다</span><p style="margin:.4em 0">지시문(프롬프트), 문서 넣기(RAG)</p><p class="cap">문서가 바뀌면 다음 질문부터 바로 반영됩니다.</p></div>
        <div class="panel fadein" style="animation-delay:.3s"><b>모델을 바꾼다</b> <span class="cap">학습 한 번</span><p style="margin:.4em 0">파인튜닝: 답하는 형식과 판단 기준을 몸에 익힘</p><p class="cap">학습 데이터, 장비, 평가가 필요합니다. 사실이 바뀌면 다시 학습해야 합니다.</p></div></div>
        <div class="panel fadein" style="animation-delay:.6s"><b>고르는 순서</b><ol class="lst"><li>지시문에 목적, 형식, 제약을 다 적었는가?</li><li>모델이 모르는 사실이 필요한가? → 문서로 넣기(RAG)</li><li>다 적었는데도 형식이나 기준을 지키지 않는가? → 파인튜닝 검토</li></ol></div>`;
      return;
    }
  }};
}
"""

body_js = head_js + cover_js + new_js + temp_js + branch_js + hal_js + ctx_js + embed_js + agent_js + inject_js + summary_js + nav_js

# 가져온 장면의 화면 글자를 입문판 말투로 맞춘다
body_js = sub(body_js, "'<p class=\"cap\">우리가 API에 보내는 것: 메시지 목록</p>'", "'<p class=\"cap\">우리가 보내는 것: 메시지 목록</p>'")
for a, b in [
    ("'모델 → 도구 호출: search_docs({\"query\": \"E-2210 알람\"}), 종료 이유: 도구 요청(tool_use)'", "'모델이 쓴 글: \"문서 검색 도구로 E-2210 알람을 찾아 주세요\"'"),
    ("'코드: 단계 상한 ✓ 등록된 도구인가 ✓ 인자가 스키마에 맞는가 ✓ 권한 ✓ (읽기 도구라 승인 불필요) → 실행'", "'프로그램: 횟수 ✓ 있는 도구인가 ✓ 요청 형식 ✓ 권한 ✓ (읽기만 하므로 승인 불필요) → 대신 검색'"),
    ("'도구 결과: MAN-WB-001 와이어 본더 운용 매뉴얼 외 4건 → 메시지에 붙여 다시 요청'", "'검색 결과: 와이어 본더 운용 매뉴얼 외 4건 → 결과를 붙여 모델에게 다시 물음'"),
    ("'모델 → 도구 호출: read_doc({\"doc_id\": \"MAN-WB-001\"})'", "'모델이 쓴 글: \"와이어 본더 운용 매뉴얼을 읽어 주세요\"'"),
    ("'코드: 검사 통과 → 실행 → 매뉴얼 본문을 붙여 다시 요청'", "'프로그램: 확인 → 매뉴얼 본문을 붙여 다시 물음'"),
    ("'모델 → 종료 이유: 답 완료(end) \"EFO(electronic flame-off) 전극과 와이어 끝의 간격을 확인합니다. [MAN-WB-001]\"'", "'모델의 답: \"와이어 끝을 녹이는 전극과 와이어 사이의 간격을 확인합니다. [와이어 본더 운용 매뉴얼]\"'"),
    ("const gates = ['단계 상한', '등록된 도구', '인자 검증', '권한', '사람 승인'];", "const gates = ['횟수 상한', '있는 도구인가', '요청 형식', '권한', '사람 승인'];"),
    ("코드(하네스)</text>", "프로그램</text>"),
    ("'search_docs, read_doc, update_doc'", "'문서 검색, 문서 읽기, 문서 고치기'"),
    ("scenes.agent = {steps: 6,", "scenes.agent = {steps: 4,"),
    ("scenes.inject = {steps: 3,", "scenes.inject = {steps: 2,"),
    ("역할 표시 토큰은 시스템과 사용자만 나눕니다. 사용자 메시지에 붙은 문서의 글이 지시인지 데이터인지 표시하는 장치는 없습니다.", "표시는 시스템과 사용자만 나눕니다. 사용자 메시지에 붙은 문서의 글이 명령인지 자료인지 표시하는 장치는 없습니다."),
    ("['<|system|>', ...toks(sys), '<|user|>',", "['[시스템]', ...toks(sys), '[사용자]',"),
    ("'<p class=\"cap\">모델이 받는 것: 역할 표시 토큰으로 이은 글 한 덩어리(표시 토큰은 모델마다 다릅니다)</p>", "'<p class=\"cap\">모델이 받는 것: 누가 한 말인지 표시를 붙여 이은 글 한 줄</p>"),
    ("<span class=\"r\">&lt;|${roles[r]}|&gt;</span>", "<span class=\"r\">[${r}]</span>"),
    ("<span class=\"r\">&lt;|assistant|&gt;</span>", "<span class=\"r\">[어시스턴트]</span>"),
]:
    body_js = sub(body_js, a, b)

html = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<title>생성형 AI 입문</title>
<style>{css}{new_css}</style>
</head>
<body>
<div class="deck" id="deck">

{''.join(slides)}
</div>

<div class="notebox" id="noteBox" hidden></div>
<nav class="bar" aria-label="슬라이드 이동">
 <button class="nav" id="prevBtn" aria-label="이전">←</button>
 <span id="count" class="mono" style="white-space:nowrap"></span>
 <div class="prog"><i id="progI"></i></div>
 <div class="dots" id="dots"></div>
 <span id="mins" style="white-space:nowrap"></span>
 <span class="help">N 노트, O 처음</span>
 <button class="nav" id="noteBtn" aria-label="발표자 노트">N</button>
 <button class="nav" id="nextBtn" aria-label="다음">→</button>
</nav>

<script>{body_js}</script>
</body>
</html>
"""
OUT.write_text(html, encoding='utf-8')
print(OUT, len(slides), 'slides', sum(int(m) for m in re.findall(r'data-min="(\d+)"', html)), 'min')
