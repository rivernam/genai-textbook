# 설치: python -m pip install transformers torch
# 12장의 예제는 1장의 공개 모델 Qwen2.5-0.5B-Instruct를 PC의 CPU에서 실행합니다. 처음 한 번 약 1GB를 내려받습니다
# 예제 12-1~12-3과 실습 12-1은 API 키 없이 실행할 수 있습니다. 실습 12-2만 API를 호출합니다
import csv

MODEL = os.environ.get('LOCAL_LLM_MODEL') or 'Qwen/Qwen2.5-0.5B-Instruct'


def load_local_model():
    import embed
    embed.ask_endpoint(MODEL)
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from transformers.utils import logging as transformers_logging
    transformers_logging.disable_progress_bar()
    local_only = embed.local_files_only()
    model_path = embed.local_model_path(MODEL, local_only=local_only)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=local_only)
    model = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=local_only)
    model.generation_config.update(do_sample=False, temperature=None, top_p=None, top_k=None)
    return tokenizer, model


with open(f'{DATA}/후공정_문장.txt', encoding='utf-8') as file:
    sentences = [line.strip() for line in file if line.strip()][:10]   # 손실을 계산할 후공정 문장 10개
with open(f'{DATA}/알람.csv', encoding='utf-8') as file:
    alarms = list(csv.DictReader(file))           # 11장의 설비 알람 96건. 열: 번호, 알람, 표준, 용도


def answer(model, question, max_new_tokens=30):
    """질문 하나에 대한 모델의 답"""
    import torch
    messages = [{'role': 'system', 'content': '질문에 한 문장으로 답한다.'}, {'role': 'user', 'content': question}]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors='pt')
    with torch.no_grad():
        output = model.generate(**inputs, max_new_tokens=max_new_tokens)
    return tokenizer.decode(output[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()


def mean_loss(model):
    """문장별 토큰 평균 손실을 구한 뒤 10개 문장에 대해 평균합니다."""
    import torch
    total = 0.0
    for sentence in sentences:
        ids = tokenizer(sentence, return_tensors='pt')['input_ids']
        with torch.no_grad():
            total += model(ids, labels=ids).loss.item()
    return total / len(sentences)


# 100만 토큰당 실습용 단가(달러). 계약 단가로 바꿉니다.
PRICES = {'input': 0.10, 'output': 0.50}


def request_usage(replies, prices):
    """요청당 평균 입력·출력 토큰 수와 비용. 사용량이 비어 있으면 None."""
    if not replies or any(reply.input_tokens is None or reply.output_tokens is None for reply in replies):
        return None
    input_tokens = sum(reply.input_tokens for reply in replies) / len(replies)
    output_tokens = sum(reply.output_tokens for reply in replies) / len(replies)
    cost = (input_tokens * prices['input'] + output_tokens * prices['output']) / 1_000_000
    return input_tokens, output_tokens, cost


print(f'알람 {len(alarms)}건')
