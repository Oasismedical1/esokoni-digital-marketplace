from django.contrib import admin, messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Business, BusinessMembership, BusinessDocument, BusinessVerificationHistory, BusinessStatus, BusinessActivity
from . import services


def _download_link(doc):
    if not doc or not doc.pk or not doc.file:
        return "-"
    url = reverse("admin:businesses_businessdocument_download", args=[doc.pk])
    return format_html('<a href="{}">Download {}</a>', url, doc.original_name or "file")


class MembershipInline(admin.TabularInline):
    model = BusinessMembership; extra = 0; autocomplete_fields = ['user']


class DocumentInline(admin.TabularInline):
    """Read-only here: documents are private, so no file widget (it would try to
    build a public link). Use the Download link."""
    model = BusinessDocument
    extra = 0
    fields = ['doc_type', 'original_name', 'size', 'notes', 'uploaded_by', 'created_at', 'download']
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="File")
    def download(self, obj):
        return _download_link(obj)


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ['name','business_type','status','district','owner','created_at']
    list_filter = ['business_type','status','district','is_active']
    search_fields = ['name','email','phone','registration_number']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [MembershipInline, DocumentInline]
    readonly_fields = ['verified_at','verified_by','created_at','updated_at']

    def save_model(self, request, obj, form, change):
        old = None
        if change and obj.pk:
            old = Business.objects.filter(pk=obj.pk).values_list('status', flat=True).first()
        super().save_model(request, obj, form, change)
        if old is None or old == obj.status:
            return
        reason = obj.rejection_reason or 'Changed in admin'
        BusinessVerificationHistory.objects.create(business=obj, from_status=old, to_status=obj.status,
                                                   reason=reason, decided_by=request.user)
        if obj.status == BusinessStatus.SUSPENDED:
            n = services.hold_business_listings(obj, request.user, reason)
            self.message_user(request, f"{n} advertisement(s) taken down.", messages.WARNING)
        elif old == BusinessStatus.SUSPENDED and obj.status == BusinessStatus.VERIFIED:
            n = services.release_business_listings(obj, request.user)
            self.message_user(request, f"{n} advertisement(s) restored.")


@admin.register(BusinessMembership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ['business','user','role','status','created_at']
    list_filter = ['role','status']; search_fields = ['user__email','business__name']


@admin.register(BusinessDocument)
class DocAdmin(admin.ModelAdmin):
    list_display = ['business','doc_type','original_name','uploaded_by','created_at','download']
    list_filter = ['doc_type']
    search_fields = ['business__name', 'original_name']
    fields = ['business', 'doc_type', 'original_name', 'content_type', 'size', 'notes', 'uploaded_by', 'created_at', 'download']
    readonly_fields = ['business', 'original_name', 'content_type', 'size', 'uploaded_by', 'created_at', 'download']

    def has_add_permission(self, request):
        return False  # uploads go through the app so files are checked

    @admin.display(description="File")
    def download(self, obj):
        return _download_link(obj)

    def get_urls(self):
        extra = [path('<int:pk>/download/', self.admin_site.admin_view(self.download_view),
                      name='businesses_businessdocument_download')]
        return extra + super().get_urls()

    def download_view(self, request, pk):
        if not request.user.is_staff:
            raise Http404
        doc = get_object_or_404(BusinessDocument, pk=pk)
        try:
            fh = doc.file.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404("File missing")
        resp = FileResponse(fh, as_attachment=True, filename=doc.original_name or doc.file.name.rsplit('/', 1)[-1],
                            content_type=doc.content_type or 'application/octet-stream')
        resp['Cache-Control'] = 'private, no-store'
        return resp


@admin.register(BusinessVerificationHistory)
class HistAdmin(admin.ModelAdmin):
    list_display = ['business','from_status','to_status','decided_by','created_at']
    list_filter = ['to_status']


@admin.register(BusinessActivity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ['business', 'action', 'actor', 'listing_reference', 'created_at']
    list_filter = ['action']
    search_fields = ['business__name', 'actor__email', 'detail', 'listing_reference']
    readonly_fields = [f.name for f in BusinessActivity._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
