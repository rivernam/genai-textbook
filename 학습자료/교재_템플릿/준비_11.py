# 설치: python -m pip install transformers torch peft
# 11장의 예제는 1장의 공개 모델 Qwen2.5-0.5B-Instruct를 PC의 CPU에서 학습합니다. 처음 한 번 약 1GB를 내려받습니다
# API 키가 없어도 예제와 실습은 실행할 수 있습니다.
import csv
import re

import embed
import torch

MODEL = os.environ.get('LOCAL_LLM_MODEL') or 'Qwen/Qwen2.5-0.5B-Instruct'
embed.ask_endpoint(MODEL)                         # 모델이 PC에 없고 HF_ENDPOINT가 비어 있으면 주소를 묻습니다
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.utils import logging as transformers_logging
transformers_logging.disable_progress_bar()
torch.manual_seed(0)                              # LoRA 행렬의 초깃값을 실행할 때마다 같게 합니다
local_only = embed.local_files_only()
model_path = embed.local_model_path(MODEL, local_only=local_only)
tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=local_only)
model = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=local_only)   # CPU는 16비트(bf16) 계산이 느리므로 32비트(fp32)로 불러옵니다
model.generation_config.update(do_sample=False, temperature=None, top_p=None, top_k=None)  # 언제나 1위 토큰을 고릅니다

with open(f'{DATA}/알람.csv', encoding='utf-8') as file:
    alarms = list(csv.DictReader(file))           # 설비 알람 96건. 열: 번호, 알람, 표준, 용도
train_rows = [row for row in alarms if row['용도'] == '학습']
held_out = [row for row in alarms if row['용도'] == '평가']
# 평가용 파일의 앞뒤 절반에 이 데이터의 설비 접두어 DS, DB, MD가 각각 들어 있습니다.
validation_rows, test_rows = held_out[:16], held_out[16:]
SYSTEM = '설비 알람을 사내 표준 형식으로 바꿔 답한다.'


def chat_prompt(alarm, system=SYSTEM):
    """시스템 프롬프트와 알람을 채팅 템플릿에 넣고, 모델의 답 차례를 여는 표시까지 붙인 글"""
    messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': alarm}]
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def make_batch(rows, max_length=128):
    """학습 데이터 여러 건을 패딩한 배치로 만듭니다. 손실은 답(표준 형식) 부분에서만 계산합니다"""
    texts = [chat_prompt(row['알람']) + row['표준'] + '<|im_end|>' for row in rows]
    batch = tokenizer(texts, padding=True, truncation=True, max_length=max_length, return_tensors='pt')
    labels = batch['input_ids'].clone()
    for index, row in enumerate(rows):
        prompt_length = len(tokenizer(chat_prompt(row['알람']))['input_ids'])
        labels[index, :prompt_length] = -100      # -100인 위치는 손실 계산에서 뺍니다
    labels[batch['attention_mask'] == 0] = -100   # 패딩 위치도 뺍니다
    batch['labels'] = labels
    return batch


def answer(model, alarm, system=SYSTEM):
    """알람 하나에 대한 모델의 답(최대 20토큰)"""
    model.eval()
    inputs = tokenizer(chat_prompt(alarm, system), return_tensors='pt').to(model.device)   # 모델이 GPU에 있으면 입력도 GPU로
    with torch.no_grad():
        output = model.generate(**inputs, max_new_tokens=20, do_sample=False)   # 언제나 1위 토큰을 고릅니다
    return tokenizer.decode(output[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()


print(f'PC에서 학습하는 모델: {MODEL}')
print(f'학습 데이터 {len(train_rows)}건, 검증셋 {len(validation_rows)}건, 테스트셋 {len(test_rows)}건. 예: {train_rows[0]["알람"]} → {train_rows[0]["표준"]}')
