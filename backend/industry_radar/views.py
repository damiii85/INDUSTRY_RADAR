
from django.core.paginator import EmptyPage, Paginator
from django.db import transaction
from django.db.models import BooleanField, Case, Count, Exists, F, OuterRef, Prefetch, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView
from common.pagination import PublicPagination

from accounts.serializers import StrictSerializer
from companies.models import Company
from companies.services import annotated_reports, analysis_status
from .models import (
    BusinessReport, SourceBlock, InsightComment, InsightCommentLike, InsightPost, InsightPostLike,
    InsightPostScrap,
)
from .serializers import (
    CommentInput, CommentOutput, CompanyQuery, PageInput, PostInput, PostOutput, PostQuery,
    SavedPostOutput,
)
from .parsing import PARSER_VERSION
from .report_selection import business_overview, selected_report_ids


class ReportQuerySerializer(StrictSerializer):
    year = serializers.IntegerField(min_value=1900, max_value=9999, required=False)
    as_of = serializers.DateField(default=timezone.localdate)
    include_versions = serializers.BooleanField(default=False)
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=20)


class PublicReportSerializer(serializers.ModelSerializer):
    selected = serializers.BooleanField(read_only=True)
    analysis_status = serializers.SerializerMethodField()
    business_overview = serializers.SerializerMethodField()

    class Meta:
        model = BusinessReport
        fields = [
            'id', 'fiscal_year', 'period_end', 'rcept_no', 'filed_at',
            'filed_at_precision', 'report_name', 'is_correction', 'is_withdrawn',
            'selected', 'analysis_state', 'analysis_status', 'source_url', 'business_overview',
        ]

    def get_analysis_status(self, report):
        return analysis_status([report])

    def get_business_overview(self, report):
        return business_overview(report, report.public_paragraphs)


class CompanyReportsView(ListAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = PublicReportSerializer
    pagination_class = PublicPagination

    def get_queryset(self):
        get_object_or_404(Company, pk=self.kwargs['pk'])
        query = ReportQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        # Select versions at the requested cutoff, never today's is_current flag.
        versions = annotated_reports().filter(
            company_id=self.kwargs['pk'], filed_at__date__lte=params['as_of'],
        )
        versions = versions.annotate(selected=Case(
            When(pk__in=selected_report_ids(params['as_of']), then=Value(True)),
            default=Value(False), output_field=BooleanField(),
        ))
        if 'year' in params:
            versions = versions.filter(fiscal_year=params['year'])
        if not params['include_versions']:
            versions = versions.filter(selected=True)
        paragraphs = SourceBlock.objects.filter(
            review_state='ready', kind='paragraph',
        ).filter(
            Q(parser_version=PARSER_VERSION) | Q(parser_version=F('report__active_parser_version')),
        ).only('id', 'report_id', 'parser_version', 'section_path', 'text', 'text_sha256').order_by('order')
        return versions.order_by('-fiscal_year', '-filed_at', '-rcept_no', '-pk').prefetch_related(
            Prefetch('sourceblock_set', queryset=paragraphs, to_attr='public_paragraphs'),
        )


def active_posts():
    return InsightPost.objects.filter(is_active=True)


def active_comments():
    return InsightComment.objects.filter(is_active=True, post__is_active=True)


def with_likes(queryset, like_model, target, user):
    likes = like_model.objects.filter(**{target: OuterRef("pk")})
    counts = likes.values(target).annotate(total=Count("pk")).values("total")
    liked = Exists(likes.filter(user=user)) if user.is_authenticated else Value(False)
    return queryset.annotate(
        like_count=Coalesce(Subquery(counts), 0), liked=liked,
        is_mine=Case(When(author_id=user.pk, then=Value(True)), default=Value(False)),
    )


def post_output(queryset, user):
    comment_counts = (
        InsightComment.objects.filter(post_id=OuterRef("pk"), is_active=True)
        .order_by()
        .values("post_id")
        .annotate(total=Count("pk"))
        .values("total")
    )
    scraps = InsightPostScrap.objects.filter(post_id=OuterRef("pk"), user_id=user.pk)
    posts = queryset.select_related("company").annotate(
        comment_count=Coalesce(Subquery(comment_counts), 0),
        scrapped=Exists(scraps) if user.is_authenticated else Value(False),
    )
    return with_likes(posts, InsightPostLike, "post_id", user)


def comment_output(queryset, user):
    return with_likes(queryset, InsightCommentLike, "comment_id", user)


def page_response(request, queryset, query, serializer):
    paginator = Paginator(queryset, query["page_size"])
    try:
        page = paginator.page(query["page"])
    except EmptyPage as exc:
        raise ValidationError({"page": ["검색 결과의 페이지 범위를 벗어났습니다."]}) from exc

    def page_link(number):
        params = request.query_params.copy()
        params["page"] = number
        return f"{request.path}?{params.urlencode()}"

    return Response({
        "count": paginator.count,
        "next": page_link(page.next_page_number()) if page.has_next() else None,
        "previous": page_link(page.previous_page_number()) if page.has_previous() else None,
        "results": serializer(page.object_list, many=True).data,
    })


def require_author(request, item):
    if item.author_id != request.user.pk:
        raise PermissionDenied("작성자만 수정하거나 삭제할 수 있습니다.")


class CommunityView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]


class SavedPostList(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SavedPostOutput
    pagination_class = PublicPagination

    def get_queryset(self):
        return InsightPostScrap.objects.filter(
            user=self.request.user, post__is_active=True,
        ).select_related("post__company").order_by("-created_at", "-pk")


class PostScrap(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        with transaction.atomic():
            post = get_object_or_404(active_posts().select_for_update(), pk=pk)
            InsightPostScrap.objects.get_or_create(user=request.user, post=post)
        return Response({"scrapped": True})

    def delete(self, request, pk):
        InsightPostScrap.objects.filter(user=request.user, post_id=pk).delete()
        return Response({"scrapped": False})


class PostCompanies(CommunityView):
    def get(self, request):
        serializer = CompanyQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = serializer.validated_data["q"]
        companies = Company.objects.filter(
            Q(name__icontains=query) | Q(stock_code__icontains=query),
        ).order_by("name", "pk")[:30]
        return Response({"results": list(companies.values("id", "name", "stock_code"))})


class PostList(CommunityView):
    def get(self, request):
        serializer = PostQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = serializer.validated_data
        posts = active_posts()
        if query["mine"]:
            if not request.user.is_authenticated:
                raise NotAuthenticated()
            posts = posts.filter(author=request.user)
        if query["q"]:
            title_match = Q(title__icontains=query["q"])
            body_match = Q(body__icontains=query["q"])
            matches = {"title": title_match, "body": body_match}
            posts = posts.filter(matches.get(query.get("search_by"), title_match | body_match))
        if "company_id" in query:
            company = get_object_or_404(Company, pk=query["company_id"])
            posts = posts.filter(company=company)
        posts = post_output(posts.order_by("-created_at", "-id"), request.user)
        return page_response(request, posts, query, PostOutput)

    def post(self, request):
        serializer = PostInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = InsightPost.objects.create(author=request.user, **serializer.validated_data)
        post.like_count = 0
        post.liked = False
        post.scrapped = False
        post.comment_count = 0
        post.is_mine = True
        return Response(PostOutput(post).data, status=status.HTTP_201_CREATED)


class CommentList(CommunityView):
    def get(self, request, post_id):
        get_object_or_404(active_posts(), pk=post_id)
        serializer = PageInput(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        comments = active_comments().filter(post_id=post_id).order_by("-created_at", "-id")
        return page_response(
            request, comment_output(comments, request.user), serializer.validated_data, CommentOutput,
        )

    @transaction.atomic
    def post(self, request, post_id):
        post = get_object_or_404(active_posts().select_for_update(), pk=post_id)
        serializer = CommentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = InsightComment.objects.create(
            author=request.user, post=post, **serializer.validated_data,
        )
        comment.like_count = 0
        comment.liked = False
        comment.is_mine = True
        return Response(CommentOutput(comment).data, status=status.HTTP_201_CREATED)


class EntryDetail(CommunityView):
    def get(self, request, pk):
        return self.detail_response(request, pk)

    def detail_response(self, request, pk):
        item = get_object_or_404(self.output(self.active(), request.user), pk=pk)
        return Response(self.output_serializer(item).data)

    @transaction.atomic
    def patch(self, request, pk):
        item = self.lock_entry(pk)
        require_author(request, item)
        serializer = self.input_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(item, field, value)
        item.save(update_fields=[*serializer.validated_data, "updated_at"])
        return self.detail_response(request, pk)

    @transaction.atomic
    def delete(self, request, pk):
        item = self.lock_entry(pk)
        require_author(request, item)
        item.is_active = False
        item.save(update_fields=["is_active", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


def lock_post(pk):
    return get_object_or_404(active_posts().select_for_update(), pk=pk)


def lock_comment(pk):
    comment = get_object_or_404(active_comments(), pk=pk)
    lock_post(comment.post_id)
    return get_object_or_404(active_comments().select_for_update(of=("self",)), pk=pk)


class PostDetail(EntryDetail):
    active = staticmethod(active_posts)
    output = staticmethod(post_output)
    lock_entry = staticmethod(lock_post)
    input_serializer = PostInput
    output_serializer = PostOutput

    @transaction.atomic
    def get(self, request, pk):
        if request.method == "GET":
            active_posts().filter(pk=pk).update(view_count=F("view_count") + 1)
        return super().get(request, pk)


class CommentDetail(EntryDetail):
    active = staticmethod(active_comments)
    output = staticmethod(comment_output)
    lock_entry = staticmethod(lock_comment)
    input_serializer = CommentInput
    output_serializer = CommentOutput


class LikeView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def put(self, request, pk):
        item = self.lock_entry(pk)
        item.likes.get_or_create(user=request.user)
        return Response({"liked": True, "like_count": item.likes.count()})

    @transaction.atomic
    def delete(self, request, pk):
        item = self.lock_entry(pk)
        item.likes.filter(user=request.user).delete()
        return Response({"liked": False, "like_count": item.likes.count()})


class PostLike(LikeView):
    lock_entry = staticmethod(lock_post)


class CommentLike(LikeView):
    lock_entry = staticmethod(lock_comment)
