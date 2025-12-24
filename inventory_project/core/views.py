import csv
import datetime
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, F
from .models import Product, AuditLog
import qrcode
from io import BytesIO
from django.urls import reverse
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

# --- CONFIG: PRESET LIST ---
PRESET_ITEMS = [
    {'name': 'Apple',  'default_price': 1.50, 'desc': 'Fresh Batch (Red)'},
    {'name': 'Banana', 'default_price': 0.80, 'desc': 'Imported'},
    {'name': 'Orange', 'default_price': 1.20, 'desc': 'Citrus Grade A'},
    {'name': 'Grapes', 'default_price': 2.50, 'desc': 'Seedless'},
    {'name': 'Mango',  'default_price': 3.00, 'desc': 'Seasonal'},
    {'name': 'Potato', 'default_price': 0.50, 'desc': 'Russet Bulk'},
    {'name': 'Tomato', 'default_price': 1.00, 'desc': 'Vine Ripened'},
    {'name': 'Onion',  'default_price': 0.60, 'desc': 'Yellow Mesh Bag'},
    {'name': 'Carrot', 'default_price': 0.90, 'desc': 'Organic'},
]

# --- HELPER: Save action to database ---
def log_action(user, action, details):
    # Ensure details don't exceed max length of DB column
    if len(details) > 300:
        details = details[:297] + "..."
    AuditLog.objects.create(user=user, action=action, details=details)

# 1. Main Inventory Page
@login_required
def inventory_page(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        quantity = request.POST.get('quantity')
        price = request.POST.get('price')
        description = request.POST.get('description', '')
        
        Product.objects.create(name=name, quantity=quantity, price=price, description=description)
        log_action(request.user, "CREATED", f"Manual entry: {name}")
        messages.success(request, f"SUCCESS: NEW ASSET '{name}' REGISTERED.")
        return redirect('inventory')

    query = request.GET.get('q')
    if query:
        product_list = Product.objects.filter(name__icontains=query).order_by('-id')
    else:
        product_list = Product.objects.all().order_by('-id')

    paginator = Paginator(product_list, 10)
    page_number = request.GET.get('page')
    products = paginator.get_page(page_number)

    total_value = product_list.aggregate(total=Sum(F('quantity') * F('price')))['total'] or 0.00

    return render(request, 'core/inventory.html', {
        'products': products, 
        'query': query,
        'total_value': total_value,
        'presets': PRESET_ITEMS 
    })

# 2. Add Preset
@login_required
def add_preset(request, name):
    preset_data = next((item for item in PRESET_ITEMS if item['name'] == name), None)
    
    if preset_data:
        product, created = Product.objects.get_or_create(
            name=name,
            defaults={
                'quantity': 0, 
                'price': preset_data['default_price'],
                'description': preset_data.get('desc', '')
            } 
        )
        
        if created:
            log_action(request.user, "CREATED", f"Quick Load: {name}")
            messages.success(request, f"ASSET INITIALIZED: '{name}'. PLEASE SET QUANTITY.")
        else:
            messages.info(request, f"ASSET '{name}' FOUND. OPENING EDITOR.")
        
        return redirect('edit_product', pk=product.id)
    return redirect('inventory')

# 3. Delete Product
@login_required
def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        name = product.name
        product.delete()
        log_action(request.user, "DELETED", f"Deleted asset: {name}")
        messages.error(request, f"WARNING: ASSET '{name}' HAS BEEN TERMINATED.")
    return redirect('inventory')

# 4. Edit Product
@login_required
def edit_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        old_qty = product.quantity
        product.name = request.POST.get('name')
        product.quantity = int(request.POST.get('quantity'))
        product.price = request.POST.get('price')
        product.description = request.POST.get('description')
        product.save()
        
        log_action(request.user, "EDITED", f"Modified {product.name}")
        messages.success(request, f"UPDATE COMPLETE: '{product.name}' SAVED.")
        return redirect('inventory')
        
    return render(request, 'core/edit.html', {'product': product})

# 5. Rapid Buttons
@login_required
def adjust_stock(request, pk, action):
    product = get_object_or_404(Product, pk=pk)
    
    if action == 'plus':
        product.quantity += 1
        log_msg = f"RAPID (+): {product.name}"
        msg_type = messages.success
    elif action == 'minus' and product.quantity > 0:
        product.quantity -= 1
        log_msg = f"RAPID (-): {product.name}"
        msg_type = messages.warning
    else:
        return redirect('inventory')

    product.save()
    log_action(request.user, "RESTOCK", log_msg)
    msg_type(request, f"STOCK ADJUSTMENT: {product.name} ({action.upper()})")
    return redirect('inventory')

# 6. Audit Logs
@login_required
def audit_logs(request):
    sort_by = request.GET.get('sort', '-timestamp')
    valid_sorts = {
        'timestamp': 'timestamp', '-timestamp': '-timestamp',
        'user': 'user__username', '-user': '-user__username',
        'action': 'action', '-action': '-action',
        'details': 'details', '-details': '-details',
    }
    if sort_by not in valid_sorts:
        sort_by = '-timestamp'
    
    logs = AuditLog.objects.all().order_by(valid_sorts[sort_by])
    return render(request, 'core/logs.html', {'logs': logs, 'current_sort': sort_by})

# 7. CSV Exports
@login_required
def export_inventory_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="inventory_report.csv"'
    writer = csv.writer(response)
    writer.writerow(['ID', 'NAME', 'DESCRIPTION', 'QUANTITY', 'UNIT_PRICE', 'TOTAL_VALUE']) 
    for product in Product.objects.all():
        writer.writerow([product.id, product.name, product.description, product.quantity, product.price, product.total_value])
    return response

@login_required
def export_logs_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="audit_logs.csv"'
    writer = csv.writer(response)
    writer.writerow(['TIMESTAMP', 'USER', 'ACTION', 'DETAILS']) 
    for log in AuditLog.objects.all().order_by('-timestamp'):
        writer.writerow([log.timestamp, log.user.username, log.action, log.details])
    return response

# 8. Dashboard
@login_required
def dashboard(request):
    total_products = Product.objects.count()
    total_value = Product.objects.aggregate(total=Sum(F('quantity') * F('price')))['total'] or 0
    low_stock_count = Product.objects.filter(quantity__lt=5).count()
    
    top_products = Product.objects.annotate(val=F('quantity') * F('price')).order_by('-val')[:5]
    product_names = [p.name for p in top_products]
    product_values = [float(p.val) for p in top_products]

    return render(request, 'core/dashboard.html', {
        'total_products': total_products,
        'total_value': total_value,
        'low_stock_count': low_stock_count,
        'product_names': product_names,
        'product_values': product_values,
    })

# 9. QR Code Generator
@login_required
def generate_qr(request, pk):
    product = get_object_or_404(Product, pk=pk)
    edit_url = request.build_absolute_uri(reverse('edit_product', args=[pk]))
    
    qr_img = qrcode.make(edit_url)
    buffer = BytesIO()
    qr_img.save(buffer, format="PNG")
    buffer.seek(0)
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'filename="label_{product.name}.pdf"'
    
    p = canvas.Canvas(response)
    p.setLineWidth(2)
    p.rect(50, 600, 200, 200)
    p.setFont("Courier-Bold", 14)
    p.drawString(60, 780, f"ASSET: {product.name.upper()}")
    image = ImageReader(buffer)
    p.drawImage(image, 75, 630, 150, 150)
    p.setFont("Courier", 10)
    p.drawString(60, 615, f"ID: #{product.id} | VAL: ${product.price}")
    p.showPage()
    p.save()
    return response

# 10. Bulk Actions (UPDATED)
@login_required
def bulk_action(request):
    if request.method == 'POST':
        selected_ids = request.POST.getlist('selected_items')
        action_type = request.POST.get('action_type')

        if not selected_ids:
            messages.error(request, "NO ASSETS SELECTED.")
            return redirect('inventory')

        # --- UPDATED DELETE LOGIC ---
        if action_type == 'delete':
            # 1. Fetch products first to get names
            products_to_delete = Product.objects.filter(id__in=selected_ids)
            
            # 2. Create list of names (e.g. ['Apple', 'Banana'])
            deleted_names = list(products_to_delete.values_list('name', flat=True))
            name_str = ", ".join(deleted_names)
            
            # 3. Perform Delete
            count = products_to_delete.delete()
            
            # 4. Log specific details
            log_action(request.user, "BULK DELETE", f"Terminated: {name_str}")
            messages.success(request, f"BULK TERMINATED: {count[0]} ITEMS.")
            
        elif action_type == 'restock':
            for product in Product.objects.filter(id__in=selected_ids):
                product.quantity += 10
                product.save()
            log_action(request.user, "BULK RESTOCK", f"Added +10 qty to {len(selected_ids)} items.")
            messages.success(request, f"BULK RESTOCK (+10) APPLIED TO {len(selected_ids)} ITEMS.")

    return redirect('inventory')

# 11. Low Stock Report
@login_required
def download_low_stock_report(request):
    critical_items = Product.objects.filter(quantity__lt=5)
    
    lines = []
    lines.append(">> SYSTEM CRITICAL STOCK REPORT")
    lines.append(f">> GENERATED: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f">> OPERATOR: {request.user.username.upper()}")
    lines.append("-" * 50)
    
    if not critical_items:
        lines.append("[ SYSTEM STATUS: NOMINAL. NO CRITICAL ALERTS. ]")
    else:
        lines.append(f"WARNING: {critical_items.count()} ITEMS REQUIRE IMMEDIATE ATTENTION.\n")
        for item in critical_items:
            lines.append(f"[ID: {item.id}] {item.name.upper()}")
            lines.append(f"    NOTE:        {item.description}")
            lines.append(f"    CURRENT QTY: {item.quantity}")
            lines.append(f"    UNIT COST:   ${item.price}")
            lines.append("-" * 30)
            
    response = HttpResponse("\n".join(lines), content_type='text/plain')
    response['Content-Disposition'] = 'attachment; filename="critical_stock_report.txt"'
    log_action(request.user, "REPORT", "Downloaded Critical Stock Report")
    return response