def client_ip(request):
    if request is None:
        return None
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = (fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")) or None
    return ip


def record(request, action, target=None, *, before=None, after=None, reason="", actor=None):
    """Write one audit row. `target` may be a model instance or a (type, id, label) tuple."""
    from ..models import AdminActionLog
    actor = actor or (getattr(request, "user", None) if request is not None else None)
    if actor is not None and not getattr(actor, "is_authenticated", False):
        actor = None
    if target is None:
        ttype, tid, label = "", "", ""
    elif isinstance(target, tuple):
        ttype, tid, label = target
    else:
        ttype, tid, label = target._meta.model_name, str(target.pk), str(target)[:255]
    return AdminActionLog.objects.create(
        actor=actor, actor_email=getattr(actor, "email", "") or "", action=action[:80],
        target_type=str(ttype)[:40], target_id=str(tid)[:64], target_label=str(label)[:255],
        before=before or {}, after=after or {}, reason=reason or "", ip_address=client_ip(request))


def snapshot(obj, fields):
    out = {}
    for f in fields:
        v = getattr(obj, f, None)
        if hasattr(v, "pk"):
            v = v.pk
        out[f] = v if isinstance(v, (str, int, float, bool, type(None))) else str(v)
    return out
