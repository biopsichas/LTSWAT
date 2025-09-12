import os
import settings
from sqlalchemy import create_engine
import numpy as np;
import pandas as pnd;
import geopandas as gpnd

from shapely.geometry.polygon import Polygon
from shapely.geometry.multipolygon import MultiPolygon

import csv
from io import StringIO

def pg_engine(databseName="postgres",PGDBhost="localhost",PGPort=5432):
	#from sqlalchemy import create_engine
	return create_engine(r"postgresql+psycopg2://postgres:@{2}:{1}/{0}".format(databseName,PGPort,PGDBhost))

def OGR_pgdataset(databseName="postgres",PGDBhost="localhost",PGPort=5432, user="postgres"):
	return r"PG: dbname={0} host={2} port={1} user={3}}".format(databseName,PGPort,PGDBhost,user)

def getSchemaString(shcemaName=None):
	return "" if shcemaName is None else '"{0}".'.format(shcemaName)

def executeSQL(SQLText,engine=None):
	if engine is None:
		eng = settings.pg_engine()
	else:
		eng = engine
	with eng.connect() as con:
		rs = con.execute(SQLText)
		print('execute status:', str(rs))
	if engine is None:
		eng=None

def create_Schema(schema_name,engine=None):
	executeSQL(f"CREATE SCHEMA IF NOT EXISTS {schema_name};", engine)

# geoDataFrame(geopandas) to postresql
def gdf_to_postgis(gdf, schema, tablename,engine=None):
	if engine is None:
		conn = settings.pg_engine()
	create_Schema(schema, conn)
	gdf.to_postgis(tablename, conn, schema=schema, if_exists='replace')
	if engine is None:
		del conn
	
#DataFrame(pandas) to postresql
def df_to_postgre(df, schema, tablename,engine=None):
	eng = settings.pg_engine() if engine is None else engine
	create_Schema(schema, eng)
	if df.shape[0]<10:
		df.to_sql(tablename, eng, schema=schema, if_exists='replace')
	else:
		#https://stackoverflow.com/questions/23103962/how-to-write-dataframe-to-postgres-table
		df.head(0).to_sql(tablename, eng, schema=schema, if_exists='replace',index=False) #drops old table and creates new empty table
		conn = eng.raw_connection()
		cur = conn.cursor()
		output = StringIO()
		df.to_csv(output, sep='\t', header=False, index=False, na_rep='')
		output.seek(0)
		contents = output.getvalue()
		#cur.copy_from(output, f'{schema}.{tablename}', null="") # null values become ''
		cur.copy_expert(f"COPY {schema}.{tablename} FROM STDIN WITH CSV DELIMITER E'\\t' QUOTE E'\\b' NULL AS ''", output)
		conn.commit()
	if engine is None:
		del eng

def copyDataFromGeoSource(schemaName,tableName,source,source_layer=None,geometryType=None):
	from osgeo import ogr, gdal
	gdal.UseExceptions()
	connString = settings.OGR_pgdataset()
	layers = []
	create_Schema(schemaName)
	if source_layer is not None: layers.append(source_layer)
	_options = gdal.VectorTranslateOptions(
		format='PostgreSQL', #'GPKG' 'KML' "OpenFileGDB" 'PostgreSQL'
		#SQLStatement=f'select * from Union',
		SQLDialect='OGRSQL',
		geometryType=geometryType,
		layerName=tableName.lower(),
		layers=layers,
		layerCreationOptions=[
			f'SCHEMA={schemaName}','GEOMETRY_NAME=shape','OVERWRITE=YES']
	)
	src_ds = source
	dest_ds = gdal.OpenEx(connString, gdal.OF_VECTOR)
	res = gdal.VectorTranslate(dest_ds, src_ds, options=_options)
	del src_ds, dest_ds, res

def copyData2Database(schemaName,tableName,source,source_layer=None,geometryType=None):
	def readWriteGopandas(source,source_layer,schemaName,tableName, driver=None):
		gdf = gpnd.read_file(source,driver=driver,layer=source_layer)
		gdf.columns = [s.lower() for s in gdf.columns]
		if gdf.geometry is not None and gdf.geometry.name is not None:
			gdf.rename({gdf.geometry.name:'shape'}, axis=1, inplace=True)
			gdf.set_geometry('shape', inplace=True)
			if np.any([type(feature) == MultiPolygon for feature in gdf.geometry]):
				gdf['shape'] = [MultiPolygon([feature]) if type(feature) == Polygon else feature for feature in gdf.geometry]
		if gdf.geometry.crs is None:
			df = pnd.DataFrame(gdf.drop(columns='shape'))
			df_to_postgre(df, schemaName, tableName,engine=None)
		else:
			gdf_to_postgis(gdf,schemaName,tableName)
	sourceType = os.path.splitext(source)[1].lower()
	if sourceType=='.gdb':
		if source_layer is None: source_layer = tableName
		try:
			copyDataFromGeoSource(schemaName,tableName,source,source_layer,geometryType=geometryType)
		except:
			readWriteGopandas(source,source_layer,schemaName,tableName,driver='FileGDB')
	elif sourceType=='.geojson':
		try:
			copyDataFromGeoSource(schemaName,tableName,source,geometryType=geometryType)
		except:
			readWriteGopandas(source,source_layer,schemaName,tableName)
	elif sourceType=='.shp':
		#geometryType='MultiLineString'
		try:
			copyDataFromGeoSource(schemaName,tableName, source, geometryType=geometryType)
		except:
			readWriteGopandas(source,source_layer,schemaName,tableName)
	elif (sourceType=='.txt') or (sourceType=='.csv'):
		df = pnd.read_csv(source,sep="\t")
		df.columns = [s.lower() for s in df.columns]
		df_to_postgre(df, schemaName, tableName,engine=None)
	elif (sourceType=='.xls') or (sourceType=='.xlsx'):
		df = pnd.read_excel(source, sheet_name = source_layer)
		df.columns = [s.lower() for s in df.columns]
		df_to_postgre(df, schemaName, tableName,engine=None)
	elif sourceType=='.gpkg':
		if source_layer is None: source_layer = tableName
		try:
			copyDataFromGeoSource(schemaName,tableName,source,source_layer,geometryType=geometryType)
		except:
			readWriteGopandas(source,source_layer,schemaName,tableName)

def getTableNameFromTuple(nameTuple):
	return '"{0}".{1}'.format(nameTuple[0],nameTuple[1])

def getCompleteTableName(tblName):
	if isinstance(tblName,tuple):
		return getTableNameFromTuple(tblName)
	else:
		return 'public.{0}'.format(tblName)

def DropTableSQL(tableName,shcemaName=None):
	if isinstance(tableName,tuple):
		return "DROP TABLE IF EXISTS {0};".format(getTableNameFromTuple(tableName))
	else:
		return "DROP TABLE IF EXISTS {schema}{table};".format(table=tableName, schema=getSchemaString(shcemaName))

def DropTable(tableName,shcemaName=None,engine=None):
	sqltxt = ""
	if isinstance(tableName,tuple) and shcemaName is None:
		sqltxt = DropTableSQL(tableName[0],tableName[1])
	else:
		sqltxt = DropTableSQL(tableName,shcemaName)
	executeSQL(sqltxt,engine)

def get_table_fields(table, engine=None):
	eng = settings.pg_engine() if engine is None else engine
	res=""
	conn = eng.raw_connection()
	try:
		cur = conn.cursor()
		cur.execute('select * from {0} where false'.format(getCompleteTableName(table)));
		cur.fetchall()
		if cur.description is not None:
			res =[col.name for col in cur.description]
	finally:
		conn.commit()
		cur.close()
	if engine is None:
		del eng
	return res

def table_drop_columns(table,columns,engine=None):
	if (columns is not None) and (len(columns)>0):
		sql_str = "ALTER TABLE {0} ".format(getCompleteTableName(table));
		sql_str = sql_str+ ",".join("DROP COLUMN {0}".format(cn) for cn in columns) +";"
		executeSQL(sql_str,engine)

def table_leave_columns(table,leave_columns,engine=None):
	eng = settings.pg_engine() if engine is None else engine
	tfields = get_table_fields(table,eng)
	tfields = [f for f in tfields if f not in leave_columns]
	table_drop_columns(table,tfields,eng)
	if engine is None:
		del eng

def table_rename_columns(in_table, rename_dist, engine=None):
	#rename_dist = {old_name1:new_name1,old_name2:new_name2, ...}
	eng = settings.pg_engine() if engine is None else engine
	table_name = getCompleteTableName(in_table)
	for old_name, new_name in rename_dist.items():
		sql_str = f"ALTER TABLE {table_name} RENAME COLUMN {old_name} TO {new_name};"
		executeSQL(sql_str,eng)
	if engine is None:
		del eng

def table_join(in_table, in_field,out_table, join_table, join_field, join_type="FULL OUTER JOIN", engine=None):
	#INNER JOIN
	#FULL (OUTER) JOIN
	#Inner join
	eng = settings.pg_engine() if engine is None else engine
	DropTable(out_table[1],out_table[0],engine=eng)
	in_table_cn = getCompleteTableName(in_table)
	out_table_cn = getCompleteTableName(out_table)
	join_table_cn = getCompleteTableName(join_table)
	in_f = get_table_fields(in_table,eng)
	j_f = get_table_fields(join_table,eng)
	in_fs = set(in_f)
	j_f =[(f, f in in_fs) for f in j_f]
	sql_str = "CREATE TABLE {0} AS ".format(out_table_cn)
	sql_str = sql_str + "SELECT " +",".join([
		",".join(["tbl1.{0} as {0}".format(f) for f in in_f]),
		",".join(["tbl2.{0} as {1}{0}".format(f,"_j" if isInIfs else "") for f,isInIfs in j_f])
		])
	sql_str = sql_str + " FROM {0} as tbl1 ".format(in_table_cn)
	sql_str = sql_str + join_type
	sql_str = sql_str + " {0} as tbl2 ".format(join_table_cn)
	sql_str=sql_str+"on tbl1.{0}=tbl2.{1};".format(in_field,join_field)
	executeSQL(sql_str,eng)
	if engine is None:
		del eng

def table_statistics(in_table, out_table, statistics_fields=None, case_field=None, engine=None):
	#
	#statistics_fields = [("fieldName","SUM"])] => returns column SUM_fieldName
	#case_field = [] list of columns name
	#
	eng = settings.pg_engine() if engine is None else engine
	in_table_cn = getCompleteTableName(in_table)
	out_table_cn = getCompleteTableName(out_table)
	DropTable(out_table[1], out_table[0], engine)
	sql_str = "CREATE TABLE {0} AS ".format(out_table_cn)
	sql_str = sql_str + "select "
	sfl = []
	if case_field is not None :
		sfl.append(",".join(case_field))
	sfl.append(",".join([
		"{2}({0}) as {1}_{2}".format( f[0] if f[1].lower!="count" else "*",f[0],f[1]) for f in statistics_fields
		]))
	sql_str = sql_str + ",".join(sfl)
	sql_str = sql_str + " from {in_table_cn}".format(in_table_cn=in_table_cn)
	if case_field is not None:
		sql_str = sql_str + " group by {0}".format(",".join(case_field))
	sql_str=sql_str+";"
	executeSQL(sql_str,eng)
	if engine is None:
		del eng

def getMaxValueSQL(columnName,tableName,shcemaName=None):
	return 'SELECT max({field}) FROM {sch}{tbl};'.format(
				sch=getSchemaString(shcemaName),
				tbl=tableName,
				field=columnName)

def getMaxValue(columnName,tableName,shcemaName=None,engine=None):
	max_val = None
	sqltxt = getMaxValueSQL(columnName,tableName,shcemaName)
	if engine is None:
		eng = settings.pg_engine()
	else:
		eng = engine
	with eng.connect() as con:
		rs = con.execute(sqltxt)
		for r in rs:
			max_val = r[0]
			break
	if engine is None:
		eng=None
	return max_val

def convertCoordSystemSQL(geomColumnName,tableName,toSRID,geomType="MultiPolygon",shcemaName=None):
	return """ALTER TABLE {sch}{TBL}
	ALTER COLUMN shape TYPE geometry({geomType}, {toSRID}) 
	USING ST_Transform({geomCol}, {toSRID});""".format(
		sch=getSchemaString(shcemaName),TBL=tableName,geomCol=geomColumnName,toSRID=toSRID,geomType=geomType)

def convertCoordSystem(geomColumnName,tableName,toSRID,geomType="MULTIPOLYGON",shcemaName=None,engine=None):
	SQLtxt = convertCoordSystemSQL(geomColumnName,tableName,toSRID,geomType,shcemaName)
	executeSQL(SQLtxt,engine)

def readWholeTable(tablename, engine=None,geomColumn=None):
	tn = getCompleteTableName(tablename)
	sql=f"select * from {tn}"
	return readSqlAsTable(sql, engine, geomColumn)

def readSqlAsTable(SQLtxt,engine=None,geomColumn=None):
	if engine is None:
		eng = settings.pg_engine()
	else:
		eng = engine
	if geomColumn is not None:
		res=gpnd.read_postgis(SQLtxt, eng, geom_col=geomColumn) #,crs='EPSG:3346')
	else:
		res = pnd.read_sql(SQLtxt, eng, index_col=None, coerce_float=True, params=None, parse_dates=None, columns=None, chunksize=None)
		#pnd.read_sql_table(table_name, con, schema=None, index_col=None, coerce_float=True, parse_dates=None, columns=None, chunksize=None)
	if engine is None:
		eng=None
	return res

def createShapeTableWithLookup4Rasterization(result_raster_lookupTBL, result_shape_TBL,raster_ID_Field,
			lookupTBL_schema, lookupTBL, lookupTBL_JoinField, id_Field,
			shapeTBL_schema, shapeTBL, shapeTBL_JoinField, geom_col="shape",res_geom_col="shape",toSRID=None,engine=None):
	gomertry = '"{shapeTBL_schema}".{shapeTBL}.{geom_col}'
	if toSRID is not None:
		gomertry = 'ST_Transform({GCOL}, {SRID})'.format(SRID=toSRID,GCOL=gomertry)
	gomertry = gomertry+ " as {res_geom_col}"
	SQL="""
	DROP TABLE IF EXISTS {result_shape_TBL};
	DROP TABLE IF EXISTS "{shapeTBL_schema}".{result_raster_lookupTBL};
	WITH
		table0 as (
			SELECT DISTINCT {id_Field} FROM "{lookupTBL_schema}".{lookupTBL}
		)
	SELECT {id_Field}, (ROW_NUMBER() OVER(ORDER BY {id_Field})) as {raster_ID_Field} 
		INTO "{shapeTBL_schema}".{result_raster_lookupTBL}
		FROM table0 ORDER BY {id_Field};

	WITH
		jtable AS (
			SELECT "{lookupTBL_schema}".{lookupTBL}.{id_Field},
			"""		#"{shapeTBL_schema}".{shapeTBL}.{geom_col} as {res_geom_col}
	SQL=SQL+ gomertry +"""
	FROM "{shapeTBL_schema}".{shapeTBL} 
			LEFT OUTER JOIN "{lookupTBL_schema}".{lookupTBL} 
				ON ("{shapeTBL_schema}".{shapeTBL}.{shapeTBL_JoinField} = "{lookupTBL_schema}".{lookupTBL}.{lookupTBL_JoinField})
		)
	SELECT "{shapeTBL_schema}".{result_raster_lookupTBL}.{raster_ID_Field}, jtable.{id_Field}, jtable.{res_geom_col} 
		INTO {result_shape_TBL}
		from jtable
		LEFT OUTER JOIN "{shapeTBL_schema}".{result_raster_lookupTBL} ON (jtable.{id_Field} = "{shapeTBL_schema}".{result_raster_lookupTBL}.{id_Field});
	"""
	sqltxt= SQL.format(
			result_raster_lookupTBL=result_raster_lookupTBL, 
			result_shape_TBL=result_shape_TBL,raster_ID_Field=raster_ID_Field,
			lookupTBL_schema=lookupTBL_schema, lookupTBL=lookupTBL, 
			lookupTBL_JoinField=lookupTBL_JoinField, id_Field=id_Field,
			shapeTBL_schema=shapeTBL_schema, shapeTBL=shapeTBL, shapeTBL_JoinField=shapeTBL_JoinField, 
			geom_col=geom_col,
			res_geom_col=res_geom_col
			)
	executeSQL(sqltxt,engine)

def createShapeTable4Rasterization(result_raster_lookupTBL, result_shape_TBL,raster_ID_Field,
			id_Field,
			shapeTBL_schema, shapeTBL, geom_col="shape",res_geom_col="shape",toSRID=None,engine=None):
	gomertry = '"{shapeTBL_schema}".{shapeTBL}.{geom_col}'
	if toSRID is not None:
		gomertry = 'ST_Transform({GCOL}, {SRID})'.format(SRID=toSRID,GCOL=gomertry)
	gomertry = gomertry+ " as {res_geom_col}"
	SQL="""
	DROP TABLE IF EXISTS {result_shape_TBL};
	DROP TABLE IF EXISTS "{shapeTBL_schema}".{result_raster_lookupTBL};
	WITH
		table0 as (
			SELECT DISTINCT {id_Field} FROM "{shapeTBL_schema}".{shapeTBL}
		)
	SELECT {id_Field}, (ROW_NUMBER() OVER(ORDER BY {id_Field})) as {raster_ID_Field} 
		INTO "{shapeTBL_schema}".{result_raster_lookupTBL}
		FROM table0 ORDER BY {id_Field};

	SELECT "{shapeTBL_schema}".{result_raster_lookupTBL}.{raster_ID_Field}, 
		"{shapeTBL_schema}".{shapeTBL}.{id_Field}, 
		"""
		#"{shapeTBL_schema}".{shapeTBL}.{geom_col} as res_geom_col
	SQL=SQL+ gomertry +"""
		INTO {result_shape_TBL}
		from "{shapeTBL_schema}".{shapeTBL}
		LEFT OUTER JOIN "{shapeTBL_schema}".{result_raster_lookupTBL} 
			ON ("{shapeTBL_schema}".{shapeTBL}.{id_Field} = "{shapeTBL_schema}".{result_raster_lookupTBL}.{id_Field});
	"""
	sqltxt= SQL.format(
			result_raster_lookupTBL=result_raster_lookupTBL, 
			result_shape_TBL=result_shape_TBL,raster_ID_Field=raster_ID_Field,
			id_Field=id_Field,
			shapeTBL_schema=shapeTBL_schema, shapeTBL=shapeTBL,
			geom_col=geom_col,
			res_geom_col=res_geom_col
			)
	executeSQL(sqltxt,engine)

def createShapeTable4RasterizationSelect(result_raster_lookupTBL, result_shape_TBL,raster_ID_Field,
			id_Field,selectSQLtxt,engine=None):
	SQL="""
	DROP TABLE IF EXISTS {result_shape_TBL};
	DROP TABLE IF EXISTS {result_raster_lookupTBL};

	CREATE TABLE {result_shape_TBL} as {selectSQL};
	ALTER TABLE {result_shape_TBL} DROP COLUMN IF EXISTS {raster_ID_Field};
	ALTER TABLE {result_shape_TBL} ADD COLUMN {raster_ID_Field} integer;

	WITH
		table0 as ({selectSQL}),
		table1 as ( SELECT DISTINCT {id_Field} FROM table0)
	SELECT {id_Field}, (ROW_NUMBER() OVER(ORDER BY {id_Field})) as {raster_ID_Field} 
		INTO {result_raster_lookupTBL}
		FROM table1 ORDER BY {id_Field};

	UPDATE {result_shape_TBL} SET {raster_ID_Field} = {result_raster_lookupTBL}.{raster_ID_Field} 
	FROM {result_raster_lookupTBL} 
	WHERE {result_shape_TBL}.{id_Field} = {result_raster_lookupTBL}.{id_Field};
	"""
	sqltxt= SQL.format(
			result_raster_lookupTBL=getCompleteTableName(result_raster_lookupTBL),
			result_shape_TBL=getCompleteTableName(result_shape_TBL),
			raster_ID_Field=raster_ID_Field,
			id_Field=id_Field,
			selectSQL=selectSQLtxt)
	#print(sqltxt)
	executeSQL(sqltxt,engine)


def PandasDataFrameToDB(dataFrame,engine,tableName,schema="public"):
	# TODO: test procedure
	if engine is None:
		eng = settings.pg_engine()
	else:
		eng = engine
	dataFrame.to_sql("{0}".format(tableName),con=eng,schema='{0}'.format(schema),index=False,if_exists='replace',method=psql_insert_copy)
	#method = "multi"
	if engine is None:
		eng=None

def psql_insert_copy(table, conn, keys, data_iter):
	"""
	Execute SQL statement inserting data
	https://pandas.pydata.org/pandas-docs/stable/user_guide/io.html#io-sql-method
	Parameters
	----------
	table : pandas.io.sql.SQLTable
	conn : sqlalchemy.engine.Engine or sqlalchemy.engine.Connection
	keys : list of str
		Column names
	data_iter : Iterable that iterates the values to be inserted
	"""
	# gets a DBAPI connection that can provide a cursor
	dbapi_conn = conn.connection
	with dbapi_conn.cursor() as cur:
		s_buf = StringIO()
		writer = csv.writer(s_buf)
		writer.writerows(data_iter)
		s_buf.seek(0)
		columns = ', '.join('"{}"'.format(k) for k in keys)
		if table.schema:
			table_name = '{}.{}'.format(table.schema, table.name)
		else:
			table_name = table.name

		sql = 'COPY {} ({}) FROM STDIN WITH CSV'.format(
			table_name, columns)
		cur.copy_expert(sql=sql, file=s_buf)