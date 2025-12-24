from django.urls import path
from .views import (
    inventory_page, 
    delete_product, 
    edit_product, 
    adjust_stock, 
    audit_logs, 
    export_inventory_csv, 
    export_logs_csv,
    dashboard,
    add_preset,
    bulk_action,              # <--- NEW IMPORT
    download_low_stock_report # <--- NEW IMPORT
)
from .api_views import product_list

urlpatterns = [
    # ... existing paths ...
    path('', inventory_page, name='inventory'),
    path('dashboard/', dashboard, name='dashboard'),
    path('preset/<str:name>/', add_preset, name='add_preset'),
    path('delete/<int:pk>/', delete_product, name='delete_product'),
    path('edit/<int:pk>/', edit_product, name='edit_product'),
    path('adjust/<int:pk>/<str:action>/', adjust_stock, name='adjust_stock'),
    path('logs/', audit_logs, name='audit_logs'),
    path('export/inventory/', export_inventory_csv, name='export_inventory'),
    path('export/logs/', export_logs_csv, name='export_logs'),
    path('api/products/', product_list, name='api-products'),

    # --- NEW POWER FEATURES ---
    path('bulk/', bulk_action, name='bulk_action'),
    path('report/low-stock/', download_low_stock_report, name='low_stock_report'),
]