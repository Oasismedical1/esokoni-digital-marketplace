"""Staff access for communication management, using the Stage 7 roles."""
from apps.administration.permissions import AdminPermission

CanView = AdminPermission.require("communications.view")
CanManage = AdminPermission.require("communications.manage")
