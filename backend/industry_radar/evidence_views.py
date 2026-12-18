from datetime import date
import hashlib
import json

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import StrictSerializer
from companies.models import Company
from .models import CompanyEvidenceSnapshot


class EvidenceQuery(StrictSerializer):
    as_of = serializers.DateField(default=timezone.localdate)

    def validate_as_of(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('미래 기준일은 사용할 수 없습니다.')
        return value


def latest_evidence(company, provider, scope, as_of):
    row = CompanyEvidenceSnapshot.objects.filter(
        company=company, provider=provider, scope_key=scope,
        collected_at__date__lte=as_of,
    ).order_by('-collected_at', '-pk').first()
    if row is None:
        return None
    serialized = json.dumps(row.payload, sort_keys=True, ensure_ascii=False)
    if hashlib.sha256(serialized.encode()).hexdigest() != row.content_hash:
        return None
    payload = dict(row.payload)
    if provider == 'kipris':
        # Preserve the provider sample count but show only patents public by the cutoff.
        patents = []
        for patent in payload.get('patents', []):
            try:
                if date.fromisoformat(patent['public_date']) <= as_of:
                    patents.append(patent)
            except (ValueError, TypeError, KeyError):
                continue
        payload['patents'] = patents
        payload['sample_count'] = len(patents)
    return {'collected_at': row.collected_at.isoformat(), 'data': payload}


class CompanyEvidenceView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        company = get_object_or_404(Company, pk=pk)
        query = EvidenceQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        as_of = query.validated_data['as_of']
        patents = latest_evidence(company, 'kipris', 'company-name-sample', as_of)
        statistics = [row for scope in ('national_manufacturing', 'electronics_manufacturing',
                                       'semiconductor_manufacturing', 'robot_parts_software')
                      if (row := latest_evidence(company, 'kosis', scope, as_of))]
        return Response({'company_id': pk, 'as_of': as_of.isoformat(),
                         'patents': patents, 'statistics': statistics,
                         'score_eligible': False,
                         'warning': '현시점 기술·시장 참고 자료입니다. 과거 유사도와 신사업 성공 확률에 반영하지 않습니다.'})
