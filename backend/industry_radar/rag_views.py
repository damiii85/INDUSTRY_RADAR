from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from industry_radar.ai_client import AIError
from .rag_services import VERSION, ask, available_cases, quota
from .serializers import CompanyRagInput, RagInput
from .company_rag import (
    VERSION as COMPANY_VERSION, reports_for, retrieve_company,
    suggested_company_questions, COMPARISON_VERSION, retrieve_comparison,
    suggested_comparison_questions,
)


class CaseRagView(APIView):
    permission_classes = [IsAuthenticated]
    input_serializer = RagInput

    def answer(self, user, params):
        return ask(user, params)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def get(self, request):
        return Response({'quota': quota(request.user), 'strategy': VERSION, 'cases': available_cases(),
                         'today': timezone.localdate().isoformat()})

    def post(self, request):
        if len(request.body) > 32768:
            raise ValidationError('질문 요청은 32KiB 이하여야 합니다.')
        serializer = self.input_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            return Response(self.answer(request.user, serializer.validated_data))
        except AIError as error:
            code = str(error)
            status = (409 if code == 'RAG_SOURCE_CHANGED' else 502 if code.startswith('RAG_')
                      else 504 if code == 'AI_TIMEOUT_NO_RETRY' else 503)
            return Response({'error': {'code': code, 'message': '답변을 검증하지 못했습니다. 자동 재시도하지 않습니다.',
                                       'fields': {}}}, status=status)


class CompanyRagView(CaseRagView):
    input_serializer = CompanyRagInput

    def comparison_scope(self, user, params):
        from accounts.models import AccountProfile
        from companies.models import Company
        from django.shortcuts import get_object_or_404

        params = dict(params)
        for field in ('company_id', 'peer_id'):
            if field in params and not 1 <= params[field] <= 2**63 - 1:
                raise ValidationError({field: '유효한 기업 번호를 입력해 주세요.'})
        get_object_or_404(Company, pk=params['company_id'])
        if not params.get('peer_id'):
            registered = AccountProfile.objects.filter(user=user).values_list(
                'analysis_company_id', flat=True,
            ).first()
            if registered and registered != params['company_id']:
                # Registered company is always the left side ("우리 기업").
                params['peer_id'] = params['company_id']
                params['company_id'] = registered
        if params.get('peer_id'):
            if params['peer_id'] == params['company_id']:
                raise ValidationError('서로 다른 두 기업을 선택해 주세요.')
            get_object_or_404(Company, pk=params['peer_id'])
        return params

    def get(self, request):
        from companies.models import Company
        from django.shortcuts import get_object_or_404
        try:
            company_id = int(request.query_params.get('company_id', ''))
        except (ValueError, TypeError):
            raise ValidationError({'company_id': '기업 번호가 필요합니다.'})
        scope_params = {'company_id': company_id}
        if request.query_params.get('peer_id'):
            try:
                scope_params['peer_id'] = int(request.query_params['peer_id'])
            except (ValueError, TypeError):
                raise ValidationError({'peer_id': '비교 기업 번호를 확인해 주세요.'})
        scope_params = self.comparison_scope(request.user, scope_params)
        company_id = scope_params['company_id']
        company = get_object_or_404(Company, pk=company_id)
        today = timezone.localdate()

        def catalog(item):
            return {'company_id': item.pk, 'company_name': item.name,
                    'expansion_business': '기업 공시·재무 자료',
                    'years': sorted(set(reports_for(item.pk, today).values_list('fiscal_year', flat=True)))}

        left = catalog(company)
        peer = catalog(Company.objects.get(pk=scope_params['peer_id'])) if scope_params.get('peer_id') else None
        years = sorted(set(left['years'] + (peer['years'] if peer else [])))
        suggestions = []
        if request.query_params.get('years'):
            scope = CompanyRagInput(data={
                **scope_params,
                'years': request.query_params['years'].split(','),
                'as_of': request.query_params.get('as_of', today.isoformat()),
                'question': '예시 질문 확인', 'external_ai_consent': True,
            })
            scope.is_valid(raise_exception=True)
            suggest = suggested_comparison_questions if peer else suggested_company_questions
            suggestions = suggest(scope.validated_data)
        return Response({'quota': quota(request.user), 'strategy': COMPARISON_VERSION if peer else COMPANY_VERSION,
                         'comparison': bool(peer), 'peer': peer,
                         'scope_notice': '' if peer else '현재 기업 한 곳의 자료를 검색합니다. 마이페이지에 비교 기준 기업을 등록하거나 기업 비교 화면에서 두 기업을 선택해 주세요.',
                         'suggested_questions': suggestions,
                         'today': today.isoformat(), 'company': {**left, 'years': years}})

    def answer(self, user, params):
        params = self.comparison_scope(user, params)
        if params.get('peer_id'):
            return ask(user, params, retriever=retrieve_comparison, strategy=COMPARISON_VERSION)
        return ask(user, params, retriever=retrieve_company, strategy=COMPANY_VERSION)
