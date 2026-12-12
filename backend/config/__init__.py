import pymysql

# Allow PyMySQL to act as a drop-in replacement for mysqlclient on all platforms.
pymysql.install_as_MySQLdb()
# Satisfy Django's minimum mysqlclient version check when using PyMySQL.
pymysql.version_info = (2, 2, 1, "final", 0)
