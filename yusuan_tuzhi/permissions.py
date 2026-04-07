# yusuan_tuzhi/permissions.py
from rest_framework import permissions

class IsDeveloper(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.profile.role == 'developer'

class IsUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.profile.role == 'user'

class IsManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.profile.role == 'manager'

class IsOwnerOrReadOnly(permissions.BasePermission):
    """用于对象级权限：使用者只能操作自己的项目，管理者只能查看"""
    def has_object_permission(self, request, view, obj):
        if request.user.profile.role == 'developer':
            return True
        if request.user.profile.role == 'manager':
            return request.method in permissions.SAFE_METHODS
        if request.user.profile.role == 'user':
            # 检查 obj 是否属于当前用户的工作空间
            if hasattr(obj, 'workspace'):
                return obj.workspace.user == request.user
            elif hasattr(obj, 'project'):
                return obj.project.workspace.user == request.user
            else:
                return False
        return False