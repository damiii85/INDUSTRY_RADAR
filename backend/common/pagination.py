from urllib.parse import urlsplit

from rest_framework.pagination import PageNumberPagination


class PublicPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 50

    def get_paginated_response(self, data):
        response = super().get_paginated_response(data)
        for name in ('next', 'previous'):
            if response.data[name]:
                parsed = urlsplit(response.data[name])
                response.data[name] = parsed.path + ('?' + parsed.query if parsed.query else '')
        return response
