"""
Uso PyMySQL para conectarme a MySQL porque mysqlclient es difícil de
instalar en Windows. Con esto Django lo usa como si fuera MySQLdb.
"""
import pymysql

pymysql.install_as_MySQLdb()
