# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.contrib.gis.db import models
  
from django.contrib.gis.db import models as gis_models



class Administrativevillage(models.Model):
    ogc_fid = models.AutoField(primary_key=True)
    objectid_1 = models.DecimalField(max_digits=11, decimal_places=0, blank=True, null=True)
    objectid = models.DecimalField(max_digits=11, decimal_places=0, blank=True, null=True)
    id = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    type = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    subtype = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    name = models.CharField(max_length=254, blank=True, null=True)
    comment = models.CharField(max_length=254, blank=True, null=True)
    province = models.CharField(max_length=254, blank=True, null=True)
    city = models.CharField(max_length=254, blank=True, null=True)
    county = models.CharField(max_length=254, blank=True, null=True)
    town = models.CharField(max_length=254, blank=True, null=True)
    cqhdm = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    xzqhdm = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    qxqhdm = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_leng = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    wkb_geometry = models.MultiPolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'administrativevillage'


class AttachFunctionArea(models.Model):
    ogc_fid = models.AutoField(primary_key=True)
    scene_id = models.CharField(max_length=254, blank=True, null=True)
    id_old = models.CharField(max_length=200, blank=True, null=True)
    gis_typ = models.CharField(max_length=254, blank=True, null=True)
    province = models.CharField(max_length=254, blank=True, null=True)
    city = models.CharField(max_length=254, blank=True, null=True)
    county = models.CharField(max_length=254, blank=True, null=True)
    town = models.CharField(max_length=254, blank=True, null=True)
    xzqhdm = models.CharField(max_length=12, blank=True, null=True)
    scene_name = models.CharField(max_length=254, blank=True, null=True)
    longitude = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    latitude = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    catelevel1 = models.CharField(max_length=254, blank=True, null=True)
    catelevel2 = models.CharField(max_length=254, blank=True, null=True)
    catelevel3 = models.CharField(max_length=254, blank=True, null=True)
    gradea = models.CharField(max_length=254, blank=True, null=True)
    gradeb = models.CharField(max_length=254, blank=True, null=True)
    topictagsa = models.CharField(max_length=254, blank=True, null=True)
    topictagsb = models.CharField(max_length=254, blank=True, null=True)
    topictagsc = models.CharField(max_length=254, blank=True, null=True)
    build_cnt = models.CharField(max_length=254, blank=True, null=True)
    scene_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    road_len = models.CharField(max_length=200, blank=True, null=True)
    road_wid = models.CharField(max_length=200, blank=True, null=True)
    备注 = models.CharField(max_length=200, blank=True, null=True)
    wkb_geometry = models.MultiPolygonField(srid=4326, blank=True, null=True)
    build_id_involved = models.CharField(blank=True, null=True, db_comment='所涉楼宇id（逗号隔开）')
    build_name_involved = models.CharField(blank=True, null=True, db_comment='所涉楼宇名称（逗号隔开）')
    flag = models.CharField(max_length=32, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'attach_function_area'


class AuthGroup(models.Model):
    name = models.CharField(unique=True, max_length=150)

    class Meta:
        managed = False
        db_table = 'auth_group'


class AuthGroupPermissions(models.Model):
    id = models.BigAutoField(primary_key=True)
    group = models.ForeignKey(AuthGroup, models.DO_NOTHING)
    permission = models.ForeignKey('AuthPermission', models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'auth_group_permissions'
        unique_together = (('group', 'permission'),)


class AuthPermission(models.Model):
    name = models.CharField(max_length=255)
    content_type = models.ForeignKey('DjangoContentType', models.DO_NOTHING)
    codename = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'auth_permission'
        unique_together = (('content_type', 'codename'),)


class AuthUser(models.Model):
    password = models.CharField(max_length=128)
    last_login = models.DateTimeField(blank=True, null=True)
    is_superuser = models.BooleanField()
    username = models.CharField(unique=True, max_length=150)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.CharField(max_length=254)
    is_staff = models.BooleanField()
    is_active = models.BooleanField()
    date_joined = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'auth_user'


class AuthUserGroups(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(AuthUser, models.DO_NOTHING)
    group = models.ForeignKey(AuthGroup, models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'auth_user_groups'
        unique_together = (('user', 'group'),)


class AuthUserUserPermissions(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(AuthUser, models.DO_NOTHING)
    permission = models.ForeignKey(AuthPermission, models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'auth_user_user_permissions'
        unique_together = (('user', 'permission'),)


from django.contrib.gis.db import models as gis_models

from django.contrib.gis.db import models as gis_models

class CellMeasurements(models.Model):
    # 所有字段与数据库 gis.cell_measurements_new 保持一致
    cell_id = models.CharField(max_length=50)
    cell_type = models.CharField(max_length=10)
    mnc = models.SmallIntegerField()
    enb_id = models.IntegerField()
    lon = models.FloatField(blank=True, null=True)
    lat = models.FloatField(blank=True, null=True)
    pci = models.IntegerField(blank=True, null=True)
    tac = models.IntegerField(blank=True, null=True)
    earfcn = models.IntegerField(blank=True, null=True)
    rsrp_greater_than_40 = models.IntegerField(blank=True, null=True)
    rsrp_40 = models.IntegerField(blank=True, null=True)
    rsrp_39 = models.IntegerField(blank=True, null=True)
    rsrp_38 = models.IntegerField(blank=True, null=True)
    rsrp_37 = models.IntegerField(blank=True, null=True)
    rsrp_36 = models.IntegerField(blank=True, null=True)
    rsrp_35 = models.IntegerField(blank=True, null=True)
    rsrp_34 = models.IntegerField(blank=True, null=True)
    rsrp_33 = models.IntegerField(blank=True, null=True)
    rsrp_32 = models.IntegerField(blank=True, null=True)
    rsrp_31 = models.IntegerField(blank=True, null=True)
    rsrp_30 = models.IntegerField(blank=True, null=True)
    rsrp_29 = models.IntegerField(blank=True, null=True)
    rsrp_28 = models.IntegerField(blank=True, null=True)
    rsrp_27 = models.IntegerField(blank=True, null=True)
    rsrp_26 = models.IntegerField(blank=True, null=True)
    rsrp_25 = models.IntegerField(blank=True, null=True)
    rsrp_24 = models.IntegerField(blank=True, null=True)
    rsrp_23 = models.IntegerField(blank=True, null=True)
    rsrp_22 = models.IntegerField(blank=True, null=True)
    rsrp_21 = models.IntegerField(blank=True, null=True)
    rsrp_20 = models.IntegerField(blank=True, null=True)
    rsrp_less_than_20 = models.IntegerField(blank=True, null=True)
    num_poor_quality = models.IntegerField(blank=True, null=True)
    num_all = models.IntegerField(blank=True, null=True)
    rsrp_avg = models.FloatField(blank=True, null=True)
    sinr_avg = models.FloatField(blank=True, null=True)
    city_id = models.IntegerField(blank=True, null=True)   # 关键修改：原 city_code 改为 city_id
    pt_month = models.IntegerField()
    geom = gis_models.PointField(srid=4326, blank=True, null=True)
    qufen_id = models.CharField(max_length=255, blank=True, null=True, verbose_name='区县面ID')
    is_shared = models.BooleanField(default=False, verbose_name='是否共享（同enb_id,cell_id,band同时存在电信和联通）')
    is_effective_shared = models.BooleanField(default=False, db_column='is_effective_shared')
    # 注意：db_column 确保映射到数据库中的实际列名

    class Meta:
        db_table = 'gis"."cell_measurements_new'  # 指向实际表名（分区主表）
        managed = False  # Django 不管理表结构

    def __str__(self):
        return f"{self.cell_id} - {self.pt_month}"

class DataFileImportLog(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    )
    file_name = models.CharField(max_length=255)
    file_path = models.TextField()
    file_size_bytes = models.BigIntegerField(blank=True, null=True)
    city_code = models.CharField(max_length=10, blank=True, null=True)
    pt_month = models.IntegerField(blank=True, null=True)
    record_count = models.IntegerField(blank=True, null=True)
    field_names = models.TextField(blank=True, help_text="逗号分隔的字段名")
    import_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    imported_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'gis.data_file_import_log'
        managed = False
        indexes = [
            models.Index(fields=['pt_month']),
            models.Index(fields=['city_code']),
            models.Index(fields=['import_status']),
        ]

    def __str__(self):
        return f"{self.file_name} ({self.import_status})"


class Citystate(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    dsqhdm = models.TextField(blank=True, null=True)
    sqhdm = models.TextField(blank=True, null=True)
    shape_leng = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    wkb_geometry = models.PolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'citystate'


class Concentration(models.Model):
    # 使用 ogc_fid 作为主键（根据之前修正，字段名应为 ogc_fid，但原文件中为 gc_fid，我们修正为 ogc_fid）
    ogc_fid = models.AutoField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    geom = models.MultiPolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'concentration'


class Countyseat(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'countyseat'


class Districtcounty(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    qxqhdm = models.TextField(blank=True, null=True)
    sqhdm = models.TextField(blank=True, null=True)
    dsqhdm = models.TextField(blank=True, null=True)
    shape_leng = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    wkb_geometry = models.MultiPolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'districtcounty'


class DjangoAdminLog(models.Model):
    action_time = models.DateTimeField()
    object_id = models.TextField(blank=True, null=True)
    object_repr = models.CharField(max_length=200)
    action_flag = models.SmallIntegerField()
    change_message = models.TextField()
    content_type = models.ForeignKey('DjangoContentType', models.DO_NOTHING, blank=True, null=True)
    user = models.ForeignKey(AuthUser, models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'django_admin_log'


class DjangoContentType(models.Model):
    app_label = models.CharField(max_length=100)
    model = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'django_content_type'
        unique_together = (('app_label', 'model'),)


class DjangoMigrations(models.Model):
    id = models.BigAutoField(primary_key=True)
    app = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    applied = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'django_migrations'


class DjangoSession(models.Model):
    session_key = models.CharField(primary_key=True, max_length=40)
    session_data = models.TextField()
    expire_date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'django_session'


class Generalurban(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'generalurban'


class GisCity(models.Model):
    id = models.TextField(primary_key=True)  # 设为主键
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    shape_leng = models.FloatField(blank=True, null=True)
    shape_area = models.FloatField(blank=True, null=True)
    wkb_geometry = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis"."gis_qufen'  # 注意 schema 引用


class GisQufen(models.Model):
    id = models.TextField(primary_key=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    county = models.TextField(blank=True, null=True)   # 区县公司名称
    shape_leng = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    wkb_geometry = models.MultiPolygonField(srid=4326, blank=True, null=True)
    地市 = models.CharField(max_length=255, blank=True, null=True)
    区县 = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis_qufen'

    def __str__(self):
        return self.county or self.id


class GisTopographicMapContour(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    land_id = models.TextField(blank=True, null=True)
    gis_type = models.TextField(blank=True, null=True)
    dem_value = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    landform = models.TextField(blank=True, null=True)
    land_len = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    wkb_geometry = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis_topographic_map_contour'


class GisTopographicMapHills(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    land_id = models.TextField(blank=True, null=True)
    gis_type = models.TextField(blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    landform = models.TextField(blank=True, null=True)
    land_area = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    land_len = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis_topographic_map_hills'


class GisTopographicMapMountain(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    land_id = models.TextField(blank=True, null=True)
    gis_type = models.TextField(blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    landform = models.TextField(blank=True, null=True)
    land_area = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    land_len = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis_topographic_map_mountain'


class GisTopographicMapPlain(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    land_id = models.TextField(blank=True, null=True)
    gis_type = models.TextField(blank=True, null=True)
    province = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    landform = models.TextField(blank=True, null=True)
    land_area = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    land_len = models.DecimalField(max_digits=65535, decimal_places=65535, blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis_topographic_map_plain'


class Mainurban(models.Model):
    id = models.TextField(primary_key=True)  # 设为主键
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'mainurban'


class Microteaching(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    city_id = models.TextField(blank=True, null=True)
    city_name = models.TextField(blank=True, null=True)
    county_id = models.TextField(blank=True, null=True)
    county_name = models.TextField(blank=True, null=True)
    grid_code = models.TextField(blank=True, null=True)
    grid_name = models.TextField(blank=True, null=True)
    mini_grid_code = models.TextField(blank=True, null=True)
    mini_grid_name = models.TextField(blank=True, null=True)
    stat_month = models.TextField(blank=True, null=True)
    stat_date = models.TextField(blank=True, null=True)
    wkb_geometry = models.GeometryField(srid=4326, blank=True, null=True)
    type = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'microteaching'


class MountainRural(models.Model):
    id = models.TextField(primary_key=True)  # 设为主键
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'mountain_rural'


class PlainRural(models.Model):
    id = models.TextField(primary_key=True)  # 设为主键
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'plain_rural'


class Province(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField(blank=True, null=True)
    sqhdm = models.TextField(blank=True, null=True)
    shape_leng = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    wkb_geometry = models.PolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'province'


class Villagestown(models.Model):
    id = models.TextField(primary_key=True)  # 设为主键
    name = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    area_type = models.TextField(blank=True, null=True)
    reamrk = models.TextField(blank=True, null=True)
    geom = models.GeometryField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'villagestown'


class Villagetownship(models.Model):
    ogc_fid = models.AutoField(primary_key=True)
    objectid = models.DecimalField(max_digits=11, decimal_places=0, blank=True, null=True)
    id = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    type = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    subtype = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    name = models.CharField(max_length=254, blank=True, null=True)
    comment = models.CharField(max_length=254, blank=True, null=True)
    province = models.CharField(max_length=254, blank=True, null=True)
    city = models.CharField(max_length=254, blank=True, null=True)
    county = models.CharField(max_length=254, blank=True, null=True)
    xzqhdm = models.CharField(max_length=12, blank=True, null=True)
    qxqhdm = models.CharField(max_length=12, blank=True, null=True)
    shape_leng = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    shape_area = models.DecimalField(max_digits=31, decimal_places=15, blank=True, null=True)
    wkb_geometry = models.MultiPolygonField(srid=4326, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'villagetownship'


class Wholeprovincegrid(models.Model):
    id = models.AutoField(primary_key=True)  # 添加自增主键
    city_id = models.TextField(blank=True, null=True)
    city_name = models.TextField(blank=True, null=True)
    county_id = models.TextField(blank=True, null=True)
    county_name = models.TextField(blank=True, null=True)
    grid_code = models.TextField(blank=True, null=True)
    grid_name = models.TextField(blank=True, null=True)
    stat_month = models.TextField(blank=True, null=True)
    stat_date = models.TextField(blank=True, null=True)
    wkb_geometry = models.GeometryField(srid=4326, blank=True, null=True)
    type = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wholeprovincegrid'

class DataFileImportLog(models.Model):
    file_name = models.CharField(max_length=255)
    file_path = models.TextField()
    file_size_bytes = models.BigIntegerField(blank=True, null=True)
    city_code = models.CharField(max_length=10, blank=True, null=True)
    pt_month = models.IntegerField(blank=True, null=True)
    record_count = models.IntegerField(blank=True, null=True)
    field_names = models.TextField(blank=True, null=True)
    import_status = models.CharField(max_length=20, default='pending')
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    imported_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gis"."data_file_import_log'

class CityRegionMapping(models.Model):
    """
    城市区域映射表
    将 cell_measurements 的 city_id 转换为业务管理区域，处理特殊行政区划。
    """
    LEVEL_CHOICES = (
        ('city', '地市'),
        ('county', '区县'),
    )
    city_code = models.CharField(max_length=6, unique=True, verbose_name='6位行政区划代码')
    city_name = models.CharField(max_length=50, verbose_name='展示名称')
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, verbose_name='级别')
    parent_code = models.CharField(max_length=6, blank=True, null=True, verbose_name='上级地市代码')
    gis_qufen_county = models.CharField(max_length=50, blank=True, null=True, verbose_name='对应 gis_qufen 区县名称')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'gis"."city_region_mapping'   # 放在 gis schema 下
        verbose_name = '城市区域映射'
        verbose_name_plural = '城市区域映射'

    def __str__(self):
        return f"{self.city_name} ({self.city_code}) - {self.get_level_display()}"

class RegionStats(models.Model):
    """
    区域月度聚合统计表（预计算）
    按省/市/县、月份、网络制式分别存储聚合指标。
    """
    LEVEL_CHOICES = (
        ('province', '省'),
        ('city', '市'),
        ('county', '县'),
    )
    NETWORK_CHOICES = (
        ('4G', '4G'),
        ('5G', '5G'),
        ('unknown', '未知'),   # 处理非4/5的cell_type
    )
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, verbose_name='层级')
    region_code = models.CharField(max_length=50, verbose_name='区域代码')  # 省级420000，市级city_id，县级qufen_id
    region_name = models.CharField(max_length=100, verbose_name='区域名称')
    pt_month = models.CharField(max_length=6, verbose_name='统计月份')
    network_type = models.CharField(max_length=10, choices=NETWORK_CHOICES, verbose_name='网络制式')

    # 运营商统计（含未知运营商）
    operator_stats = models.JSONField(default=dict, verbose_name='运营商统计')
    # 格式：{"0": {"cell_count":..., "sample_count":..., "avg_rsrp":..., "avg_sinr":..., "poor_ratio":...},
    #       "1": {...}, "11": {...}, "other": {...}}

    # 频段统计（待你提供映射表后启用，目前全部计入unknown）
    frequency_stats = models.JSONField(default=dict, verbose_name='频段统计')
    # 格式：{"low": {"cell_count":...}, "mid":..., "high":..., "unknown":...}

    # 质量等级统计（基于配置的阈值）
    quality_stats = models.JSONField(default=dict, verbose_name='质量等级统计')
    # 格式：{"good": {"cell_count":...}, "normal":..., "medium":..., "poor":...}

    # 总体指标
    total_cells = models.IntegerField(default=0, verbose_name='小区总数')
    total_samples = models.BigIntegerField(default=0, verbose_name='采样点总数')
    avg_rsrp = models.FloatField(null=True, blank=True, verbose_name='平均RSRP')
    avg_sinr = models.FloatField(null=True, blank=True, verbose_name='平均SINR')
    poor_ratio = models.FloatField(null=True, blank=True, verbose_name='弱覆盖比例')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    share_stats = models.JSONField(default=dict, verbose_name='电联共享统计')

    class Meta:
        db_table = 'gis"."region_stats'
        unique_together = ('level', 'region_code', 'pt_month', 'network_type')
        indexes = [
            models.Index(fields=['level', 'region_code', 'pt_month', 'network_type']),
        ]

    def __str__(self):
        return f"{self.get_level_display()}-{self.region_name}-{self.pt_month}-{self.network_type}"

class FrequencyBandMapping(models.Model):
    """
    频段映射表，将 earfcn 和 cell_type 映射到频段名称及高中低频分类。
    用于报表中的频段分布展示，并支持通过 Admin 管理。
    """
    earfcn = models.IntegerField(verbose_name='频点')
    cell_type = models.CharField(max_length=10, verbose_name='网络制式', help_text='如 "4" 或 "5"')
    band_name = models.CharField(max_length=50, verbose_name='频段名称', help_text='例如 "900M", "2100M"')
    frequency_range = models.CharField(
        max_length=10,
        choices=[
            ('low', '低频'),
            ('mid', '中频'),
            ('high', '高频'),
            ('unknown', '未知')
        ],
        default='unknown',
        verbose_name='高中低频分类'
    )

    class Meta:
        db_table = 'gis"."frequency_band_mapping'  # 放在 gis schema 下
        unique_together = ('earfcn', 'cell_type')   # 同一频点和制式唯一
        verbose_name = '频段映射'
        verbose_name_plural = '频段映射'

    def __str__(self):
        return f"{self.earfcn} ({self.cell_type}) -> {self.band_name} ({self.get_frequency_range_display()})"


class CellMeasurementsWithBand(models.Model):
    """映射到视图 gis.cell_measurements_with_band，包含 band_name 字段"""
    cell_id = models.CharField(max_length=50)
    cell_type = models.CharField(max_length=10)
    mnc = models.SmallIntegerField()
    enb_id = models.IntegerField()
    # ... 其他字段 ...
    pt_month = models.IntegerField()
    qufen_id = models.CharField(max_length=255, blank=True, null=True)
    band_name = models.CharField(max_length=50, blank=True, null=True)  # 关键字段
    geom = gis_models.PointField(srid=4326, blank=True, null=True)
    # 仅包含必要字段，避免重复定义

    class Meta:
        managed = False
        db_table = 'gis"."cell_measurements_with_band'  # 视图名