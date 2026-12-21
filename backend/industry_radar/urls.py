from django.urls import path

from .views import (
    CommentDetail, CommentLike, CommentList, PostCompanies, PostDetail, PostLike,
    PostList, PostScrap, SavedPostList,
)
from .rag_views import CaseRagView

urlpatterns = [
    path('chat/', CaseRagView.as_view(), name='case-rag'),
    path("post-companies/", PostCompanies.as_view()),
    path("posts/", PostList.as_view()),
    path("me/scraps/", SavedPostList.as_view()),
    path("posts/<int:pk>/", PostDetail.as_view()),
    path("posts/<int:pk>/like/", PostLike.as_view()),
    path("posts/<int:pk>/scrap/", PostScrap.as_view()),
    path("posts/<int:post_id>/comments/", CommentList.as_view()),
    path("comments/<int:pk>/", CommentDetail.as_view()),
    path("comments/<int:pk>/like/", CommentLike.as_view()),
]
