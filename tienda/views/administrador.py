"""
=====================================================================
 Vistas del ADMINISTRADOR: panel de ventas y archivos privados
=====================================================================
@staff_member_required envía al login del admin a quien no sea administrador.
"""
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
    Permite al ADMINISTRADOR escuchar un archivo privado (canción completa)
    desde el formulario del admin, para revisar lo que subió.

    'nombre' es la ruta dentro de la carpeta privada (canciones/x.wav).
    El almacenamiento rechaza rutas con '..' que intenten salir de la
    carpeta (SuspiciousFileOperation), así que no se puede leer otro
    archivo del servidor.
    """
    almacenamiento = Cancion._meta.get_field('archivo').storage
    if not almacenamiento.exists(nombre):
        raise Http404('Archivo no encontrado')
    return FileResponse(almacenamiento.open(nombre, 'rb'))


@staff_member_required
def panel_ventas(request):
    """
    Resumen del negocio para el administrador:
      - Indicadores: ingresos, pedidos pagados, clientes, canciones a la venta.
      - Ventas de los últimos 6 meses (para la gráfica de barras).
      - Las 5 canciones más vendidas.
      - Los últimos 10 pedidos pagados.

    @staff_member_required envía al login del admin a quien no sea administrador.
    """
    pagados = Pedido.objects.filter(estado=Pedido.Estado.PAGADO)

    indicadores = {
        'ingresos': pagados.aggregate(total=Sum('total'))['total'] or 0,
        'pedidos': pagados.count(),
        'clientes': User.objects.filter(is_staff=False).count(),
        'canciones': Cancion.objects.disponibles().count(),
        # Total regalado con cupones en pedidos pagados
        'descuentos': pagados.aggregate(total=Sum('descuento'))['total'] or 0,
    }

    # --- Ventas por mes (últimos 6 meses) ---
    # Se agrupa en Python (y no en SQL) para no depender de las tablas de
    # zonas horarias de MySQL, que Laragon no trae instaladas.
    hoy = timezone.localdate()
    meses = OrderedDict()
    anio, mes = hoy.year, hoy.month
    for _ in range(6):
        meses[(anio, mes)] = 0
        anio, mes = (anio, mes - 1) if mes > 1 else (anio - 1, 12)
    meses = OrderedDict(reversed(list(meses.items())))   # Del más antiguo al más reciente

    desde = timezone.now() - timedelta(days=186)
    for fecha, total in pagados.filter(fecha_pedido__gte=desde).values_list('fecha_pedido', 'total'):
        local = timezone.localtime(fecha)
        clave = (local.year, local.month)
        if clave in meses:
            meses[clave] += total

    nombres_mes = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
    maximo = max(meses.values()) or 1     # Evita dividir entre cero si no hay ventas
    ventas_por_mes = [
        {
            'etiqueta': f'{nombres_mes[m - 1]} {a}',
            'total': total,
            'porcentaje': int(total * 100 / maximo),   # Alto de la barra en la gráfica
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
