from rest_framework import serializers
from .models import Project
from rest_framework import serializers
from .models import Project, BudgetFile, DrawingFile
from django.contrib.auth.models import User
from .models import UserProfile

class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ['id', 'name', 'description', 'created_at']

class BudgetFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetFile
        fields = ['id', 'file_type', 'file', 'uploaded_at']

class DrawingFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = DrawingFile
        fields = ['id', 'file', 'uploaded_at']

class UserRoleSerializer(serializers.ModelSerializer):
    role = serializers.CharField(source='profile.role')
    username = serializers.CharField()
    email = serializers.EmailField()
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'role']

