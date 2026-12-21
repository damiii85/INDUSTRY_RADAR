"""Concrete review tasks; never turn a role proposal into a disclosure fact."""

import re


VERSION = 'evidence-direction-v1'
ROLES = {
    '기계·가공': ('가공·제작 공정 참여', '도면·재료·공차와 현재 공정의 대응표',
                '요구 공차·재료·검사 기준을 현재 설비로 충족하는지 확인'),
    '열관리': ('열관리 설계·시험 참여', '요구 성능과 설계·시험 역량의 대응표',
              '요구 성능과 시험 조건을 재현할 수 있는지 확인'),
    '소프트웨어': ('제어·운영 소프트웨어 연동 참여', '고객 인터페이스와 현재 소프트웨어의 연동 범위',
                  '고객 시스템의 인터페이스·운영·안전 조건에 대응 가능한지 확인'),
    '전기·전자': ('전자·제어 부품 개발 참여', '고객 전기·제어 사양과 현재 개발 범위의 대응표',
                 '고객의 전기·신뢰성 시험 기준을 충족할 수 있는지 확인'),
    '로봇 부품': ('구동 부품 개발·시험 참여', '부품 요구 사양과 현재 개발·시험 역량의 대응표',
                 '요구 성능·내구·안전 기준을 시험으로 확인할 수 있는지 검토'),
    '로봇 시스템': ('로봇 시스템 적용·통합 참여', '고객 공정과 현재 로봇 시스템의 적용 범위',
                   '고객 공정에서 운용·안전·시스템 연동을 검증할 수 있는지 확인'),
}
# Literal vocabulary recognition only: absence is unknown, never a new product.
PRODUCT_TERMS = re.compile(
    r'냉각수\s*분배[ㆍ·]?\s*공급\s*통합\s*모듈|공조시스템|공조\s*시스템|'
    r'냉각수\s*모듈|AMR|액추에이터|Actuator|레그\s*모듈|BMS', re.IGNORECASE)


def build_direction(candidate):
    suitability = candidate['suitability']
    basis = suitability['basis']
    supported = suitability['level'] in {'direct', 'adjacent'} and bool(basis)
    role = next((ROLES[b['domain']] for b in basis if b['domain'] in ROLES), None)
    evidence, products, seen_proofs, seen_products = [], [], set(), set()
    for row in candidate['timeline']:
        for proof in row['evidence']:
            key = (proof['source_block_id'], proof['quote'])
            if key not in seen_proofs:
                seen_proofs.add(key)
                evidence.append(proof)
            for match in PRODUCT_TERMS.finditer(proof['quote']):
                name = match.group(0)
                if name.casefold() not in seen_products:
                    seen_products.add(name.casefold())
                    products.append({'name': name, 'evidence': proof})
    executed = any(row['stage'] in {'production_supply', 'commercialized', 'revenue_generating'}
                   and row['subsequent_event'] == 'confirmed' for row in candidate['timeline'])
    status = ('conditional_review' if executed else 'exploratory') if supported and role else 'needs_information'
    if status == 'needs_information':
        steps = [{
            'action': '현재 제품·공정·보유 기술 보완',
            'deliverable': '현재 직접 공급하는 제품과 수행 공정, 보유 기술을 적은 회사 소개',
            'decision_rule': '현재 역량과 해당 분야를 연결할 근거가 생기기 전에는 진출 방향 결정을 보류',
        }]
    else:
        steps = [
            {'action': '구체적인 검토 대상과 고객 사양 확인',
             'deliverable': f"{candidate['expansion_business']}에서 참여할 제품·공정과 고객 요구 사양",
             'decision_rule': '제품 세부명·고객 요구조건을 확인하지 못하면 적합성 판단을 보류'},
            {'action': '현재 역량과 요구조건 대조', 'deliverable': role[1], 'decision_rule': role[2]},
            {'action': '작은 검증 범위와 중단 기준 결정',
             'deliverable': '시제품·연동·시험 중 가능한 검증 항목과 통과 기준을 적은 계획',
             'decision_rule': '미확인 요구사항이나 충족하지 못한 핵심 조건은 보완·협력 가능성을 확인한 뒤 재판단'},
        ]
    return {
        'version': VERSION, 'status': status, 'kind': 'review_proposal',
        'target': candidate['expansion_business'],
        'headline': (f"{candidate['expansion_business']} 관련 {role[0]} 가능성을 검토해 보세요."
                     if status != 'needs_information' else '진출 방향을 정하기 전에 현재 역량 정보를 보완해 주세요.'),
        'entry_role': role[0] if status != 'needs_information' else None,
        'member_basis': basis if status != 'needs_information' else [],
        'observed_products': products, 'public_evidence': evidence,
        'unconfirmed': ['참여할 세부 제품·공정과 고객 요구 사양',
                        '추가 기술·설비·시험·인증의 실제 필요 여부',
                        '투자 규모·제품별 매출·수익성과 자사 신규성'],
        'validation_steps': steps,
        'caution': ('사례의 실행은 계획·개발 수준이거나 사건 시점이 불명확합니다. 실제 양산·매출을 확인한 방향 제안이 아닙니다.'
                    if status == 'exploratory' else
                    '공시는 다른 기업의 사실이며 참여 방식과 검증 과제는 검토 제안입니다. 실행 가능성이나 성공률을 보장하지 않습니다.'),
    }
