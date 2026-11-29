from django.http import FileResponse, Http404
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from ..permissions import AdminPermission

P = AdminPermission.require


class Pager(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


def paginate(request, qs, serializer_class, **kw):
    pager = Pager()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response(serializer_class(page, many=True, **kw).data)


def bad(msg, status=400):
    return Response({"detail": str(msg)}, status=status)


def private_file(field, filename, content_type):
    try:
        fh = field.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("File missing")
    resp = FileResponse(fh, as_attachment=True, filename=filename or field.name.rsplit("/", 1)[-1],
                        content_type=content_type or "application/octet-stream")
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
