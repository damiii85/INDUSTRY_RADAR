from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from industry_radar.ai_client import AIError
from .rag_services import VERSION, ask, available_cases, quota
from .serializers import CompanyRagInput, RagInput
from .company_rag import VERSION as COMPANY_VERSION, reports_for, retrieve_company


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

    def get(self, request):
        from companies.models import Company
        from django.shortcuts import get_object_or_404
        try:
            company_id = int(request.query_params.get('company_id', ''))
        except (ValueError, TypeError):
            raise ValidationError({'company_id': '기업 번호가 필요합니다.'})
        company = get_object_or_404(Company, pk=company_id)
        today = timezone.localdate()
        years = sorted(set(reports_for(company_id, today).values_list('fiscal_year', flat=True)))
        return Response({'quota': quota(request.user), 'strategy': COMPANY_VERSION,
                         'today': today.isoformat(), 'company': {
                             'company_id': company.pk, 'company_name': company.name,
                             'expansion_business': '기업 공시·재무 자료', 'years': years}})

    def answer(self, user, params):
        return ask(user, params, retriever=retrieve_company, strategy=COMPANY_VERSION)
