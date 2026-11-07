import pytest
from app.core.rbac import RoleEnum, PermissionEnum, has_permission, ROLE_PERMISSIONS

def test_tc016_stores_user_cannot_lock_period():
    """TC-016: Stores Manager cannot lock reporting period (requires Finance Manager)"""
    stores_roles = [RoleEnum.STORES.value]
    assert has_permission(stores_roles, PermissionEnum.PERIOD_LOCK) is False
    assert has_permission(stores_roles, PermissionEnum.COSTING_APPROVE_POLICY) is False

def test_finance_manager_permissions():
    """Finance Manager has cost policy approval and period lock permissions"""
    fin_roles = [RoleEnum.FINANCE.value]
    assert has_permission(fin_roles, PermissionEnum.PERIOD_LOCK) is True
    assert has_permission(fin_roles, PermissionEnum.PERIOD_REOPEN) is True
    assert has_permission(fin_roles, PermissionEnum.COSTING_APPROVE_POLICY) is True

def test_qc_manager_permissions():
    """QC Manager can approve QC and record test results, but cannot lock periods"""
    qc_roles = [RoleEnum.QC.value]
    assert has_permission(qc_roles, PermissionEnum.QUALITY_APPROVE) is True
    assert has_permission(qc_roles, PermissionEnum.QUALITY_CREATE) is True
    assert has_permission(qc_roles, PermissionEnum.PERIOD_LOCK) is False

def test_plant_head_permissions():
    """Plant Head can approve production runs and stock adjustments"""
    ph_roles = [RoleEnum.PLANT_HEAD.value]
    assert has_permission(ph_roles, PermissionEnum.PRODUCTION_APPROVE) is True
    assert has_permission(ph_roles, PermissionEnum.INVENTORY_APPROVE_ADJUSTMENT) is True

def test_admin_cannot_silently_approve_own_cost_policy():
    """GP-02 Rule 81: Admin cannot approve their own cost-policy or period-lock by default"""
    admin_roles = [RoleEnum.ADMIN.value]
    assert has_permission(admin_roles, PermissionEnum.COSTING_APPROVE_POLICY) is False
    assert has_permission(admin_roles, PermissionEnum.PERIOD_LOCK) is False

