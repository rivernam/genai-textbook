"""13장과 관통 프로젝트 5, 6단계의 에이전트 루프. 이 장의 가드레일(단계 상한, 인자 검증, 권한, 사람 승인, 오류 결과)을 넣었다."""
from jsonschema import Draft202012Validator

import llm

STOP_STATUS = {'max_tokens': '출력 잘림', 'refusal': '거절'}


def run_tool_loop(question, *, system, tools, functions, max_steps=6, model='소형',
                  authorize=None, write_tools=(), approve=None, ask=None,
                  on_reply=None, on_tool_result=None):
    """정상 종료만 답으로 반환합니다. 도구 호출은 검증, 권한, 승인 순으로 확인합니다."""
    if max_steps < 1:
        raise ValueError('단계 상한은 1 이상이어야 합니다.')
    ask = llm.ask_messages if ask is None else ask
    validators = {
        tool['name']: Draft202012Validator({**tool['input_schema'], 'additionalProperties': False})
        for tool in tools
    }
    result = {'answer': '', 'status': '단계 상한', 'error': None,
              'steps': 0, 'tokens': 0, 'trace': []}
    messages = [{'role': 'user', 'content': question}]
    used_ids = set()
    for step in range(1, max_steps + 1):
        result['steps'] = step
        try:
            reply = ask(messages, system=system, tools=tools, model=model, max_tokens=2000)
        except llm.CallError as error:
            result.update(status='오류', error=error.kind, tokens=None)
            break
        if result['tokens'] is not None:
            if reply.input_tokens is None or reply.output_tokens is None:
                result['tokens'] = None
            else:
                result['tokens'] += reply.input_tokens + reply.output_tokens
        if on_reply is not None:
            on_reply(step, reply)
        if reply.stop_reason != 'tool_use':
            if reply.stop_reason == 'end' and not reply.tool_calls and reply.text.strip():
                result.update(answer=reply.text, status='완료')
            elif reply.stop_reason == 'end':
                result.update(status='오류', error='정상 종료 응답 형식 오류')
            else:
                result.update(status=STOP_STATUS.get(reply.stop_reason, '오류'), error=reply.stop_reason)
            break

        ids = [call.id for call in reply.tool_calls]
        if not ids or not all(ids) or len(set(ids)) != len(ids) or used_ids.intersection(ids):
            result.update(status='오류', error='잘못된 도구 호출 ID')
            break
        if step == max_steps:
            # 도구 결과를 보낼 다음 요청이 없으므로 실행하지 않습니다.
            break
        used_ids.update(ids)
        messages.append(llm.assistant_turn(reply))
        for call in reply.tool_calls:
            validator = validators.get(call.name)
            output, failed = _run_tool(call, validator, functions, authorize, write_tools, approve)
            result['trace'].append((call.name, call.arguments, failed))
            if on_tool_result is not None:
                on_tool_result(call, output, failed)
            messages.append(llm.tool_result(call, output, is_error=failed))
    return result


def _run_tool(call, validator, functions, authorize, write_tools, approve):
    if validator is None or call.name not in functions:
        return '사용할 수 없는 도구입니다.', True
    if not isinstance(call.arguments, dict) or '_파싱_오류' in call.arguments or not validator.is_valid(call.arguments):
        return '도구 인자가 스키마에 맞지 않습니다.', True
    try:
        if authorize is not None and not authorize(call):
            return '도구를 실행할 권한이 없습니다.', True
        if call.name in write_tools and (approve is None or not approve(call)):
            return '사람이 승인하지 않아 실행하지 않았습니다.', True
        output = functions[call.name](**call.arguments)
        if not isinstance(output, str):
            return '도구 결과가 문자열이 아닙니다.', True
        return output, False
    except Exception:
        # 내부 예외의 상세 메시지는 도구 결과에 넣지 않습니다.
        return '도구 실행에 실패했습니다. 도구와 인자를 확인하세요.', True
