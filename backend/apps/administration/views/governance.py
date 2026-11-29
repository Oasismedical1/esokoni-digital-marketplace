"""Stage 7B staff endpoints: risk, finance monitoring, analytics, exports, catalogue and
geography, platform settings and policies, privacy requests and security incidents."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.categories.models import Category, CategoryField
from apps.locations.models import Country, District, Locality, Region, Town

from ..models import DataRequest, PolicyDocument, RiskAlert, RiskAssessment, SecurityIncident
from ..permissions import has_admin_perm
from ..services import analytics, audit, finance, platform, privacy
from ..services import reports as report_svc
from .common import P, bad, paginate

User = get_user_model()


# ---------------- risk ----------------

class RiskAlertSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True, default=None)
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True, default=None)

    class Meta:
        model = RiskAlert
        fields = ["id", "kind", "level", "detail", "evidence", "status", "user", "user_email", "listing_reference",
                  "business", "review_note", "created_at", "closed_at"]


@api_view(["GET"])
@permission_classes([P("risk.view")])
def risk_alerts(request):
    """?status=open (default; open + reviewing) | all | <status>  &level=high"""
    qs = RiskAlert.objects.select_related("user", "listing")
    st = request.query_params.get("status", "open")
    if st == "open":
        qs = qs.filter(status__in=["open", "reviewing"])
    elif st != "all":
        qs = qs.filter(status=st)
    if request.query_params.get("level"):
        qs = qs.filter(level=request.query_params["level"])
    order = {"high": 0, "medium": 1, "low": 2}
    rows = sorted(qs[:500], key=lambda a: (order.get(a.level, 9), -a.created_at.timestamp()))
    return paginate(request, rows, RiskAlertSerializer)


@api_view(["POST"])
@permission_classes([P("risk.manage")])
def risk_review(request, pk):
    """{status: reviewing|closed_no_action|closed_action, note}. Restricting or suspending the
    person is a separate, deliberate step under User management."""
    a = get_object_or_404(RiskAlert, pk=pk)
    st = request.data.get("status")
    note = str(request.data.get("note") or "").strip()
    if st not in ("reviewing", "closed_no_action", "closed_action"):
        return bad("status must be reviewing, closed_no_action or closed_action")
    if st.startswith("closed") and not note:
        return bad("Explain the outcome.")
    before = {"status": a.status}
    a.status = st
    a.reviewed_by = request.user
    a.review_note = note
    a.closed_at = timezone.now() if st.startswith("closed") else None
    a.save()
    if a.user_id:
        from ..services.risk import reassess
        reassess(a.user)
    audit.record(request, f"risk.{st}", ("riskalert", a.pk, a.detail), before=before, after={"status": st}, reason=note)
    return Response(RiskAlertSerializer(a).data)


@api_view(["GET"])
@permission_classes([P("risk.view")])
def risk_user(request, pk):
    u = get_object_or_404(User, pk=pk)
    ra = RiskAssessment.objects.filter(user=u).first()
    return Response({"user": u.id, "score": ra.score if ra else 0, "level": ra.level if ra else "low",
                     "factors": ra.factors if ra else [],
                     "alerts": RiskAlertSerializer(RiskAlert.objects.filter(user=u)[:50], many=True).data})


# ---------------- finance, analytics, exports ----------------

@api_view(["GET"])
@permission_classes([P("finance.view")])
def finance_overview(request):
    start, end = analytics.period(request.query_params)
    return Response(finance.overview(start, end))


@api_view(["GET"])
@permission_classes([P("finance.view")])
def finance_reconciliation(request):
    """?from&to &problems=1 (only rows with a problem). Export: /admin/reports/reconciliation/?file=csv"""
    start, end = analytics.period(request.query_params, default_days=7)
    rows = finance.reconciliation_rows(start, end)
    if request.query_params.get("problems") in ("1", "true"):
        rows = [r for r in rows if r["problems"]]
    return Response({"from": start.date(), "rows": rows, "with_problems": sum(1 for r in rows if r["problems"])})


@api_view(["GET"])
@permission_classes([P("analytics.view")])
def analytics_view(request):
    """?from=YYYY-MM-DD&to=YYYY-MM-DD (or ?days=30) &group=day|week|month"""
    start, end = analytics.period(request.query_params)
    group = request.query_params.get("group", "day")
    data = analytics.overview(start, end, group)
    if not has_admin_perm(request.user, "finance.view"):
        data["commercial"].pop("revenue", None)
        data["commercial"].pop("revenue_series", None)
    return Response(data)


@api_view(["GET"])
@permission_classes([P("dashboard.view")])
def export_report(request, name):
    """/admin/reports/<users|listings|businesses|revenue|reconciliation|cases>/?file=csv|xlsx|html&from&to
    (html opens a printable page: use Print > Save as PDF)."""
    if name not in report_svc.REPORTS:
        return bad("Unknown report. Choose: " + ", ".join(report_svc.REPORTS), 404)
    fn, perm = report_svc.REPORTS[name]
    if not has_admin_perm(request.user, perm):
        return bad("You do not have permission for this report.", 403)
    start, end = analytics.period(request.query_params)
    fmt = request.query_params.get("file", "csv")
    resp = report_svc.render(name, fn(start, end), fmt, start, end)
    if resp is None:
        return bad("Excel export needs the openpyxl package: pip install -r requirements.txt")
    audit.record(request, "report.exported", ("report", name, f"{name} {start.date()}..{end.date()}"),
                 after={"format": fmt})
    return resp



def _plain(data):
    """Form posts (QueryDict) make DRF read a missing yes/no box as False. Use a plain dict instead,
    so a field that is left out gets its normal default (e.g. is_active=True)."""
    return data.dict() if hasattr(data, "dict") else data

# ---------------- categories and fields ----------------

class CategoryAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "icon", "is_active", "sort_order",
                  "allowed_listing_types", "is_prohibited"]
        extra_kwargs = {"slug": {"required": False}}

    def validate_allowed_listing_types(self, v):
        from apps.listings.models import Listing
        ok = {c for c, _ in Listing.TYPES}
        bad_types = [t for t in (v or []) if t not in ok]
        if bad_types:
            raise serializers.ValidationError(f"Unknown listing types: {bad_types}. Use: {sorted(ok)}")
        return v

    def validate(self, attrs):
        parent = attrs.get("parent")
        if parent is not None and self.instance is not None:
            node = parent
            while node is not None:
                if node.pk == self.instance.pk:
                    raise serializers.ValidationError({"parent": "A category cannot be inside itself."})
                node = node.parent
        return attrs


class FieldAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoryField
        fields = ["id", "category", "label", "key", "field_type", "choices", "is_required", "sort_order",
                  "is_searchable", "is_filterable", "unit", "help_text", "min_value", "max_value", "max_length", "pattern"]
        read_only_fields = ["category"]
        extra_kwargs = {"key": {"required": False}}

    def validate(self, attrs):
        ftype = attrs.get("field_type", getattr(self.instance, "field_type", "text"))
        choices = attrs.get("choices", getattr(self.instance, "choices", ""))
        if ftype in ("choice", "multichoice") and not [c for c in (choices or "").splitlines() if c.strip()]:
            raise serializers.ValidationError({"choices": "List the options, one per line."})
        if ftype == "measurement" and not attrs.get("unit", getattr(self.instance, "unit", "")):
            raise serializers.ValidationError({"unit": "Give the unit, e.g. acres."})
        pattern = attrs.get("pattern")
        if pattern:
            import re
            try:
                re.compile(pattern)
            except re.error:
                raise serializers.ValidationError({"pattern": "Not a valid pattern."})
        return attrs


@api_view(["GET", "POST"])
@permission_classes([P("catalogue.manage")])
def categories(request):
    if request.method == "GET":
        qs = Category.objects.all().order_by("parent_id", "sort_order", "name")
        return Response(CategoryAdminSerializer(qs, many=True).data)
    ser = CategoryAdminSerializer(data=_plain(request.data))
    ser.is_valid(raise_exception=True)
    c = ser.save()
    audit.record(request, "catalogue.category_created", c, after=ser.data)
    return Response(CategoryAdminSerializer(c).data, status=201)


@api_view(["PATCH"])
@permission_classes([P("catalogue.manage")])
def category_detail(request, pk):
    """Rename, move, reorder (sort_order), activate/deactivate, listing types, prohibited."""
    c = get_object_or_404(Category, pk=pk)
    before = CategoryAdminSerializer(c).data
    ser = CategoryAdminSerializer(c, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save()
    audit.record(request, "catalogue.category_changed", c, before=before, after=ser.data)
    return Response(ser.data)


@api_view(["POST"])
@permission_classes([P("catalogue.manage")])
def category_reorder(request):
    """{order: [category ids in the new order]} - sets sort_order 10, 20, 30..."""
    ids = [int(i) for i in (request.data.get("order") or []) if str(i).isdigit()]
    for n, cid in enumerate(ids, start=1):
        Category.objects.filter(pk=cid).update(sort_order=n * 10)
    audit.record(request, "catalogue.reordered", ("category", "", "reorder"), after={"order": ids})
    return Response({"order": ids})


@api_view(["GET", "POST"])
@permission_classes([P("catalogue.manage")])
def category_fields(request, pk):
    c = get_object_or_404(Category, pk=pk)
    if request.method == "GET":
        return Response(FieldAdminSerializer(c.dynamic_fields.all(), many=True).data)
    ser = FieldAdminSerializer(data=_plain(request.data))
    ser.is_valid(raise_exception=True)
    key = ser.validated_data.get("key") or slugify(ser.validated_data["label"]).replace("-", "_")
    if CategoryField.objects.filter(category=c, key=key).exists():
        return bad("This category already has a detail with that key.")
    f = ser.save(category=c, key=key)
    audit.record(request, "catalogue.field_created", f, after=FieldAdminSerializer(f).data)
    return Response(FieldAdminSerializer(f).data, status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([P("catalogue.manage")])
def field_detail(request, pk):
    f = get_object_or_404(CategoryField, pk=pk)
    before = FieldAdminSerializer(f).data
    if request.method == "DELETE":
        if f.values.exists():
            return bad("Adverts already use this detail. Untick 'filterable'/'required' instead of deleting it.")
        audit.record(request, "catalogue.field_deleted", f, before=before)
        f.delete()
        return Response(status=204)
    ser = FieldAdminSerializer(f, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save()
    audit.record(request, "catalogue.field_changed", f, before=before, after=ser.data)
    return Response(ser.data)


# ---------------- locations ----------------

LOCATION_MODELS = {
    "countries": (Country, ["id", "code", "name", "currency", "phone_prefix", "is_active", "sort_order"], None),
    "regions": (Region, ["id", "country", "name", "slug", "is_active"], "country"),
    "districts": (District, ["id", "region", "name", "slug", "is_active"], "region"),
    "towns": (Town, ["id", "district", "name", "slug", "is_active"], "district"),
    "localities": (Locality, ["id", "town", "name", "slug", "is_active"], "town"),
}


def _loc_serializer(model, fields):
    extra = {"slug": {"required": False}} if "slug" in fields else {}
    return type(f"{model.__name__}AdminSerializer", (serializers.ModelSerializer,),
                {"Meta": type("Meta", (), {"model": model, "fields": fields, "extra_kwargs": extra})})


@api_view(["GET", "POST"])
@permission_classes([P("catalogue.manage")])
def locations(request, kind):
    """/admin/locations/<countries|regions|districts|towns|localities>/ ?parent=<id>"""
    if kind not in LOCATION_MODELS:
        return bad("Unknown location type.", 404)
    model, fields, parent = LOCATION_MODELS[kind]
    Ser = _loc_serializer(model, fields)
    if request.method == "GET":
        qs = model.objects.all()
        if parent and str(request.query_params.get("parent") or "").isdigit():
            qs = qs.filter(**{f"{parent}_id": int(request.query_params["parent"])})
        return Response(Ser(qs[:2000], many=True).data)
    data = dict(_plain(request.data))
    if "slug" in fields and not data.get("slug"):
        data["slug"] = slugify(data.get("name", ""))
    ser = Ser(data=data)
    ser.is_valid(raise_exception=True)
    obj = ser.save()
    audit.record(request, f"locations.{kind}_created", obj, after=ser.data)
    return Response(ser.data, status=201)


@api_view(["PATCH"])
@permission_classes([P("catalogue.manage")])
def location_detail(request, kind, pk):
    if kind not in LOCATION_MODELS:
        return bad("Unknown location type.", 404)
    model, fields, _ = LOCATION_MODELS[kind]
    Ser = _loc_serializer(model, fields)
    obj = get_object_or_404(model, pk=pk)
    before = Ser(obj).data
    ser = Ser(obj, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save()
    audit.record(request, f"locations.{kind}_changed", obj, before=before, after=ser.data)
    return Response(ser.data)


# ---------------- platform settings and policies ----------------

@api_view(["GET", "PATCH"])
@permission_classes([P("settings.view")])
def settings_view(request):
    """GET all settings. PATCH {key: value, ...} needs settings.manage; every change is audited."""
    if request.method == "GET":
        return Response(platform.all_settings())
    if not has_admin_perm(request.user, "settings.manage"):
        return bad("You can view settings but not change them.", 403)
    changes = {k: v for k, v in request.data.items() if not str(k).startswith("_")}
    unknown = [k for k in changes if k not in platform.DEFINITIONS]
    if unknown:
        return bad(f"Unknown settings: {unknown}")
    reason = str(request.data.get("_reason", "")) if hasattr(request.data, "get") else ""
    for key, value in changes.items():
        old = platform.set_value(key, value, request.user)
        audit.record(request, f"settings.{key}", ("platformsetting", key, key), before={"value": old},
                     after={"value": value}, reason=reason)
    return Response(platform.all_settings())


class PolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = PolicyDocument
        fields = ["id", "kind", "version", "title", "content", "is_current", "published_at", "created_at"]
        read_only_fields = ["is_current", "published_at", "created_at"]


@api_view(["GET", "POST"])
@permission_classes([P("settings.view")])
def policies(request):
    """POST {kind, version, title, content} creates a draft (needs settings.manage)."""
    if request.method == "GET":
        return Response(PolicySerializer(PolicyDocument.objects.all(), many=True).data)
    if not has_admin_perm(request.user, "settings.manage"):
        return bad("Not allowed.", 403)
    ser = PolicySerializer(data=_plain(request.data))
    ser.is_valid(raise_exception=True)
    doc = ser.save(created_by=request.user)
    audit.record(request, "policy.draft_created", doc, after={"kind": doc.kind, "version": doc.version})
    return Response(PolicySerializer(doc).data, status=201)


@api_view(["POST"])
@permission_classes([P("settings.manage")])
def policy_publish(request, pk):
    doc = get_object_or_404(PolicyDocument, pk=pk)
    with transaction.atomic():
        PolicyDocument.objects.filter(kind=doc.kind, is_current=True).update(is_current=False)
        doc.is_current = True
        doc.published_at = timezone.now()
        doc.save(update_fields=["is_current", "published_at"])
    audit.record(request, "policy.published", doc, after={"kind": doc.kind, "version": doc.version})
    return Response(PolicySerializer(doc).data)


# ---------------- privacy requests and security incidents ----------------

class DataRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataRequest
        fields = ["id", "user", "user_email", "kind", "details", "status", "response", "due_at", "completed_at", "created_at"]


@api_view(["GET"])
@permission_classes([P("compliance.manage")])
def data_requests(request):
    qs = DataRequest.objects.all()
    st = request.query_params.get("status", "open")
    if st == "open":
        qs = qs.filter(status__in=["open", "in_progress"])
    elif st != "all":
        qs = qs.filter(status=st)
    return paginate(request, qs.order_by("due_at"), DataRequestSerializer)


@api_view(["POST"])
@permission_classes([P("compliance.manage")])
def data_request_complete(request, pk):
    """{status: in_progress|completed|rejected, response, anonymise?: true (deletion requests only)}"""
    dr = get_object_or_404(DataRequest, pk=pk)
    st = request.data.get("status")
    response = str(request.data.get("response") or "").strip()
    if st not in ("in_progress", "completed", "rejected"):
        return bad("status must be in_progress, completed or rejected")
    if st != "in_progress" and not response:
        return bad("Write the reply to the person.")
    anonymise = str(request.data.get("anonymise", "")).lower() in ("1", "true", "yes")
    if anonymise:
        if dr.kind != "deletion" or st != "completed" or dr.user is None:
            return bad("Anonymising is only for completed deletion requests of an existing account.")
        if dr.user.is_superuser or dr.user.is_staff:
            return bad("Remove administrator access before deleting a staff account.")
        privacy.anonymise_user(dr.user)
        response += " " + privacy.FINANCIAL_NOTE
    before = {"status": dr.status}
    dr.status = st
    dr.response = response
    dr.handled_by = request.user
    if st != "in_progress":
        dr.completed_at = timezone.now()
    dr.save()
    audit.record(request, f"privacy.{dr.kind}.{st}", ("datarequest", dr.pk, dr.user_email), before=before,
                 after={"status": st, "anonymised": anonymise}, reason=response)
    if dr.user is not None and not anonymise:
        from apps.notifications.services import notify
        notify(dr.user, "security", f"Your privacy request: {dr.get_status_display()}", response[:200])
    return Response(DataRequestSerializer(dr).data)


class IncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityIncident
        fields = ["id", "title", "severity", "status", "description", "detected_at", "personal_data_involved",
                  "affected_users", "actions_taken", "regulator_notified_at", "users_notified_at", "created_at",
                  "resolved_at"]


@api_view(["GET", "POST"])
@permission_classes([P("compliance.manage")])
def incidents(request):
    if request.method == "GET":
        return Response(IncidentSerializer(SecurityIncident.objects.all()[:200], many=True).data)
    ser = IncidentSerializer(data=_plain(request.data))
    ser.is_valid(raise_exception=True)
    inc = ser.save(reported_by=request.user)
    audit.record(request, "incident.recorded", inc, after={"severity": inc.severity})
    data = IncidentSerializer(inc).data
    if inc.personal_data_involved:
        data["reminder"] = ("Personal data is involved: assess whether the Personal Data Protection Office and "
                            "affected people must be notified, and record the dates here.")
    return Response(data, status=201)


@api_view(["PATCH"])
@permission_classes([P("compliance.manage")])
def incident_detail(request, pk):
    inc = get_object_or_404(SecurityIncident, pk=pk)
    before = IncidentSerializer(inc).data
    ser = IncidentSerializer(inc, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    obj = ser.save()
    if obj.status == "resolved" and not obj.resolved_at:
        obj.resolved_at = timezone.now()
        obj.save(update_fields=["resolved_at"])
    audit.record(request, "incident.updated", inc, before=before, after=IncidentSerializer(obj).data)
    return Response(IncidentSerializer(obj).data)
