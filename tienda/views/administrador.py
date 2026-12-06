"""Vistas del administrador: panel de ventas y archivos privados."""
from collections import OrderedDict
from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.utils import timezone

from ..models import Cancion, Pedido


@staff_member_required
def archivo_privado_admin(request, nombre):
    """
    Deja que el admin escuche la canción completa que subió. Si la ruta trae
    '..' para salir de la carpeta, Django la rechaza.
    """
    almacenamiento = Cancion._meta.get_field('archivo').storage
    if not almacenamiento.exists(nombre):
        raise Http404('Archivo no encontrado')
    return FileResponse(almacenamiento.open(nombre, 'rb'))


@staff_member_required
def panel_ventas(request):
    """Panel de ventas: cifras, ventas de 6 meses, top 5 y últimos pedidos."""
    pagados = Pedido.objects.filter(estado=Pedido.Estado.PAGADO)

    indicadores = {
        'ingresos': pagados.aggregate(total=Sum('total'))['total'] or 0,
        'pedidos': pagados.count(),
        'clientes': User.objects.filter(is_staff=False).count(),
        'canciones': Cancion.objects.disponibles().count(),
        # lo que se ha descontado con cupones
        'descuentos': pagados.aggregate(total=Sum('descuento'))['total'] or 0,
    }

    # Ventas por mes. Lo agrupo en Python porque el MySQL de Laragon no
    # tiene las tablas de zona horaria y en SQL fallaba.
    hoy = timezone.localdate()
    meses = OrderedDict()
    anio, mes = hoy.year, hoy.month
    for _ in range(6):
        meses[(anio, mes)] = 0
        anio, mes = (anio, mes - 1) if mes > 1 else (anio - 1, 12)
    meses = OrderedDict(reversed(list(meses.items())))   # del más viejo al más nuevo

    desde = timezone.now() - timedelta(days=186)
    for fecha, total in pagados.filter(fecha_pedido__gte=desde).values_list('fecha_pedido', 'total'):
        local = timezone.localtime(fecha)
        clave = (local.year, local.month)
        if clave in meses:
            meses[clave] += total

    nombres_mes = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
    maximo = max(meses.values()) or 1     # para no dividir entre 0
    ventas_por_mes = [
        {
            'etiqueta': f'{nombres_mes[m - 1]} {a}',
            'total': total,
            'porcentaje': int(total * 100 / maximo),   # alto de la barra
        }
        for (a, m), total in meses.items()
    ]

    top_canciones = (
        Cancion.objects
        .annotate(
            num_ventas=Count('ventas', filter=Q(ventas__pedido__estado=Pedido.Estado.PAGADO)),
            ingresos=Sum('ventas__precio_unitario', filter=Q(ventas__pedido__estado=Pedido.Estado.PAGADO)),
        )
        .filter(num_ventas__gt=0)
        .order_by('-num_ventas', 'titulo')[:5]
    )

    ultimos = pagados.select_related('usuario').annotate(num_canciones=Count('detalles'))[:10]

    return render(request, 'tienda/panel_ventas.html', {
        'indicadores': indicadores,
        'ventas_por_mes': ventas_por_mes,
        'top_canciones': top_canciones,
        'ultimos': ultimos,
    })
