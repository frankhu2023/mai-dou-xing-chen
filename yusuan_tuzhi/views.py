from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate, login
from .models import UserWorkspace, Project, BudgetFile, DrawingFile
from .serializers import ProjectSerializer
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework.parsers import MultiPartParser, FormParser
from .permissions import IsDeveloper, IsUser, IsManager, IsOwnerOrReadOnly
from rest_framework.permissions import IsAuthenticated
from .serializers import UserRoleSerializer
from rest_framework.permissions import IsAuthenticated
from .permissions import IsManager  # 需要之前定义的权限类
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth.models import User
from .models import UserProfile
from .serializers import UserRoleSerializer
import zipfile
import tempfile
import shutil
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
        if request.user.profile.role == 'developer':
            projects = Project.objects.all()
        elif request.user.profile.role == 'manager':
            projects = Project.objects.all()
        else:  # user
            projects = request.user.workspace.projects.all()
        serializer = ProjectSerializer(projects, many=True)
        return Response(serializer.data)

    def post(self, request):
        if request.user.profile.role not in ['developer', 'user']:
            return Response({'error': '无权限创建项目'}, status=403)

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

class UserRoleListView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def get(self, request):
        users = User.objects.all()
        serializer = UserRoleSerializer(users, many=True)
        return Response(serializer.data)

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email')
        role = request.data.get('role', 'user')
        if not username or not password:
            return Response({'error': '用户名和密码必填'}, status=400)
        if User.objects.filter(username=username).exists():
            return Response({'error': '用户名已存在'}, status=400)
        user = User.objects.create_user(username=username, password=password, email=email)
        UserProfile.objects.create(user=user, role=role)
        serializer = UserRoleSerializer(user)
        return Response(serializer.data, status=201)

class RoleListView(APIView):
    permission_classes = [IsAuthenticated, IsManager]  # 仅管理者可访问

    def get(self, request):
        # 角色列表（可从数据库读取，这里先硬编码）
        roles = [
            {"name": "开发者", "description": "创建/编辑能力", "user_count": 3},
            {"name": "使用者", "description": "调用能力/启动流程", "user_count": 12},
            {"name": "管理者", "description": "全平台管理", "user_count": 2},
        ]
        return Response(roles)

class UserCreateView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email')
        role = request.data.get('role', 'user')  # 默认使用者

        if not username or not password:
            return Response({'error': '用户名和密码必填'}, status=400)
        if User.objects.filter(username=username).exists():
            return Response({'error': '用户名已存在'}, status=400)
        if role not in ['developer', 'user', 'manager']:
            return Response({'error': '角色无效'}, status=400)

        user = User.objects.create_user(username=username, password=password, email=email)
        UserProfile.objects.create(user=user, role=role)
        serializer = UserRoleSerializer(user)
        return Response(serializer.data, status=201)

class BatchUploadView(APIView):
    parser_classes = (MultiPartParser, FormParser)
    permission_classes = [IsAuthenticated]

    def post(self, request):
        zip_file = request.FILES.get('zip_file')
        if not zip_file:
            return Response({'error': '请上传 zip 文件'}, status=400)

        workspace = request.user.workspace
        results = {'success': [], 'failed': []}

        with tempfile.TemporaryDirectory() as tmpdir:
            # 解压 zip
            with zipfile.ZipFile(zip_file, 'r') as zf:
                zf.extractall(tmpdir)

            # 遍历一级子目录
            for item in os.listdir(tmpdir):
                item_path = os.path.join(tmpdir, item)
                if not os.path.isdir(item_path):
                    continue  # 跳过文件

                # 查找预算 Excel 和图纸 DXF
                budget_files = [f for f in os.listdir(item_path) if f.endswith('.xlsx')]
                drawing_files = [f for f in os.listdir(item_path) if f.endswith('.dxf')]

                if not budget_files or not drawing_files:
                    results['failed'].append({'name': item, 'reason': '缺少预算或图纸文件'})
                    continue

                # 创建项目
                project = Project.objects.create(
                    workspace=workspace,
                    name=item,
                    description='批量导入'
                )

                # 处理预算文件（取第一个）
                for bf in budget_files:
                    with open(os.path.join(item_path, bf), 'rb') as f:
                        budget_file = BudgetFile.objects.create(
                            project=project,
                            file_type='distribution',  # 可改进：根据文件名判断分布/信源
                            file=SimpleUploadedFile(bf, f.read())
                        )
                # 处理图纸文件
                for df in drawing_files:
                    with open(os.path.join(item_path, df), 'rb') as f:
                        drawing_file = DrawingFile.objects.create(
                            project=project,
                            file=SimpleUploadedFile(df, f.read())
                        )

                results['success'].append(item)

        return Response(results)

class FileDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, project_id, file_id, file_type):
        try:
            project = request.user.workspace.projects.get(id=project_id)
        except Project.DoesNotExist:
            return Response({'error': '项目不存在'}, status=404)

        if file_type == 'budget':
            try:
                file_obj = BudgetFile.objects.get(id=file_id, project=project)
            except BudgetFile.DoesNotExist:
                return Response({'error': '文件不存在'}, status=404)
        elif file_type == 'drawing':
            try:
                file_obj = DrawingFile.objects.get(id=file_id, project=project)
            except DrawingFile.DoesNotExist:
                return Response({'error': '文件不存在'}, status=404)
        else:
            return Response({'error': '文件类型错误'}, status=400)

        # 删除物理文件
        if file_obj.file:
            file_obj.file.delete()
        file_obj.delete()
        return Response({'message': '删除成功'})