"""Conservative domain checklist, separate from disclosure facts and similarity."""

import re


VERSION = 'capability-checklist-v3'
# These are review heuristics, never evidence of a member's technical capability.
DOMAINS = {
    'machining': ('기계·가공', ('정밀가공', '정밀 가공', '금속', '절삭', '하우징', '샤시'),
                  ['도면·공차와 재료 요구사항', '시제품 품질·내구 검증']),
    'thermal': ('열관리', ('열관리', '열 관리', '냉각', '공조', '열유체'),
                ['열유체 설계·성능 검증', '기밀·내구 시험과 고객 품질 승인']),
    'robotics': ('로봇 시스템', ('amr', '자율이동', '물류로봇', '물류 로봇', '로봇 시스템'),
                 ['주행·제어·안전 검증', '고객 공정과의 시스템 통합']),
    'robotics_parts': ('로봇 부품', ('로봇 부품', '로봇부품', '액추에이터', 'actuator', '레그 모듈'),
                       ['구동부 설계·내구 시험', '고객 부품 사양·안전 검증']),
    'software': ('소프트웨어', ('소프트웨어', '관제', '프로그래밍', '제어 소프트웨어'),
                 ['운영 환경 연동과 장애 대응', '보안·성능 검증']),
    'electronics': ('전기·전자', ('회로', '전자제어', '전자 제어', '반도체', '전력전자'),
                    ['회로·전기 안전 검증', '고객 규격과 신뢰성 시험']),
}
ADJACENT = {
    'thermal': {'machining'}, 'machining': {'thermal'},
    'robotics': {'software', 'electronics'},
    'robotics_parts': {'machining', 'electronics', 'robotics'},
    'software': {'robotics', 'electronics'}, 'electronics': {'software', 'robotics'},
}
NON_CURRENT = re.compile(
    r'예정|계획|희망|관심|검토|목표|추진|미보유|보유하지|없(?:음|습니다|으며|고|는)|않(?:습니다|고|는)|못하')


def domains(text):
    normalized = text.casefold()
    found = {key for key, (_, words, _) in DOMAINS.items()
             if any(word in normalized for word in words)}
    # A software supplier mentioning a robot is not a whole-robot manufacturer.
    if 'software' in found and not any(word in normalized for word in (
            '완제품', '하드웨어', 'amr 시스템', '로봇 시스템')):
        found -= {'robotics', 'robotics_parts'}
    return found


def assess_suitability(profile, analysis, candidate):
    """Use literal current-input quotes, excluding interests, plans and negations."""
    member = {}
    for field in ('current_business', 'products_services', 'capabilities'):
        for fact in analysis.facts.get(field, []):
            quote = fact.get('quote', '')
            if (not isinstance(quote, str) or not quote.strip()
                    or quote not in profile.business_description or NON_CURRENT.search(quote)):
                continue
            for domain in domains(quote):
                member.setdefault(domain, []).append({'field': field, 'quote': quote})
    # A disclosure quote may describe both the OLD business and the target.
    # Never turn its old capability keywords into expansion-domain evidence.
    target = domains(candidate['expansion_business'])
    if not target:
        target = domains('\n'.join(row.get('product', '') for row in candidate['timeline']))
    direct = target & member.keys()
    adjacent = {key for key in member if any(key in ADJACENT.get(t, set()) for t in target)}
    level = 'direct' if direct else 'adjacent' if adjacent else 'unknown'
    related = direct or adjacent
    return {
        'version': VERSION, 'level': level,
        'label': {'direct': '입력 역량과 같은 분야', 'adjacent': '인접 분야로 조건부 검토',
                  'unknown': '역량 연관성 확인 필요'}[level],
        'basis': [{'domain': DOMAINS[key][0], 'member_evidence': member[key],
                   'relation': 'direct' if key in direct else 'adjacent'}
                  for key in sorted(related)],
        'target_domains': [DOMAINS[key][0] for key in sorted(target)],
        'checks': list(dict.fromkeys(check for key in sorted(target) for check in DOMAINS[key][2]))
                  or ['제품 사양·필요 기술과 현재 역량의 연관성'],
        'limitations': ['분야 키워드에 따른 검토 보조이며 기술 전이·실행 가능성을 증명하지 않습니다.',
                       '추가 확인 항목은 일반 점검 기준이며 미보유 판정이나 공시 사실이 아닙니다.'],
    }


def priority(candidate):
    executed = any(row['subsequent_event'] == 'confirmed' and row['stage'] in {
        'production_supply', 'commercialized', 'revenue_generating',
    } for row in candidate['timeline'])
    level = candidate['suitability']['level']
    return (1 if level == 'unknown' else 0, 0 if executed else 1,
            {'direct': 0, 'adjacent': 1, 'unknown': 2}[level])
