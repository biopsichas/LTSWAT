
# -*- coding: utf-8 -*-
"""
Created on Wed May 07 11:20:59 2014

@author: Juris
"""
import os
#import arcpy,gdbtools
import settings
import GDAL_helper
import PG_helper
import geopandas as gpnd

def ElevationAtNodes():
	"""
	 function extracts DEM values at nodal points for calculation of river slopes
	"""
	print("Preparing elevation at nodes")
	con = settings.pg_engine()
	sql = r'SELECT * from "{0}".{1}'.format(settings.RiverNodeFile[0],settings.RiverNodeFile[1])
	gdf = gpnd.read_postgis(sql, con, geom_col='shape')#,crs='EPSG:3346')
	geom = gdf["shape"]
	coords = [(x,y) for x, y in zip(geom.x, geom.y)]
	res = GDAL_helper.ExtractValuesFromRaster(settings.DEMFile,coords)
	gdf["from_dem"] = res
	gdf.to_postgis(settings.nodeElevationFile[1].lower(), con, schema=settings.nodeElevationFile[0], if_exists='replace')
	con=None
	print("Elevation at nodes prepared")
	
def CalcRiverWidthDepth():
	RDC = getattr(settings,"RiversData",None)
	if RDC is None:
		return None

	#DataFileName= getattr(RDC,"DataFileShortestDist","None")
	#if DataFileName is not None:
	#	print(f"Copy data from {DataFileName} to {RDC.TableShapesShortestDist}")
	#	PG_helper.copyData2Database(RDC.TableShapesShortestDist[0],RDC.TableShapesShortestDist[1],DataFileName[0],DataFileName[1])

	#if DataFileName is not None:
	#	print(f"Delete table {RDC.TableShapesShortestDist}")
	#	PG_helper.DropTable(RDC.TableShapesShortestDist[0],RDC.TableShapesShortestDist[1])
	engine = settings.pg_engine()
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL}
	(	count double precision,
		mean double precision,
		std double precision,
		min double precision,
		max double precision,
		raster_id integer,
		catchmentid bigint);
	""".format(resTBL=PG_helper.getCompleteTableName(settings.segmentDepthTable))
	PG_helper.executeSQL(SQLtxt,engine=engine)

	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE IF NOT EXISTS {resTBL}
	(	id integer,
		catchmentid bigint,
		segmentid bigint,
		shape geometry,
		area double precision,
		perimeter double precision,
		width double precision,
		lwidth double precision);
	""".format(resTBL=PG_helper.getCompleteTableName(settings.riverPolyCatchmentIntersect))
	#DataFileName= getattr(RDC,"DataFileDepthWidth","None")
	#if DataFileName is not None:
	#	print(f"Copy data from {DataFileName} to {RDC.TableShapesDepthWidth}")
	#	PG_helper.copyData2Database(RDC.TableShapesDepthWidth[0],RDC.TableShapesDepthWidth[1],DataFileName[0],DataFileName[1])
	#if DataFileName is not None:
	#	print(f"Delete table {RDC.TableShapesDepthWidth}")
	#	PG_helper.DropTable(RDC.TableShapesDepthWidth[0],RDC.TableShapesDepthWidth[1])

def CalcRiverWidthFromPolygons():
	if getattr(settings,"RiversPolygons",None) is None:
		return None
	print("Calculating river width from GDR10LT polygons")
	engine = settings.pg_engine()
	temp1 = ("public","river_Temp_table_001")
	temp2 = ("public","river_Temp_table_002")
	temp3 = ("public","river_Temp_table_003")
	temp4 = ("public","river_Temp_table_004")
	temp5 = ("public","river_Temp_table_005")
	## 3.1.selecting water polygons
	#arcpy.MakeFeatureLayer_management(settings.RiversPolygons,"PLOTAI_Layer","GKODAS LIKE 'hd%'")
	## 3.2 intersecting with catchments
	#tempnameIntersect="_i".join(os.path.splitext(settings.GDRintersectCatchments))
	#arcpy.Intersect_analysis(["PLOTAI_Layer",settings.CatchmentFile],tempnameIntersect,"ALL","#","INPUT")
	#-- Query returned successfully in 15 min 55 secs.
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p1.{idf},p2.{ctchidf},
	CASE WHEN ST_CoveredBy(p1.shape, p2.shape) 
	THEN p1.shape ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape 
	FROM {rvrTBL} AS p1 JOIN {ctchTBL} AS p2 
	ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) )
	""".format(resTBL=PG_helper.getCompleteTableName(temp1),
				rvrTBL=PG_helper.getCompleteTableName(settings.RiversPolygons),
				ctchTBL=PG_helper.getCompleteTableName(settings.CatchmentFile),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				idf=getattr(settings,"RiversPolyIdField","objectid"))
	if False:
		SQLtxt=SQLtxt+"""WHERE p1.GKODAS LIKE 'hd%%';"""
	else:
		SQLtxt=SQLtxt+";"
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 3.3 spatial join to select polygons for main rivers
	#tempnameJoin="_j".join(os.path.splitext(settings.GDRintersectCatchments))
	#arcpy.SpatialJoin_analysis(tempnameIntersect,settings.RiverSegmentFile,tempnameJoin,
	#"JOIN_ONE_TO_ONE","KEEP_ALL",
	#"{cid} {cid} true true false 4 Long 0 0 ,First,#,{isect},{cid},-1,-1;{sid} {sid} true true false 4 Long 0 0 ,First,#,{segf},{sid},-1,-1".format(
	#cid=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
	#sid=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
	#isect=tempnameIntersect,segf=settings.RiverSegmentFile),"INTERSECT","#","#")
	## 3.4. select only main river polygons
	#arcpy.MakeFeatureLayer_management(tempnameJoin,"tempJoin","{#} IS NOT null".format(sid=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"]))
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p1.{ridf},p1.{ctchidf},p2.{segidf},p1.shape
	FROM {rvrTBL} AS p1 JOIN {segTBL} AS p2 
	ON ((p1.{ctchidf}=p2.{segidf}) AND ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape));
	-- Query returned successfully in 30 secs 672 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(temp2),
				rvrTBL=PG_helper.getCompleteTableName(temp1),
				segTBL=PG_helper.getCompleteTableName(settings.RiverSegmentFile),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				ridf=getattr(settings,"RiversPolyIdField","objectid"))
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 3.5 Dissolve
	#arcpy.Dissolve_management("tempJoin",settings.GDRintersectCatchments,settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],"#","MULTI_PART","DISSOLVE_LINES")
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT min({ctchidf}) as {ctchidf},{segidf}, ST_Union(shape) as shape 
	FROM {rvrTBL} GROUP BY {segidf};
	-- Query returned successfully in 15 secs 602 msec
	""".format(resTBL=PG_helper.getCompleteTableName(settings.GDRintersectCatchments),
				rvrTBL=PG_helper.getCompleteTableName(temp2),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 3.6. calculate width=2*area/perimeter
	#arcpy.AddField_management(settings.GDRintersectCatchments,settings.fieldnameWidth,"DOUBLE","#","#","#","#","NULLABLE","NON_REQUIRED","#")
	#arcpy.CalculateField_management(settings.GDRintersectCatchments,settings.fieldnameWidth,"2* !Shape_Area! / !Shape_Length!","PYTHON_9.3","#")		
	## 3.7 export widths to table
	#dw=os.path.split(settings.riverWidthGDR_table)
	#arcpy.TableToTable_conversion(settings.GDRintersectCatchments,dw[0],dw[1],"#",
	#"{cid} {cid} true true false 4 Long 0 0 ,First,#,{cf},{cid},-1,-1;{cw} {cw} true true false 8 Double 0 0 ,First,#,{cf},{cw},-1,-1".format(
	#	cf=settings.GDRintersectCatchments,
	#	cw=settings.fieldnameWidth,
	#	cid=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]),"#")
	SQLtxt= """
	ALTER TABLE {resTBL} 
	DROP COLUMN IF EXISTS area,
	DROP COLUMN IF EXISTS perimeter,
	DROP COLUMN IF EXISTS {wf},
	DROP COLUMN IF EXISTS lwidth;

	ALTER TABLE {resTBL} 
	ADD COLUMN area double precision,
	ADD COLUMN perimeter double precision,
	ADD COLUMN {wf} double precision,
	ADD COLUMN lwidth double precision;

	WITH 
	tbl1 AS (SELECT {segidf},ST_Perimeter(shape) as perimeter, ST_Area(shape) as area From {resTBL}),
	tbl2 AS (SELECT *,2*area/perimeter as {wf} From tbl1)
	UPDATE {resTBL} SET (area,perimeter,{wf})=(SELECT area,perimeter,{wf} FROM tbl2 WHERE {resTBL}.{segidf} = tbl2.{segidf});

	UPDATE {resTBL} SET (lwidth)=(SELECT {resTBL}.perimeter/2/{segTBL}.{lenf} FROM {segTBL} WHERE {resTBL}.{segidf} = {segTBL}.{segidf});
	-- Query returned successfully in 2 secs 481 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(settings.GDRintersectCatchments),
			segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
			segTBL =PG_helper.getCompleteTableName(settings.RiverSegmentFile),
			lenf=settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],
			wf=settings.fieldnameWidth)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	PG_helper.DropTable(temp1,engine = engine)
	PG_helper.DropTable(temp2,engine = engine)
	PG_helper.DropTable(temp3,engine = engine)
	PG_helper.DropTable(temp4,engine = engine)
	PG_helper.DropTable(temp5,engine = engine)
	engine = None
	print("CalcRiverWidthFromPolygons done")



def CalcRiverWidthDepthFromFloodprojectresults():
	if getattr(settings,"riverFPPolygons",None) is None:
		return None
	print("Calculating river width and depth from flood project results")
	engine = settings.pg_engine()
	temp1 = ("public","river_Temp_table_001")
	temp2 = ("public","river_Temp_table_002")
	temp3 = ("public","river_Temp_table_003")
	temp4 = ("public","river_Temp_table_004")
	temp5 = ("public","river_Temp_table_005")
	
	## 2.1. intersection of river polygons with catchments
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p1.{idf},p2.{ctchidf},
	CASE WHEN ST_CoveredBy(p1.shape, p2.shape) 
	THEN p1.shape ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape 
	FROM {rvrTBL} AS p1 LEFT OUTER JOIN {ctchTBL} AS p2 
	ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) );
	-- Query returned successfully in 3 min 30 secs.
	""".format(resTBL=PG_helper.getCompleteTableName(temp1),
				rvrTBL=PG_helper.getCompleteTableName(settings.riverFPPolygons),
				ctchTBL=PG_helper.getCompleteTableName(settings.CatchmentFile),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				idf="id")
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 2.2. spatial join with river segments to identify polygons belonging to main channels
	## 2.3. filter only those polygons intersecting river
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p1.{ridf},p1.{ctchidf},p2.{segidf},p1.shape
	FROM {rvrTBL} AS p1 JOIN {segTBL} AS p2 
	ON ((p1.{ctchidf}=p2.{segidf}) AND ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape));
	-- Query returned successfully in 2 secs 783 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(temp2),
				rvrTBL=PG_helper.getCompleteTableName(temp1),
				segTBL=PG_helper.getCompleteTableName(settings.RiverSegmentFile),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				ridf="id")
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 2.4. Make Buffer around model river segments (250 m)
	SQLtxt = """DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT {segidf},{segidf} as {ctchidf}, ST_Buffer(shape, {buffer}) as shape FROM {segTBL};
	-- Query returned successfully in 32 secs 648 msec.
	""".format(	segTBL=PG_helper.getCompleteTableName(settings.RiverSegmentFile),
				resTBL=PG_helper.getCompleteTableName(settings.riverBuffer2File),
				buffer=settings.riverBuffer2, 
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 2.5. clip by buffered segments
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p1.{ridf},p1.{ctchidf},p1.{segidf},
	ST_Multi(ST_Intersection(p1.shape, p2.shape)) AS shape
	FROM {rvrTBL} AS p1 JOIN {segTBL} AS p2 
	ON (p1.{segidf}=p2.{segidf}) AND (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape));
	-- Query returned successfully in 2 secs 220 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(temp3),
				rvrTBL=PG_helper.getCompleteTableName(temp2),
				segTBL=PG_helper.getCompleteTableName(settings.riverBuffer2File),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				ridf="id")
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 2.6 dissolve clipped polygons
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT min({ridf}) as {ridf},min({ctchidf}) as {ctchidf},{segidf}, ST_Union(shape) as shape 
	FROM {rvrTBL} GROUP BY {segidf};
	-- Query returned successfully in 506 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(settings.riverPolyCatchmentIntersect),
				rvrTBL=PG_helper.getCompleteTableName(temp3),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				ridf="id")
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	## 2.7 add field for storing width, calculate width=2*Area/Perimeter
	## Perimeter/2/SegmentLength
	SQLtxt= """
	ALTER TABLE {resTBL} 
	DROP COLUMN IF EXISTS area,
	DROP COLUMN IF EXISTS perimeter,
	DROP COLUMN IF EXISTS {wf},
	DROP COLUMN IF EXISTS lwidth;

	ALTER TABLE {resTBL} 
	ADD COLUMN area double precision,
	ADD COLUMN perimeter double precision,
	ADD COLUMN {wf} double precision,
	ADD COLUMN lwidth double precision;

	WITH 
	tbl1 AS (SELECT {segidf},ST_Perimeter(shape) as perimeter, ST_Area(shape) as area From {resTBL}),
	tbl2 AS (SELECT *,2*area/perimeter as {wf} From tbl1)
	UPDATE {resTBL} SET (area,perimeter,{wf})=(SELECT area,perimeter,{wf} FROM tbl2 WHERE {resTBL}.{segidf} = tbl2.{segidf});

	UPDATE {resTBL} SET (lwidth)=(SELECT {resTBL}.perimeter/2/{segTBL}.{lenf} FROM {segTBL} WHERE {resTBL}.{segidf} = {segTBL}.{segidf});
	-- Query returned successfully in 253 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(settings.riverPolyCatchmentIntersect),
			segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
			segTBL =PG_helper.getCompleteTableName(settings.RiverSegmentFile),
			lenf=settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],
			wf=settings.fieldnameWidth)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)

	## 2.8 calculate depth of river segments
	lengthfraction=0.5
	SQLtxt="""SELECT * FROM {tbl} where lwidth>{lfract}""".format(
		tbl=PG_helper.getCompleteTableName(settings.riverPolyCatchmentIntersect),
		lfract=lengthfraction)
	shapeTable = ("public","rivers_id_shape_001")
	lookupTable = ("public","rivers_id_lookup_001")
	raster_ID_field = "raster_id"
	id_Field=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()
	PG_helper.createShapeTable4RasterizationSelect(
		result_raster_lookupTBL=lookupTable,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=id_Field,
		selectSQLtxt=SQLtxt,
		engine = engine)
	print("Table 4 rasterization prepared")
	#Query returned successfully in 108 msec.
	shapeDS = settings.OGR_pgdataset()
	tempZonalRaster = settings.riverDepthGrid + ".temp.zonal.tif"
	GDAL_helper.rasterizeShapesTemplateRaster(settings.riverDepthGrid, tempZonalRaster,shapeDS, shapeTable[1], raster_ID_field)
	stat = GDAL_helper.rasterZonalStat(tempZonalRaster,settings.riverDepthGrid)
	stat[id_Field]=-1
	PG_helper.DropTable(settings.segmentDepthTable[1],settings.segmentDepthTable[0],engine)
	stat.to_sql("{0}".format(settings.segmentDepthTable[1]),con=engine,
			 schema='{0}'.format(settings.segmentDepthTable[0]),index=False )
	SQLtxt="""UPDATE {statTBL} SET ({id_Field})=(SELECT {id_Field} FROM {lookupTBL} 
	WHERE {statTBL}.{raster_ID_Field} = {lookupTBL}.{raster_ID_Field})""".format(
		lookupTBL=PG_helper.getCompleteTableName(lookupTable),
		statTBL=PG_helper.getCompleteTableName(settings.segmentDepthTable),
		id_Field=id_Field,raster_ID_Field=raster_ID_field)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	PG_helper.DropTable(shapeTable,engine = engine)
	PG_helper.DropTable(lookupTable,engine = engine)
	PG_helper.DropTable(temp1,engine = engine)
	PG_helper.DropTable(temp2,engine = engine)
	PG_helper.DropTable(temp3,engine = engine)
	PG_helper.DropTable(temp4,engine = engine)
	PG_helper.DropTable(temp5,engine = engine)
	GDAL_helper.removeFileIfExists(tempZonalRaster)
	engine=None
	print("CalcRiverWidthDepthFromFloodprojectresults done")

def TransferringManningsCoefficients():
	DataFileName= getattr(settings,"DataFileManning","None")
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.ManningCoefFile}")
		PG_helper.copyData2Database(settings.ManningCoefFile[0],settings.ManningCoefFile[1],DataFileName[0],DataFileName[1])
	print(f"Transferring Manning's coefficients from {settings.ManningCoefFile}")
	engine = settings.pg_engine()
	temp1 = ("public","river_Temp_table_001")
	temp2 = ("public","river_Temp_table_002")
	temp3 = ("public","river_Temp_table_003")
	temp4 = ("public","river_Temp_table_004")
	temp5 = ("public","river_Temp_table_005")

	#gdbtools.CreateDataWorkspace(settings.riverBuffer1File)
	#gdbtools.CreateDataWorkspace(settings.segmentManningtable)
	## 1.1. Make [small] Buffer around model river segments
	#	arcpy.Buffer_analysis(settings.RiverSegmentFile,settings.riverBuffer1File,"{0} Meters".format(settings.riverBuffer1),"FULL","FLAT","NONE","#")
	## 1.2 intersect buffers around river segments with polyline feature class of Manning's coefficients
	#	tempFC="in_memory/riverisect"
	#tempFC=settings.projectDir+"GIS/riverParam.gdb/rivermannisect"
	#arcpy.Intersect_analysis([settings.ManningCoefFile,settings.riverBuffer1File],tempFC,"ALL","#","INPUT")
	SQLtxt = """DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT {segidf},{segidf} as {ctchidf}, ST_Buffer(shape, {buffer}) as shape FROM {segTBL};
	-- Query returned successfully in 7 secs 573 msec.
	""".format(	segTBL=PG_helper.getCompleteTableName(settings.RiverSegmentFile),
				resTBL=PG_helper.getCompleteTableName(settings.riverBuffer1File),
				buffer=settings.riverBuffer1, 
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT p2.{ctchidf}, p2.{segidf}, p1.{mannf}, ST_Intersection(p1.shape, p2.shape) as shape 
	FROM {mannTBL} AS p1 JOIN {rvrTBL} AS p2 ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) );
	-- Query returned successfully in 15 min 55 secs.
	""".format(resTBL=PG_helper.getCompleteTableName(temp1),
				rvrTBL=PG_helper.getCompleteTableName(settings.riverBuffer1File),
				mannTBL=PG_helper.getCompleteTableName(settings.ManningCoefFile),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				mannf=settings.fieldNameManningCoef)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)

	## 1.3 add fields for weighted calculation of Manning's coefficient (averaging): SumLen
	#arcpy.AddField_management(tempFC,"SumLen","DOUBLE","#","#","#","#","NULLABLE","NON_REQUIRED","#")
	#arcpy.CalculateField_management(tempFC,"SumLen","!{0}!*!Shape_Length!".format(settings.fieldNameManningCoef),"PYTHON_9.3","#")
	## 1.4. calculate sums of SumLen and Shape_length over each river segment
	#arcpy.Statistics_analysis(tempFC,settings.segmentManningtable,"SumLen SUM;Shape_Length SUM",
	#					   settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])
	## 1.5 add Manning coef field and calculate it
	#arcpy.AddField_management(settings.segmentManningtable,settings.fieldNameManningCoef,
	#					   "DOUBLE","#","#","#","#","NULLABLE","NON_REQUIRED","#")
	#arcpy.CalculateField_management(settings.segmentManningtable,settings.fieldNameManningCoef,
	#							 "!SUM_SumLen!/ !SUM_Shape_Length!","PYTHON_9.3","#")
	lengthfraction=0.2
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS SELECT min({ctchidf}) as {ctchidf},{segidf},
	AVG({mannf}) as avg_mann, SUM(ST_Length(shape)) as {lenf},
	SUM({mannf} * ST_Length(shape))/SUM(ST_Length(shape)) as {mannf}, ST_Union(shape) as shape 
	FROM {rvrTBL} GROUP BY {segidf};
	-- Query returned successfully in 408 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(settings.segmentManningtable),
				rvrTBL=PG_helper.getCompleteTableName(temp1),
				ctchidf=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
				mannf=settings.fieldNameManningCoef,
				lenf=settings.WatershedDefinitionVars["FIELDNAME_LENGTH"])
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	SQLtxt= """
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS rel_length;
	ALTER TABLE {resTBL} ADD COLUMN rel_length double precision;
	UPDATE {resTBL} SET (rel_length)=(SELECT {resTBL}.{lenf}/{segTBL}.{lenf} FROM {segTBL} WHERE {resTBL}.{segidf} = {segTBL}.{segidf});
	-- Query returned successfully in 172 msec.
	""".format(resTBL=PG_helper.getCompleteTableName(settings.segmentManningtable),
			segTBL =PG_helper.getCompleteTableName(settings.RiverSegmentFile),
			segidf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
			lenf=settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],
			lfractf=lengthfraction)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	SQLtxt="DELETE FROM {resTBL} WHERE rel_length<{lfractf};".format(
		resTBL=PG_helper.getCompleteTableName(settings.segmentManningtable),
		lenf=settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],
		lfractf=lengthfraction)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	engine = None
	PG_helper.DropTable(temp1,engine = engine)
	PG_helper.DropTable(temp2,engine = engine)
	PG_helper.DropTable(temp3,engine = engine)
	PG_helper.DropTable(temp4,engine = engine)
	PG_helper.DropTable(temp5,engine = engine)

	if DataFileName is not None:
		print(f"Delete table {settings.ManningCoefFile}")
		PG_helper.DropTable(settings.ManningCoefFile[0],settings.ManningCoefFile[1])
	print(f"River segment Manning's coefficients table prepared in {settings.segmentManningtable}")


def PrepareRiverData():
	"""
	geospatial operations for preparation of river width and depth
	"""
	print("Start geospatial operations for preparation of river width and depth.")
	CalcRiverWidthDepthFromFloodprojectresults()
	
	CalcRiverWidthFromPolygons()

	CalcRiverWidthDepth()
	TransferringManningsCoefficients()
	print("TransferringManningsCoefficients done")

def riverWidthFromWatershedArea(area):
	"""
	function supplied by Svajunas Plunge in file Area Width Depth relationship.xlsx
	this gives river width in meters from watershed area in hectares
	I truncated quadratic approximation function at area of 40000 ha, to skip decrease of width with increasing area
	"""
	thresholdarea=40000
	a=max(min(area,thresholdarea),0)
	return -1.672673E-08*a*a + 1.673244E-03*a + 5.133688E+00

def riverDepthFromWatershedArea(area):
	"""
	function supplied by Svajunas Plunge in file Area Width Depth relationship.xlsx
	this gives river depth in meters from watershed area in hectares
	I truncated quadratic approximation function at area of 40000 ha, to skip decrease of depth with increasing area
	"""
	thresholdarea=40000
	a=max(min(area,thresholdarea),0)
	return -6.638265E-10*a*a + 5.140400E-05*a + 3.613521E-01

def readRiverParameters(self):
	"""
	function reads river width and depth to Triversegment objects
	this is method of Tproject
	"""
	## set default width and depth
	for seg in self.segments.values():
		if seg.catchment.totalarea>0.0:
			seg.width = riverWidthFromWatershedArea(seg.catchment.totalarea/1e4) ## conversion of m^2 to hectares
			seg.depth = riverDepthFromWatershedArea(seg.catchment.totalarea/1e4) ## conversion of m^2 to hectares
		else:	
			seg.width = settings.riverDefaults["defaultWidth"]
			seg.depth = settings.riverDefaults["defaultDepth"]
		seg.ManningCoef=settings.riverDefaults["defaultManningCoef"]

	## reading width obtained from GDR10LT polygons
	engine = settings.pg_engine()
	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(settings.GDRintersectCatchments),#riverWidthGDR_table),
		fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],settings.fieldnameWidth]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			cid,w = row
			c = self.catchments.get(cid)
			if c is not None:
				c.segment.width = w
	
	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(settings.segmentDepthTable),
		fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],"mean","std"]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			cid,meand,stdd = row
			c = self.catchments.get(cid)
			if c is not None:
				c.segment.depth = meand+stdd

	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(settings.segmentManningtable),
		fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],settings.fieldNameManningCoef]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			sid,m = row
			s =self.segments.get(sid)
			if s is not None:
				s.ManningCoef = m
	print("River widths,depth, ManningCoef are read")
	engine = None
