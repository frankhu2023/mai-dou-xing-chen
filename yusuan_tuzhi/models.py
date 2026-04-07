from django.db import models
from django.contrib.auth.models import User

class UserWorkspace(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='workspace')
    created_at = models.DateTimeField(auto_now_add=True)

class Project(models.Model):
    workspace = models.ForeignKey(UserWorkspace, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class BudgetFile(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='budget_files')
    file_type = models.CharField(max_length=20, choices=[('distribution', '分布预算'), ('source', '信源预算')])
    file = models.FileField(upload_to='budget/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

class DrawingFile(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='drawing_files')
    file = models.FileField(upload_to='drawing/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('developer', '开发者'),
        ('user', '使用者'),
        ('manager', '管理者'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    # 其他扩展字段

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"
        