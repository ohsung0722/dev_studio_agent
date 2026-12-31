import json

from langgraph.runtime import Runtime

from domain import SCENARIO, choose_option
from state_v3 import MissionContext, MissionState


def summarize(state: MissionState, runtime: Runtime[MissionContext]):
    """두 보고서를 Supervisor에게 비교시키고 제안과 선택지 ID를 반환한다."""
    # 1단계: Supervisor가 판단할 자료를 모은다. (이벤트, 두 보고서, 선호, 옵션)
    materials = {
        'event': SCENARIO['event'],
        'expert_a': state['expert_a'], 
        'expert_b': state['expert_b'],
        'preference': state.get('preference', ''), # 필수로 입력하지 않아도 되는 값이라 get('a', '')
        'options': SCENARIO['options']
    }


    # 2단계: 자료를 JSON으로 바꿔 Supervisor에게 전달
    payload = json.dumps(materials, ensure_ascii=False)
    supervisor = runtime.context['supervisor']
    answer = supervisor(payload)


    # 3단계: 허용 목록에 없는 선택지를 골랐다면 추천 선택지로 바꾸기
    option_id = answer['option_id']
    if choose_option(option_id) is None:
        option_id = SCENARIO['recommended']


    # 4단계: 설명은 proposal, 선택지는 option_id에 저장
    return {'proposal': answer['summary'], 'option_id': option_id}







