# 5장 LLM API

강의 2일차 파트 1에 해당합니다.

채팅 화면에서는 질문을 한 건씩 붙여 넣고 응답을 눈으로 읽습니다. 같은 일을 문의 1만 건에 하려면 프로그램이 LLM(large language model)에 요청을 보내고 응답을 받아야 합니다. 이 장은 그 요청과 응답, 요금, 실패 처리를 설명합니다.

## 학습 목표

1. API(application programming interface) 요청에 넣는 값과 응답으로 돌아오는 값(응답 텍스트, 토큰 사용량, 종료 이유)을 설명하고, Anthropic SDK(software development kit)와 OpenAI SDK로 같은 요청을 보낼 수 있습니다.
2. 요금이 입력 토큰과 출력 토큰으로 계산되고 thinking 토큰도 출력 토큰에 들어간다는 것을 설명하고, 대량 작업의 요금을 보내기 전에 어림할 수 있습니다.
3. 같은 문의를 모델 등급별로 보내 정확도, 시간, 요금을 측정하고 그 결과로 등급을 고를 수 있습니다.
4. 실패를 세 가지(기다리면 풀리는 오류, 요청을 고쳐야 풀리는 오류, 예외 없이 끝난 실패)로 나누고, 각각을 어떻게 처리할지 설명할 수 있습니다. 한 번에 몇 건까지 병렬로 보낼지(`max_workers`) 레이트 리밋으로 어림할 수 있습니다.
5. effort와 프롬프트 캐싱이 각각 어떤 토큰을 줄여 요금을 낮추는지 설명할 수 있습니다.

예제 5-1~5-3은 API로 Claude 모델이나 사내 API의 모델을 호출합니다. 예제 5-1의 effort 비교는 Anthropic API에서만 실행됩니다. 모델의 응답, 토큰 수, 걸린 시간은 실행할 때마다 교재와 다를 수 있습니다.

## 요청과 응답

:::요점
프로그램은 모델 이름, 최대 출력 토큰, 메시지 목록을 담은 요청을 보내고, 응답 텍스트, 토큰 사용량, 종료 이유를 담은 응답을 받습니다. 응답 텍스트만 읽지 않고 종료 이유를 먼저 확인합니다.
:::

[[API]](application programming interface)는 프로그램이 다른 프로그램의 기능을 정해진 형식으로 요청하고 결과를 받는 인터페이스입니다. LLM API에서 프로그램이 보내는 한 번의 [[요청]](request)에는 어느 모델에 보낼지, 출력을 최대 몇 토큰까지 허용할지, 무엇을 물을지가 들어 있습니다. 서버는 모델이 생성한 글과 그 과정의 기록을 [[응답]](response)으로 돌려줍니다. 요청과 응답은 HTTP로 주고받지만, 이를 직접 조립하지 않고 [[SDK]](software development kit)를 씁니다. SDK는 요청을 조립하고, 응답을 파이썬 객체로 바꾸고, 실패를 파이썬 예외로 바꿔 주는 라이브러리입니다.

이 교재는 두 가지 API로 실행합니다. Anthropic API는 Claude 모델을 제공하는 Anthropic의 API이고, OpenAI 호환 API는 OpenAI의 Chat Completions 요청 형식을 그대로 따르는 API입니다. 사내 API가 이 형식을 따르므로 OpenAI SDK(`openai` 패키지)에 사내 주소를 넣어 씁니다.

<figure>
<svg viewBox="0 0 680 236" role="img" aria-label="요청과 응답의 구성. 요청에는 model(모델 이름), max_tokens(최대 출력 토큰), system(시스템 프롬프트), messages(메시지 목록), output_config(effort와 출력 형식, Anthropic만)가 들어갑니다. API 서버에서 모델이 토큰을 생성한 뒤, 응답에는 content(thinking 블록과 text 블록), usage(입력 토큰, 출력 토큰, 그중 thinking 토큰), stop_reason(종료 이유)이 들어 있습니다.">
<rect x="10" y="30" width="250" height="196" rx="8" fill="var(--sheet)" stroke="var(--line)"/><text x="135" y="20" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">요청</text><text x="24" y="58" fill="var(--teal)" font-size="12" font-weight="700">model</text><text x="120" y="58" fill="var(--ink)" font-size="12">모델 이름</text><text x="24" y="92" fill="var(--teal)" font-size="12" font-weight="700">max_tokens</text><text x="120" y="92" fill="var(--ink)" font-size="12">최대 출력 토큰</text><text x="24" y="126" fill="var(--teal)" font-size="12" font-weight="700">system</text><text x="120" y="126" fill="var(--ink)" font-size="12">시스템 프롬프트</text><text x="24" y="160" fill="var(--teal)" font-size="12" font-weight="700">messages</text><text x="120" y="160" fill="var(--ink)" font-size="12">메시지 목록</text><text x="24" y="194" fill="var(--teal)" font-size="12" font-weight="700">output_config</text><text x="120" y="194" fill="var(--ink)" font-size="12">effort, 출력 형식</text><text x="120" y="212" fill="var(--ink-soft)" font-size="11">(Anthropic만)</text>
<line x1="266" y1="128" x2="300" y2="128" stroke="var(--teal)" stroke-width="2"/><polygon points="300,123 308,128 300,133" fill="var(--teal)"/><rect x="312" y="96" width="96" height="64" rx="8" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="360" y="122" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">API 서버</text><text x="360" y="142" text-anchor="middle" fill="var(--ink-soft)" font-size="11">토큰을 생성</text><line x1="412" y1="128" x2="414" y2="128" stroke="var(--teal)" stroke-width="2"/><polygon points="414,123 422,128 414,133" fill="var(--teal)"/>
<rect x="426" y="30" width="244" height="196" rx="8" fill="var(--sheet)" stroke="var(--line)"/><text x="548" y="20" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">응답</text><text x="440" y="58" fill="var(--teal)" font-size="12" font-weight="700">content</text><rect x="440" y="68" width="100" height="24" rx="4" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="490" y="84" text-anchor="middle" fill="var(--ink)" font-size="11">thinking 블록</text><rect x="548" y="68" width="108" height="24" rx="4" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="602" y="84" text-anchor="middle" fill="var(--ink)" font-size="11">text 블록(응답)</text><text x="440" y="122" fill="var(--teal)" font-size="12" font-weight="700">usage</text><text x="440" y="142" fill="var(--ink)" font-size="12">입력 토큰, 출력 토큰</text><text x="440" y="160" fill="var(--ink-soft)" font-size="11">(출력 토큰에 thinking 토큰 포함)</text><text x="440" y="192" fill="var(--teal)" font-size="12" font-weight="700">stop_reason</text><text x="530" y="192" fill="var(--ink)" font-size="12">종료 이유</text>
</svg>
<figcaption>요청 하나에 응답 하나가 돌아오며, 응답에는 생성한 글과 함께 토큰 사용량과 종료 이유가 들어 있습니다.</figcaption>
</figure>

Anthropic API에서 요청에 꼭 넣는 값은 세 가지입니다. `model`은 모델 이름, `max_tokens`는 [[최대 출력 토큰]], `messages`는 대화의 [[메시지]] 목록입니다. OpenAI 호환 API는 `max_tokens`를 넣지 않아도 되지만, 이 교재는 두 API 모두 넣습니다. OpenAI API 문서는 `max_tokens`를 폐기 예정으로 두고 `max_completion_tokens`(thinking 토큰 포함)를 쓰게 하며, OpenAI의 o 시리즈 모델은 `max_tokens`를 지원하지 않습니다(2026-12 확인). 사내 서버가 `max_tokens`에 400을 돌려주면 사내 안내를 확인하고, 환경 변수 `LLM_OPENAI_MAX_TOKENS_FIELD`를 `max_completion_tokens`로 설정합니다. 그러면 `llm.py`와 예제 5-1이 이 이름으로 최대 출력 토큰을 보냅니다. 시스템 프롬프트(3장)는 Anthropic API에서는 `system` 파라미터로, OpenAI 호환 API에서는 `messages` 맨 앞의 system 메시지로 보냅니다.

응답에서는 세 가지를 읽습니다. 응답 텍스트는 Anthropic API에서는 `content` 목록의 `text` 블록에 있고(그 앞에 thinking 블록이 올 수 있습니다, 2장), OpenAI 호환 API에서는 `choices[0].message.content`에 있습니다. `usage`는 이 요청에 쓴 토큰 수이고, 요금은 이 값으로 계산합니다. [[종료 이유]](stop reason)는 모델이 생성을 멈춘 이유입니다. 종료 이유가 정상 종료가 아니면 응답 텍스트가 있어도 그대로 쓰지 않습니다. 조건은 "정상 종료일 때만 쓴다"로 작성합니다. "잘림이면 버린다"로 작성하면 새로 생긴 종료 이유가 왔을 때 잘못된 응답을 저장합니다.

| 뜻 | Anthropic `stop_reason` | OpenAI 호환 `finish_reason` | `llm.py`의 `Reply.stop_reason` |
| --- | --- | --- | --- |
| 정상 종료(요청의 `stop_sequences`에 지정한 문자열에서 멈춘 경우 포함) | `end_turn`, `stop_sequence` | `stop` | `end` |
| 최대 출력 토큰이나 컨텍스트 윈도우에 닿아 잘림 | `max_tokens`, `model_context_window_exceeded` | `length` | `max_tokens` |
| 안전 기준에 따른 거절 | `refusal` | `content_filter`, 또는 `message.refusal`에 거절 문장 | `refusal` |
| 도구 호출 요청(13장) | `tool_use` | `tool_calls` | `tool_use` |
| 그 밖의 종료 이유 | `pause_turn` 등 위에 없는 값 | 위에 없는 값 | `other` |

이 교재의 예제는 공통 호출 함수 `llm.py`로 요청을 보냅니다. `llm.send()`는 요청을 한 번 보내고, `llm.ask()`는 여기에 재시도("실패 유형" 절)를 더합니다. 두 함수 모두 어느 SDK를 쓰든 같은 `Reply`(응답 텍스트 `text`, `input_tokens`, `output_tokens`, `stop_reason`, 답한 모델 이름 `model`, `seconds`)를 돌려줍니다. 두 SDK를 직접 부르는 코드는 예제 5-1에서 한 번만 나란히 보여 줍니다.

## 토큰과 요금

:::요점
요금은 입력 토큰 수와 출력 토큰 수에 각각의 단가를 곱해 더한 값이고, 출력 단가가 입력의 5배입니다. thinking 토큰은 응답에 보이지 않아도 출력 토큰으로 계산되므로, 요금을 어림할 때 출력을 응답 텍스트 길이만으로 잡으면 적게 나옵니다.
:::

LLM API의 요금은 토큰 수로 계산합니다. [[단가]](price)는 토큰 100만 개당 요금이고, 입력 토큰과 출력 토큰의 단가가 다릅니다. Anthropic API의 현행 모델은 세 등급 모두 출력 단가가 입력 단가의 5배입니다(아래 표, 2026-11 확인). 제공사가 단가를 정한 이유를 밝히지는 않지만, 생성 방식의 차이가 있습니다. 입력은 모든 토큰을 한 번에 계산하지만, 출력은 토큰 하나를 생성할 때마다 계산을 한 번씩 하고 그 토큰을 입력에 붙여 다시 계산합니다(1장).

| 교재의 등급 | `llm.py`가 쓰는 Anthropic 모델 | 입력 단가 | 출력 단가 | 캐시 읽기 단가 |
| --- | --- | --- | --- | --- |
| 소형 | Claude Haiku 5.5 | 0.10달러 | 0.50달러 | 0.01달러 |
| 기본 | Claude Sonnet 5.5 | 2달러 | 10달러 | 0.10달러 |
| 대형 | Claude Opus 5.5 | 4달러 | 20달러 | 0.20달러 |

Haiku 5.5의 단가는 프롬프트가 10만 토큰 이하일 때의 값이고, 넘으면 입력 0.50달러, 출력 2.50달러입니다. 캐시 읽기 단가는 "프롬프트 캐싱" 절에서 설명합니다. 사내 API의 단가는 사내 안내를 따릅니다. 노트북 준비 셀의 `PRICES`에 이 표의 단가와 캐시 쓰기 단가(입력 단가의 1.25배)가 들어 있고, `cost(reply, tier)`가 응답 하나의 요금을 계산합니다. 서버가 토큰 수를 알려 주지 않으면 `cost()`는 `None`을 돌려줍니다. `format_cost()`는 요금이 `None`이면 "알 수 없음"으로 출력합니다.

출력 토큰에는 응답 텍스트뿐 아니라 thinking 토큰도 들어갑니다(2장). 현행 Claude 모델은 thinking 내용을 기본으로 보여 주지 않지만, 생성한 thinking 토큰은 모두 출력 토큰으로 요금이 붙습니다. 그래서 짧게 답한 응답도 출력 토큰이 수백 개일 수 있습니다.

<figure>
<svg viewBox="0 0 680 150" role="img" aria-label="입력 1,000토큰, thinking 200토큰, 응답 텍스트 100토큰인 요청을 기본 등급 단가로 계산한 그림. 토큰 수로는 입력이 1,300토큰 가운데 77%이지만, 요금 0.005달러 가운데 입력은 0.002달러(40%), thinking이 0.002달러(40%), 응답 텍스트가 0.001달러(20%)입니다.">
<text x="10" y="44" fill="var(--ink)" font-size="12" font-weight="700">토큰 수</text><rect x="100" y="26" width="385" height="28" fill="var(--sheet)" stroke="var(--line)"/><text x="292" y="45" text-anchor="middle" fill="var(--ink)" font-size="12">입력 1,000</text><rect x="485" y="26" width="77" height="28" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="523" y="45" text-anchor="middle" fill="var(--ink)" font-size="11">thinking 200</text><rect x="562" y="26" width="38" height="28" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="581" y="45" text-anchor="middle" fill="var(--ink)" font-size="11">100</text><text x="610" y="45" fill="var(--ink-soft)" font-size="12">1,300</text>
<text x="10" y="98" fill="var(--ink)" font-size="12" font-weight="700">요금</text><rect x="100" y="80" width="200" height="28" fill="var(--sheet)" stroke="var(--line)"/><text x="200" y="99" text-anchor="middle" fill="var(--ink)" font-size="12">입력 0.002달러</text><rect x="300" y="80" width="200" height="28" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="400" y="99" text-anchor="middle" fill="var(--ink)" font-size="12">thinking 0.002달러</text><rect x="500" y="80" width="100" height="28" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="550" y="99" text-anchor="middle" fill="var(--ink)" font-size="11">응답 0.001달러</text><text x="610" y="99" fill="var(--ink-soft)" font-size="12">0.005달러</text>
<text x="340" y="138" text-anchor="middle" fill="var(--ink-soft)" font-size="12">기본 등급 단가(입력 2달러, 출력 10달러)로 계산한 예. 주황색은 응답에 보이지 않는 thinking 토큰입니다</text>
</svg>
<figcaption>출력 단가가 입력의 5배이므로 토큰 수의 23%인 출력(thinking 포함)이 요금의 60%를 차지합니다.</figcaption>
</figure>

thinking에 쓴 토큰 수는 응답에서 따로 확인할 수 있습니다. Anthropic API는 `usage.output_tokens_details.thinking_tokens`에 출력 토큰 가운데 thinking에 쓴 수를 적어 줍니다. 이 값은 요약해서 돌려준 thinking 글이 아니라 모델이 실제로 생성한 thinking 토큰의 수이고, `output_tokens`에 이미 포함되어 있습니다(2026-11 확인). OpenAI 호환 API는 `usage.completion_tokens_details.reasoning_tokens`라는 같은 뜻의 필드가 있지만, 서버가 이 값을 채우지 않으면 비어 있습니다.

### 보내기 전에 토큰 세기

요금을 미리 어림하려면 입력 토큰 수를 알아야 합니다. Claude의 토크나이저는 공개되어 있지 않으므로, Anthropic API가 제공하는 [[토큰 세기]](token counting) 기능으로 셉니다. 요청과 같은 모델, 시스템 프롬프트, 메시지를 보내면 생성 없이 입력 토큰 수만 돌려줍니다. 요금은 들지 않고, 분당 요청 수의 상한만 따로 있습니다. 돌려주는 값은 추정값이라 실제 요청의 입력 토큰과 조금 다를 수 있습니다(2026-11 확인). `llm.count_tokens()`가 이 기능을 부르고, OpenAI 호환 API에는 표준 기능이 없어 `None`을 돌려줍니다. 그때는 몇 건을 실제로 보내 `Reply.input_tokens`로 어림합니다.

출력 토큰은 보내기 전에 셀 수 없습니다. 몇 건을 실제로 보내 출력 토큰의 평균을 측정하고, 그 값으로 전체를 어림합니다. 이때 출력에 thinking 토큰이 들어 있다는 점을 빼놓지 않습니다.

## 출력 토큰의 양을 정하는 effort

:::요점
effort는 모델이 응답 하나에 토큰을 얼마나 쓸지 정하는 Anthropic API의 설정입니다. 낮추면 주로 thinking이 줄어 출력 토큰과 시간이 줄고(응답 텍스트와 도구 호출도 간결해질 수 있습니다), 어려운 문제에서는 정확도도 함께 낮아질 수 있습니다.
:::

[[effort]]는 `output_config`의 `effort` 값으로, `low`, `medium`, `high`, `xhigh`, `max` 가운데 하나를 넣습니다. 값을 넣지 않으면 모델마다 정해진 기본값을 씁니다. Claude Haiku 5.5와 Claude Opus 5.5는 `medium`, Claude Sonnet 5.5는 `high`가 기본값입니다(2026-11 확인). effort는 thinking뿐 아니라 응답 텍스트와 도구 호출을 포함한 모든 출력 토큰에 작용합니다.

effort는 정해진 토큰 수의 상한이 아닙니다. 낮은 effort에서도 어려운 문제에는 thinking을 하고, 같은 문제에서 높은 effort일 때보다 적게 할 뿐입니다. 최대 출력 토큰은 thinking과 응답 텍스트를 합친 길이를 자르는 상한이므로, effort를 높일 때는 `max_tokens`도 넉넉하게 둡니다. 분류처럼 답이 정해진 일은 낮은 effort부터 시험하고, 정확도가 떨어지는지 표본으로 확인한 뒤 정합니다.

OpenAI API에는 비슷한 파라미터 `reasoning_effort`가 있지만, OpenAI 호환 서버가 이 값을 지원하는지는 서버의 안내에서 확인해야 하고, `llm.py`의 함수도 effort를 받지 않습니다. 아래 예제는 Anthropic SDK를 직접 불러 effort를 바꿔 봅니다.

:::예제 5-1 SDK로 직접 보내기
같은 계산 문제를 SDK로 직접 보내고, 응답의 블록 종류, 종료 이유, 입력 토큰, 출력 토큰과 그중 thinking 토큰을 봅니다. Anthropic 쪽은 effort를 `low`와 `high`로 바꿔 두 번 보내고 출력 토큰이 어떻게 다른지 봅니다. 두 코드 가운데 지금 쓰는 API에 해당하는 쪽만 실행되고, 이 셀은 API를 2번(OpenAI 호환은 1번) 호출합니다.

:::탭 Anthropic
```python
question = 'UPH 1,200인 와이어 본더 3대가 하루 22시간, 가동률 87%로 돌면 하루 생산량은 몇 개입니까? 숫자만 답하세요.'
if llm.provider() == 'anthropic':
    import anthropic
    client = anthropic.Anthropic()                    # 환경 변수 ANTHROPIC_API_KEY를 읽습니다
    for effort in ['low', 'high']:
        response = client.messages.create(
            model=llm.model_name('소형'), max_tokens=4000,   # max_tokens에는 thinking 토큰도 들어갑니다
            system='너는 후공정 라인의 생산 계산을 돕는 도우미다.',
            messages=[{'role': 'user', 'content': question}],
            output_config={'effort': effort})        # Anthropic API에만 있는 설정입니다
        usage, text = response.usage, ''.join(block.text for block in response.content if block.type == 'text')
        thinking = usage.output_tokens_details.thinking_tokens if usage.output_tokens_details else '알 수 없음'
        print(f'effort={effort}: 블록 {[block.type for block in response.content]}, 종료 이유 {response.stop_reason}')
        print(f'  입력 {usage.input_tokens}토큰, 출력 {usage.output_tokens}토큰(그중 thinking {thinking}) → {text.strip()}')
else:
    print('Anthropic을 쓰지 않으므로 건너뜁니다.')
```
:::
:::탭 OpenAI 호환
```python
question = 'UPH 1,200인 와이어 본더 3대가 하루 22시간, 가동률 87%로 돌면 하루 생산량은 몇 개입니까? 숫자만 답하세요.'
if llm.provider() == 'openai':
    from openai import OpenAI
    client = OpenAI(base_url=os.environ['OPENAI_BASE_URL'], api_key=os.environ['OPENAI_API_KEY'])
    limit_field = os.environ.get('LLM_OPENAI_MAX_TOKENS_FIELD', 'max_tokens')   # max_tokens 또는 max_completion_tokens
    response = client.chat.completions.create(
        model=llm.model_name('소형'), **{limit_field: 4000},
        messages=[{'role': 'system', 'content': '너는 후공정 라인의 생산 계산을 돕는 도우미다.'},
                  {'role': 'user', 'content': question}])      # 시스템 프롬프트는 맨 앞의 system 메시지입니다
    choice, usage = response.choices[0], response.usage
    details = usage.completion_tokens_details
    thinking = details.reasoning_tokens if details and details.reasoning_tokens is not None else '알 수 없음'
    print(f'종료 이유 {choice.finish_reason}, 입력 {usage.prompt_tokens}토큰, '
          f'출력 {usage.completion_tokens}토큰(그중 thinking {thinking}) → {(choice.message.content or '').strip()}')   # 거절하면 content가 None일 수 있습니다
else:
    print('OpenAI 호환 API를 쓰지 않으므로 건너뜁니다.')
```
:::
:::

교재의 실행에서 effort가 `low`일 때 출력 66토큰 가운데 thinking이 62토큰, `high`일 때 85토큰 가운데 81토큰이었고, 두 번 모두 답은 68,904로 맞았습니다. 응답 텍스트는 숫자 하나뿐이어서 출력 토큰의 대부분이 응답에 보이지 않는 thinking이었습니다. 이 정도의 계산에서는 effort를 낮춰도 답이 같았고 출력 토큰은 줄었습니다. 줄어드는 폭은 실행마다 다릅니다. 두 SDK 코드의 차이는 시스템 프롬프트를 넣는 곳과, 응답 텍스트, 토큰 수, 종료 이유를 읽는 이름입니다.

## 모델 등급 고르기

:::요점
등급이 높은 모델은 단가가 높지만, 출력 토큰 수는 등급 순서를 따르지 않을 수 있습니다. 정답 라벨이 있는 표본으로 등급마다 정확도, 시간, 요금을 측정하고, 필요한 정확도를 내는 가장 낮은 등급을 고릅니다.
:::

같은 제공사의 모델은 능력과 가격에 따라 여러 등급으로 나뉩니다. 이 교재는 이를 [[모델 등급]](model tier)이라 하고 소형, 기본, 대형으로 부릅니다. 높은 등급은 단가가 높은 대신 판단이 까다로운 입력에서 더 정확할 수 있습니다. 응답 시간은 등급에 따라서도 달라지고, 출력 토큰이 많을수록 길어집니다.

어느 등급이 충분한지는 모델 설명만 읽어서는 알 수 없습니다. 정답 라벨(사람이 미리 정해 둔 정답, 4장)이 있는 표본을 등급마다 보내 정확도, 시간, 요금을 나란히 놓고 봅니다. 쉬운 입력만 고르면 등급 사이의 차이가 드러나지 않으므로, 표본에는 판단이 어려운 입력을 넣습니다. 등급을 올려도 정확도가 그대로라면 분류 기준이 모호해서일 수 있으므로, 틀린 문의를 읽고 기준을 먼저 고칩니다(4장 "프롬프트 설계").

:::예제 5-2 등급별 정확도, 시간, 요금
4장의 문의 데이터에서 두 라벨에 걸쳐 판단하기 어려운 문의 15건(Q41~Q55)을 한 요청에 담아 소형, 기본, 대형 모델에 보냅니다. 준비 셀의 `numbered()`, `parse_labels()`, `accuracy()`는 4장의 같은 이름의 함수와 같은 일을 합니다. `timeout`은 응답을 기다리는 최대 시간(초)입니다(이 장 "실패 유형" 절). 보내기 전에 센 입력 토큰과 실제 입력 토큰, 정확도, 출력 토큰, 걸린 시간, 요금을 비교합니다. 이 셀은 API를 3번 호출하고, 토큰 세기를 3번 부릅니다(요금 없음).

```python
hard = inquiries[40:55]                                # Q41~Q55, 두 라벨에 걸쳐 헷갈리는 문의
system = ('문의를 다음 판정 기준을 위에서부터 차례로 적용해 하나의 라벨로 분류한다. '
          '1. 사람이 다치거나 다칠 위험이 있으면 안전 2. 원하는 것이 문서나 기록의 전달이면 문서와 데이터 요청 '
          '3. 원인 설비가 특정되고 조치 대상이 설비이면 설비 이상 4. 제품 결과에 이상이 있고 원인 설비가 특정되지 않으면 품질. '
          '답은 "번호: 라벨" 형식으로 한 줄에 한 건씩만 쓴다.')
messages = [{'role': 'user', 'content': numbered(hard)}]
shown = lambda count: '알 수 없음' if count is None else f'{count:,}토큰'   # 서버가 토큰 수를 알려 주지 않으면 None
for tier in ['소형', '기본', '대형']:
    counted = llm.count_tokens(messages, system=system, model=tier)       # 보내기 전에 셉니다. OpenAI 호환이면 None
    reply = llm.send(messages, system=system, model=tier, max_tokens=16000, timeout=300)  # thinking이 길 수 있어 출력과 대기 시간(초)을 넉넉히 둡니다
    score = f'{accuracy(parse_labels(reply.text), hard):.0%}' if reply.stop_reason == 'end' else '측정 안 함'   # 잘린 응답은 채점하지 않습니다
    print(f'{tier}: 종료 이유 {reply.stop_reason}, 정확도 {score}, 입력 {shown(counted)}→{shown(reply.input_tokens)}, '
          f'출력 {shown(reply.output_tokens)}, {reply.seconds:.1f}초, 요금 {format_cost(cost(reply, tier))}')
```
:::

교재의 실행에서 정확도는 소형과 대형이 15건 모두, 기본이 14건(93%)이었습니다. 등급이 높다고 더 맞히지는 않았습니다. 요금은 대형이 0.0213달러로 소형(0.0009달러)의 약 25배였고, 시간은 소형 7.0초, 기본 8.2초, 대형 8.3초로 차이가 1.3초였습니다. 응답은 15줄인데 출력은 884~1,521토큰이었고, 출력 토큰이 가장 많은 것은 소형(1,521토큰)이었습니다. 응답 15줄에 쓴 토큰은 그중 일부이고, 나머지는 응답에 보이지 않는 thinking입니다. 토큰 세기로 미리 센 입력 914토큰은 실제 입력 토큰과 같았습니다. 판정 기준을 프롬프트에 적어 준 이 일에서는 소형으로 충분했습니다. 15건은 작은 표본이므로, 실제로 등급을 정할 때는 표본을 늘리고 여러 번 실행해 정확도의 변동도 확인합니다.

## 실패 유형

:::요점
API 요청의 실패는 세 가지입니다. 기다렸다 다시 보내면 풀리는 오류는 재시도하고, 요청을 고쳐야 풀리는 오류는 바로 멈추고, 예외 없이 끝났지만 쓸 수 없는 응답은 응답 검사로 찾아냅니다.
:::

서버는 요청이 실패하면 [[상태 코드]](status code)로 이유를 알립니다. 4xx는 요청 쪽의 문제, 5xx는 서버 쪽의 문제입니다. 다만 429(레이트 리밋)는 4xx이지만 대부분 기다리면 풀립니다. 월 사용 한도에 닿은 429는 예외입니다(아래 "기다리면 풀리는 오류"). SDK는 이 상태 코드를 예외로 바꿔 발생시키고, `llm.py`는 다시 `llm.CallError` 하나로 바꿉니다. `CallError`의 `kind`는 오류의 종류이고, `retryable`은 기다렸다 다시 보내면 풀릴 수 있는 오류인지를 알려 줍니다.

<figure>
<svg viewBox="0 0 680 214" role="img" aria-label="실패의 세 가지. 첫째, 예외가 나고 기다리면 풀리는 오류: 429 레이트 리밋, 500과 529 서버 과부하, 타임아웃, 연결 실패. 백오프하며 재시도합니다. 둘째, 예외가 나고 요청을 고쳐야 풀리는 오류: 400 잘못된 요청, 401 키 오류, 403 권한 없음, 404 없는 모델. 재시도하지 않고 멈춥니다. 셋째, 예외 없이 끝난 실패: 종료 이유가 max_tokens나 refusal인 응답, 요구한 형식이 아닌 응답, 빈 응답 텍스트. 응답 검사로 찾아 실패 목록에 남깁니다.">
<rect x="10" y="10" width="210" height="194" rx="8" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="115" y="32" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">기다리면 풀리는 오류</text><text x="115" y="50" text-anchor="middle" fill="var(--ink-soft)" font-size="11">예외 발생, retryable=True</text><text x="26" y="80" fill="var(--ink)" font-size="12">429 레이트 리밋</text><text x="26" y="102" fill="var(--ink)" font-size="12">500, 529 서버 오류, 과부하</text><text x="26" y="124" fill="var(--ink)" font-size="12">타임아웃</text><text x="26" y="146" fill="var(--ink)" font-size="12">연결 실패</text><line x1="26" y1="164" x2="204" y2="164" stroke="var(--line)"/><text x="115" y="188" text-anchor="middle" fill="var(--teal)" font-size="12" font-weight="700">백오프하며 재시도</text>
<rect x="235" y="10" width="210" height="194" rx="8" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="340" y="32" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">요청을 고쳐야 풀리는 오류</text><text x="340" y="50" text-anchor="middle" fill="var(--ink-soft)" font-size="11">예외 발생, retryable=False</text><text x="251" y="80" fill="var(--ink)" font-size="12">400 잘못된 요청</text><text x="251" y="102" fill="var(--ink)" font-size="12">401 키 오류</text><text x="251" y="124" fill="var(--ink)" font-size="12">403 권한 없음</text><text x="251" y="146" fill="var(--ink)" font-size="12">404 없는 모델이나 주소</text><line x1="251" y1="164" x2="429" y2="164" stroke="var(--line)"/><text x="340" y="188" text-anchor="middle" fill="var(--amber)" font-size="12" font-weight="700">재시도하지 않고 멈춤</text>
<rect x="460" y="10" width="210" height="194" rx="8" fill="var(--sheet)" stroke="var(--line)"/><text x="565" y="32" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">예외 없이 끝난 실패</text><text x="565" y="50" text-anchor="middle" fill="var(--ink-soft)" font-size="11">응답은 받았지만 쓸 수 없음</text><text x="476" y="80" fill="var(--ink)" font-size="12">종료 이유 max_tokens(잘림)</text><text x="476" y="102" fill="var(--ink)" font-size="12">종료 이유 refusal(거절)</text><text x="476" y="124" fill="var(--ink)" font-size="12">요구한 형식이 아닌 응답</text><text x="476" y="146" fill="var(--ink)" font-size="12">빈 응답 텍스트</text><line x1="476" y1="164" x2="654" y2="164" stroke="var(--line)"/><text x="565" y="188" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">응답 검사, 실패 목록</text>
</svg>
<figcaption>실패는 처리 방법에 따라 세 가지로 나뉩니다.</figcaption>
</figure>

### 기다리면 풀리는 오류

[[레이트 리밋]](rate limit)은 일정 시간에 보낼 수 있는 요청 수와 토큰 수의 상한입니다. Anthropic API는 모델마다 분당 요청 수, 분당 입력 토큰 수, 분당 출력 토큰 수의 상한을 두고, 어느 하나라도 넘으면 429 오류가 납니다. 남은 허용량은 정해진 시각에 한꺼번에 초기화되지 않고 시간이 지나는 만큼 조금씩 다시 채워지므로(token bucket 방식), 잠시 기다리면 다시 보낼 수 있습니다. `retry-after` 헤더가 있으면 헤더에 적힌 초만큼 기다립니다. HTTP 표준은 날짜 형식도 허용하므로 `llm.py`는 두 형식을 모두 읽습니다. 같은 429라도 월 사용 한도에 닿은 경우에는 다음 달까지 풀리지 않고 `retry-after` 헤더도 없습니다(2026-11 확인).

[[타임아웃]](timeout)은 응답 대기 시간의 상한입니다. 상한 안에 응답이 오지 않으면 SDK가 요청을 포기하고 예외를 발생시킵니다. 출력이 길거나 thinking이 길면 응답이 늦으므로, 타임아웃은 측정한 응답 시간보다 넉넉하게 둡니다.

이런 오류는 같은 요청을 다시 보내는 [[재시도]](retry)로 풀립니다. 재시도할 때는 대기 시간을 1초, 2초, 4초처럼 늘려 가는 [[백오프]](backoff)를 씁니다. 레이트 리밋에 걸린 요청 여러 개를 같은 간격으로 재시도하면 재시도 시각이 다시 겹치므로, 대기 시간에 작은 무작위 값인 [[지터]](jitter)를 더합니다.

<figure>
<svg viewBox="0 0 680 128" role="img" aria-label="retry-after 헤더가 없을 때의 재시도 시간 순서. 1번째 시도가 429로 실패하면 1초와 지터만큼 기다리고, 2번째 시도가 다시 429로 실패하면 2초와 지터만큼 기다린 뒤, 3번째 시도에서 응답을 받습니다. 3번째도 실패하면 실패 목록에 남깁니다.">
<line x1="20" y1="60" x2="660" y2="60" stroke="var(--line)" stroke-width="2"/><rect x="20" y="40" width="80" height="40" rx="4" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="60" y="58" text-anchor="middle" fill="var(--ink)" font-size="12">1번째</text><text x="60" y="73" text-anchor="middle" fill="var(--amber)" font-size="11">429</text><text x="160" y="52" text-anchor="middle" fill="var(--ink-soft)" font-size="12">1초 + 지터</text><rect x="220" y="40" width="80" height="40" rx="4" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="260" y="58" text-anchor="middle" fill="var(--ink)" font-size="12">2번째</text><text x="260" y="73" text-anchor="middle" fill="var(--amber)" font-size="11">429</text><text x="410" y="52" text-anchor="middle" fill="var(--ink-soft)" font-size="12">2초 + 지터</text><rect x="520" y="40" width="80" height="40" rx="4" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="560" y="58" text-anchor="middle" fill="var(--ink)" font-size="12">3번째</text><text x="560" y="73" text-anchor="middle" fill="var(--teal)" font-size="11">응답</text><text x="340" y="112" text-anchor="middle" fill="var(--ink-soft)" font-size="12">3번째도 실패하면 더 보내지 않고 실패 목록에 남깁니다</text>
</svg>
<figcaption>retry-after 헤더가 없으면 재시도할 때마다 대기 시간을 두 배로 늘리고 지터를 더합니다.</figcaption>
</figure>

SDK에도 자동 재시도가 있습니다. Anthropic SDK는 연결 실패, 타임아웃, 408, 409, 429, 500 이상을 기본 2번 재시도하고, 기본 타임아웃은 10분입니다(2026-11 확인). SDK의 재시도와 직접 작성한 재시도를 함께 쓰면 전체 시도 횟수는 두 횟수의 곱이 됩니다. SDK가 요청 하나를 최대 3번(처음 1번과 재시도 2번) 보내고, 직접 작성한 코드가 이것을 3번 부르면 최대 9번 보냅니다. 그래서 `llm.py`는 SDK의 재시도를 끄고(`max_retries=0`) `llm.ask()` 한 곳에서만 재시도합니다. `llm.ask()`는 대기 시간을 `llm.retry_delay(error, attempt)`로 정합니다. 이 함수는 `retry-after` 헤더가 있으면 그 시간(60초를 넘으면 60초)에 0~1초의 지터를 더해 돌려줍니다. 헤더가 없으면 1초, 2초, 4초에 지터를 더한 시간을 돌려줍니다. 실습 P1처럼 재시도를 직접 작성할 때도 이 함수로 대기 시간을 정합니다.

### 요청을 고쳐야 풀리는 오류

400(요청 형식이 잘못됨), 401(키가 틀림), 403(권한 없음), 404(없는 모델이나 주소)는 같은 요청을 몇 번 다시 보내도 똑같이 실패합니다. 재시도하면 시간만 쓰므로, 바로 멈추고 요청이나 설정을 고칩니다. 400은 입력이 컨텍스트 윈도우를 넘을 때(3장)도 납니다.

### 예외 없이 끝난 실패

예외 없이 응답을 받았어도 쓸 수 없는 응답이 있습니다. 종료 이유가 `max_tokens`이면 응답이 중간에 끊겼고, `refusal`이면 모델이 답하지 않았습니다. 정상 종료했더라도 요구한 형식이 아니거나 응답 텍스트가 비어 있을 수 있습니다. 이처럼 오류나 예외 없이 끝났지만 결과를 쓸 수 없는 실패를 [[조용한 실패]](silent failure)라고 합니다. 이런 실패는 `try`와 `except`로 잡히지 않으므로, 받은 응답을 코드로 확인하는 [[응답 검사]](response validation)로 찾아냅니다.

:::예제 5-3 세 가지 실패
없는 모델 이름, 0.5초 타임아웃, 20토큰의 최대 출력 토큰으로 같은 요청을 보냅니다. 없는 모델 이름과 타임아웃 요청이 실패할 때 어떤 예외가 발생하는지, 셋째 요청은 예외 없이 무엇을 돌려주는지 봅니다. 이 셀은 API를 최대 3번 호출합니다. 재시도가 섞이지 않도록 `llm.send()`로 한 번씩만 보냅니다.

```python
messages = [{'role': 'user', 'content': '와이어 본딩 공정을 세 문장으로 설명해 주세요.'}]
cases = {'없는 모델 이름': dict(model='claude-no-such-model'),
         '타임아웃 0.5초': dict(model='소형', timeout=0.5),        # 0.5초 안에 응답이 오지 않으면 포기합니다
         '최대 출력 토큰 20': dict(model='소형', max_tokens=20)}    # thinking 토큰도 이 20토큰 안에 들어갑니다
for name, options in cases.items():
    try:
        reply = llm.send(messages, **options)
        print(f'{name}: 예외 없음, 종료 이유 {reply.stop_reason}, 출력 {reply.output_tokens}토큰, 응답 텍스트 {reply.text!r}')
    except llm.CallError as error:
        print(f'{name}: 예외 {error.kind}, 상태 코드 {error.status}, 재시도할 오류인지 {error.retryable}')
```
:::

없는 모델 이름은 404로 실패했고 재시도할 오류가 아니었습니다. 0.5초 타임아웃은 서버 응답을 받기 전에 포기했으므로 상태 코드 없이 `timeout`이 되었고, 재시도할 오류였습니다. 최대 출력 토큰 20은 예외 없이 끝났지만 종료 이유가 `max_tokens`이고, 응답 텍스트는 문장 중간에서 끊겼습니다. 이 응답은 `try`와 `except`로는 찾을 수 없고, 종료 이유를 확인해야 찾을 수 있습니다.

이 세 가지 처리를 문의 여러 건에 적용하면 [[배치 처리]](batch processing) 코드가 됩니다. 재시도를 끝까지 실패한 건과 응답 검사에 걸린 건은 버리지 않고, 식별자와 사유를 [[실패 목록]](failure list)에 남겨 사람이 다시 처리하게 합니다. 관통 프로젝트 1단계(실습 P1)에서는 재시도를 끝까지 실패한 건을 "실패", 응답 검사에 걸린 건을 "확인 필요"로 표시하고 둘 다 목록에 남깁니다.

## 여러 요청을 병렬로 보내기

:::요점
요청 하나의 응답 시간은 대부분 서버가 출력 토큰을 생성하는 시간이므로, 여러 요청을 병렬로 보내면 대기 시간이 겹쳐 전체 시간이 줄어듭니다. 한 번에 보낼 요청 수는 레이트 리밋으로 어림해 정하고, 그래도 생기는 429는 재시도로 처리합니다.
:::

모델은 출력 토큰을 하나씩 생성해 이어 붙이므로(1장), 요청 하나가 몇 초씩 걸립니다. 그동안 요청을 보낸 프로그램은 계산하지 않고 응답을 기다리기만 합니다. 문의 100건을 한 건씩 차례로 보내면 이 대기 시간이 100번 더해집니다. 여러 요청을 차례로 기다리지 않고 한꺼번에 보내는 [[병렬 처리]](parallel requests)를 하면 대기 시간이 겹칩니다. 요청 하나가 3초 걸리고 한 번에 8건까지 병렬로 보내면, 100건은 약 300초가 아니라 약 40초(100 ÷ 8 × 3초)에 끝납니다. 이 계산은 서버가 여러 요청을 함께 처리해 요청 하나의 응답 시간이 그대로라고 가정한 것입니다. 처리 용량이 작은 서버에서는 요청이 서버에서 차례를 기다리므로 요청마다 응답 시간이 늘어납니다.

파이썬에서는 `concurrent.futures.ThreadPoolExecutor`로 요청을 병렬로 보냅니다. 스레드는 한 프로그램 안에서 따로 실행되는 작업 흐름입니다. 일반적으로 쓰는 파이썬 구현(CPython)은 한 번에 스레드 하나만 파이썬 코드를 실행하지만, 한 스레드가 응답을 기다리는 동안 다른 스레드가 다음 요청을 보낼 수 있습니다. `with ThreadPoolExecutor(max_workers=8) as pool:` 안에서 `pool.map(함수, 목록)`을 호출하면, 진행 중인 요청이 8건이 될 때까지 보내고 하나가 끝날 때마다 다음 요청을 보냅니다. 결과는 요청이 끝난 순서와 상관없이 입력 순서대로 돌려줍니다. 문의 여러 건을 병렬로 보내고 결과를 저장하는 코드는 관통 프로젝트 2단계(6장)에서 작성합니다.

### 한 번에 보낼 요청 수

병렬로 보낼 때는 다음을 확인합니다.

- 분당 요청 수는 `max_workers` × 60초 ÷ 요청 하나의 응답 시간으로 어림합니다. 앞의 예는 분당 약 160건(8 × 60 ÷ 3)입니다. 분당 입력 토큰과 분당 출력 토큰(thinking 포함)은 이 값에 요청 하나의 입력 토큰과 출력 토큰을 각각 곱해 어림합니다. 셋 가운데 하나라도 레이트 리밋을 넘으면 429가 나므로, `max_workers`는 세 값이 상한을 넘지 않도록 정합니다. thinking 때문에 출력 토큰이 많으면 분당 출력 토큰이 먼저 상한에 닿을 수 있습니다.
- Anthropic API는 분당 상한을 더 짧은 간격으로 나눠 적용하기도 합니다. 예를 들어 분당 60건을 초당 1건으로 적용합니다. 병렬 처리를 시작하면 `max_workers`건의 요청을 한꺼번에 보내므로, 분당 평균이 상한 아래여도 429를 받을 수 있습니다(2026-11 확인). 이런 429는 백오프와 지터로 재시도합니다.
- `list(pool.map(...))`으로 결과를 모을 때 호출 하나에서 예외가 발생하면, 그 예외가 결과를 꺼낼 때 다시 발생해 이미 받은 결과까지 잃고, 아직 시작하지 않은 호출은 취소됩니다. 그래서 병렬로 실행하는 함수는 예외를 잡아 실패 사유를 결과에 적어 돌려줍니다. 실습 P1에서 작성하는 `answer()`도 `llm.CallError`를 잡아 `status`와 `reason`에 적습니다.
- 프롬프트 캐싱(다음 절)을 쓰지 않으면 병렬로 보내도 요금은 같습니다. 보내는 토큰 수는 그대로이고, 줄어드는 것은 전체 시간뿐입니다. 캐싱을 쓸 때는 첫 요청의 응답이 시작된 뒤에 나머지 요청을 보냅니다. 캐시는 첫 응답이 시작된 뒤에야 읽을 수 있으므로, 그 전에 병렬로 보낸 요청은 캐시를 읽지 못하고 저마다 캐시 쓰기 단가를 냅니다(2026-11 확인).

## 프롬프트 캐싱

:::요점
요청마다 같은 앞부분(시스템 프롬프트, 긴 문서, 대화 이력)을 보내면, 프롬프트 캐싱으로 그 앞부분을 서버에 저장해 두고 다음 요청에서 입력 단가의 0.1배 이하로 다시 읽을 수 있습니다. 앞부분이 한 글자라도 다르면 캐시를 읽지 못합니다.
:::

3장의 대화 이력, 4장의 긴 시스템 프롬프트와 few-shot 예시처럼 요청마다 같은 앞부분을 다시 보내는 경우가 많습니다. 모델은 요청마다 입력 전체를 처음부터 계산하므로, 같은 앞부분이라도 매번 입력 단가를 냅니다. [[프롬프트 캐싱]](prompt caching)은 서버가 앞부분의 계산 결과를 저장해 두었다가, 다음 요청의 앞부분이 똑같으면 그 결과를 다시 읽는 기능입니다. 다시 계산하지 않으므로 단가가 낮고 응답도 빨라집니다.

<figure>
<svg viewBox="0 0 680 160" role="img" aria-label="프롬프트 캐싱. 1번째 요청은 시스템 프롬프트 800토큰을 캐시에 쓰며 입력 단가의 1.25배를 내고, 문의 60토큰은 입력 단가를 냅니다. 5분 안에 보낸 2번째 요청은 같은 시스템 프롬프트 800토큰을 캐시에서 읽어 입력 단가의 0.1배를 내고, 다른 문의 60토큰은 입력 단가를 냅니다. 시스템 프롬프트가 한 글자라도 바뀐 3번째 요청은 캐시를 읽지 못합니다.">
<text x="10" y="36" fill="var(--ink)" font-size="12" font-weight="700">1번째 요청</text><rect x="100" y="16" width="400" height="30" fill="var(--amber-wash)" stroke="var(--amber)"/><text x="300" y="36" text-anchor="middle" fill="var(--ink)" font-size="12">시스템 프롬프트 800토큰: 캐시 쓰기(입력 단가 × 1.25)</text><rect x="500" y="16" width="60" height="30" fill="var(--sheet)" stroke="var(--line)"/><text x="530" y="36" text-anchor="middle" fill="var(--ink)" font-size="11">문의 A</text>
<text x="10" y="86" fill="var(--ink)" font-size="12" font-weight="700">2번째 요청</text><rect x="100" y="66" width="400" height="30" fill="var(--teal-wash)" stroke="var(--teal)"/><text x="300" y="86" text-anchor="middle" fill="var(--ink)" font-size="12">같은 시스템 프롬프트: 캐시 읽기(입력 단가 × 0.1)</text><rect x="500" y="66" width="60" height="30" fill="var(--sheet)" stroke="var(--line)"/><text x="530" y="86" text-anchor="middle" fill="var(--ink)" font-size="11">문의 B</text><text x="570" y="86" fill="var(--ink-soft)" font-size="11">5분 안</text>
<text x="10" y="136" fill="var(--ink)" font-size="12" font-weight="700">3번째 요청</text><rect x="100" y="116" width="400" height="30" fill="var(--sheet)" stroke="var(--line)" stroke-dasharray="5 3"/><text x="300" y="136" text-anchor="middle" fill="var(--ink)" font-size="12">한 글자 바뀐 시스템 프롬프트: 캐시를 읽지 못함</text><rect x="500" y="116" width="60" height="30" fill="var(--sheet)" stroke="var(--line)"/><text x="530" y="136" text-anchor="middle" fill="var(--ink)" font-size="11">문의 C</text>
</svg>
<figcaption>앞부분이 똑같은 요청만 캐시를 읽습니다.</figcaption>
</figure>

캐시는 요청의 맨 앞부터 같은 부분까지만 적용됩니다. 그래서 바뀌지 않는 내용(시스템 프롬프트, 고정된 문서)을 앞에 두고, 요청마다 바뀌는 내용(질문, 현재 시각)을 뒤에 둡니다. 시스템 프롬프트 맨 앞에 현재 시각을 넣으면 요청마다 앞부분이 달라져 캐시를 한 번도 읽지 못합니다.

Anthropic API의 수치는 다음과 같습니다(2026-11 확인).

- 요청에 `cache_control`을 넣어야 캐싱합니다. 캐시를 처음 쓸 때는 입력 단가의 1.25배를 내고, 캐시를 읽을 때는 0.1배(Sonnet 5.5와 Opus 5.5는 0.05배)를 냅니다. 그래서 같은 앞부분을 두 번만 보내도 캐싱하지 않을 때보다 저렴합니다.
- 캐시는 기본으로 5분 동안 유지되고, 읽을 때마다 5분이 다시 시작됩니다. 1시간 동안 유지하는 설정은 캐시 쓰기 단가가 입력 단가의 2배입니다.
- 앞부분이 512토큰(현행 모델 기준)보다 짧으면 표시를 해도 캐싱하지 않습니다.
- 응답의 `usage.cache_creation_input_tokens`는 캐시에 쓴 토큰 수, `usage.cache_read_input_tokens`는 캐시에서 읽은 토큰 수입니다. 이 둘은 `input_tokens`와 따로 집계됩니다.

`llm.py`는 Anthropic API에 `cache_control`을 넣지 않으므로, Anthropic API로 실행한 예제는 캐시를 쓰지 않습니다. OpenAI API는 지원 모델에서 프롬프트 캐싱이 기본으로 켜져 있어, 요청에 표시하지 않아도 앞부분을 캐싱합니다. GPT-5.6 이후 모델은 앞부분이 1,024토큰 이상이면 캐싱합니다. 그 이전 모델은 도구, 이미지, 출력 스키마 같은 요청 설정에 따라 최소 길이가 바뀝니다(2026-12 확인). OpenAI 호환 서버가 캐싱을 지원하는지와 그 단가는 사내 안내에서 확인합니다.

## 개념 확인 실습

실습은 장 노트북의 빈칸을 채워 실행합니다. 코드를 실행하기 전에 결과를 먼저 예측해 적고, 실행한 뒤 예측과 다른 부분을 이 장의 원리로 설명해 봅니다.

:::실습 5-1 한 달 요금 어림하기
문의를 한 건에 한 요청씩 한 달에 1만 건 분류합니다. 요청마다 시스템 프롬프트 800토큰과 문의 60토큰을 보내고, 출력은 thinking을 포함해 평균 40토큰이라고 가정합니다.

1. 등급마다 한 달 요금을 계산하는 `monthly_cost()`를 작성합니다.
2. 같은 함수로 시스템 프롬프트를 캐싱할 때(`cached=True`)의 요금도 계산합니다. 캐싱은 첫 요청에서 캐시에 쓰고 나머지 요청은 모두 캐시에서 읽는다고 가정합니다.
3. 실행하기 전에 `my_guess`에 대형 모델의 두 요금을 어림해 적습니다.
4. 실행해 등급마다 두 요금이 출력되고 맨 아래의 `assert` 세 줄을 통과하면 끝납니다. 소형은 캐싱 없이 1.06달러, 캐싱하면 0.34달러이고, 요청이 0건이면 캐싱해도 요금이 0달러입니다.

API를 호출하지 않습니다.

:::힌트
캐싱할 때 시스템 프롬프트는 첫 요청만 캐시 쓰기 단가(`cache_write`)를, 나머지 9,999건은 캐시 읽기 단가(`cache_read`)를 냅니다. 문의와 출력은 캐싱과 관계없이 모든 요청이 입력 단가와 출력 단가를 냅니다. 요청이 0건이면 캐시에 쓰는 요청도 없습니다.
:::

```python
def monthly_cost(tier, requests=10_000, system_tokens=800, inquiry_tokens=60, output_tokens=40, cached=False):
    """한 달 요금(달러). PRICES의 단가를 씁니다. cached=True면 시스템 프롬프트를 캐싱합니다"""
    return 0.0  # TODO


my_guess = {'대형, 캐싱 없음': None, '대형, 캐싱': None}  # TODO: 달러로 어림해 적습니다
for tier in PRICES:
    print(f'{tier}: 캐싱 없음 {monthly_cost(tier):,.2f}달러, 캐싱 {monthly_cost(tier, cached=True):,.2f}달러')
print('예측:', my_guess)
assert round(monthly_cost('소형'), 2) == 1.06
assert round(monthly_cost('소형', cached=True), 2) == 0.34
assert monthly_cost('소형', requests=0, cached=True) == 0
```

:::풀이
입력 요금은 시스템 프롬프트와 문의로 나눠 계산합니다. 캐싱하면 시스템 프롬프트는 첫 요청만 캐시 쓰기 단가, 나머지는 캐시 읽기 단가를 냅니다.

```python
def monthly_cost(tier, requests=10_000, system_tokens=800, inquiry_tokens=60, output_tokens=40, cached=False):
    """한 달 요금(달러). PRICES의 단가를 씁니다. cached=True면 시스템 프롬프트를 캐싱합니다"""
    if requests == 0:                             # 보낸 요청이 없으면 캐시 쓰기 요금도 없습니다
        return 0.0
    price = PRICES[tier]
    if cached:
        system_cost = system_tokens * (price['cache_write'] + (requests - 1) * price['cache_read'])
    else:
        system_cost = requests * system_tokens * price['input']
    rest = requests * (inquiry_tokens * price['input'] + output_tokens * price['output'])
    return (system_cost + rest) / 1_000_000


my_guess = {'대형, 캐싱 없음': 50, '대형, 캐싱': 20}
for tier in PRICES:
    print(f'{tier}: 캐싱 없음 {monthly_cost(tier):,.2f}달러, 캐싱 {monthly_cost(tier, cached=True):,.2f}달러')
print('예측:', my_guess)
assert round(monthly_cost('소형'), 2) == 1.06
assert round(monthly_cost('소형', cached=True), 2) == 0.34
assert monthly_cost('소형', requests=0, cached=True) == 0
```

대형 모델은 캐싱 없이 한 달 42.40달러, 캐싱하면 12.00달러이고, 소형은 1.06달러와 0.34달러입니다. 같은 등급에서는 캐싱으로 요금이 약 70% 줄고, 소형과 대형 사이에는 40배 차이가 납니다. 캐싱해도 출력 요금(대형 8달러)은 그대로이므로 캐싱한 뒤에는 출력이 요금의 대부분을 차지합니다. 출력 40토큰은 thinking을 포함한 가정입니다. 예제 5-2의 건당 출력(약 60~100토큰)처럼 출력을 100토큰으로 잡으면, 대형은 54.40달러에서 24.00달러로 줄어 절감 비율이 약 56%로 낮아집니다. 이 계산은 모든 요청이 앞 요청 뒤 5분 안에 온다고 가정한 것입니다. 간격이 5분을 넘으면 캐시가 만료되어 그때마다 캐시 쓰기 단가를 냅니다.
:::
:::

## 관통 프로젝트 1단계

이 교재는 여러 장에 걸쳐 "사내 문서 질의응답 도우미"를 한 단계씩 만듭니다. 1단계는 질문을 API로 보내 답을 받되, 실패가 섞여도 멈추지 않고 요금과 실패를 기록하는 함수를 만듭니다. 6장에서는 답을 구조화된 데이터로 받아 여러 건을 병렬로 처리하고 저장하며(2단계), 7장과 8장에서 사내 문서를 검색해 근거를 붙입니다(3단계).

:::실습 P1 질문에 답하는 함수
질문 하나를 API로 보내고 결과를 dict로 돌려주는 `answer()`를 작성합니다. 실패가 섞여도 멈추지 않고 요금과 실패를 기록합니다.

할 일

1. 재시도할 오류(`error.retryable`)는 `llm.retry_delay()`가 정한 시간(`retry-after` 헤더의 값, 없으면 백오프와 지터)만큼 기다리며 `tries`번까지 보내고, 고쳐야 풀리는 오류는 다시 보내지 않고 바로 "실패"로 돌려줍니다.
2. 정상 종료가 아닌 응답과, 정상 종료했지만 응답 텍스트가 비어 있는 응답은 "확인 필요"로 표시합니다.
3. `send`와 `sleep`을 인자로 받게 합니다. 그러면 아래 테스트처럼 실제 API 대신 [[mock]](미리 정해 둔 응답이나 오류를 돌려주는 테스트용 객체)을 넣어 재시도 동작을 요금 없이 확인할 수 있습니다.
4. 셀을 실행해 테스트 다섯 줄과 문의 5건의 답, 요금 합계를 출력합니다.

완료 기준

- 테스트 다섯 줄이 "완료, 실패, 실패, 확인 필요, 확인 필요"로 나오고, 문의 5건의 답과 요금 합계가 출력됩니다.
- 429를 두 번 받은 뒤 성공하면 "완료", 세 번 모두 429면 "실패", 404는 한 번만 보내고 "실패"입니다.
- 종료 이유가 `end`가 아니면 응답 텍스트가 있어도 "확인 필요"이고, `end`여도 응답 텍스트가 비어 있으면 "확인 필요"입니다.
- 잘린 응답의 결과 dict에 `input_tokens` 50, `output_tokens` 2000, 0보다 큰 `cost`, 응답에 적힌 모델 이름 `model`('mock')이 들어 있습니다. 모델 이름은 6장에서 결과를 저장할 때 씁니다.

테스트는 mock으로 실행하므로 API를 호출하지 않고, 문의 5건에 API를 5번 호출합니다.

:::힌트
힌트 1. `for attempt in range(tries):` 안에서 `send([{'role': 'user', 'content': question}], system=SYSTEM, model=tier, max_tokens=2000)`으로 보내고, `except llm.CallError as error:`에서 `error.retryable`이 거짓이면 바로 결과를 돌려줍니다.

힌트 2. 대기 시간은 `llm.retry_delay(error, attempt)`로 정합니다("기다리면 풀리는 오류" 절). 마지막 시도 뒤에는 기다리지 않습니다.
:::

```python
SYSTEM = '너는 반도체 후공정 라인의 문의에 답하는 도우미다. 사내 정보를 모르면 지어내지 말고 모른다고 답한다.'


def answer(question, tier='소형', tries=3, send=llm.send, sleep=time.sleep):
    """질문 하나에 답합니다. 돌려주는 dict의 키: question, status('완료', '확인 필요', '실패'),
    answer, input_tokens, output_tokens, cost, model(응답에 적힌 실제 모델 이름), reason"""
    return {'question': question, 'status': '실패', 'answer': '', 'input_tokens': 0,
            'output_tokens': 0, 'cost': 0.0, 'model': '', 'reason': '작성하지 않음'}  # TODO


def mock_send(results):
    """미리 정해 둔 결과를 차례로 돌려주는 mock. 결과가 예외이면 발생시킵니다"""
    queue = list(results)

    def send(messages, **options):
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
    return send


done = llm.Reply(text='완료된 답', input_tokens=50, output_tokens=20, stop_reason='end', model='mock', seconds=0.1)
cut = llm.Reply(text='잘린 답', input_tokens=50, output_tokens=2000, stop_reason='max_tokens', model='mock', seconds=0.1)
empty = llm.Reply(text='', input_tokens=50, output_tokens=0, stop_reason='end', model='mock', seconds=0.1)
busy, missing = llm.CallError('rate_limit', 429, '요청이 많음'), llm.CallError('not_found', 404, '없는 모델')
no_wait = lambda seconds: None                       # 테스트에서는 기다리지 않습니다
print('429 두 번 뒤 성공:', answer('질문', send=mock_send([busy, busy, done]), sleep=no_wait)['status'])
print('429 세 번:', answer('질문', send=mock_send([busy, busy, busy]), sleep=no_wait)['status'])
print('404 한 번(다음 응답은 성공):', answer('질문', send=mock_send([missing, done]), sleep=no_wait)['status'])
cut_result = answer('질문', send=mock_send([cut]), sleep=no_wait)
print('잘린 응답:', cut_result['status'], cut_result)
print('빈 응답:', answer('질문', send=mock_send([empty]), sleep=no_wait)['status'])

results = [answer(item['문의']) for item in inquiries if item['번호'] in ('Q31', 'Q33', 'Q35', 'Q36', 'Q38')]
for result in results:
    print(f"\n[{result['status']}] {result['question']}\n  → {result['answer'].strip()[:100]}")
known = [result['cost'] for result in results if result['cost'] is not None]   # 토큰 수를 알 수 없는 건은 뺍니다
print(f"\n요금 합계 {sum(known):.5f}달러(토큰 수를 알 수 없는 {len(results) - len(known)}건 제외), "
      f"실패와 확인 필요 목록 {[(result['question'], result['reason']) for result in results if result['status'] != '완료']}")
```

:::풀이
`except`에서 오류를 두 가지로 나누고, 응답을 받으면 종료 이유와 응답 텍스트로 상태를 정합니다.

```python
SYSTEM = '너는 반도체 후공정 라인의 문의에 답하는 도우미다. 사내 정보를 모르면 지어내지 말고 모른다고 답한다.'


def answer(question, tier='소형', tries=3, send=llm.send, sleep=time.sleep):
    """질문 하나에 답합니다. 돌려주는 dict의 키: question, status('완료', '확인 필요', '실패'),
    answer, input_tokens, output_tokens, cost, model(응답에 적힌 실제 모델 이름), reason"""
    result = {'question': question, 'status': '실패', 'answer': '', 'input_tokens': 0,
              'output_tokens': 0, 'cost': 0.0, 'model': '', 'reason': ''}
    for attempt in range(tries):
        try:
            reply = send([{'role': 'user', 'content': question}], system=SYSTEM, model=tier, max_tokens=2000)
        except llm.CallError as error:
            result['reason'] = str(error)
            if not error.retryable:
                return result                         # 요청을 고쳐야 풀리는 오류는 다시 보내지 않습니다
            if attempt < tries - 1:
                sleep(llm.retry_delay(error, attempt))  # retry-after 헤더의 값, 없으면 1초, 2초 …에 지터를 더한 시간
            continue
        usable = reply.stop_reason == 'end' and reply.text.strip() != ''   # 정상 종료여도 빈 응답은 쓸 수 없습니다
        result.update(answer=reply.text, input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                      cost=cost(reply, tier), model=reply.model,
                      reason='빈 응답' if reply.stop_reason == 'end' and not usable else reply.stop_reason,
                      status='완료' if usable else '확인 필요')
        return result
    return result


def mock_send(results):
    """미리 정해 둔 결과를 차례로 돌려주는 mock. 결과가 예외이면 발생시킵니다"""
    queue = list(results)

    def send(messages, **options):
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
    return send


done = llm.Reply(text='완료된 답', input_tokens=50, output_tokens=20, stop_reason='end', model='mock', seconds=0.1)
cut = llm.Reply(text='잘린 답', input_tokens=50, output_tokens=2000, stop_reason='max_tokens', model='mock', seconds=0.1)
empty = llm.Reply(text='', input_tokens=50, output_tokens=0, stop_reason='end', model='mock', seconds=0.1)
busy, missing = llm.CallError('rate_limit', 429, '요청이 많음'), llm.CallError('not_found', 404, '없는 모델')
no_wait = lambda seconds: None                       # 테스트에서는 기다리지 않습니다
print('429 두 번 뒤 성공:', answer('질문', send=mock_send([busy, busy, done]), sleep=no_wait)['status'])
print('429 세 번:', answer('질문', send=mock_send([busy, busy, busy]), sleep=no_wait)['status'])
print('404 한 번(다음 응답은 성공):', answer('질문', send=mock_send([missing, done]), sleep=no_wait)['status'])
cut_result = answer('질문', send=mock_send([cut]), sleep=no_wait)
print('잘린 응답:', cut_result['status'], cut_result)
print('빈 응답:', answer('질문', send=mock_send([empty]), sleep=no_wait)['status'])

results = [answer(item['문의']) for item in inquiries if item['번호'] in ('Q31', 'Q33', 'Q35', 'Q36', 'Q38')]
for result in results:
    print(f"\n[{result['status']}] {result['question']}\n  → {result['answer'].strip()[:100]}")
known = [result['cost'] for result in results if result['cost'] is not None]   # 토큰 수를 알 수 없는 건은 뺍니다
print(f"\n요금 합계 {sum(known):.5f}달러(토큰 수를 알 수 없는 {len(results) - len(known)}건 제외), "
      f"실패와 확인 필요 목록 {[(result['question'], result['reason']) for result in results if result['status'] != '완료']}")
```

테스트 다섯 줄은 mock으로 확인하므로 어느 API를 쓰든 "완료, 실패, 실패, 확인 필요, 확인 필요"로 나옵니다. 교재의 실행에서 문의 5건은 모두 정상 종료했고, 모델은 사내 문서의 위치를 알 수 없다고 답했습니다. 모델은 사내 문서를 본 적이 없고, 시스템 프롬프트가 모르는 사내 정보를 지어내지 말라고 했기 때문입니다. 이 질문에 답하려면 사내 문서를 검색해 입력에 넣어야 하고, 이것이 3단계(7장과 8장)입니다. 답의 내용과 요금 합계는 모델과 실행마다 다릅니다.
:::
:::

## 자가점검

**1.** 응답 텍스트가 들어 있는데도 그대로 저장하면 안 되는 응답은 어떤 경우입니까? 코드에서 무엇을 확인해야 합니까?

:::정답
종료 이유가 정상 종료가 아닌 경우입니다. `max_tokens`이면 응답이 중간에 끊겼고, `refusal`이면 모델이 답하지 않았습니다. 코드는 종료 이유가 정상 종료(`end_turn`, OpenAI 호환은 `stop`)일 때만 응답을 쓰고, 그 밖의 값은 모두 실패 목록에 남깁니다.
:::

**2.** 응답 텍스트는 숫자 하나뿐인데 출력 토큰이 300개로 나왔습니다. 어디에 토큰이 쓰였고, 요금은 무엇을 기준으로 계산됩니까? 확인하려면 어느 값을 봅니까?

:::정답
모델이 응답 전에 thinking을 했고, thinking 토큰이 출력 토큰에 들어갔습니다. 요금은 응답 텍스트 길이가 아니라 thinking을 포함한 출력 토큰 수로 계산됩니다. Anthropic API는 `usage.output_tokens_details.thinking_tokens`에 그중 thinking에 쓴 토큰 수를 적어 줍니다.
:::

**3.** 문의 1만 건을 분류할 모델 등급을 정하려 합니다. 무엇을 준비해 어떤 순서로 정합니까?

:::정답
정답 라벨이 있는 표본을 준비합니다. 판단이 어려운 문의를 섞어야 등급 사이의 차이가 드러납니다. 등급마다 이 표본을 보내 정확도, 시간, 요금을 측정하고, 필요한 정확도를 내는 가장 낮은 등급을 고릅니다. 높은 등급에서도 틀리는 문의가 남으면 등급보다 분류 기준을 먼저 고칩니다.
:::

**4.** 다음 실패를 재시도할 것, 바로 멈출 것, 응답 검사로 찾아낼 것으로 나눠 보세요. (가) 429 (나) 404 (다) 종료 이유 `max_tokens` (라) 타임아웃 (마) 401

:::정답
재시도할 것은 (가)와 (라)입니다. 기다리면 풀릴 수 있으므로 백오프와 지터를 넣어 다시 보냅니다. 바로 멈출 것은 (나)와 (마)입니다. 모델 이름이나 키를 고쳐야 하므로 같은 요청을 다시 보내도 실패합니다. (다)는 예외 없이 응답을 받았으므로 응답 검사로 찾아내 실패 목록에 남깁니다.
:::

**5.** SDK의 기본 재시도(2번)를 켜 둔 채 직접 작성한 재시도로 3번까지 보내면, 실패가 계속될 때 요청을 최대 몇 번 보냅니까? 어떻게 고칩니까?

:::정답
SDK는 요청 하나를 처음 1번과 재시도 2번으로 최대 3번 보내고, 직접 작성한 재시도가 이것을 3번 부르므로 최대 9번입니다. 대기 시간도 함께 늘어납니다. 재시도 횟수는 한 곳에서만 정하도록 SDK의 재시도를 끕니다(`max_retries=0`).
:::

**6.** 응답에 평균 4초 걸리는 요청을 한 번에 10건까지 병렬로 보내려 합니다(`max_workers=10`). 분당 요청 수의 상한이 100건이면 어떤 일이 생깁니까? 어떻게 고칩니까?

:::정답
한 번에 10건까지 보내면 분당 약 150건(10 × 60초 ÷ 4초)을 보내므로 상한 100건을 넘어 429가 납니다. `max_workers`를 6 이하로 낮추면 분당 약 90건으로 상한을 넘지 않습니다. 응답 시간은 요청마다 다르므로 그래도 429가 날 수 있고, 그런 요청은 백오프와 지터로 재시도합니다.
:::

**7.** 요청마다 같은 3,000토큰짜리 시스템 프롬프트를 보내고 있습니다. effort를 낮추는 것과 프롬프트 캐싱을 쓰는 것은 각각 어떤 토큰의 요금을 줄입니까? 캐싱이 효과를 내려면 시스템 프롬프트를 어떻게 작성해야 합니까?

:::정답
effort는 출력 토큰(주로 thinking)을 줄이고, 프롬프트 캐싱은 반복해서 보내는 입력 토큰의 단가를 낮춥니다. 캐싱은 요청의 앞부분이 똑같을 때만 적용되므로, 시스템 프롬프트에 요청마다 바뀌는 내용(현재 시각, 질문)을 넣지 않고 바뀌는 내용은 뒤에 둡니다.
:::

## 참고 문헌

- Anthropic. Claude API 문서: Messages API의 `usage` 필드(`output_tokens_details.thinking_tokens`), 종료 이유(2026-11 확인).
- Anthropic. Claude API 문서: Pricing, Token counting, Effort, Rate limits, Errors, Prompt caching(2026-11 확인).
- OpenAI Python SDK 3.16.2: `CompletionUsage`의 `completion_tokens_details.reasoning_tokens`(2026-11 확인).
- OpenAI. API 문서: Prompt caching(지원 모델에서 기본으로 켜지는 캐싱, 캐싱하는 최소 길이)(2026-12 확인).
