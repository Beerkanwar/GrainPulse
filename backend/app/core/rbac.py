from enum import Enum
from typing import Set, Dict, List

class RoleEnum(str, Enum):
    ADMIN = "Administrator"
    PLANT_HEAD = "Plant Head"
    PROCUREMENT = "Procurement Manager"
    STORES = "Stores Manager"
    QC = "QC Manager"
    PRODUCTION = "Production Supervisor"
    UTILITIES = "Utilities Operator"
    FINANCE = "Finance Manager"
    AUDITOR = "Auditor"

class PermissionEnum(str, Enum):
    # Analytics & Dashboards
    ANALYTICS_VIEW = "analytics:view"
    ANALYTICS_EXPORT = "analytics:export"

    # Masters
    MASTERS_VIEW = "masters:view"
    MASTERS_EDIT = "masters:edit"

    # Goods Receipts
    RECEIPTS_VIEW = "receipts:view"
    RECEIPTS_CREATE = "receipts:create"
    RECEIPTS_EDIT = "receipts:edit"
    RECEIPTS_SUBMIT = "receipts:submit"
    RECEIPTS_APPROVE_EXCEPTION = "receipts:approve_exception"

    # Quality
    QUALITY_VIEW = "quality:view"
    QUALITY_CREATE = "quality:create"
    QUALITY_APPROVE = "quality:approve"

    # Inventory
    INVENTORY_VIEW = "inventory:view"
    INVENTORY_POST_RECEIPT = "inventory:post_receipt"
    INVENTORY_RECORD_MOVEMENT = "inventory:record_movement"
    INVENTORY_APPROVE_ADJUSTMENT = "inventory:approve_adjustment"

    # Production
    PRODUCTION_VIEW = "production:view"
    PRODUCTION_CREATE = "production:create"
    PRODUCTION_EDIT = "production:edit"
    PRODUCTION_SUBMIT = "production:submit"
    PRODUCTION_APPROVE = "production:approve"

    # Utilities
    UTILITIES_VIEW = "utilities:view"
    UTILITIES_CREATE = "utilities:create"
    UTILITIES_APPROVE = "utilities:approve"

    # Costing & Policies
    COSTING_VIEW = "costing:view"
    COSTING_APPROVE_POLICY = "costing:approve_policy"
    PERIOD_LOCK = "period:lock"
    PERIOD_REOPEN = "period:reopen"

    # Imports
    IMPORTS_VIEW = "imports:view"
    IMPORTS_CREATE = "imports:create"
    IMPORTS_COMMIT = "imports:commit"

    # Audit
    AUDIT_VIEW = "audit:view"

    # Admin
    ADMIN_MANAGE_USERS = "admin:manage_users"

ROLE_PERMISSIONS: Dict[RoleEnum, Set[PermissionEnum]] = {
    RoleEnum.ADMIN: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.ANALYTICS_EXPORT,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.MASTERS_EDIT,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.RECEIPTS_CREATE,
        PermissionEnum.RECEIPTS_EDIT,
        PermissionEnum.RECEIPTS_SUBMIT,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.INVENTORY_RECORD_MOVEMENT,
        PermissionEnum.PRODUCTION_VIEW,
        PermissionEnum.PRODUCTION_CREATE,
        PermissionEnum.UTILITIES_VIEW,
        PermissionEnum.UTILITIES_CREATE,
        PermissionEnum.COSTING_VIEW,
        PermissionEnum.IMPORTS_VIEW,
        PermissionEnum.IMPORTS_CREATE,
        PermissionEnum.IMPORTS_COMMIT,
        PermissionEnum.AUDIT_VIEW,
        PermissionEnum.ADMIN_MANAGE_USERS,
        # Note: As per GP-02 rule 81, System Admin cannot approve their own cost-policy, period-lock or adjustment
    },
    RoleEnum.PLANT_HEAD: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.ANALYTICS_EXPORT,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.RECEIPTS_APPROVE_EXCEPTION,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.INVENTORY_APPROVE_ADJUSTMENT,
        PermissionEnum.PRODUCTION_VIEW,
        PermissionEnum.PRODUCTION_APPROVE,
        PermissionEnum.UTILITIES_VIEW,
        PermissionEnum.UTILITIES_APPROVE,
        PermissionEnum.COSTING_VIEW,
        PermissionEnum.IMPORTS_VIEW,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.FINANCE: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.ANALYTICS_EXPORT,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.PRODUCTION_VIEW,
        PermissionEnum.UTILITIES_VIEW,
        PermissionEnum.COSTING_VIEW,
        PermissionEnum.COSTING_APPROVE_POLICY,
        PermissionEnum.PERIOD_LOCK,
        PermissionEnum.PERIOD_REOPEN,
        PermissionEnum.IMPORTS_VIEW,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.PROCUREMENT: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.MASTERS_EDIT,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.RECEIPTS_CREATE,
        PermissionEnum.RECEIPTS_EDIT,
        PermissionEnum.RECEIPTS_SUBMIT,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.IMPORTS_VIEW,
        PermissionEnum.IMPORTS_CREATE,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.STORES: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.RECEIPTS_CREATE,
        PermissionEnum.RECEIPTS_EDIT,
        PermissionEnum.RECEIPTS_SUBMIT,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.INVENTORY_POST_RECEIPT,
        PermissionEnum.INVENTORY_RECORD_MOVEMENT,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.QC: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.QUALITY_CREATE,
        PermissionEnum.QUALITY_APPROVE,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.PRODUCTION: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.PRODUCTION_VIEW,
        PermissionEnum.PRODUCTION_CREATE,
        PermissionEnum.PRODUCTION_EDIT,
        PermissionEnum.PRODUCTION_SUBMIT,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.UTILITIES: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.UTILITIES_VIEW,
        PermissionEnum.UTILITIES_CREATE,
        PermissionEnum.AUDIT_VIEW,
    },
    RoleEnum.AUDITOR: {
        PermissionEnum.ANALYTICS_VIEW,
        PermissionEnum.ANALYTICS_EXPORT,
        PermissionEnum.MASTERS_VIEW,
        PermissionEnum.RECEIPTS_VIEW,
        PermissionEnum.QUALITY_VIEW,
        PermissionEnum.INVENTORY_VIEW,
        PermissionEnum.PRODUCTION_VIEW,
        PermissionEnum.UTILITIES_VIEW,
        PermissionEnum.COSTING_VIEW,
        PermissionEnum.AUDIT_VIEW,
    },
}

def has_permission(user_roles: List[str], required_permission: PermissionEnum) -> bool:
    for role_name in user_roles:
        try:
            role = RoleEnum(role_name)
            if required_permission in ROLE_PERMISSIONS.get(role, set()):
                return True
        except ValueError:
            continue
    return False

