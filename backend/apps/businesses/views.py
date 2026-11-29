from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from .models import (Business, BusinessMembership, BusinessDocument, BusinessVerificationHistory, MembershipRole,
                     MembershipStatus, BusinessStatus, log_activity)
from .serializers import (BusinessSerializer, BusinessPublicSerializer, BusinessMembershipSerializer,
                          BusinessDocumentSerializer, BusinessActivitySerializer)
from .permissions import get_membership, can_manage_business, can_manage_staff
from .documents import DocumentRejected, check_document
from . import services
from apps.administration.permissions import has_admin_perm, is_platform_admin
from apps.listings.models import Listing
from apps.notifications.services import notify

User = get_user_model()

# Who may see a business page without being a member.
DIRECTORY_STATUSES = [BusinessStatus.VERIFIED]
STOREFRONT_STATUSES = [BusinessStatus.VERIFIED, BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW,
                       BusinessStatus.NEEDS_DOCUMENTS]

# Managers may change only the shop-window details, not identity or registration.
MANAGER_EDITABLE = {'description', 'phone', 'whatsapp', 'email', 'website', 'facebook', 'instagram', 'tiktok',
                    'physical_address', 'logo', 'banner'}

ASSIGNABLE_ROLES = {MembershipRole.ADMIN, MembershipRole.MANAGER, MembershipRole.LISTING_MANAGER, MembershipRole.VIEWER}
SETTABLE_STATUSES = {MembershipStatus.ACTIVE, MembershipStatus.SUSPENDED}

# Admin decisions: action -> (new status, statuses it may come from)
DECISIONS = {
    'under_review': (BusinessStatus.UNDER_REVIEW, {BusinessStatus.PENDING}),
    'request_documents': (BusinessStatus.NEEDS_DOCUMENTS, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW}),
    'approve': (BusinessStatus.VERIFIED, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW, BusinessStatus.SUSPENDED}),
    'reject': (BusinessStatus.REJECTED, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW, BusinessStatus.NEEDS_DOCUMENTS}),
    'suspend': (BusinessStatus.SUSPENDED, {BusinessStatus.VERIFIED, BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW,
                                           BusinessStatus.NEEDS_DOCUMENTS}),
}
NEEDS_REASON = {'reject', 'suspend', 'request_documents'}
DECISION_MESSAGES = {
    'under_review': ('Your business is being reviewed', 'An ESOKONI officer is now checking your details.'),
    'request_documents': ('More documents needed', 'Please upload: {reason}. Then submit for verification again.'),
    'approve': ('Your business is verified', 'Your storefront now shows the verified badge.'),
    'reject': ('Verification not approved', 'Reason: {reason}. You can correct the details and submit again.'),
}


def can_see_documents(business, user):
    """Verification documents hold IDs and tax numbers: owner, business admins and
    ESOKONI staff only."""
    if not user or not user.is_authenticated:
        return False
    return has_admin_perm(user, 'documents.view') or business.owner_id == user.id or can_manage_business(business, user)


def is_owner(business, user):
    return user.is_authenticated and business.owner_id == user.id


class BusinessViewSet(viewsets.ModelViewSet):
    queryset = Business.objects.all().select_related('district','town','owner').prefetch_related('memberships')
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_serializer_class(self):
        return BusinessPublicSerializer if self.action in ['list','retrieve'] else BusinessSerializer

    def get_permissions(self):
        if self.action in ['list','retrieve','listings']: return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == 'list':
            # public directory: verified, active businesses only; paid spotlight/promotion first
            qs = qs.filter(is_active=True, status__in=DIRECTORY_STATUSES).order_by('-is_spotlight', '-is_promoted', 'name')
            district = self.request.query_params.get('district')
            if district:
                qs = qs.filter(district_id=district) if str(district).isdigit() else qs.filter(district__slug=district)
            btype = self.request.query_params.get('type')
            if btype:
                qs = qs.filter(business_type=btype)
            q = (self.request.query_params.get('q') or '').strip()
            if q:
                qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
            return qs
        if self.action in ['retrieve', 'listings']:
            visible = Q(is_active=True, status__in=STOREFRONT_STATUSES)
            user = self.request.user
            if user.is_authenticated:
                if is_platform_admin(user):
                    return qs
                member_of = BusinessMembership.objects.filter(user=user, status=MembershipStatus.ACTIVE).values('business_id')
                visible |= Q(owner=user) | Q(id__in=member_of)
            return qs.filter(visible)
        return qs

    def get_object(self):
        """Accepts the number (/businesses/12/) or the name slug (/businesses/teso-electronics/)."""
        value = str(self.kwargs.get(self.lookup_url_kwarg or self.lookup_field, ''))
        qs = self.filter_queryset(self.get_queryset())
        obj = get_object_or_404(qs, pk=int(value)) if value.isdigit() else get_object_or_404(qs, slug=value)
        self.check_object_permissions(self.request, obj)
        return obj

    def retrieve(self, request, *args, **kwargs):
        b = self.get_object()
        u = request.user
        insider = u.is_authenticated and (is_platform_admin(u) or b.owner_id == u.id or get_membership(b, u))
        ser_class = BusinessSerializer if insider else BusinessPublicSerializer
        return Response(ser_class(b, context={'request': request}).data)

    def perform_create(self, serializer):
        b = serializer.save(owner=self.request.user)
        BusinessMembership.objects.create(business=b, user=self.request.user, role=MembershipRole.OWNER, added_by=self.request.user)
        log_activity(b, self.request.user, 'business_created', b.name)

    def perform_update(self, serializer):
        b = self.get_object()
        user = self.request.user
        if not (can_manage_business(b, user) or is_owner(b, user) or has_admin_perm(user, 'verification.decide')):
            m = get_membership(b, user)
            if not (m and m.role == MembershipRole.MANAGER):
                raise PermissionDenied('Not authorised to edit this business')
            blocked = set(serializer.validated_data) - MANAGER_EDITABLE
            if blocked:
                raise PermissionDenied('Managers can only change contact details, description, logo and banner. '
                                       'Not allowed: ' + ', '.join(sorted(blocked)))
        changed = [k for k, v in serializer.validated_data.items() if getattr(b, k) != v]
        serializer.save()
        if changed:
            log_activity(b, user, 'profile_edited', 'Changed: ' + ', '.join(changed))

    def destroy(self, request, *args, **kwargs):
        b = self.get_object()
        if not (b.owner_id == request.user.id or has_admin_perm(request.user, 'users.manage')):
            return Response({'detail': 'Only the owner can delete this business.'}, status=403)
        if b.listings.exists():
            return Response({'detail': 'This business has advertisements. Deactivate it instead.'}, status=400)
        for d in b.documents.all():
            d.file.delete(save=False)
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my(self, request):
        ids = BusinessMembership.objects.filter(user=request.user, status=MembershipStatus.ACTIVE).values_list('business_id', flat=True)
        qs = Business.objects.filter(Q(id__in=ids) | Q(owner=request.user))
        data = BusinessSerializer(qs, many=True, context={'request': request}).data
        roles = dict(BusinessMembership.objects.filter(user=request.user, status=MembershipStatus.ACTIVE)
                     .values_list('business_id', 'role'))
        for row in data:
            row['my_role'] = roles.get(row['id'], MembershipRole.OWNER)
        return Response(data)

    # ---------------- staff ----------------

    @action(detail=True, methods=['get','post'], permission_classes=[IsAuthenticated])
    def members(self, request, pk=None):
        b = self.get_object()
        if request.method == 'GET':
            if not get_membership(b, request.user) and not is_platform_admin(request.user) and not is_owner(b, request.user):
                return Response({'detail':'Not a member'}, status=403)
            return Response(BusinessMembershipSerializer(b.memberships.all(), many=True).data)
        # POST - add staff by email
        if not can_manage_staff(b, request.user): return Response({'detail':'Only owner/admin can add staff'}, status=403)
        email = str(request.data.get('email','')).strip().lower()
        role = request.data.get('role', MembershipRole.VIEWER)
        if role == MembershipRole.OWNER:
            return Response({'detail':'Cannot add another owner. The owner can transfer ownership instead.'}, status=400)
        if role not in ASSIGNABLE_ROLES:
            return Response({'role': [f'Choose one of: {", ".join(sorted(ASSIGNABLE_ROLES))}.']}, status=400)
        if role == MembershipRole.ADMIN and not is_owner(b, request.user):
            return Response({'detail':'Only the owner can add business admins.'}, status=403)
        try: user = User.objects.get(email=email)
        except User.DoesNotExist: return Response({'detail':'No ESOKONI account uses this email. Ask them to register first.'}, status=404)
        if user.id == request.user.id:
            return Response({'detail':'You are already part of this business.'}, status=400)
        from apps.billing.services.subscriptions import staff_limit
        limit = staff_limit(b)
        if limit is not None:
            already = BusinessMembership.objects.filter(business=b, user=user, status=MembershipStatus.ACTIVE).exists()
            used = b.memberships.filter(status=MembershipStatus.ACTIVE).exclude(role=MembershipRole.OWNER).count()
            if not already and used >= limit:
                return Response({'detail': f"This business's package allows {limit} staff account(s). Upgrade to add more.",
                                 'code': 'staff_limit', 'upgrade': '/api/v1/billing/plans/'}, status=400)
        m, created = BusinessMembership.objects.get_or_create(business=b, user=user, defaults={'role':role,'added_by':request.user})
        if not created:
            if m.role == MembershipRole.OWNER:
                return Response({'detail':'This person is the owner.'}, status=400)
            m.role=role; m.status=MembershipStatus.ACTIVE; m.save()
        log_activity(b, request.user, 'staff_added', f'{user.email} as {m.get_role_display()}')
        notify(user, 'business', f'You were added to {b.name}', f'Your role: {m.get_role_display()}.', f'/businesses/{b.id}')
        return Response(BusinessMembershipSerializer(m).data, status=201 if created else 200)

    @action(detail=True, methods=['patch','delete'], url_path='members/(?P<member_id>[^/.]+)', permission_classes=[IsAuthenticated])
    def member_detail(self, request, pk=None, member_id=None):
        b = self.get_object()
        if not can_manage_staff(b, request.user): return Response({'detail':'Only owner/admin'}, status=403)
        try: m = b.memberships.get(id=member_id)
        except (BusinessMembership.DoesNotExist, ValueError): return Response({'detail':'Not found'}, status=404)
        if m.role == MembershipRole.OWNER: return Response({'detail':'Cannot change/remove owner'}, status=400)
        if m.user_id == request.user.id:
            return Response({'detail':'You cannot change your own role or access.'}, status=400)
        if m.role == MembershipRole.ADMIN and not is_owner(b, request.user):
            return Response({'detail':'Only the owner can change or remove a business admin.'}, status=403)
        if request.method == 'PATCH':
            role = request.data.get('role'); st = request.data.get('status')
            if role is not None:
                if role not in ASSIGNABLE_ROLES:
                    return Response({'role': [f'Choose one of: {", ".join(sorted(ASSIGNABLE_ROLES))}.']}, status=400)
                if role == MembershipRole.ADMIN and not is_owner(b, request.user):
                    return Response({'detail':'Only the owner can make someone a business admin.'}, status=403)
                m.role = role
            if st is not None:
                if st not in SETTABLE_STATUSES:
                    return Response({'status': ['Use active or suspended. To remove someone, use DELETE.']}, status=400)
                m.status = st
            m.save()
            log_activity(b, request.user, 'staff_changed', f'{m.user.email}: {m.get_role_display()}, {m.get_status_display()}')
            return Response(BusinessMembershipSerializer(m).data)
        m.status = MembershipStatus.REMOVED; m.save()
        log_activity(b, request.user, 'staff_removed', m.user.email)
        return Response(status=204)

    @action(detail=True, methods=['post'], url_path='transfer-ownership', permission_classes=[IsAuthenticated])
    def transfer_ownership(self, request, pk=None):
        """Owner hands the business to an existing active staff member.
        Needs the owner's password. The old owner stays on as business admin."""
        b = self.get_object()
        if not is_owner(b, request.user):
            return Response({'detail':'Only the owner can transfer ownership.'}, status=403)
        if not request.user.check_password(request.data.get('password') or ''):
            return Response({'password': ['Password is incorrect.']}, status=400)
        email = str(request.data.get('email','')).strip().lower()
        new = (BusinessMembership.objects.filter(business=b, user__email__iexact=email, status=MembershipStatus.ACTIVE)
               .select_related('user').first())
        if not new or new.user_id == request.user.id:
            return Response({'detail':'The new owner must already be an active staff member of this business.'}, status=400)
        with transaction.atomic():
            old_m, _ = BusinessMembership.objects.get_or_create(business=b, user=request.user, defaults={'role': MembershipRole.OWNER})
            old_m.role = MembershipRole.ADMIN; old_m.status = MembershipStatus.ACTIVE; old_m.save()
            new.role = MembershipRole.OWNER; new.save()
            b.owner = new.user; b.save(update_fields=['owner', 'updated_at'])
            BusinessVerificationHistory.objects.create(
                business=b, from_status=b.status, to_status=b.status, decided_by=request.user,
                reason=f'Ownership transferred from {request.user.email} to {new.user.email}')
            log_activity(b, request.user, 'ownership_transferred', f'to {new.user.email}')
        notify(new.user, 'business', f'You now own {b.name}', 'Ownership was transferred to you.', f'/businesses/{b.id}')
        return Response({'owner': new.user.email, 'your_role': MembershipRole.ADMIN})

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def activity(self, request, pk=None):
        b = self.get_object()
        m = get_membership(b, request.user)
        allowed = is_platform_admin(request.user) or is_owner(b, request.user) or (
            m is not None and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.MANAGER])
        if not allowed:
            return Response({'detail':'Only the owner, admins and managers can see staff activity.'}, status=403)
        qs = b.activity.select_related('actor')
        actor = request.query_params.get('user')
        if actor and str(actor).isdigit():
            qs = qs.filter(actor_id=int(actor))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(BusinessActivitySerializer(page, many=True).data)

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def dashboard(self, request, pk=None):
        """Numbers for the business dashboard. Any active staff member may see them."""
        b = self.get_object()
        if not (is_platform_admin(request.user) or is_owner(b, request.user) or get_membership(b, request.user)):
            return Response({'detail':'Not a member'}, status=403)
        qs = Listing.objects.filter(business=b)
        counts = dict(qs.order_by().values_list('status').annotate(n=Count('id')).values_list('status', 'n'))
        from apps.inquiries.models import Inquiry
        inq = Inquiry.objects.filter(listing__business=b)
        return Response({
            'business': {'id': b.id, 'name': b.name, 'status': b.status, 'verified': b.status == BusinessStatus.VERIFIED},
            'listings_by_status': {k: counts.get(k, 0) for k, _ in Listing.STATUSES},
            'live_listings': Listing.objects.live().filter(business=b).count(),
            'total_views': qs.aggregate(v=Sum('views_count'))['v'] or 0,
            'inquiries': inq.count(),
            'unanswered_inquiries': inq.filter(status__in=['new', 'read']).count(),
            'staff': b.memberships.filter(status=MembershipStatus.ACTIVE).count(),
        })

    # ---------------- documents ----------------

    @action(detail=True, methods=['get','post'], permission_classes=[IsAuthenticated],
            parser_classes=[MultiPartParser, FormParser])
    def documents(self, request, pk=None):
        b = self.get_object()
        if not can_see_documents(b, request.user):
            return Response({'detail':'Only the owner, business admins and ESOKONI staff can see documents.'}, status=403)
        if request.method == 'GET':
            return Response(BusinessDocumentSerializer(b.documents.all(), many=True, context={'request':request}).data)
        ser = BusinessDocumentSerializer(data=request.data, context={'request':request})
        ser.is_valid(raise_exception=True)
        upload = ser.validated_data['file']
        try:
            ctype, safe_name = check_document(upload)
        except DocumentRejected as exc:
            return Response({'file': [str(exc)]}, status=400)
        original = (upload.name or '')[:255]
        upload.name = safe_name
        doc = ser.save(business=b, uploaded_by=request.user, original_name=original,
                       content_type=ctype, size=upload.size or 0)
        log_activity(b, request.user, 'document_uploaded', f'{doc.get_doc_type_display()}: {original}')
        return Response(BusinessDocumentSerializer(doc, context={'request':request}).data, status=201)

    @action(detail=True, methods=['get'], url_path=r'documents/(?P<doc_id>\d+)/download', permission_classes=[IsAuthenticated])
    def download_document(self, request, pk=None, doc_id=None):
        b = self.get_object()
        if not can_see_documents(b, request.user):
            return Response({'detail':'Not authorised'}, status=403)
        try:
            doc = b.documents.get(pk=doc_id)
        except BusinessDocument.DoesNotExist:
            raise Http404
        try:
            fh = doc.file.open('rb')
        except (FileNotFoundError, OSError):
            return Response({'detail':'File is missing on the server.'}, status=404)
        resp = FileResponse(fh, as_attachment=True, filename=doc.original_name or doc.file.name.rsplit('/', 1)[-1],
                            content_type=doc.content_type or 'application/octet-stream')
        resp['Cache-Control'] = 'private, no-store'
        resp['X-Content-Type-Options'] = 'nosniff'
        return resp

    @action(detail=True, methods=['delete'], url_path=r'documents/(?P<doc_id>\d+)', permission_classes=[IsAuthenticated])
    def delete_document(self, request, pk=None, doc_id=None):
        b = self.get_object()
        if not can_see_documents(b, request.user):
            return Response({'detail':'Not authorised'}, status=403)
        if b.status in [BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW] and not has_admin_perm(request.user, 'verification.decide'):
            return Response({'detail':'Documents cannot be removed while the business is being reviewed.'}, status=400)
        try:
            doc = b.documents.get(pk=doc_id)
        except BusinessDocument.DoesNotExist:
            raise Http404
        log_activity(b, request.user, 'document_deleted', doc.original_name or doc.get_doc_type_display())
        doc.file.delete(save=False)
        doc.delete()
        return Response(status=204)

    # ---------------- verification ----------------

    def _submit(self, request):
        b = self.get_object()
        if not (can_manage_business(b, request.user) or is_owner(b, request.user)):
            return Response({'detail':'Only owner/admin'}, status=403)
        if b.status not in [BusinessStatus.DRAFT, BusinessStatus.REJECTED, BusinessStatus.NEEDS_DOCUMENTS]:
            return Response({'detail':f'Cannot submit from {b.get_status_display()}.'}, status=400)
        old=b.status; b.status=BusinessStatus.PENDING; b.save()
        BusinessVerificationHistory.objects.create(business=b, from_status=old, to_status=b.status, reason='Submitted for verification', decided_by=request.user)
        log_activity(b, request.user, 'verification_submitted')
        return Response({'status':b.status})

    @action(detail=True, methods=['post'], url_path='submit-verification', permission_classes=[IsAuthenticated])
    def submit_verification(self, request, pk=None):
        return self._submit(request)

    @action(detail=True, methods=['post'], url_path='submit_verification', permission_classes=[IsAuthenticated])
    def submit_verification_old(self, request, pk=None):
        # old address kept for anything already using it
        return self._submit(request)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def verify(self, request, pk=None):
        """ESOKONI staff only. action = under_review | request_documents | approve | reject | suspend"""
        if not has_admin_perm(request.user, 'verification.decide'): return Response({'detail':'Admin only'}, status=403)
        b = self.get_object(); action_name = request.data.get('action'); reason = str(request.data.get('reason','')).strip()
        if action_name not in DECISIONS:
            return Response({'detail':'action must be one of: ' + ', '.join(DECISIONS)}, status=400)
        new_status, allowed_from = DECISIONS[action_name]
        if action_name in NEEDS_REASON and not reason:
            return Response({'detail':'A reason is required.'}, status=400)
        if b.status not in allowed_from:
            return Response({'detail':f'Cannot {action_name.replace("_", " ")} a business that is {b.get_status_display().lower()}.'}, status=400)
        old=b.status; b.status=new_status
        b.rejection_reason = reason if action_name in ('reject', 'request_documents') else ''
        if action_name=='approve': b.verified_at=timezone.now(); b.verified_by=request.user
        b.save()
        BusinessVerificationHistory.objects.create(business=b, from_status=old, to_status=b.status, reason=reason, decided_by=request.user)
        taken_down = restored = 0
        if action_name == 'suspend':
            taken_down = services.hold_business_listings(b, request.user, reason)  # also notifies the owner
        else:
            if action_name == 'approve' and old == BusinessStatus.SUSPENDED:
                restored = services.release_business_listings(b, request.user)
            title, body = DECISION_MESSAGES[action_name]
            notify(b.owner, 'verification', f'{b.name}: {title}', body.format(reason=reason), f'/businesses/{b.id}')
        log_activity(b, request.user, f'verification_{action_name}', reason)
        from apps.administration.services import audit as admin_audit
        admin_audit.record(request, f'verification.business.{action_name}', b, before={'status': old},
                           after={'status': b.status}, reason=reason)
        return Response({'status':b.status, 'ads_taken_down': taken_down, 'ads_restored': restored})

    @action(detail=True, methods=['get'], url_path='verification-history', permission_classes=[IsAuthenticated])
    def verification_history(self, request, pk=None):
        b = self.get_object()
        if not can_see_documents(b, request.user):
            return Response({'detail':'Not authorised'}, status=403)
        rows = [{'from_status': h.from_status, 'to_status': h.to_status, 'reason': h.reason, 'created_at': h.created_at}
                for h in b.verification_history.order_by('-created_at', '-id')]
        return Response(rows)

    @action(detail=True, methods=['get'], permission_classes=[AllowAny])
    def listings(self, request, pk=None):
        b = self.get_object()
        qs = (Listing.objects.live().filter(business=b)
              .select_related('category', 'district', 'town', 'locality', 'seller', 'business')
              .prefetch_related('photos').order_by('-is_featured', '-published_at')[:50])
        from apps.listings.serializers import ListingCardSerializer
        return Response(ListingCardSerializer(qs, many=True, context={'request':request}).data)
