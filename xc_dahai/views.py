from django.shortcuts import render

def dashboard(request):
    return render(request, 'xc_dahai/dashboard.html')

def capability_market(request):
    return render(request, 'xc_dahai/capability_market.html')

def flow_designer(request):
    return render(request, 'xc_dahai/flow_designer.html')

def data_catalog(request):
    return render(request, 'xc_dahai/data_catalog.html')

def role_center(request):
    return render(request, 'xc_dahai/role_center.html')