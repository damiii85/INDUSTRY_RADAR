from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from industry_radar.ai_client import AIError
from .rag_services import VERSION, ask, available_cases, quota
from .serializers import RagInput


class CaseRagView(APIView):
    permission_classes = [IsAuthenticated]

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
        serializer = RagInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            return Response(ask(request.user, serializer.validated_data))
        except AIError as error:
            code = str(error)
            status = (409 if code == 'RAG_SOURCE_CHANGED' else 502 if code.startswith('RAG_')
                      else 504 if code == 'AI_TIMEOUT_NO_RETRY' else 503)
            return Response({'error': {'code': code, 'message': '답변을 검증하지 못했습니다. 자동 재시도하지 않습니다.',
                                       'fields': {}}}, status=status)
