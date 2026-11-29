import os, textwrap
from pathlib import Path

BASE = Path(__file__).resolve().parent
def write(path, content):
    p = BASE / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")
    print(f"OK: {path}")

# --- apps/businesses ---
write("apps/businesses/__init__.py", "")
write("apps/businesses/apps.py", """
    from django.apps import AppConfig
    class BusinessesConfig(AppConfig):
        default_auto_field = 'django.db.models.BigAutoField'
        name = 'apps.businesses'
        verbose_name = 'Businesses'
""")
write("apps/businesses/migrations/__init__.py", "")

write("apps/businesses/models.py", """
    from django.db import models
    from django.conf import settings
    from django.utils.text import slugify
    from django.core.validators import RegexValidator

    User = settings.AUTH_USER_MODEL

    class BusinessType(models.TextChoices):
        COMPANY = 'company', 'Registered Company'
        SOLE = 'sole', 'Sole Proprietorship'
        PARTNERSHIP = 'partnership', 'Partnership'
        RETAIL = 'retail', 'Retail Shop'
        WHOLESALE = 'wholesale', 'Wholesale Business'
        DEALER = 'dealer', 'Motor Vehicle Dealership'
        AGENCY = 'agency', 'Property Agency'
        AGRI = 'agri', 'Agricultural Dealer'
        SERVICE = 'service', 'Service Provider'
        OTHER = 'other', 'Other Business'

    class BusinessStatus(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PENDING = 'pending', 'Pending Verification'
        UNDER_REVIEW = 'under_review', 'Under Review'
        VERIFIED = 'verified', 'Verified'
        REJECTED = 'rejected', 'Rejected'
        SUSPENDED = 'suspended', 'Suspended'

    class MembershipRole(models.TextChoices):
        OWNER = 'owner', 'Owner'
        ADMIN = 'admin', 'Business Admin'
        MANAGER = 'manager', 'Manager'
        LISTING_MANAGER = 'listing_manager', 'Listing Manager'
        VIEWER = 'viewer', 'Viewer'

    class MembershipStatus(models.TextChoices):
        ACTIVE = 'active', 'Active'
        SUSPENDED = 'suspended', 'Suspended'
        REMOVED = 'removed', 'Removed'

    class Business(models.Model):
        name = models.CharField(max_length=200)
        slug = models.SlugField(max_length=220, unique=True, blank=True)
        business_type = models.CharField(max_length=20, choices=BusinessType.choices, default=BusinessType.OTHER)
        description = models.TextField(blank=True)
        category = models.ForeignKey('categories.Category', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
        registration_number = models.CharField(max_length=100, blank=True)
        phone = models.CharField(max_length=20, blank=True)
        whatsapp = models.CharField(max_length=20, blank=True)
        email = models.EmailField(blank=True)
        website = models.URLField(blank=True)
        facebook = models.URLField(blank=True)
        instagram = models.URLField(blank=True)
        tiktok = models.URLField(blank=True)
        district = models.ForeignKey('locations.District', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
        town = models.ForeignKey('locations.Town', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
        locality = models.ForeignKey('locations.Locality', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
        physical_address = models.CharField(max_length=255, blank=True)
        logo = models.ImageField(upload_to='businesses/logos/', blank=True, null=True)
        banner = models.ImageField(upload_to='businesses/banners/', blank=True, null=True)
        status = models.CharField(max_length=20, choices=BusinessStatus.choices, default=BusinessStatus.DRAFT)
        is_active = models.BooleanField(default=True)
        rejection_reason = models.TextField(blank=True)
        verified_at = models.DateTimeField(null=True, blank=True)
        verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_businesses')
        owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name='owned_businesses')
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        class Meta:
            ordering = ['-created_at']
            indexes = [models.Index(fields=['status', '-created_at']), models.Index(fields=['district', 'status'])]

        def save(self, *args, **kwargs):
            if not self.slug:
                base = slugify(self.name) or 'business'
                slug, i = base, 1
                while Business.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                    i += 1; slug = f"{base}-{i}"
                self.slug = slug
            super().save(*args, **kwargs)

        def __str__(self): return self.name

        @property
        def is_verified(self): return self.status == BusinessStatus.VERIFIED

    class BusinessMembership(models.Model):
        business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='memberships')
        user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='business_memberships')
        role = models.CharField(max_length=20, choices=MembershipRole.choices, default=MembershipRole.VIEWER)
        status = models.CharField(max_length=20, choices=MembershipStatus.choices, default=MembershipStatus.ACTIVE)
        added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='added_memberships')
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        class Meta:
            unique_together = [('business', 'user')]
            ordering = ['-created_at']
            indexes = [models.Index(fields=['business', 'status']), models.Index(fields=['user', 'status'])]

        def __str__(self): return f"{self.user} - {self.business} ({self.role})"

    class BusinessDocument(models.Model):
        DOC_TYPES = [('registration', 'Certificate of Registration'), ('licence', 'Trading Licence'), ('tin', 'TIN / Tax Document'), ('id', 'Owner ID'), ('authorisation', 'Agency / Dealership Authorisation'), ('other', 'Other')]
        business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='documents')
        doc_type = models.CharField(max_length=20, choices=DOC_TYPES, default='other')
        file = models.FileField(upload_to='businesses/docs/')
        notes = models.CharField(max_length=255, blank=True)
        uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_business_docs')
        created_at = models.DateTimeField(auto_now_add=True)

        def __str__(self): return f"{self.business} - {self.get_doc_type_display()}"

    class BusinessVerificationHistory(models.Model):
        business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='verification_history')
        from_status = models.CharField(max_length=20, blank=True)
        to_status = models.CharField(max_length=20)
        reason = models.TextField(blank=True)
        decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='business_verification_decisions')
        created_at = models.DateTimeField(auto_now_add=True)
        class Meta:
            ordering = ['-created_at']
        def __str__(self): return f"{self.business} {self.from_status} -> {self.to_status}"
""")

write("apps/businesses/permissions.py", """
    from rest_framework.permissions import BasePermission, IsAuthenticated
    from .models import BusinessMembership, MembershipRole, MembershipStatus

    def get_membership(business, user):
        if not user or not user.is_authenticated: return None
        return BusinessMembership.objects.filter(business=business, user=user, status=MembershipStatus.ACTIVE).first()

    def can_manage_listings(business, user):
        m = get_membership(business, user)
        return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.MANAGER, MembershipRole.LISTING_MANAGER])

    def can_manage_business(business, user):
        m = get_membership(business, user)
        return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN])

    def can_manage_staff(business, user):
        m = get_membership(business, user)
        return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN])

    class IsBusinessMember(BasePermission):
        def has_object_permission(self, request, view, obj):
            return get_membership(obj, request.user) is not None or request.user.is_staff
""")

write("apps/businesses/serializers.py", """
    from rest_framework import serializers
    from .models import Business, BusinessMembership, BusinessDocument
    from apps.listings.models import Listing

    class BusinessPublicSerializer(serializers.ModelSerializer):
        listings_count = serializers.SerializerMethodField()
        class Meta:
            model = Business
            fields = ['id','name','slug','business_type','description','category','phone','whatsapp','email','website','facebook','instagram','tiktok','district','town','locality','physical_address','logo','banner','status','is_active','created_at','listings_count']
            read_only_fields = ['slug','status','created_at','listings_count']
        def get_listings_count(self, obj):
            return Listing.objects.filter(business=obj, status='approved').count()

    class BusinessSerializer(BusinessPublicSerializer):
        class Meta(BusinessPublicSerializer.Meta):
            fields = BusinessPublicSerializer.Meta.fields + ['registration_number','rejection_reason','verified_at','owner']

    class BusinessMembershipSerializer(serializers.ModelSerializer):
        user_email = serializers.EmailField(source='user.email', read_only=True)
        user_name = serializers.CharField(source='user.full_name', read_only=True)
        class Meta:
            model = BusinessMembership
            fields = ['id','business','user','user_email','user_name','role','status','added_by','created_at']
            read_only_fields = ['business','added_by','created_at']

    class BusinessDocumentSerializer(serializers.ModelSerializer):
        class Meta:
            model = BusinessDocument
            fields = ['id','business','doc_type','file','notes','uploaded_by','created_at']
            read_only_fields = ['business','uploaded_by','created_at']
""")

write("apps/businesses/views.py", """
    from django.contrib.auth import get_user_model
    from django.utils import timezone
    from rest_framework import viewsets, status
    from rest_framework.decorators import action
    from rest_framework.response import Response
    from rest_framework.permissions import IsAuthenticated, AllowAny
    from .models import Business, BusinessMembership, BusinessDocument, BusinessVerificationHistory, MembershipRole, MembershipStatus, BusinessStatus
    from .serializers import BusinessSerializer, BusinessPublicSerializer, BusinessMembershipSerializer, BusinessDocumentSerializer
    from .permissions import get_membership, can_manage_business, can_manage_staff, can_manage_listings
    from apps.listings.models import Listing

    User = get_user_model()

    class BusinessViewSet(viewsets.ModelViewSet):
        queryset = Business.objects.all().select_related('district','town','owner').prefetch_related('memberships')
        def get_serializer_class(self):
            return BusinessPublicSerializer if self.action in ['list','retrieve'] else BusinessSerializer
        def get_permissions(self):
            if self.action in ['list','retrieve']: return [AllowAny()]
            return [IsAuthenticated()]
        def get_queryset(self):
            qs = super().get_queryset()
            if self.action == 'list':
                return qs.filter(is_active=True, status__in=[BusinessStatus.VERIFIED, BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW])
            return qs
        def perform_create(self, serializer):
            b = serializer.save(owner=self.request.user)
            BusinessMembership.objects.create(business=b, user=self.request.user, role=MembershipRole.OWNER, added_by=self.request.user)
        def perform_update(self, serializer):
            b = self.get_object()
            if not (can_manage_business(b, self.request.user) or self.request.user.is_staff):
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied('Not authorised to edit this business')
            serializer.save()

        @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
        def my(self, request):
            ids = BusinessMembership.objects.filter(user=request.user, status=MembershipStatus.ACTIVE).values_list('business_id', flat=True)
            qs = Business.objects.filter(id__in=ids)
            return Response(BusinessSerializer(qs, many=True, context={'request': request}).data)

        @action(detail=True, methods=['get','post'], permission_classes=[IsAuthenticated])
        def members(self, request, pk=None):
            b = self.get_object()
            if request.method == 'GET':
                if not get_membership(b, request.user) and not request.user.is_staff:
                    return Response({'detail':'Not a member'}, status=403)
                return Response(BusinessMembershipSerializer(b.memberships.all(), many=True).data)
            # POST - add staff by email
            if not can_manage_staff(b, request.user): return Response({'detail':'Only owner/admin can add staff'}, status=403)
            email = request.data.get('email','').strip().lower()
            role = request.data.get('role', MembershipRole.VIEWER)
            if role == MembershipRole.OWNER: return Response({'detail':'Cannot add another owner via this endpoint. Use transfer.'}, status=400)
            try: user = User.objects.get(email=email)
            except User.DoesNotExist: return Response({'detail':'User with this email not found'}, status=404)
            m, created = BusinessMembership.objects.get_or_create(business=b, user=user, defaults={'role':role,'added_by':request.user})
            if not created:
                m.role=role; m.status=MembershipStatus.ACTIVE; m.save()
            return Response(BusinessMembershipSerializer(m).data, status=201 if created else 200)

        @action(detail=True, methods=['patch','delete'], url_path='members/(?P<member_id>[^/.]+)', permission_classes=[IsAuthenticated])
        def member_detail(self, request, pk=None, member_id=None):
            b = self.get_object()
            if not can_manage_staff(b, request.user): return Response({'detail':'Only owner/admin'}, status=403)
            try: m = b.memberships.get(id=member_id)
            except BusinessMembership.DoesNotExist: return Response({'detail':'Not found'}, status=404)
            if m.role == MembershipRole.OWNER: return Response({'detail':'Cannot change/remove owner'}, status=400)
            if request.method == 'PATCH':
                role = request.data.get('role'); st = request.data.get('status')
                if role and role != MembershipRole.OWNER: m.role = role
                if st: m.status = st
                m.save(); return Response(BusinessMembershipSerializer(m).data)
            m.status = MembershipStatus.REMOVED; m.save(); return Response(status=204)

        @action(detail=True, methods=['get','post'], permission_classes=[IsAuthenticated])
        def documents(self, request, pk=None):
            b = self.get_object()
            if not get_membership(b, request.user) and not request.user.is_staff:
                return Response({'detail':'Not authorised'}, status=403)
            if request.method == 'GET':
                return Response(BusinessDocumentSerializer(b.documents.all(), many=True, context={'request':request}).data)
            ser = BusinessDocumentSerializer(data=request.data, context={'request':request})
            ser.is_valid(raise_exception=True)
            ser.save(business=b, uploaded_by=request.user)
            return Response(ser.data, status=201)

        @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
        def submit_verification(self, request, pk=None):
            b = self.get_object()
            if not can_manage_business(b, request.user): return Response({'detail':'Only owner/admin'}, status=403)
            if b.status not in [BusinessStatus.DRAFT, BusinessStatus.REJECTED]:
                return Response({'detail':f'Cannot submit from {b.status}'}, status=400)
            old=b.status; b.status=BusinessStatus.PENDING; b.save()
            BusinessVerificationHistory.objects.create(business=b, from_status=old, to_status=b.status, reason='Submitted for verification', decided_by=request.user)
            return Response({'status':b.status})

        @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
        def verify(self, request, pk=None):
            # Admin only - approve / reject / suspend
            if not request.user.is_staff: return Response({'detail':'Admin only'}, status=403)
            b = self.get_object(); action_name = request.data.get('action'); reason = request.data.get('reason','')
            mapping = {'approve': BusinessStatus.VERIFIED, 'reject': BusinessStatus.REJECTED, 'suspend': BusinessStatus.SUSPENDED, 'under_review': BusinessStatus.UNDER_REVIEW}
            if action_name not in mapping: return Response({'detail':'action must be approve/reject/suspend/under_review'}, status=400)
            old=b.status; b.status=mapping[action_name]; b.rejection_reason=reason if action_name=='reject' else ''
            if action_name=='approve': b.verified_at=timezone.now(); b.verified_by=request.user
            b.save()
            BusinessVerificationHistory.objects.create(business=b, from_status=old, to_status=b.status, reason=reason, decided_by=request.user)
            return Response({'status':b.status})

        @action(detail=True, methods=['get'], permission_classes=[AllowAny])
        def listings(self, request, pk=None):
            b = self.get_object()
            qs = Listing.objects.filter(business=b, status='approved').order_by('-created_at')[:50]
            from apps.listings.serializers import ListingSerializer
            return Response(ListingSerializer(qs, many=True, context={'request':request}).data)
""")

write("apps/businesses/urls.py", """
    from rest_framework.routers import DefaultRouter
    from .views import BusinessViewSet
    router = DefaultRouter()
    router.register('', BusinessViewSet, basename='business')
    urlpatterns = router.urls
""")

write("apps/businesses/admin.py", """
    from django.contrib import admin
    from .models import Business, BusinessMembership, BusinessDocument, BusinessVerificationHistory

    class MembershipInline(admin.TabularInline):
        model = BusinessMembership; extra = 0; autocomplete_fields = ['user']

    class DocumentInline(admin.TabularInline):
        model = BusinessDocument; extra = 0

    @admin.register(Business)
    class BusinessAdmin(admin.ModelAdmin):
        list_display = ['name','business_type','status','district','owner','created_at']
        list_filter = ['business_type','status','district','is_active']
        search_fields = ['name','email','phone','registration_number']
        prepopulated_fields = {'slug': ('name',)}
        inlines = [MembershipInline, DocumentInline]
        readonly_fields = ['verified_at','verified_by','created_at','updated_at']

    @admin.register(BusinessMembership)
    class MembershipAdmin(admin.ModelAdmin):
        list_display = ['business','user','role','status','created_at']
        list_filter = ['role','status']; search_fields = ['user__email','business__name']

    @admin.register(BusinessDocument)
    class DocAdmin(admin.ModelAdmin):
        list_display = ['business','doc_type','uploaded_by','created_at']
        list_filter = ['doc_type']

    @admin.register(BusinessVerificationHistory)
    class HistAdmin(admin.ModelAdmin):
        list_display = ['business','from_status','to_status','decided_by','created_at']
        list_filter = ['to_status']
""")

# --- Patch listings/models.py: add business FK (non-destructive) ---
p = BASE / "apps/listings/models.py"
t = p.read_text(encoding="utf-8")
if "business = models.ForeignKey" not in t:
    # add after owner/seller field - find first ForeignKey to user
    t = t.replace(
        "    # existing fields",
        "    # existing fields"
    )
    # Insert after class Listing line's first field block: safe insert before 'def __str__' if exists else append
    if "business =" not in t:
        # insert field just before created_at if present, else before __str__
        if "    created_at" in t:
            t = t.replace("    created_at", "    business = models.ForeignKey('businesses.Business', on_delete=models.SET_NULL, null=True, blank=True, related_name='listings')\n    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_listings')\n    last_modified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='modified_listings')\n    created_at", 1)
        else:
            t = t.replace("class Listing", "class Listing", 1)
    p.write_text(t, encoding="utf-8")
    print("OK: apps/listings/models.py -> added business FK")
else:
    print("SKIP: listings business FK already OK")

# --- Patch config/settings.py ---
p = BASE / "config/settings.py"
t = p.read_text(encoding="utf-8")
if "'apps.businesses'" not in t:
    t = t.replace("'apps.locations',", "'apps.locations',\n    'apps.businesses',")
    if "'apps.businesses'" not in t:
        t = t.replace("apps.locations", "apps.locations',\n    'apps.businesses")
    p.write_text(t, encoding="utf-8")
    print("OK: config/settings.py -> added apps.businesses")
else:
    print("SKIP: settings already has businesses")

# --- Patch config/urls.py ---
p = BASE / "config/urls.py"
t = p.read_text(encoding="utf-8")
if "businesses" not in t:
    t = t.replace("urlpatterns = [", "urlpatterns = [\n    path('api/businesses/', include('apps.businesses.urls')),")
    p.write_text(t, encoding="utf-8")
    print("OK: config/urls.py -> added businesses API")
else:
    print("SKIP: urls already has businesses")

print("\\nDONE Stage 4. Now run:\\n  python manage.py makemigrations businesses listings\\n  python manage.py migrate\\n  python manage.py check")