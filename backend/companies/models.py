"""Persistent domain records; cross-record evidence checks belong in services."""

from django.core.validators import RegexValidator
from django.db import models


class Company(models.Model):
    corp_code = models.CharField(
        max_length=8,
        validators=[RegexValidator(r"\A[0-9]{8}\Z")],
        unique=True,
    )
    name = models.CharField(max_length=200)
    stock_code = models.CharField(max_length=6, blank=True)
    industry_code = models.CharField(max_length=16, blank=True)
    industry_category = models.CharField(max_length=40, blank=True)
    industry_tags = models.JSONField(default=list)
    industry_classification_version = models.CharField(max_length=40, blank=True)
    profile = models.JSONField(default=dict)
    profile_fetched_at = models.DateTimeField(null=True, blank=True)
    dart_modified_on = models.DateField(null=True, blank=True)
    is_supported = models.BooleanField(default=False)
