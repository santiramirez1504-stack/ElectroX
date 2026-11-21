"""
Paquete de configuración del proyecto ElectroX.

Django, por defecto, se conecta a MySQL con la librería 'mysqlclient'
(módulo MySQLdb), que en Windows es difícil de instalar. En su lugar
usamos PyMySQL (100 % Python) y le decimos que se haga pasar por
MySQLdb. Esto se ejecuta antes que cualquier otra cosa del proyecto.
"""
import pymysql

pymysql.install_as_MySQLdb()
