from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate, login
from .models import UserWorkspace, Project, BudgetFile, DrawingFile
from .serializers import ProjectSerializer
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework.parsers import MultiPartParser, FormParser

@method_decorator(csrf_exempt, name='dispatch')
class LoginView(APIView):
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if user:
            login(request, user)
            UserWorkspace.objects.get_or_create(user=user)
            return Response({'message': '登录成功', 'username': user.username})
        return Response({'error': '用户名或密码错误'}, status=status.HTTP_401_UNAUTHORIZED)

class ProjectListCreateView(APIView):
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=status.HTTP_401_UNAUTHORIZED)
        projects = request.user.workspace.projects.all()
        serializer = ProjectSerializer(projects, many=True)
        return Response(serializer.data)

    def post(self, request):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=status.HTTP_401_UNAUTHORIZED)
        name = request.data.get('name')
        if not name:
            return Response({'error': '项目名称不能为空'}, status=status.HTTP_400_BAD_REQUEST)
        project = Project.objects.create(workspace=request.user.workspace, name=name, description=request.data.get('description', ''))
        serializer = ProjectSerializer(project)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

class BudgetFileUploadView(APIView):
    parser_classes = (MultiPartParser, FormParser)
    def post(self, request, project_id):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=401)
        try:
            project = request.user.workspace.projects.get(id=project_id)
        except Project.DoesNotExist:
            return Response({'error': '项目不存在'}, status=404)
        file_type = request.data.get('file_type')
        if file_type not in ['distribution', 'source']:
            return Response({'error': 'file_type 必须为 distribution 或 source'}, status=400)
        budget_file = BudgetFile.objects.create(project=project, file_type=file_type, file=request.data['file'])
        return Response({'id': budget_file.id, 'file_type': budget_file.file_type, 'file_url': budget_file.file.url}, status=201)

class DrawingFileUploadView(APIView):
    parser_classes = (MultiPartParser, FormParser)
    def post(self, request, project_id):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=401)
        try:
            project = request.user.workspace.projects.get(id=project_id)
        except Project.DoesNotExist:
            return Response({'error': '项目不存在'}, status=404)
        drawing_file = DrawingFile.objects.create(project=project, file=request.data['file'])
        return Response({'id': drawing_file.id, 'file_url': drawing_file.file.url}, status=201)

class ProjectFilesView(APIView):
    def get(self, request, project_id):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=401)
        try:
            project = request.user.workspace.projects.get(id=project_id)
        except Project.DoesNotExist:
            return Response({'error': '项目不存在'}, status=404)
        budget_files = list(project.budget_files.values('id', 'file_type', 'file', 'uploaded_at'))
        for f in budget_files:
            f['file_name'] = f['file'].split('/')[-1]
        drawing_files = list(project.drawing_files.values('id', 'file', 'uploaded_at'))
        for f in drawing_files:
            f['file_name'] = f['file'].split('/')[-1]
        return Response({'budget_files': budget_files, 'drawing_files': drawing_files})

class ProjectCompareView(APIView):
    def post(self, request, project_id):
        if not request.user.is_authenticated:
            return Response({'error': '未登录'}, status=401)
        try:
            project = request.user.workspace.projects.get(id=project_id)
        except Project.DoesNotExist:
            return Response({'error': '项目不存在'}, status=404)
        # TODO: 集成真实比对服务
        # 临时返回模拟数据
        return Response({
            'report_url': '/media/dummy_report.xlsx',
            'differences': [
                {'name': '室内吸顶天线', 'budget_qty': 30, 'drawing_qty': 60, 'diff': 30, 'status': '图纸多'},
                {'name': '室内壁挂天线', 'budget_qty': 7, 'drawing_qty': 20, 'diff': 13, 'status': '图纸多'},
            ]
        })