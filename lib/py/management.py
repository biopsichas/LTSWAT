# -*- coding: utf-8 -*-
"""
Created on Tue May 06 18:10:35 2014

@author: Juris
"""
import os,sys
import copy
import settings
import catchments
import PG_helper
import GDAL_helper
import pandas as pd
from osgeo import ogr, osr,gdal

def prepareCountiesraster():
	"""
	function prepares counties raster in the same extent as globalhru raster
	"""
	Co = settings.Counties
	
	DataFileName = getattr(settings.Counties,"DataFile",None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {Co.TableShapes}")
		PG_helper.copyData2Database(Co.TableShapes[0],Co.TableShapes[1],DataFileName[0],DataFileName[1])

	shapeTable=Co.TABLENAME_SHAPES4RASTER
	raster_ID_field=Co.FIELDNAME_RASTER_ID
	print("Preparing counties raster from {0}".format(Co.TableShapes))
	engine = settings.pg_engine()
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=Co.TABLENAME_RASTER_ID_LOOKUP,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=Co.IDField,
		shapeTBL_schema=Co.TableShapes[0],#settings.LandUse.TableShapes[0], 
		shapeTBL=Co.TableShapes[1],#settings.LandUse.TableShapes[1], 
		geom_col="shape",res_geom_col="shape",engine=engine)
	print("Landuse to SWAT:swatCodeIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(settings.slopeClassRaster, 
												settings.Counties.raster,
												shapeDS, shapeTable, raster_ID_field,
												constValue=0,noDataValue=0)
	PG_helper.DropTable(shapeTable,engine=engine)
	print("Counties raster {0} prepared".format(settings.Counties.raster))

def prepareCountiesByHRUs():
	Co = settings.Counties
	print("Preparing counties by HRUs")
	shapeTable=Co.TABLENAME_SHAPES4RASTER
	raster_ID_field=Co.FIELDNAME_RASTER_ID
	engine = settings.pg_engine()
	#IdCount = 1 + PG_helper.getMaxValue(raster_ID_field,Co.TABLENAME_RASTER_ID_LOOKUP,shcemaName=Co.TableShapes[0],engine)
	#GDAL_helper.copy2GTiffRaster(settings.globalHRUraster,settings.Counties.HRUraster,
	#							 dtype=gdal.GDT_Int32,dest_EPSG=3346,initVal=0,NoDataVal=0)
	#def calcIdx(**namedArrays):
	#	return namedArrays["a"]*IdCount+namedArrays["b"]
	#GDAL_helper.rasterCalc(settings.Counties.HRUraster,calcIdx,{"a":settings.globalHRUraster,"b":settings.Counties.raster})
	
	countD = PG_helper.getMaxValue(raster_ID_field,Co.TABLENAME_RASTER_ID_LOOKUP,Co.TableShapes[0],engine)+1
	print("Max value of raster_ID_field is {0}".format(countD))
	#countZ = PG_helper.getMaxValue(raster_ID_field,settings.HRUslopeTable[1],settings.HRUslopeTable[0],engine)+1
	stat = GDAL_helper.tabulateArea_2SparseMatrix(settings.globalHRUraster,settings.Counties.raster,countD)
	stat.rename(columns={"zone": "hru_id", "data": raster_ID_field},inplace=True)
	print("Table is prepared. Saving to db...")
	PG_helper.df_to_postgre(stat, Co.countiesHRUArea[0],Co.countiesHRUArea[1],engine)
	engine=None
	print("Counties HRU areas {0} prepared".format(settings.Counties.countiesHRUArea))

def landuseGroupsByCounties():
	"""
	function calculates amount of land by group in each county
	"""
	print("Preparing landuse groups")
	#Co = settings.Counties
	#shapeTable=Co.TABLENAME_SHAPES4RASTER
	#raster_ID_field=Co.FIELDNAME_RASTER_ID
	#engine = settings.pg_engine()
	#lufv = settings.LANDUSEFileVars
	#shapeTable=lufv["TABLENAME_RASTER_SWAT_ID_SHAPES"]
	#raster_ID_field=lufv["FIELDNAME_RASTER_ID"]
	#Fert.PLANTLUCLASSES
	#PG_helper.createShapeTableWithLookup4Rasterization(
	#	result_raster_lookupTBL=lufv["TABLENAME_RASTER_SWAT_ID_LOOKUP"],
	#	result_shape_TBL=shapeTable,
	#	raster_ID_Field=raster_ID_field,
	#	lookupTBL_schema=LUremaptable[0],#settings.LandUse.LUvsSWATTable[0], 
	#	lookupTBL=LUremaptable[1],#settings.LandUse.LUvsSWATTable[1], 
	#	lookupTBL_JoinField=lufv["FIELDNAME_LANDUSENAME_RM"],
	#	id_Field=lufv["FIELDNAME_SWATLUNAME"],
	#	shapeTBL_schema=LUfc[0],#settings.LandUse.TableShapes[0], 
	#	shapeTBL=LUfc[1],#settings.LandUse.TableShapes[1], 
	#	shapeTBL_JoinField=lufv["FIELDNAME_LANDUSENAME_LU"],
	#	geom_col="shape",res_geom_col="shape")

	#print("Landuse groups:raster Id table lookup created")
	#shapeDS = settings.OGR_pgdataset()
	#GDAL_helper.rasterizeShapesTemplateRaster(sloperaster, settings.LandUse.Raster,shapeDS, shapeTable, raster_ID_field)
	#PG_helper.DropTable(shapeTable)
	
	#IdCount = 1 + PG_helper.getMaxValue(raster_ID_field,
	#					  Co.TABLENAME_RASTER_ID_LOOKUP[1],
	#					  shcemaName=Co.TABLENAME_RASTER_ID_LOOKUP[0],
	#					  engine=engine)
	#GDAL_helper.copy2GTiffRaster(settings.globalhru,settings.lugroupbycountyraster,
	#							 dtype=gdal.GDT_Int32,dest_EPSG=3346,initVal=0,NoDataVal=0)
	#def calcIdx(**namedArrays):
	#	return namedArrays["a"]*IdCount+namedArrays["b"]
	#GDAL_helper.rasterCalc(settings.lugroupbycountyraster,calcIdx,{"a":settings.landusegroupraster,"b":settings.Counties.raster})

	#arcpy.CheckOutExtension("Spatial")
	#arcpy.env.overwriteOutput = True
	## join plant management table to klanduse raster attribute table
	#arcpy.MakeRasterLayer_management(settings.LandUse.Raster, "lulayer")
	#arcpy.AddJoin_management("lulayer", settings.LandUse.FIELDNAME_SWATLUNAME,
	#						 settings.PLANTLUCLASSES_TABLE["DB"]+"/"+settings.PLANTLUCLASSES_TABLE["Table"],
	#						 "SWAT_ID", "KEEP_ALL")
	### prepare landuse group raster wit attibute table
	#arcpy.gp.Lookup_sa("lulayer", settings.PLANTLUCLASSES_TABLE["Table"]+".LUClass", settings.landusegroupraster)
	#print("Preparing landuse groups by counties")
	### prepare landuse groups by counties raster
	#arcpy.gp.Combine_sa([settings.Counties.raster, settings.landusegroupraster], settings.lugroupbycountyraster)
	engine = settings.pg_engine()
	lu = settings.LandUse
	count = PG_helper.getMaxValue(lu.FIELDNAME_RASTER_ID,lu.TABLENAME_RASTER_LUGROUPS_ID_LOOKUP,lu.TableShapes[0],engine)+1
	GDAL_helper.copy2GTiffRaster(settings.Counties.raster,settings.lugroupbycountyraster,gdal.GDT_Int32,settings.CoordSyst.DefaultProj ,0,0)
	namedRasterBands={"co":settings.Counties.raster,"lu":settings.landusegroupraster}
	def numpyFunction(**namedArrays):
		return namedArrays["co"]*count + namedArrays["lu"]
	GDAL_helper.rasterCalc(settings.lugroupbycountyraster,numpyFunction, **namedRasterBands)
	stat = GDAL_helper.tabulateArea_2SparseMatrix(settings.Counties.raster,settings.landusegroupraster,dataRasterMaxIdx=count)
	stat.rename(columns={"zone": "cointy_id", "data": "lugroup_id"},inplace=True)
	PG_helper.df_to_postgre(stat,settings.lugroupbycountyAreas[0],settings.lugroupbycountyAreas[1],engine)
	engine=None

def prepareLargeFarms_Raster():
	"""
	function prepares large farms raster
	"""
	lgfarms = settings.LargeFarms
	shapeTable=lgfarms.TABLENAME_RASTER_ID_SHAPES
	raster_ID_field=lgfarms.FIELDNAME_RASTER_ID
	print("Prepare large farm raster from {0}".format(lgfarms.TableShape))
	engine = settings.pg_engine()
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=lgfarms.TABLENAME_RASTER_ID_LOOKUP,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=lgfarms.FIELDNAME_IDField,
		shapeTBL_schema=lgfarms.TableShape[0],
		shapeTBL=lgfarms.TableShape[1],
		geom_col="shape",res_geom_col="shape",engine=engine)
	print("large farm to SWAT:large farmIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(settings.slopeClassRaster, lgfarms.Raster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable,engine=engine)
	print("Prepared large farm raster:{0}".format(lgfarms.Raster))

def prepareLargeFarms():
	"""
	function prepares per HRU data about large farms
	"""	
	hru_raster = settings.globalHRUraster
	lgfarms = settings.LargeFarms
	shapeTable=lgfarms.TABLENAME_RASTER_ID_SHAPES
	raster_ID_field=lgfarms.FIELDNAME_RASTER_ID
	print("Prepare large farm raster from {0}".format(lgfarms.TableShape))
	engine = settings.pg_engine()
	# if True:
	# 	PG_helper.createShapeTable4Rasterization(
	# 		result_raster_lookupTBL=lgfarms.TABLENAME_RASTER_ID_LOOKUP,
	# 		result_shape_TBL=shapeTable,
	# 		raster_ID_Field=raster_ID_field,
	# 		id_Field=lgfarms.FIELDNAME_IDField,
	# 		shapeTBL_schema=lgfarms.TableShape[0],
	# 		shapeTBL=lgfarms.TableShape[1],
	# 		geom_col="shape",res_geom_col="shape",engine=engine)
	# 	print("large farm to SWAT:large farmIdTable created")
	# 	shapeDS = settings.OGR_pgdataset()
	# 	GDAL_helper.rasterizeShapesTemplateRaster(hru_raster, lgfarms.Raster,shapeDS, shapeTable, raster_ID_field)
	# 	print("Prepared large farm raster:{0}".format(lgfarms.Raster))
	#	PG_helper.DropTable(shapeTable,engine=engine)
	lf_count = PG_helper.getMaxValue(raster_ID_field,lgfarms.TABLENAME_RASTER_ID_LOOKUP,lgfarms.TableShape[0],engine)+1
	print("large farm count:{0}".format(lf_count))
	GDAL_helper.copy2GTiffRaster(hru_raster,lgfarms.HRURaster,gdal.GDT_Int32,settings.CoordSyst.DefaultProj,0,0)
	namedRasterBands={"hru":hru_raster,"sl":lgfarms.Raster}
	def numpyFunction(**namedArrays):
		return namedArrays["hru"]*lf_count+namedArrays["sl"]
	GDAL_helper.rasterCalc(lgfarms.HRURaster,numpyFunction, **namedRasterBands)
	print("Prepared large farm per HRU raster:{0}".format(lgfarms.HRURaster))

	maxIDX = PG_helper.getMaxValue(raster_ID_field,lgfarms.TABLENAME_RASTER_ID_LOOKUP,lgfarms.TableShape[0],engine)+1
	#countZ = PG_helper.getMaxValue(raster_ID_field,settings.HRUslopeTable[1],settings.HRUslopeTable[0],engine)+1
	stat = GDAL_helper.tabulateArea_2SparseMatrix(settings.globalHRUraster,lgfarms.Raster,maxIDX)
	stat.rename(columns={"zone": "hru_id", "data": raster_ID_field},inplace=True)
	PG_helper.DropTable(lgfarms.TABLE_BY_HRU,engine=engine)
	stat.to_sql(lgfarms.TABLE_BY_HRU[1],con=engine, schema=lgfarms.TABLE_BY_HRU[0],index=False)

	#arcpy.CheckOutExtension("Spatial")
	#arcpy.env.overwriteOutput = True
	#arcpy.env.snapRaster = settings.globalHRUraster
	#arcpy.env.extent = settings.globalHRUraster
	#arcpy.env.cellSize = settings.globalHRUraster
	#tempraster = settings.largefarmsraster+"1"
	#arcpy.FeatureToRaster_conversion(settings.largefarmsFC, "OBJECTID", tempraster)
	#arcpy.gp.RasterCalculator_sa("SetNull(IsNull({0}),1)".format(tempraster), settings.largefarmsraster)
	#arcpy.Delete_management(tempraster)
	#print("Prepared large farm raster:", settings.largefarmsraster)
	### find cell count of large farms pre each hru
	## Replace a layer/table view name with a path to a dataset (which can be a layer file) or create the layer/table view within the script
	### tabulate area work 15 times slower than combine that gives the same data, therefore we use combine_sa
	###arcpy.TabulateArea_sa(settings.globalhru,"VALUE",settings.largefarmsraster,"VALUE","U:/Grupas/AAA/Lietuva2014/Setup/GIS/hru.gdb/largefarmsbyhru","5")
	#arcpy.gp.Combine_sa([settings.globalHRUraster, settings.largefarmsraster], settings.hrulargefarms)
	#print("Prepared large farm per HRU raster:", settings.hrulargefarms)

# def prepareFarmsRaster(farmFC, farmsraster):
# 	"""
# 	function prepares raster that contains Faram id (VALDOS_NR)
# 	"""
# 	print("Prepare farm raster from ", farmsraster)
# 	arcpy.CheckOutExtension("Spatial")
# 	arcpy.env.overwriteOutput = True
# 	arcpy.env.snapRaster = settings.globalHRUraster
# 	arcpy.env.extent = settings.globalHRUraster
# 	arcpy.env.cellSize = settings.globalHRUraster
# 	tempraster = farmsraster+"1"
# 	arcpy.FeatureToRaster_conversion(farmFC, "VALDOS_NR", tempraster)
# 	#arcpy.gp.RasterCalculator_sa("SetNull(IsNull({0}),1)".format(tempraster), settings.largefarmsraster)
# 	sys.exit()			
# 	arcpy.Delete_management(tempraster)
# 	arcpy.gp.Combine_sa("cmentidraster;luraster;farmraster1","U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus")
# 	arcpy.TableToTable_conversion(in_rows="farmcidlus",out_path="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb",out_name="farmcidlus_vat",where_clause="#",field_mapping="""VALUE "VALUE" false true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus/farmcidlus,VALUE,-1,-1;COUNT "COUNT" false true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus/farmcidlus,COUNT,-1,-1;CMENTIDRASTER "CMENTIDRASTER" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus/farmcidlus,CMENTIDRASTER,-1,-1;LURASTER "LURASTER" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus/farmcidlus,LURASTER,-1,-1;FARMRASTER1 "FARMRASTER1" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farmcidlus/farmcidlus,FARMRASTER1,-1,-1""",config_keyword="#")	# table to table for export of vat
# 	arcpy.CalculateField_management(in_table="farmcidlus_vat",field="farmcidlus_vat.LEGUMES",expression="1 if !luraster_vat.SWATCODE! in ['GRBN', 'LUPN', 'PEAS', 'SOYB', 'VTCH', 'CLVR'] else 0",expression_type="PYTHON_9.3",code_block="#")
# 	arcpy.CalculateField_management(in_table="farmcidlus_vat",field="farmcidlus_vat.ARABLE",expression="1 if !luraster_vat.SWATCODE! in ['AGRC','ALFA','BARL','BWHT','CANA','CANP','CELR','CORN','CRRT','CSIL','GRBN','LMIX','LUPN','OATS','PEAS','POTA','RYE','SCAN','SGBT','SOYB','SRYE','STBR','STCN','STRC','STRY','STTR','STWH','STWW','SWHT','VTCH','WBAR','WTRC','WWHT','CLVR'] else 0",expression_type="PYTHON_9.3",code_block="#")
# 	arcpy.Statistics_analysis(in_table="farmcidlus_vat",out_table="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/arable_per_farm",statistics_fields="farmcidlus_vat.COUNT SUM",case_field="farmcidlus_vat.FARMRASTER1;farmcidlus_vat.ARABLE")
# 	arcpy.TableToTable_conversion(in_rows="arable_per_farm",out_path="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb",out_name="farms_arable_15ha",where_clause="farmcidlus_vat_ARABLE =1 and SUM_farmcidlus_vat_COUNT>=600",field_mapping="""farmcidlus_vat_FARMRASTER1 "FARMRASTER1" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/arable_per_farm,farmcidlus_vat_FARMRASTER1,-1,-1;SUM_farmcidlus_vat_COUNT "SUM_farmcidlus_vat_COUNT" true true false 8 Double 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/arable_per_farm,SUM_farmcidlus_vat_COUNT,-1,-1""",config_keyword="#")
# 	arcpy.Statistics_analysis(in_table="farmcidlus_vat",out_table="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/legumes_per_farm",statistics_fields="farmcidlus_vat.COUNT SUM",case_field="farmcidlus_vat.FARMRASTER1;farmcidlus_vat.LEGUMES")
# 	arcpy.TableToTable_conversion(in_rows="legumes_per_farm",out_path="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb",out_name="legumes",where_clause="farmcidlus_vat_LEGUMES =1",field_mapping="""farmcidlus_vat_FARMRASTER1 "FARMRASTER1" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/legumes_per_farm,farmcidlus_vat_FARMRASTER1,-1,-1;FREQUENCY "FREQUENCY" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/legumes_per_farm,FREQUENCY,-1,-1;SUM_farmcidlus_vat_COUNT "SUM_farmcidlus_vat_COUNT" true true false 8 Double 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/legumes_per_farm,SUM_farmcidlus_vat_COUNT,-1,-1""",config_keyword="#")	
# 	arcpy.gp.Combine_sa("cmentidraster;farmraster1","U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/catchment_farms")
# 	arcpy.TableToTable_conversion(in_rows="catchment_farms",out_path="U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb",out_name="catchment_farms_vat",where_clause="#",field_mapping="""Value "Value" false true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/catchment_farms/Band_1,Value,-1,-1;Count "Count" false true false 8 Double 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/catchment_farms/Band_1,Count,-1,-1;cmentidraster "cmentidraster" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/catchment_farms/Band_1,cmentidraster,-1,-1;farmraster1 "farmraster1" true true false 4 Long 0 0 ,First,#,U:/Grupas/AAA/Lietuva2014/Setup/GIS/Landuse/farms.gdb/catchment_farms/Band_1,farmraster1,-1,-1""",config_keyword="#")
# 	## te pa vidu ir vairaki sarezgiti joini sk. mxd failu
# 	##  un turpinajuma aprekini ar excel, kas ir 100x atrak ka ar arcmap				
# 	## find cell count of large farms pre each hru
# 	# Replace a layer/table view name with a path to a dataset (which can be a layer file) or create the layer/table view within the script
# 	## tabulate area work 15 times slower than combine that gives the same data, therefore we use combine_sa
# 	##arcpy.TabulateArea_sa(settings.globalhru,"VALUE",settings.largefarmsraster,"VALUE","U:/Grupas/AAA/Lietuva2014/Setup/GIS/hru.gdb/largefarmsbyhru","5")
# 	#arcpy.gp.Combine_sa([settings.globalHRUraster, settings.largefarmsraster], settings.hrulargefarms)

def prepareCatchmentsByFertregions():
	"""
		functions assigns fertilization regional coefficients to each of the catchments
	"""
	Fert= settings.Fertilizer
	DataFileName= getattr(Fert,"DataFileFertCoeff",None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {Fert.TableShape}")
		PG_helper.copyData2Database(Fert.TableShape[0],Fert.TableShape[1],DataFileName[0],DataFileName[1])
	print("Preparing fertilization regional coefficients for catchments in {0}".format(Fert.TableShape))
	#SQLtxt="""DROP TABLE IF EXISTS {resTBL};
	#CREATE TABLE {resTBL} AS
	#WITH tbl1 AS (
	#	SELECT {CatchID}, ST_Centroid(shape) AS shape
	#	FROM {CatchShapeTBL}
	# )
	#SELECT p1.{CatchID}, p1.shape, p2.{coefField}
	#FROM tbl1 AS p1 LEFT OUTER JOIN {coefsTBL} AS p2 ON (ST_Within(p1.shape, p2.shape));
	#--Query returned successfully in 38 secs 783 msec.
	#""".format(
	#		resTBL = '"{0}".{1}'.format(Fert.TableCoeffByCatchments[0],Fert.TableCoeffByCatchments[1]),
	#		coefsTBL='"{0}".{1}'.format(Fert.TableShape[0],Fert.TableShape[1]),
	#		coefField=Fert.Field_fertCoeff,
	#		CatchShapeTBL = '"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
	#		CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	#)
	SQLtxt="""DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS
	WITH tbl1 AS (SELECT p1.{CatchID}, p2.{coefField}
		FROM {CatchShapeTBL} AS p1 LEFT OUTER JOIN {coefsTBL} AS p2 
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape))),
		tbl2 AS (SELECT {CatchID}, {coefField},
		   ROW_NUMBER() OVER(PARTITION BY {CatchID} 
								 ORDER BY {coefField} DESC) AS rn
		FROM tbl1)
	SELECT {CatchID}, {coefField} FROM tbl2 WHERE rn = 1;
	--Query returned successfully in 2 min 17 secs.
	""".format(
			resTBL = '"{0}".{1}'.format(Fert.TableCoeffByCatchments[0],Fert.TableCoeffByCatchments[1]),
			coefsTBL='"{0}".{1}'.format(Fert.TableShape[0],Fert.TableShape[1]),
			coefField=Fert.Field_fertCoeff,
			CatchShapeTBL = '"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	)
	PG_helper.executeSQL(SQLtxt)
	#if DataFileName is not None:
	#	print(f"Delete table {Fert.TableShape}")
	#	PG_helper.DropTable(Fert.TableShape)
	#if DataFileName is not None:
	print("Fertilization regional coefficients are ready")
	

def readLargeFarmsperHRU(self):
	"""
	function of catchments.Tproject that read information about"large farms" in each of the HRUs
	"""
	cellarea = settings.RasterCellSize.dx*settings.RasterCellSize.dy
	lgfarms = settings.LargeFarms;
	engine = settings.pg_engine()
	#SQLtxt="SELECT * FROM {TBL};".format(TBL=PG_helper.getCompleteTableName((
	#		lgfarms.TableShape[0],lgfarms.TABLENAME_RASTER_ID_LOOKUP)))
	#df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)
	#lgfield = dict(zip(np.array(df[lgfarms.FIELDNAME_RASTER_ID]), np.array(df[lgfarms.FIELDNAME_IDField])))
	
	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(settings.LargeFarms.TABLE_BY_HRU),
		fields=",".join(["hru_id",lgfarms.FIELDNAME_RASTER_ID,"area"]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			hruid,rid,cellcount = row
			HRU = self.HRUs.get(hruid)
			if HRU is not None:
				HRU.largeFarmAreaFraction += cellcount*cellarea / HRU.area
	engine = None

## classes for holding lookup tables
class Tfertsoildata:
	"""soil specific parameters necessary for fertilizer anmount calculation
	"""
	def __init__(self):
		self.Soil = None # reference to TSoil  object
		self.CLAY = 0.0 # content of clay particles smaller than 0.01 mm, %
		self.CBN = 0.0 # organic carbon content, %
		self.SOLP = 0.0 # soil phosphorus content, mg/kg
		self.PH = 0.0 # PH of soil


class Tfertcropdata:
	"""crop specific parameters necessary for fertilizer anmount calculation
	"""
	def __init__(self):
		self.landuse = None # reference to TlanduseObject
		self.Method = 1
		self.Std_yield = 0.0 # standard crop yield, tonne/ha
		self.N_Demand = 0.0 # Standard demand of Nitrogen fertilizer, kg/ha
		self.P_Demand = 0.0 # Standard demand of Phosphorus fertilizer, kg/ha
		self.Preplant_N = 0.0 # Nitrogen content in the soil after preplant, kg/ha
		self.Preplant_P = 0.0 # Phosphorus content in the soil after preplant, kg/ha


class Tcountydata:
	"""county specific parameters
	"""
	def __init__(self):
		self.id = -1 # county identifier (KODAS)
		self.agriculturalarea = 0.0 # ha - area of agicultural lands (as calculated from landuse)
		self.livestockdensity = 0.0 # units/ha
		self.Sav_id = "" ## id of county 2 level grouping (savivaldybe)
		self.Apskr_id = "" ## id of county 3 level grouping (apskritis)
		self.planned_yield = {}  ## planned yield by landuse.id


class Tfertproject:
	"""object holding all lookup information necessary for fertilizer amount calculation
	"""
	def __init__(self, aproject):
		self.project = aproject ## object of type Tself.project
		self.soildata = {}  ## dictionary by soil.code
		self.cropdata = {}  ## dictionary by landuse.code
		self.countydata = {}  ## dictionary by county KODAS
		self.lugroups = {} ## dictionary by lu group rasterID
		self.PLANTFERT_TABLE = settings.Fert.PLANTFERT #PLANTFERT_TABLE
		self.LIVESTOCK_TABLE = settings.Fert.LIVESTOCK #LIVESTOCK_TABLE
		self.PLANNEDYIELD_TABLE = settings.Fert.PLANNEDYIELD
	def __copy__(self): ## returns copy of Tfertproject object
#		print "COPY FERTPROJECT"
		copyobj = Tfertproject(self.project)
		copyobj.soildata = copy.copy(self.soildata) ## shallow copy! 
		copyobj.cropdata = copy.copy(self.cropdata) ## shallow copy! 
		copyobj.countydata = copy.copy(self.countydata) ## shallow copy! 
		copyobj.lugroups = copy.copy(self.lugroups) ## shallow copy! 
		#copyobj.PLANTFERT_TABLE = self.PLANTFERT_TABLE.copy()
		copyobj.PLANTFERT_TABLE = copy.deepcopy(self.PLANTFERT_TABLE)
		#copyobj.LIVESTOCK_TABLE = self.LIVESTOCK_TABLE.copy()
		copyobj.LIVESTOCK_TABLE = copy.deepcopy(self.LIVESTOCK_TABLE)
		#copyobj.PLANNEDYIELD_TABLE = self.PLANNEDYIELD_TABLE.copy()
		copyobj.PLANNEDYIELD_TABLE = copy.deepcopy(self.PLANNEDYIELD_TABLE)
		return copyobj


	def __deepcopy__(self, memo): ## returns copy of Tfertproject object
		return self.__copy__()


	def readFromDB(self): ## reading from tables
		print("Initializing fertilization calculations...")
		print(f"reading soil data from {settings.SWAT2012DB.USERSOIL_TABLE}")
		engine = settings.pg_engine()
		## reading soil data
		self.soildata = {}
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName(settings.SWAT2012DB.USERSOIL_TABLE),
			fields = ",".join(["snam","clay1","sol_cbn1","sol_labp1","sol_ph1"]))
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for snam,clay1,sol_cbn1,sol_labp1,sol_ph1 in rows:
				if snam in self.project.soilcodes:
					sd = Tfertsoildata()
					sd.Soil = self.project.soilcodes[snam]
					sd.CLAY = clay1
					sd.CBN = sol_cbn1
					sd.SOLP = sol_labp1
					sd.PH = sol_ph1
					self.soildata[sd.Soil.code] = sd
				else:
					print("WARNING:", snam, " from usersoil not in project.soilcodes")
		## reading crop specific data
		print("reading plant data from {self.PLANTFERT_TABLE}")
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName(self.PLANTFERT_TABLE),
			fields = ",".join(["SWAT_ID","METHOD","STD_YIELD","N_DEMAND","P_DEMAND","PREPLANT_N","PREPLANT_P"]))
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for SWAT_ID,METHOD,STD_YIELD,N_DEMAND,P_DEMAND,PREPLANT_N,PREPLANT_P in rows:
				if SWAT_ID not in self.project.landusecodes:
					##adding additional landusecode		
					landuse = catchments.TLanduse(-1, SWAT_ID)
					self.project.landusecodes[landuse.code]=landuse
				sd = self.cropdata.get(SWAT_ID)
				if sd is None:
					sd = Tfertcropdata()
				sd.landuse = self.project.landusecodes[SWAT_ID]
				sd.Method = METHOD
				sd.Std_yield = STD_YIELD
				sd.N_Demand = N_DEMAND
				sd.P_Demand = P_DEMAND
				sd.Preplant_N = PREPLANT_N
				sd.Preplant_P = PREPLANT_P
				self.cropdata[sd.landuse.code] = sd
		## reading counties table
		self.countydata = {}
		print(f"reading counties from {settings.Counties.TableShapes}")
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName(settings.Counties.TableShapes),
			fields = settings.Counties.IDField)
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for (cid,) in rows:
				cd = Tcountydata()
				cd.id = cid
				self.countydata[cid] = cd
		## lookup table - value county raster value versus county id
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName((settings.Counties.TableShapes[0], settings.Counties.TABLENAME_RASTER_ID_LOOKUP)),
			fields = ",".join([settings.Counties.FIELDNAME_RASTER_ID,settings.Counties.IDField]))
		clok = {}
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for rid,cid in rows:
				clok[rid] = cid
		## lookup table for landuse groups
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName((settings.LandUse.TableShapes[0], settings.LandUse.TABLENAME_RASTER_LUGROUPS_ID_LOOKUP)),
			fields = ",".join([settings.LandUse.FIELDNAME_RASTER_ID,settings.LandUse.FIELDNAME_LUGROUPNAME]))
		self.lugroups = {} ## dictionary by lu group rasterID
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for rid,cid in rows:
				self.lugroups[rid] = cid

		print(f"Reading agricultural areas per county from {settings.lugroupbycountyAreas}")
		cellArea=settings.RasterCellSize.dx*settings.RasterCellSize.dy/ 10000 # area in hectares!!!
		SQLtxt = " SELECT {fields} FROM {TBL}".format(
			TBL=PG_helper.getCompleteTableName(settings.lugroupbycountyAreas),
			fields = ",".join(["lugroup_id","cointy_id","area"]))
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for lugr_id,coid,counta in rows:
				lugr = self.lugroups.get(lugr_id)
				if lugr is not None:
					co = clok.get(coid)
					if co is not None:
						if lugr.upper() in settings.agriculturalgroups:
							sd = self.countydata[co]
							sd.agriculturalarea += counta*cellArea

		## reading livestock data
		CoIDField=settings.Counties.IDField #.upper()
		print(f"Reading livestosk numbers from {self.LIVESTOCK_TABLE}")
		SQLtxt = "select {fields} from {tbl}".format(
			tbl=PG_helper.getCompleteTableName(self.LIVESTOCK_TABLE),
			fields=",".join([CoIDField,"LIVESTOCK_UNITS","AGRICULTURAL_AREA"]))
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for cid,unts,aarea in rows:
				if unts is None:
					unts=0
				sd = self.countydata.get(cid)
				if sd is not None:
					if sd.agriculturalarea > 0.0:
						sd.livestockdensity = unts/sd.agriculturalarea
					else:
						sd.livestockdensity = unts/aarea

		# TODO check if admin regions is still necessary, if yes change county id field type to text
		# print(f"Reading ADMINREGIONS_TABLE from {settings.Fert.ADMINREGIONS}")
		# SQLtxt = "select {fields} from {tbl}".format(
		# 	tbl=PG_helper.getCompleteTableName(settings.Fert.ADMINREGIONS),
		# 	fields=",".join([CoIDField,"SAV_ID","APS_ID"]))
		# with engine.connect() as con:
		# 	rows = con.execute(SQLtxt);
		# 	for cid,Sav_id,Apskr_id in rows:
		# 		sd = self.countydata.get(cid)
		# 		if sd is not None:
		# 			sd.Sav_id = Sav_id
		# 			sd.Apskr_id =Apskr_id
		## reading planned yield
		print(f"Reading planned yield from {self.PLANNEDYIELD_TABLE}")
		SQLtxt = "select {fields} from {tbl}".format(
			tbl=PG_helper.getCompleteTableName(self.PLANNEDYIELD_TABLE),
			fields=",".join([CoIDField,"SWAT_ID","planned_yield"]))
		with engine.connect() as con:
			rows = con.execute(SQLtxt);
			for cid,lucode,PLANNED_YIELD in rows:
				sd = self.countydata.get(cid)
				if sd is not None:
					sd.planned_yield[lucode] = PLANNED_YIELD
		#for c in self.countydata.itervalues():
		#	print c.id,c.planned_yield,c.agriculturalarea,c.livestockdensity

	def getFertDensity(self, soilcode, landusecode, countyid):
		"""
		 function calculates amount of n and P fertilizers given soilcode, landusecode and countyid
		 returns tuple (NFert,PFert) kg/ha or None if fertilizer is not applied
		"""
		fert = None #(NFert,PFert) kg/ha
		if soilcode in self.soildata:
			if landusecode in self.cropdata:
				sd = self.soildata[soilcode]
				pd = self.cropdata[landusecode]
				if countyid in self.countydata:
					cd = self.countydata[countyid]
					if pd.Method == 1:
						if landusecode in cd.planned_yield: ## planned yield rewuired only for method 1
							fert = getNP_Fertilizeramount(sd.CLAY, sd.CBN, sd.SOLP, sd.PH, pd.N_Demand,
														  pd.P_Demand, cd.livestockdensity, pd.Method, pd.Std_yield,
														  pd.Preplant_N, pd.Preplant_P, cd.planned_yield[landusecode])
						else:
							print("WARNING no planned yield given for", cd.id, landusecode)
					elif pd.Method == 2:
						fert = getNP_Fertilizeramount(sd.CLAY, sd.CBN, sd.SOLP, sd.PH, pd.N_Demand,
													pd.P_Demand, cd.livestockdensity, pd.Method, pd.Std_yield,
													pd.Preplant_N, pd.Preplant_P, None)
				else:
					print("WARNING in getFertDensity:", countyid, "not in mgtproj.countydata")
					if pd.Method == 2:
						## WARNING no livestock data!
						fert = getNP_Fertilizeramount(sd.CLAY, sd.CBN, sd.SOLP, sd.PH, pd.N_Demand,
													  pd.P_Demand, 0.0, pd.Method, pd.Std_yield,
													  pd.Preplant_N, pd.Preplant_P, None)
			else:
				print(f"WARNING in getFertDensity: {landusecode} not in mgtproj.cropdata")
		else:
			print(f"WARNING in getFertDensity: {soilcode} not in mgtproj.soildata")
		return fert


	def getManureDensity(self, countyid):
		"""
		calculate manure application density (Nmanure, Pmanure) in kg/ha in county with id == countyid
		based on livestock density
		"""
		manure = None
		if countyid in self.countydata:
			cd = self.countydata[countyid]
			manure = getNP_Manure(cd.livestockdensity)
		return manure


def getNP_Manure(LivestockDensity):
	return (LivestockDensity*100, LivestockDensity*40.2*0.423)


def getNP_Fertilizeramount(ClayParticles, CBN, SOLP1, SOLPH, DemandN,
						   DemandP, LivestockDensity, Method, StandardYield,
						   PreplantN, PreplantP, PlannedYield, AdjustmentFactor=1.0):
	"""
	 function calculates nitrogen and SOLP1 mineral fertilizer amounts in kg/ha
	 Input parameters:
		ClayParticles - content of clay particles smaller than 0.01 mm, %
		CBN - organic carbon content, %
		SOLP1 - soil phosphorus content, mg/kg
		SOLPH - PH of soil
		DemandN - Standard demand of Nitrogen fertilizer, kg/ha
		DemandP - Standard demand of Phosphorus fertilizer, kg/ha
		LivestockDensity - density of standart animals per agricultural area, units/ha
		Method - identifier (1 or 2) representing calculation method
		StandardYield - standard crop yield (for Method==1) in tonne/ha
		PreplantN - Nitrogen content in the soil after preplant, kg/ha (for Method==1)
		PreplantP - Phosphorus content in the soil after preplant, kg/ha (for Method==1)
		PlannedYield - planned crop yield tonne/ha  (for Method==1)
		AdjustmentFactor - Regional adjustment coefficient
	"""
	HumusContent = 1.724 * CBN ## according to soil expert ....
	# Organiska meslojuma aprekjins, gan pirmajai, gan otrajai metodikai ta pati formula
	Manure = getNP_Manure(LivestockDensity)
	uptakeCoef = 0.3
	ManureP2O5 = uptakeCoef*Manure[1]/0.423
	ManureN = uptakeCoef*Manure[0]
	NFert = 0.0
	PFert = 0.0
	if int(Method) == 1:
		if PreplantN == None:
			PreplantN = 0
		if PreplantP == None:
			PreplantP = 0
		if StandardYield == None:
			StandardYield = PlannedYield
		# Mineralmeslojuma aprekjins pirms tiek piekartotas soil korekcijas, preplant un organiska meslojuma korekcijas
		# shini formula tika pienjems, ja Planned Yield < Standard yield, tad planned yield = standard yield
		StartDemP2O5 = DemandP/0.423 + max(PlannedYield - float(StandardYield), 0) * DemandP/0.423/float(StandardYield)
		StartDemN = DemandN + max(PlannedYield - float(StandardYield), 0) * DemandN/float(StandardYield)
		#coefficient calculation
		# correction according to clay particles
		kp1 = 1
		if ClayParticles < 10.1:
			kn1 = 1.1
		elif ClayParticles < 20.1:
			kn1 = 1
		elif ClayParticles < 40.1:
			kn1 = 0.95
		elif ClayParticles < 65.1:
			kn1 = 0.9
		else:
			kp1 = 1.1
			kn1 = 0.6
		# correction according to humus content
		kp2 = 1 # P amount is not affected by humus
		if kn1 == 1.1:
			if HumusContent < 0.6:
				kn2 = 1.2
			elif HumusContent < 1.6:
				kn2 = 1.1
			elif HumusContent < 2.6:
				kn2 = 1
			elif HumusContent < 3.6:
				kn2 = 0.9
			else:
				kn2 = 0.8
		else:
			if HumusContent < 1.1:
				kn2 = 1.2
			elif HumusContent < 2.1:
				kn2 = 1.1
			elif HumusContent < 3.1:
				kn2 = 1
			elif HumusContent < 4.1:
				kn2 = 0.9
			else:
				kn2 = 0.8
		# correction according to SOLP1 content
		kn3 = 1 # N amount not affected by SOLP1 amount in soil
		if SOLP1 < 51:
			kp3 = 1.5
		elif SOLP1 < 101:
			kp3 = 1.2
		elif SOLP1 < 151:
			kp3 = 1
		elif SOLP1 < 201:
			kp3 = 0.7
		else:
			kp3 = 0.3
		# correction according to soil acidity (SOLPH)
		if SOLPH < 5.6:
			kp4 = 1.1
			kn4 = 1.1
		elif SOLPH < 6.1:
			kp4 = 1.05
			kn4 = 1.05
		elif SOLPH < 7:
			kp4 = 1
			kn4 = 1
		else:
			kp4 = 0.95
			kn4 = 0.95
		# Gala aprekins
		NFert = max(StartDemN*(kn1+kn2+kn3+kn4-3)-float(PreplantN)-ManureN, 0)
		PFert = max(StartDemP2O5*(kp1+kp2+kp3+kp4-3)-float(PreplantP)/0.423-ManureP2O5, 0)*0.423
	elif Method == 2:
		NFert = max(DemandN - ManureN, 0)
		PFert = max(DemandP/0.423 - ManureP2O5, 0)*0.423
	return (AdjustmentFactor*NFert, AdjustmentFactor*PFert)

## class for storing management practices as read from database
class TcropmanagementEntry:
	def __init__(self):
		self.landuse = None # reference to TlanduseObject
		self.luclass = "" # general class = agricultural,forest,barren,pasture,wetland,water,urban
		self.PHU = 0.0 # potential heat units to bring plant to maturity
		self.plantcode = "" ## plant string code for plant that is growing at the beginning
		## list of all operation sorted by occurence (HU)
		## key in operations dictionary is heatunits
		## values is the list, item [0] in this list is the type of operation:
		## "P" - plant, "H" - harvest&kill, "K" - kill, "Phos" - mineral fertilizer application, "Manure" - manure application,
		## "Nitr" - mineral nitrogen application, "T" - tillage, "Mowing" - hay cutting for pastures
		## next values in the list are operation dependent:
		## "H" - plantHeatunits; "Phos","Nitr" - fraction of yearly application; "T" - type of tillage (integer)
		self.operations = {}
		# plants in a community for a landuse (e.g. all plants that can be planted in management schedule)
		self.plantcommunity=[]
	def AddOperation(self, hu, oplist):
		hu_inc = 0.0001
		while hu in self.operations:
			hu += hu_inc
		self.operations[hu] = oplist
	def __copy__(self):
#		print "COPY CROPMANAGEMENTENTRY"		
		copyobj = TcropmanagementEntry()							
		copyobj.landuse = self.landuse
		copyobj.luclass	= self.luclass
		copyobj.PHU = self.PHU
		copyobj.plantcode = self.plantcode
		copyobj.operations = copy.deepcopy(self.operations)
		return copyobj						
	def __deepcopy__(self, memo): ## returns copy of Tfertproject object
		return self.__copy__()


class Tcropmanagement:
	def __init__(self, aproject):
		self.project = aproject ## object of type Tself.project
		self.data = {}  ## dictionary by lu.code of TcropManagementEntry objects
		self.fertproj = Tfertproject(aproject) ## fertilization project
		self.fertRegionalCoefs = {} ## regional coefficients of fertilization (by catchmentID)
		self.forestBiomass = {} ## initial forestbiomass per landuse
## location of input files, method readfromsettings takes them from settings.py, but they could be changed afterwards, before calling of reading procedures								
		self.PLANTLUCLASSES_TABLE = settings.Fert.PLANTLUCLASSES ## corresponds to settings.PLANTLUCLASSES_TABLE						
		self.PLANTMGT_TABLE = settings.Fert.PLANTMGT
		self.fertCoefByCatchments = settings.Fertilizer.TableCoeffByCatchments #fertCoefByCatchments
		self.FORESTBIOMASS_TABLE = settings.FORESTBIOMASS_TABLE
		self.largefarmFertilizerCoef = settings.LargeFarms.FertilizerCoef # largefarmFertilizerCoef
		self.fertilizer_calibration_coefficient = settings.Fertilizer.calibration_coefficient #fertilizer_calibration_coefficient

	def __copy__(self): ## returns copy of Tcropmanagement object
#		print "COPY CROPMANAGEMENT"		
		copyobj = Tcropmanagement(self.project)
#		copyobj.data = copy.deepcopy(self.data)
		copyobj.data = copy.copy(self.data)
		copyobj.fertproj = copy.copy(self.fertproj)
		copyobj.fertRegionalCoefs = self.fertRegionalCoefs.copy()
		copyobj.forestBiomass = self.forestBiomass.copy()
		copyobj.PLANTLUCLASSES_TABLE = copy.deepcopy(self.PLANTLUCLASSES_TABLE) ## corresponds to settings.PLANTLUCLASSES_TABLE
		copyobj.PLANTMGT_TABLE = copy.deepcopy(self.PLANTMGT_TABLE)
		copyobj.fertCoefByCatchments = self.fertCoefByCatchments
		copyobj.FORESTBIOMASS_TABLE = copy.deepcopy(self.FORESTBIOMASS_TABLE)
		copyobj.largefarmFertilizerCoef = self.largefarmFertilizerCoef
		copyobj.fertilizer_calibration_coefficient = self.fertilizer_calibration_coefficient
		return copyobj
	def __deepcopy__(self, memo): ## returns copy of Tcropmanagement object
		return self.__copy__()


	def readLandusesDB(self):
		print(f"reading landuse groups from {self.PLANTLUCLASSES_TABLE}")
		engine = settings.pg_engine()
		SQLtxt = "SELECT {fields} FROM {TBL} ".format(
			TBL=PG_helper.getCompleteTableName(self.PLANTLUCLASSES_TABLE),
			fields=",".join([ s.lower() for s in ["SWAT_ID", "LUCLASS", "PHUINITIAL", "PLANTCODE"]]))
		df_classes= pd.read_sql(SQLtxt, engine)
		for r in df_classes.itertuples(index=False):
			swat_id = r.swat_id
			if swat_id not in self.project.landusecodes:
				##adding additional landusecode
				landuse = catchments.TLanduse(-1, swat_id)
				self.project.landusecodes[landuse.code]=landuse
			## allow for overrides
			sd = self.data.get(swat_id)
			if sd is None:
				sd = TcropmanagementEntry()
			sd.landuse = self.project.landusecodes[swat_id]
			sd.luclass = r.luclass
			sd.PHU = r.phuinitial if not pd.isnull(r.phuinitial) else None
			sd.plantcode = r.plantcode if not pd.isnull(r.plantcode) else ""
			self.data[sd.landuse.code] = sd

	def readFromDB(self): ## reading from tables
		#self.readPlantIDS()
		self.fertproj.readFromDB()
		print("Initializing management practices...")
		self.readLandusesDB()
		print(f"reading management data from {self.PLANTMGT_TABLE}")
		SQLtxt = "SELECT * FROM {TBL} ".format(
			TBL=PG_helper.getCompleteTableName(self.PLANTMGT_TABLE))
		engine = settings.pg_engine()
		df = pd.read_sql(SQLtxt, engine)
		df = df.where(pd.notnull(df), None) #change nan pd.NA etc. to None
		del engine
		for code, sd in self.data.items():
			sd.operations = {}
			sd.plantcommunity = set({})
			if sd.plantcode!="":
				sd.plantcommunity.add(sd.plantcode)
			elif sd.PHU is not None:
				sd.plantcommunity.add(sd.landuse.code)
			for r in df[df['swat_id']==code].sort_values('opnpk').itertuples(index=False):
				r = r._asdict()
				hu, opnpk, optype, value, value2 = r['hu'],r['opnpk'],r['optype'],r['value'],r['value2']

				value_s =  r['value_s'] if 'value_s' in r else None
				if value_s=="":
					value_s=None
				if (pd.isnull(hu) or hu is None) and 'mon' in r and 'day' in r:
					hu = (r['mon'], r['day'])
				sd.AddOperation(opnpk, [optype, hu, value, value2, value_s])
				if optype in ['P','K','H']:
					if value_s is None:
						sd.plantcommunity.add(code)
					else:
						sd.plantcommunity.add(value_s)
		self.readFertregions()
		self.readForestBiomass()

	def AlternativeManagementFromDB(self, mngtable, luclasstable):
		"""
		function for reading alternative management sequences from DB
		"""
		newplantmgt = None
		if mngtable is not None:
			print(f"Reading alternative management data from {mngtable}")
			SQLtxt = "SELECT * FROM {TBL} ".format(
				TBL=PG_helper.getCompleteTableName(mngtable))
			engine = settings.pg_engine()
			newplantmgt = pd.read_sql(SQLtxt, engine)
		newplantluclass = None
		if luclasstable is not None:
			print(f"Reading alternative luclass data from {luclasstable}")
			SQLtxt = "SELECT * FROM {TBL} ".format(
				TBL=PG_helper.getCompleteTableName(luclasstable))
			newplantluclass = pd.read_sql(SQLtxt, engine)

		if (newplantmgt is not None) or (newplantluclass is not None):
			newsd = {}
			for code, sd in self.data.items():
				plantmgtcode = None
				plantluclasscode = None
				if newplantmgt is not None:
					plantmgtcode = newplantmgt[newplantmgt["swat_id"]==code]
					if len(plantmgtcode)==0:
						plantmgtcode = None
				if newplantluclass is not None:
					plantluclasscode = newplantluclass[newplantluclass["swat_id"]==code]
					if len(plantluclasscode) == 0:
						plantluclasscode = None
				if plantmgtcode is not None or plantluclasscode is not None: ## if empty then not replace existing
					newsd[code] = copy.copy(sd)

				if plantluclasscode is not None: ## if empty then not replace existing
					for row in plantluclasscode.itertuples():
						newsd[code].luclass = getattr(row,"luclass")
						newsd[code].PHU = getattr(row,"phuinitial")
						newsd[code].plantcode = getattr(row,"plantcode","")
						break

				if plantmgtcode is not None: ## if empty then not replace existing
					newsd[code].operations = {}
					newsd[code].plantcommunity = set({})
					if newsd[code].plantcode != "":
						newsd[code].plantcommunity.add(newsd[code].plantcode)
					elif newsd[code].PHU is not None:
						newsd[code].plantcommunity.add(newsd[code].landuse.code)

					for row in plantmgtcode.itertuples():
					## prepare list of all operations, key in dict is OPNPK
						value_string = getattr(row,"value_s","")
						if value_string == None:
							value_string = ""
						hu = getattr(row, "hu", None)
						if pd.isnull(hu) or hu == None :
							hu = (getattr(row,"mon"), getattr(row,"day"))
						newsd[code].AddOperation(
							getattr(row,"opnpk"),
							[getattr(row,"optype"), hu, getattr(row,"value"), getattr(row,"value2"), value_string])
						if getattr(row,"optype") in ['P','K','H']:
							if value_string == "":
								newsd[code].plantcommunity.add(code)
							else:
								newsd[code].plantcommunity.add(value_string)

			changed_lucodes = []
			for code in newsd:
				changed_lucodes.append(code)
				self.data[code] = newsd[code]
			print('Alternative management, changed LU codes', changed_lucodes)
			return True
		else:
			#print(f'WARNING!!!! alternative management table does not exist: {mngtable}')
			return False


	def getFertAmountHRU(self, hru, landusecode = None):
		"""
		calculation of N and P fertilizer amount for a single hru
		returns tuple (NFert,PFert) kg/ha or None if fertilizer is not applied
		landusecode - landuse code override, if None then hru.landuse.code
		"""			
		fert = None
		for countyid, area_fraction in hru.county_area_fractions.items(): ## for each of the counties intersecting hru
			countyfert = self.fertproj.getFertDensity(hru.soil.code, hru.landuse.code if landusecode == None else landusecode, countyid)
			if countyfert != None:
				## area weighted fertilizer application density, area is hru area within county having id == countyid				
				countyfert = (countyfert[0] * area_fraction, countyfert[1] * area_fraction)
				if fert == None:
					fert = countyfert
				else:
					fert = (fert[0]+countyfert[0], fert[1]+countyfert[1])
		if fert != None:			
			regCoef = 1.0
			if hru.catchment.id in self.fertRegionalCoefs:
				regCoef = self.fertRegionalCoefs[hru.catchment.id]
			## calculation of regional fertilization coefficient takiong into account large farm fraction in HRU
			regCoef = hru.largeFarmAreaFraction*self.largefarmFertilizerCoef+(1-hru.largeFarmAreaFraction)*regCoef
			## multiply by calibration coefficient if given
			try:
				calibCoef = self.fertilizer_calibration_coefficient
			except:
				calibCoef = 1.0
			## fertilizer coefficient for individual hru
			if hasattr(hru, "fertcoef"):
				calibCoef *= hru.fertcoef
			fertCoefN = hru.fertcoefN if hasattr(hru, "fertcoefN") else 1.0
			fertCoefP = hru.fertcoefP if hasattr(hru, "fertcoefP") else 1.0

			## specified (additional) fertilizer amount for particular hru, set calibCoef to 0.0 to use just that
			fertN = hru.fertN if hasattr(hru, "fertN") else 0.0
			fertP = hru.fertP if hasattr(hru, "fertP") else 0.0
			totalN, totalP = fertCoefN * calibCoef * regCoef * fert[0] + fertN, fertCoefP * calibCoef * regCoef * fert[1] + fertP
			# maximum thresholds
			if hasattr(hru, "fertMaxN"):
				if hru.fertMaxN is not None and totalN>hru.fertMaxN:
					totalN = hru.fertMaxN
			if hasattr(hru, "fertMaxP"):
				if hru.fertMaxP is not None and totalP>hru.fertMaxP:
					totalP = hru.fertMaxP

			fert = (totalN, totalP)

		return fert
	def getManureAmountHRU(self, hru):
		"""
		calculation of manure amount for a single hru
		returns tuple (Nmanure, Pmanure)kg/ha or None if manure is not applied
		"""			
		manure = None
		if hru.landuse.code in self.data:
			mgtdata = self.data[hru.landuse.code]
			groupcode = mgtdata.luclass.upper()
			if groupcode in settings.agriculturalgroups:
				for countyid, area_fraction in hru.county_area_fractions.items(): ## for each of the counties intersecting hru
					countymanure = self.fertproj.getManureDensity(countyid)
					if countymanure != None:
						## area weighted fertilizer application density, area is hru area within county having id == countyid				
						countymanure = (countymanure[0] * area_fraction, countymanure[1] * area_fraction)
						if manure == None:
							manure = countymanure
						else:
							manure = (manure[0]+countymanure[0], manure[1]+countymanure[1])
				## manure coefficient for individual hru
				if hasattr(hru, "manurecoef"):
					if manure is None:
						print("\n" + "!" * 50)
						print("WARNING: No manure data found for HRU object. Setting manure to (0, 0).")
						if hasattr(hru, 'id'):
							print(f"-> Failing HRU ID: {hru.id}")
						print("!" * 50 + "\n")
						manure = (0.0, 0.0)
					if not hasattr(hru, 'manurecoef'):
						print("\n" + "!" * 50)
						print("WARNING: hru object is missing 'manurecoef' attribute. Defaulting to 1.0.")
						if hasattr(hru, 'id'):
							print(f"-> Failing HRU ID: {hru.id}")
						print("!" * 50 + "\n")
						hru.manurecoef = 1.0
					manure = (manure[0]*hru.manurecoef,manure[1]*hru.manurecoef)
				if hasattr(hru, "fertMaxManure"): # maxManure in N units
					if hru.fertMaxManure is not None and manure[0]>hru.fertMaxManure:
						manure = (hru.fertMaxManure, manure[1]/manure[0]*hru.fertMaxManure)

		return manure
	def county_livestock_density_to_table(self):
		"""
		function outputs agricultural areas and livestock density per agicultural areas for each county
		"""				
		print("Preparing county livestock density table:", settings.COUNTY_LIVESTOCK_DENSITY_TABLE)
		arcpy.env.overwriteOutput = True								
		gdbtools.CreateTable(settings.COUNTY_LIVESTOCK_DENSITY_TABLE)
		gdbtools.AddField(settings.COUNTY_LIVESTOCK_DENSITY_TABLE, settings.Counties.IDField, "TEXT")
		gdbtools.AddField(settings.COUNTY_LIVESTOCK_DENSITY_TABLE, "AGRCAREA", "DOUBLE")
		gdbtools.AddField(settings.COUNTY_LIVESTOCK_DENSITY_TABLE, "LIVE_ST_D", "DOUBLE")
		arcpy.DeleteRows_management(settings.COUNTY_LIVESTOCK_DENSITY_TABLE)
		rows = arcpy.InsertCursor(settings.COUNTY_LIVESTOCK_DENSITY_TABLE)
		for cd in self.fertproj.countydata.values():
			row = rows.newRow()
			row.setValue(settings.Counties.IDField, cd.id)
			row.setValue("AGRCAREA", cd.agriculturalarea)
			row.setValue("LIVE_ST_D", cd.livestockdensity)
			rows.insertRow(row)
		del rows										
			
	def CalculateFertilizerPerHRU(self):
		"""
		function prepares mineral fertilization tables
		"""
		print("Preparing mineral fertilizer per HRU table:", settings.mineralFertilizertable)

		DB = MDBconnection(settings.FERT_TABLE["DB"])
		DB.RunSQL("select IFNUM,FMINN,FMINP from {0} where IFNUM={1}".format(settings.FERT_TABLE["Table"], settings.management_vars["ID_MineralN"]), commit=False)
		rows = DB.fetchDictall()
		if len(rows)>0:
			ncoef = rows[0]["FMINN"]
		else:
			ncoef = 1.0
		DB.RunSQL("select IFNUM,FMINN,FMINP from {0} where IFNUM={1}".format(settings.FERT_TABLE["Table"], settings.management_vars["ID_MineralP"]), commit=False)
		rows = DB.fetchDictall()
		if len(rows)>0:
			pcoef = rows[0]["FMINP"]
		else:
			pcoef = 1.0
		print("Mineral fertilizer coefficients in fert table {0}:N={1}:P={2}".format(settings.FERT_TABLE["Table"],ncoef,pcoef))



		arcpy.env.overwriteOutput = True								
		gdbtools.CreateTable(settings.mineralFertilizertable)
		gdbtools.AddField(settings.mineralFertilizertable, "HruID", "LONG")
		gdbtools.AddField(settings.mineralFertilizertable, "N", "DOUBLE")
		gdbtools.AddField(settings.mineralFertilizertable, "P", "DOUBLE")
		gdbtools.AddField(settings.mineralFertilizertable, "Manure", "DOUBLE")
		gdbtools.AddField(settings.mineralFertilizertable, "CountyID", "TEXT")
		arcpy.DeleteRows_management(settings.mineralFertilizertable)
		rows = arcpy.InsertCursor(settings.mineralFertilizertable)
#		print "nomaini koeficientus"
#		sys.exit()		
		summ = 0.0
		asumm = 0.0	 
								
		defaultmgtproj = self ## management project object
#		wpascoef = 0.45						
		for hid, hru in self.project.HRUs.items():
			fert = self.getFertAmountHRU(hru)
			manure = self.getManureAmountHRU(hru) ## amount of manure
												
			mgtproj = hru.cropmanagement if hru.cropmanagement!=None else defaultmgtproj						
			mgtdata = None									
			if hru.landuse.code in mgtproj.data:
				mgtdata = mgtproj.data[hru.landuse.code]
											   
												
			if fert != None or manure != None:
				row = rows.newRow()
				row.HruID = hru.id
				row.CountyID = ",".join(str(cid) for cid in hru.county_areas)
				###################				
				#	ncoef1 = ncoef * wpascoef if hru.landuse.code.upper()=="WPAS" else ncoef
				#	pcoef1 = 0.0 if hru.landuse.code.upper()=="WPAS" else pcoef
																
				nrel = 0.0
				prel = 0.0			 
				manurerel = 0.0
				for opnpk in sorted(mgtdata.operations):
					op = mgtdata.operations[opnpk]																
					if op[0]=="Phos":
						prel+=op[2]											
					if op[0]=="Nitr" or op[0]=="Cfert":
						nrel+=op[2]											
					if op[0]=="Manure":
						manurerel+=op[2]											
				###################				
				#print hru.id, hru.landuse.code, nrel, prel, manurerel, fert[0]*nrel*ncoef  if fert!=None else "None", fert[1]*prel*pcoef if fert!=None else "None", manure[0]*manurerel if manure!=None else "None"
				if fert != None:
					row.N = fert[0]*nrel*ncoef
					row.P = fert[1]*prel*pcoef
				if manure != None:
					row.Manure = manure[0]*manurerel																	 
				rows.insertRow(row)
				if fert != None:# and hru.landuse.code != "WPAS":																
					summ += fert[0]/1e4* hru.area
					asumm += hru.area																				
			else:
				if hru.landuse.code in self.data:
					if self.data[hru.landuse.code].luclass.upper() in settings.agriculturalgroups:
						print("WARNING no fertilizer calculated for ", hid, hru.soil.code, hru.landuse.code, hru.countyid)
		print("N-summ kg/year:",summ,":",asumm)		

		arcpy.AddIndex_management(settings.mineralFertilizertable, "HruID", "idxHru", "UNIQUE", "ASCENDING")
		#f = file("u:/Grupas/AAA/Lietuva2014/Setup/GIS/hrufert.txt","w")
		#f.write("\t".join(["HID","N","P"])+"\n")
		#for hid,hru in self.project.HRUs.iteritems():
		#	fert=getFertAmountHRU(hru.soil.code,hru.landuse.code,hru.countyid)
		#	if fert<>None:
		#		f.write("\t".join([str(hru.id),str(fert[0]),str(fert[1])])+"\n")
		#f.close()


	def readFertregions(self):
		"""
		function that read information about fertilization coefficients by regions for each catchment
		"""
		print(f"Reading fertilization regional coefficients from {self.fertCoefByCatchments}")
		engine = settings.pg_engine()
		SQLtxt="SELECT {fields} FROM {TBL};".format(
					TBL=PG_helper.getCompleteTableName(self.fertCoefByCatchments),
					fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
					  settings.Fertilizer.Field_fertCoeff]))
		with engine.connect() as con:
			rs = con.execute(SQLtxt)
			for cid,coef in rs:
				if coef is not None:
					self.fertRegionalCoefs[cid] = coef
		engine = None
		###self.fertRegionalCoefs = {} ## allow for overrides
		#if arcpy.Exists(self.fertCoefByCatchments):
		#	print("Reading fertilization regional coefficients from ", self.fertCoefByCatchments)
		#	rows = arcpy.SearchCursor(self.fertCoefByCatchments)
		#	for row in rows:
		#		cid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
		#		coef = row.getValue(settings.fieldname_fertcoeff)
		#		if coef != None:
		#			self.fertRegionalCoefs[cid] = coef
		#else:
		#	print("WARNING fertilization regional coefficients ", self.fertCoefByCatchments, " does not exist!")

	def readForestBiomass(self):
		import pandas as pnd
		DataFileName= getattr(settings,"DataFile_FORESTBIOMASS",None)
		if DataFileName is not None:
			print(f"Reading forest biomass from {DataFileName}")
			df = pnd.read_csv(DataFileName[0],"\t")
			df = df[["swat_id","biomass"]]
			for row in df.itertuples():
				self.forestBiomass[row.swat_id] = row.biomass
		else:
			print(f"Reading forest biomass from {self.FORESTBIOMASS_TABLE}")
			engine = settings.pg_engine()
			SQLtxt="SELECT {fields} FROM {TBL};".format(
						TBL=PG_helper.getCompleteTableName(self.FORESTBIOMASS_TABLE),
						fields=",".join(["SWAT_ID","BIOMASS"]))
			with engine.connect() as con:
				rs = con.execute(SQLtxt)
				for lucode,BIOMASS in rs:
					self.forestBiomass[lucode] = BIOMASS
			engine = None

		#DB = MDBconnection(self.FORESTBIOMASS_TABLE["DB"])
		#DB.RunSQL("select * from {0}".format(self.FORESTBIOMASS_TABLE["Table"]), commit=False)
		#rows = DB.fetchDictall()
		#for row in rows:
		#	lucode = row["SWAT_ID"]
		#	self.forestBiomass[lucode] = row["BIOMASS"]
		#DB.disconnect()
		#del DB

def updateManagement(self):
	"""
	function of mdbSetup.TMdbsetup object that update fertilization per HRU
	"""
	print("Updating management practices...")
	self.MDBconnection.RunSQL("delete * from mgt2") ## deleting existing management practices
	defaultmgtproj = self.watershed.project.mgtproj ## management project object
	for cment in self.watershed.catchments:
		for hru in cment.HRUs:
			mgtproj = hru.cropmanagement if hru.cropmanagement!=None else defaultmgtproj						
			if hru.landuse.code in mgtproj.data:
				mgtdata = mgtproj.data[hru.landuse.code]
				groupcode = mgtdata.luclass.upper()
				if groupcode  in settings.agriculturalgroups:
					## agricultural land use group
					fert = mgtproj.getFertAmountHRU(hru) ## amount of mineral fertilizer
					if fert == None:
						fert = (0.0, 0.0)																					
					manure = mgtproj.getManureAmountHRU(hru) ## amount of manure
					if manure == None:
						manure = (0.0, 0.0)																					
					#print hru.id,largefarmfraction
					for opnpk in sorted(mgtdata.operations):
						row = {}
						op = mgtdata.operations[opnpk]
						hu = op[1]
						if type(hu) is tuple:
							row["MONTH"] = hu[0]
							row["DAY"] = hu[1]
						else:
							row["HUSC"] = hu
						value_string = op[4] if len(op)>4 else ""																		
						#if (op[0]=="Phos"):
						#	print "Phos",hru.id,cment.localsubbasinnr,hru.HRUnumSubbasin,hu,fert[1]
						## planting
						if (op[0] == "P") and (groupcode == settings.groupCodeAgriculture):
							row["MGT_OP"] = 1
							## set here crop code, plant_ID will at the end of the function by update sql statement
							row["CROP"] = hru.landuse.code if value_string=="" else value_string
							plantid = mgtproj.plantIDs.get(row["CROP"]) ## check which plant is planted
							if plantid!=None:
								row["PLANT_ID"] = plantid
							else:
								row["MGT_OP"] = None
							row["HEATUNITS"] = op[2]
						## mineral phosphorus application
						elif (op[0] == "Phos") and (fert != None) and (fert[1] > 0.0):
							row["MGT_OP"] = 3
							row["FERT_ID"] = settings.management_vars["ID_MineralP"]
							if value_string != "":
								fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
								row["FRT_KG"] = fert_override[1]*op[2] ## amount of fertilizer multiplied by fraction
							else:
								row["FRT_KG"] = fert[1]*op[2] ## amount of fertilizer multiplied by fraction
							row["FRT_SURFACE"] = 0.0 ## default value (20% to the top remainder to 1st soil layer)
						## mineral nitrogen application
						elif (op[0] == "Nitr") and (fert != None) and (fert[0] > 0.0):
							row["MGT_OP"] = 3
							row["FERT_ID"] = settings.management_vars["ID_MineralN"]
							if value_string != "":
								fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
								row["FRT_KG"] = fert_override[0]*op[2] ## amount of fertilizer multiplied by fraction
							else:
								row["FRT_KG"] = fert[0]*op[2] ## amount of fertilizer multiplied by fraction
							row["FRT_SURFACE"] = 0.0 ## default value (20% to the top remainder to 1st soil layer)
						elif (op[0] == "Cfert") and (fert != None) and (fert[0] > 0.0): ## continuos fertilization
							row["MGT_OP"] = 14
							#row["CFRT_ID"] = settings.management_vars["ID_Manure"]
							row["CFRT_ID"] = settings.management_vars["ID_MineralN"]
							days_to_fertilize = op[3] ## days of continuos fertilization																				   
							row["FERT_DAYS"] = days_to_fertilize
							row["IFRT_FREQ"] = 1 
							if value_string != "":
								fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
								row["CFRT_KG"] = fert_override[0]*op[2]/days_to_fertilize
							else:
								row["CFRT_KG"] = fert[0]*op[2]/days_to_fertilize
						elif (op[0] == "Manure") and (manure != None) and (manure[0] > 0.0):
							row["MGT_OP"] = 3
							if op[3] == None:
								row["FERT_ID"] = settings.management_vars["ID_Manure"] ## default manure fertilizer identifier
							else:
								row["FERT_ID"] = int(op[3]) ## manure fertilizer identifier taken from management table
							if value_string == "FIXED":
								row["FRT_KG"] = op[2] ## amount of manure taken from value field without taking into account landuse
							else:
								row["FRT_KG"] = manure[0]*op[2] ## amount of fertilizer multiplied by fraction, manure is in Nitrogen units!
							row["FRT_SURFACE"] = 0.0 ## default value (20% to the top remainder to 1st soil layer)
						elif op[0] == "H":
							if groupcode == settings.groupCodeAgriculture:
								## harvest&kill for agricultural (not pastures)
								row["MGT_OP"] = 5
							#elif groupcode==settings.groupCodePastures: ## hay cutting on pastures
						elif op[0] == "K":
							if groupcode == settings.groupCodeAgriculture:
								## kill for agricultural (not pastures)
								row["MGT_OP"] = 8
						elif op[0] == "T":
							## tillage operation
							row["MGT_OP"] = 6
							top = int(op[2]) - 1  ## tillage identifiers from 1 in db, but from 0 in settings.management_vars["ID_Tillage"]
							row["TILLAGE_ID"] = settings.management_vars["ID_Tillage"][top] ## tillage identifier from till table in SWAT_DB
						elif op[0] == "HO": ## harvest only
							row["MGT_OP"] = 7 ## harvest only operation
							row["IHV_GBM"] = 1 ## grain harvest
							row["HARVEFF"] = 0.0 ## harvest efficiency
							row["HI_OVR"] = 0.0 # harvest index override
						elif op[0] == "Mowing":
							row["MGT_OP"] = 7 ## harvest only operation for hay cutting
							row["IHV_GBM"] = 0 ## biomass harvest
							row["HARVEFF"] = 0.0 ## harvest efficiency
							row["HI_OVR"] = 0.0 # harvest index override
						elif op[0] == "E": ## end of the year
							row["MGT_OP"] = 0
						#print "CMENT:" ,cment.localsubbasinnr, hru.HRUnumSubbasin
						#print "MANAGEMENT OP:", row
						if len(row) > 0 and row.get("MGT_OP") is not None:
							#print row
							self.RunInsertSQL('mgt2', cment.localsubbasinnr, hru.HRUnumSubbasin, row)					
					if groupcode == settings.groupCodePasture:
					## pastures - set growing
						row = {}
						row["IGRO"] = 1 # growing flag
						#row["PLANT_ID"]  # PLANT_ID already set in function FillMGTParameters
						row["BIO_INIT"] = settings.management_vars["past_bioinit"] ## initial dry biomass
						row["PHU_PLT"] = mgtdata.PHU if mgtdata.PHU != None else settings.management_vars["past_phu"] ##  pasture  PHU
						plantid = mgtproj.plantIDs.get(mgtdata.plantcode) ## check which plant is planted
						if plantid!=None:
							row["PLANT_ID"] = plantid
						self.RunUpdateSQL('mgt1', cment.localsubbasinnr, hru.HRUnumSubbasin, row)
					elif mgtdata.PHU != None: ## winter crops - set PHU and growing flag
						row = {}																								 
						row["IGRO"] = 1 # growing flag
						row["PHU_PLT"] = mgtdata.PHU
						plantid = mgtproj.plantIDs.get(mgtdata.plantcode) ## check which plant is planted
						if plantid!=None:
							row["PLANT_ID"] = plantid
						self.RunUpdateSQL('mgt1', cment.localsubbasinnr, hru.HRUnumSubbasin, row)
				elif groupcode == settings.groupCodeForest:
					## forests
					row = {}
					row["IGRO"] = 1 # growing flag
					#row["PLANT_ID"]  # PLANT_ID already set in function FillMGTParameters
					if hru.landuse.code in mgtproj.forestBiomass:
						row["BIO_INIT"] = mgtproj.forestBiomass[hru.landuse.code] ## initial dry biomass
					else:
						row["BIO_INIT"] = settings.management_vars["frst_bioinit"] ## initial dry biomass
					row["PHU_PLT"] = mgtdata.PHU if mgtdata.PHU != None else settings.management_vars["frst_phu"] ##  forest  PHU
					plantid = mgtproj.plantIDs.get(mgtdata.plantcode) ## check which plant is planted
					if plantid!=None:
						row["PLANT_ID"] = plantid
					self.RunUpdateSQL('mgt1', cment.localsubbasinnr, hru.HRUnumSubbasin, row)
				elif groupcode == settings.groupCodeWetland:																
					row = {}
					row["IGRO"] = 1 # growing flag
					#row["PLANT_ID"]  # PLANT_ID already set in function FillMGTParameters
					if hru.landuse.code in mgtproj.forestBiomass:
						row["BIO_INIT"] = mgtproj.forestBiomass[hru.landuse.code] ## initial dry biomass
					else:
						row["BIO_INIT"] = settings.management_vars["wetl_bioinit"] ## initial dry biomass
					row["PHU_PLT"] = mgtdata.PHU if mgtdata.PHU != None else settings.management_vars["wetl_phu"] ##  wetland  PHU
					plantid = mgtproj.plantIDs.get(mgtdata.plantcode) ## check which plant is planted
					if plantid!=None:
						row["PLANT_ID"] = plantid
					self.RunUpdateSQL('mgt1', cment.localsubbasinnr, hru.HRUnumSubbasin, row)
				elif groupcode in (settings.groupCodeBarren, settings.groupCodeUrban):
					row = {}
					row["IGRO"] = 1 # growing flag
					row["BIO_INIT"] = settings.management_vars["past_bioinit"]
					row["PHU_PLT"] = settings.management_vars["past_phu"] ##  pasture  PHU
					plantid = mgtproj.plantIDs.get(mgtdata.plantcode) ## check which plant is planted
					if plantid!=None:
						row["PLANT_ID"] = plantid
					self.RunUpdateSQL('mgt1', cment.localsubbasinnr, hru.HRUnumSubbasin, row)
	## convert crop code to plant_Id from crop table
	#self.LinkCrop()
	#sql = "update mgt2 inner join {table} on {table}.cpnm=mgt2.crop set PLANT_ID={table}.ICNUM".format(table=settings.CROP_TABLE["Table"])
	#self.MDBconnection.RunSQL(sql, True)
	self.MDBconnection.connection.commit()

def LoadAlternativeManagement(project, mgtid, management_def):
	if mgtid not in project.alternative_managements:
		mng_alternative = copy.copy(project.mgtproj)
		print(f'Loading alternative managements for {mgtid}: {management_def}')
		mngtable = management_def.get('plantnmg')
		luclasstable=  management_def.get('luclass')
		if mngtable != None:
			mng_alternative.PLANTMGT_TABLE = mngtable
		if luclasstable != None:
			mng_alternative.PLANTLUCLASSES_TABLE = luclasstable
	## read from DB
		if mng_alternative.AlternativeManagementFromDB(mngtable, luclasstable):
			project.alternative_managements[mgtid] = mng_alternative

def LoadAlternativeManagements(project, alternative_managements):
	"""
	:param project:
	:param managementtables:
	:param LUtables:
	:param managementset:
	:return:
	"""
	project.alternative_managements.clear()
	alternativeIDs = set()
	alternativeIDs.update([mid for mid in alternative_managements])
	for mid in alternativeIDs:
		mng_alternative = copy.copy(project.mgtproj)
		tab = alternative_managements.get(mid)
		for mdef in tab:
			print(f'Loading alternative managements for {mid}: {mdef}')
			mngtable = mdef.get('plantnmg')
			luclasstable=  mdef.get('luclass')
			if mngtable != None:
				mng_alternative.PLANTMGT_TABLE = mngtable
			if luclasstable != None:
				mng_alternative.PLANTLUCLASSES_TABLE = luclasstable
		## read from DB
			if mng_alternative.AlternativeManagementFromDB(mngtable, luclasstable):
				project.alternative_managements[mid] = mng_alternative

def IsArable(hru):
	"""
	isARABLE ==  hru landuse class is Agricultural (and not(!) pasture)
	"""
	result = False
	mgtdata = hru.getcropmanagementEntry()
	if mgtdata != None:
		groupcode = mgtdata.luclass.upper()
		if groupcode  in settings.groupCodeAgriculture:
			result = True
	return result

def IsAgricultural(hru):
	"""
	IsAgricultural ==  hru landuse class is Agricultural or Pasture
	"""
	result = False
	mgtdata = hru.getcropmanagementEntry()
	if mgtdata != None:
		groupcode = mgtdata.luclass.upper()
		if groupcode  in settings.agriculturalgroups:
			result = True
	return result
