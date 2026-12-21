"""One versioned source for notices, server validation and consent evidence."""

import hashlib
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import MemberConsent


VERSION = '2026-12-21.1'


def policy_document():
    email = settings.PRIVACY_CONTACT_EMAIL
    document = {
        'version': VERSION,
        'operator': settings.PRIVACY_OPERATOR_NAME,
        'contact_email': email,
        'contact_ready': bool(email),
        'privacy': [
            {'title': '수집·이용 목적', 'text': '회원 식별과 로그인 유지, 회원이 요청한 기업 등록·비교 보고서 저장, 게시글·댓글·반응 및 문의 처리를 위해 정보를 사용합니다.'},
            {'title': '일반 가입 시 필수 항목', 'text': '아이디, 이메일, 비밀번호의 해시값, 자동 생성 또는 직접 변경한 닉네임, 가입·변경 시각을 저장합니다. 비밀번호 원문은 저장하지 않습니다.'},
            {'title': '소셜 가입 시 필수 항목', 'text': '로그인 제공자명과 제공자가 발급한 사용자 식별자, 자동 생성 닉네임, 가입 시각을 저장합니다. Google은 계정에서 제공되는 검증된 이메일을 저장하며, 카카오 이메일·프로필 사진은 저장하지 않습니다. 소셜 계정의 비밀번호와 제공자 토큰은 저장하지 않습니다.'},
            {'title': '기능 이용 시 처리 항목', 'text': '회원이 입력·선택한 회사 정보와 관심 분야, 저장 보고서, AI 분석 결과·질문 요청 식별 해시·답변 캐시·호출 상태, 게시글·댓글·좋아요·스크랩, 동의 문서 버전·내용·시각과 철회 기록을 저장합니다. 서버 접근 로그에 접속 IP·요청 경로·시각이 포함될 수 있습니다. 공개 게시글·댓글에는 개인정보를 입력하지 마세요.'},
            {'title': '보유·이용 기간', 'text': '회원 정보와 회원 기능 이용 기록은 회원 탈퇴 또는 동의 철회에 따른 삭제 요청 처리 시까지 보유합니다. 관련 법령상 별도 보존이 필요한 경우 그 근거와 기간을 안내합니다. 삭제·철회 요청은 아래 문의 채널로 접수하며, 동의 철회만으로 기존 데이터가 즉시 자동 삭제되지는 않습니다.'},
            {'title': '거부 권리와 영향', 'text': '개인정보 수집·이용 동의를 거부할 수 있습니다. 거부하면 회원가입과 회원 전용 기능은 이용할 수 없지만 공개 기업 검색·공시 조회는 계속 이용할 수 있습니다. 기존 회원도 동의 기록이 없거나 문서가 변경되면 회원 기능 이용 전에 다시 확인합니다.'},
            {'title': '외부 로그인 및 AI', 'text': 'Google·카카오 로그인 승인과 본 서비스의 수집·이용 동의는 별개입니다. AI 기능은 SSAFY GMS로 질문·공개 공시 발췌 등 화면에 안내된 입력을 전송하며 실행 시 별도 동의를 받습니다. 개인정보가 담긴 질문이나 회사 기밀을 입력하지 마세요. 외부 AI의 처리·국외 이전·보존 조건은 공개 운영 전에 추가 확정·고지해야 합니다.'},
            {'title': '열람·정정·삭제·동의 철회', 'text': '마이페이지에서 회원 정보를 확인·수정하고 개인정보 동의를 철회할 수 있습니다. 계정 전체 삭제 등 추가 요청은 개인정보 문의 채널로 접수합니다. 문의 연락처가 미설정된 동안에는 공개 운영 준비가 완료된 상태가 아닙니다.'},
        ],
        'terms': [
            {'title': '서비스 목적', 'text': 'INDUSTRY RADAR는 공개 공시·산업 데이터를 기반으로 기업 비교와 전략 검토를 돕는 프로젝트 서비스입니다. 분석 결과는 검토용 정보이며 투자·사업 성과를 보장하지 않습니다.'},
            {'title': '회원 이용', 'text': '회원은 본인 계정으로 서비스를 이용하고 타인의 개인정보·권리 침해 내용이나 회사 기밀을 게시·입력하지 않아야 합니다. 내 기업 등록은 분석 편의를 위한 지정이며 실제 소속 인증이 아닙니다.'},
            {'title': '공개 게시물', 'text': '커뮤니티 게시글·댓글은 다른 이용자에게 공개됩니다. 작성자는 본인 게시물을 수정·비활성화할 수 있습니다. 운영자는 서비스 운영을 방해하거나 권리를 침해하는 내용을 운영 절차에 따라 제한할 수 있습니다.'},
            {'title': '서비스 변경과 문의', 'text': '프로젝트 운영 상황에 따라 기능이 변경되거나 중단될 수 있습니다. 중요한 개인정보 처리 변경은 새 문서 버전으로 안내하고 필요한 동의를 다시 받습니다. 개인정보·이용 문의는 안내된 운영자 채널을 사용합니다.'},
        ],
        'cookies': [
            {'name': settings.CSRF_COOKIE_NAME, 'purpose': '가입·로그인·로그아웃 등 요청 위조 방지',
             'duration': f'{settings.CSRF_COOKIE_AGE // 86400}일 이내', 'required': True},
            {'name': settings.JWT_REFRESH_COOKIE_NAME, 'purpose': '로그인 유지 및 서비스 토큰 갱신',
             'duration': '발급·갱신 후 7일 이내 또는 로그아웃 시 삭제', 'required': True},
            {'name': 'radar_social_state', 'purpose': '소셜 로그인 요청 일치·위조 방지',
             'duration': '10분 이내 또는 로그인 콜백 처리 시 삭제', 'required': True},
        ],
        'cookie_notice': '로그인·보안에 필요한 자사 쿠키만 사용합니다. 광고·행태 추적·분석용 선택 쿠키는 사용하지 않으므로 선택 쿠키 동의 배너를 표시하지 않습니다. 필수 쿠키는 인증·보안 요청 시 사용되며 브라우저에서 차단·삭제하면 로그인과 일부 회원 기능이 제한될 수 있습니다. Google·카카오 페이지에서 사용하는 쿠키는 해당 제공자의 정책을 따릅니다.',
    }
    document['document_hash'] = hashlib.sha256(
        json.dumps(document, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return document


def has_current_consent(user):
    document = policy_document()
    return MemberConsent.objects.filter(
        user=user, document_hash=document['document_hash'], withdrawn_at__isnull=True).exists()


def validate_acceptance(attrs):
    document = policy_document()
    if any(attrs.get(key) is not True for key in ('terms_accepted', 'privacy_accepted', 'cookies_accepted')):
        raise serializers.ValidationError('이용약관, 개인정보 수집·이용 및 필수 쿠키 안내를 각각 확인하고 동의해 주세요.')
    if (attrs.get('policy_version') != document['version']
            or attrs.get('document_hash') != document['document_hash']):
        raise serializers.ValidationError('안내 내용이 변경되었습니다. 최신 문서를 다시 확인해 주세요.')
    return document


@transaction.atomic
def save_consent(user, document, source):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    record = MemberConsent.objects.filter(user=user, document_hash=document['document_hash'],
                                          withdrawn_at__isnull=True).first()
    if record is None:
        record = MemberConsent.objects.create(user=user, policy_version=document['version'],
                                               document_hash=document['document_hash'],
                                               document=document, source=source)
    return record
