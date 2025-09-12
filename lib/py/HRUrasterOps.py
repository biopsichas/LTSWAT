import os
#import arcpy
import numpy as np
import pandas as pnd
import rasterio
#import gdbtools
import settings
import drainage
import GDAL_helper
import PG_helper
from osgeo import ogr, osr,gdal

#coordSyst=arcpy.SpatialReference()
#coordSyst.loadFromString(settings.defcoordSystTxt)
#arcpy.env.outputCoordinateSystem=coordSyst

def calculateSlopeRaster(demraster,sloperaster):
	"""
	 function for preparation of sloperaster from demraster
	 demraster (IN) - raster containing DEM
	 sloperaster (OUT) - raster that will contain slope values
	"""	
	print("Calculating slope from DEM raster:"+str(demraster))
	GDAL_helper.calculateSlope(demraster,sloperaster)
	print("Slope calculated. Slope raster file:"+str(sloperaster))

def reclassifySlope(sloperaster, slopeclassraster, slopeclasses):
	"""
	 function prepares slope class raster
	 sloperaster (IN)  - raster containing slope values
	 slopeclassraster	(OUT) - raster that will contain slopeclassnumbers
	 slope classes should be given as a list of 3 value tuples (slopefrom_inpercentrise, slopeto_inpercentrise,classnumber)
	 slope classes globally defined in variable settints.SlopeClasses	
	"""
	print("Preparing slope classification")
	print("Slope raster:"+str(sloperaster))
	print("Slope class raster:"+str(slopeclassraster))
	print("Ranges of slopes:")
	s = ""
	## sort slope classes by slopefrom
	slopeclasses.sort()
	GDAL_helper.reclassifyRaster(sloperaster, slopeclassraster, slopeclasses)
	print("Slope classification done")

def prepareCatchmentIDRaster(catchmentraster=settings.CatchmentIDRaster,
							 catchmentpolygons=settings.CatchmentFile,
							 sloperaster=settings.SlopeFile):
	"""
	 function for preparation of raster containing ids of catchments (subbasins)
	 catchmentraster (OUT)	 - raster that will contain catchmentIDs 
	 catchmentpolygons (IN) - polygon feature class containing catchment geometries and field that contains catchmentID
	 sloperaster (IN) - raster necessary for fixing the extent and cellsize
	"""
	print("Preparing catchment ID raster")
	catchfv = settings.CatchmentFileVars
	shapeTable=catchfv["TABLENAME_RASTER_SWAT_ID_SHAPES"]
	raster_ID_field=catchfv["FIELDNAME_RASTER_ID"]
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=catchfv["TABLENAME_RASTER_SWAT_ID_LOOKUP"],
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=catchfv["FIELDNAME_CATCHMENTID"],
		shapeTBL_schema=catchmentpolygons[0],#settings.LandUse.TableShapes[0], 
		shapeTBL=catchmentpolygons[1],#settings.LandUse.TableShapes[1], 
		geom_col="shape",res_geom_col="shape",toSRID=None)
	print("catchment to SWAT:RasterIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(sloperaster, catchmentraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)
	print("Catchment ID raster prepared")

def prepareLUGroupsraster():
	print("Preparing landuse groups raster")
	lu = settings.LandUse
	schema = lu.TableShapes[0]
	#settings.Fert.PLANTLUCLASSES
	engine = settings.pg_engine()
	SQLtxt = """ DROP TABLE IF EXISTS {res_lookupTBL};
	CREATE TABLE {res_lookupTBL} AS WITH tbl1 as ( SELECT DISTINCT {luclassf} FROM {fert_lookupTBL})
	SELECT {luclassf}, (ROW_NUMBER() OVER(ORDER BY {luclassf})) as {ridf} FROM tbl1 ORDER BY {luclassf};""".format(
		src_lookupTBL=PG_helper.getCompleteTableName((schema,lu.TABLENAME_RASTER_SWAT_ID_LOOKUP)),
		fert_lookupTBL=PG_helper.getCompleteTableName(settings.Fert.PLANTLUCLASSES),
		res_lookupTBL=PG_helper.getCompleteTableName((schema,lu.TABLENAME_RASTER_LUGROUPS_ID_LOOKUP)),
		luclassf =lu.FIELDNAME_LUGROUPNAME,#"luclass"
		lusgrf =lu.FIELDNAME_LUGROUPLOOKUP,#"swat_id"
		luswatf = lu.FIELDNAME_SWATLUNAME,#swatcode
		ridf =lu.FIELDNAME_RASTER_ID 
		)
	#print(SQLtxt)
	PG_helper.executeSQL(SQLtxt,engine)
	SQLtxt = """WITH p1 as (SELECT {lookup1TBL}.{luswatf},{lookup1TBL}.{ridf}, {fert_lookupTBL}.{luclassf} 
	FROM {lookup1TBL} LEFT OUTER JOIN {fert_lookupTBL} ON ({lookup1TBL}.{luswatf}={fert_lookupTBL}.{lusgrf}))
	SELECT p1.{ridf} as id1, p2.{ridf} as id2 FROM p1 LEFT OUTER JOIN {lookup2TBL} as p2 ON (p1.{luclassf}=p2.{luclassf});
	""".format(
		lookup1TBL=PG_helper.getCompleteTableName((schema,lu.TABLENAME_RASTER_SWAT_ID_LOOKUP)),
		lookup2TBL=PG_helper.getCompleteTableName((schema,lu.TABLENAME_RASTER_LUGROUPS_ID_LOOKUP)),
		fert_lookupTBL=PG_helper.getCompleteTableName(settings.Fert.PLANTLUCLASSES),
		luclassf =lu.FIELDNAME_LUGROUPNAME,#"luclass"
		lusgrf =lu.FIELDNAME_LUGROUPLOOKUP,#"swat_id"
		luswatf = lu.FIELDNAME_SWATLUNAME,#swatcode
		ridf =lu.FIELDNAME_RASTER_ID 
		)
	#print(SQLtxt)
	tbl = PG_helper.readSqlAsTable(SQLtxt,engine);
	x,y = np.array(tbl["id1"]),np.array(tbl["id2"]);
	x,idx = np.unique(x,True)
	x = x.astype(np.int32)
	y = y[idx]
	if np.max(y)<2**15:
		y=y.astype(np.int16)
	else:
		y=y.astype(np.int32)
	GDAL_helper.rasterLookup(settings.landusegroupraster, lu.Raster,x,y,noDatValDest=0)
	#x,y = np.dstack((x*3-1,x*3+1)),np.repeat(y,2) #np.dstack((x-0.5,x+0.45)),np.repeat(y,2)
	# interpolate()
	engine=None
	print("Landuse groups raster prepared")

def prepareLUraster(LUraster=settings.LandUse.Raster,
					LUfc=settings.LandUse.TableShapes,
					LUremaptable=settings.LandUse.LUvsSWATTable,
					sloperaster=settings.SlopeFile,
					DataFileShape=None,
					DataFileLOOKUP=None):
	"""
	function for preparation of raster containing LU ids and codes
	LUraster (OUT) - raster that will contain LU ids and codes
	LUfc (IN) - polygon feature class containing landuse data
	LUremaptable (IN) - lookup table relating landuses in LUfc and SWAT landuses (as defined in table settings.CROP_TABLE)
	sloperaster (IN) necessary for fixing the extent and cellsize
	"""
	if DataFileLOOKUP is not None:
		print(f"Copy data from {DataFileLOOKUP} to {LUremaptable}")
		PG_helper.copyData2Database(LUremaptable[0],LUremaptable[1],DataFileLOOKUP[0],source_layer=None, geometryType=None)

	if DataFileShape is not None:
		print(f"Copy data from {DataFileShape} to {LUfc}")
		PG_helper.copyData2Database(LUfc[0],LUfc[1],DataFileShape[0],source_layer=DataFileShape[1],geometryType=None)

	print("Preparing landuse classification raster:"+str(LUraster))
	print("Landuse polygons from "+str(LUfc))
	print("Landuse to SWAT remap table in "+str(LUremaptable))
	lu = settings.LandUse
	shapeTable=lu.TABLENAME_RASTER_SWAT_ID_SHAPES
	raster_ID_field=lu.FIELDNAME_RASTER_ID
	PG_helper.createShapeTableWithLookup4Rasterization(
		result_raster_lookupTBL=lu.TABLENAME_RASTER_SWAT_ID_LOOKUP,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		lookupTBL_schema=LUremaptable[0],#settings.LandUse.LUvsSWATTable[0], 
		lookupTBL=LUremaptable[1],#settings.LandUse.LUvsSWATTable[1], 
		lookupTBL_JoinField=lu.FIELDNAME_LANDUSENAME_RM,
		id_Field=lu.FIELDNAME_SWATLUNAME,
		shapeTBL_schema=LUfc[0],#settings.LandUse.TableShapes[0], 
		shapeTBL=LUfc[1],#settings.LandUse.TableShapes[1], 
		shapeTBL_JoinField=lu.FIELDNAME_LANDUSENAME_LU,
		geom_col="shape",res_geom_col="shape")
	print("Landuse to SWAT:swatCodeIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(sloperaster, LUraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)
	if DataFileShape is not None:
		print(f"Remove table {LUfc}")
		PG_helper.DropTable(LUfc[1],LUfc[0])
	if DataFileLOOKUP is not None:
		print(f"Remove table {LUremaptable}")
		PG_helper.DropTable(LUremaptable[1],LUremaptable[0])
	print("Landuse raster prepared")
	
def prepareLUraster_nolookup(LUraster=settings.LandUse.Raster,LUfc=settings.LandUse.TableShapes,sloperaster=settings.SlopeFile):
	"""
	function for preparation of raster containing LU ids and codes
	LUraster (OUT) - raster that will contain LU ids and codes
	LUfc (IN) - polygon feature class containing landuse data
	LUremaptable (IN) - lookup table relating landuses in LUfc and SWAT landuses (as defined in table settings.CROP_TABLE)
	sloperaster (IN) necessary for fixing the extent and cellsize
	"""
	print("Preparing landuse classification raster:"+LUraster)
	print("Landuse polygons from "+str(LUfc))
	lu = settings.LandUse
	shapeTable=lu.TABLENAME_RASTER_SWAT_ID_SHAPES
	raster_ID_field=lu.FIELDNAME_RASTER_ID
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=lu.TABLENAME_RASTER_SWAT_ID_LOOKUP,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=lu.FIELDNAME_SWATLUNAME,
		shapeTBL_schema=LUfc[0],#settings.LandUse.TableShapes[0], 
		shapeTBL=LUfc[1],#settings.LandUse.TableShapes[1], 
		geom_col="shape",res_geom_col="shape")

	print("Landuse to SWAT:swatCodeIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(sloperaster, LUraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)
	print("Landuse raster prepared")

## preparation of Soil raster
def prepareSoilraster(Soilraster, Soil_Table,Soilremaptable, sloperaster, 
					  soilInitDataFile=None,soilInitLookupDataFile=None):
	"""
	function for preparation of raster containing soil ids and codes
	Soilraster (OUT) - raster that will contain soil ids and codes
	Soilfc (IN) - polygon feature class containing soil data
	Soilremaptable (IN) - lookup table relating soils in Soilfc and SWAT soil data (as defined in table settings.USERSOIL_TABLE)
	sloperaster (IN) necessary for fixing the extent and cellsize
	"""
	USERSOILtableName = USERSOILdataFile = None
	if hasattr(settings,"Soil"):
		USERSOILdataFile = getattr(settings.Soil,"DataFileUSERSOIL",None)
		USERSOILtableName = getattr(settings.Soil,"USERSOIL_TABLE",None)
		if (USERSOILdataFile is not None) and (USERSOILtableName is not None):
			print(f"Copy data from {USERSOILdataFile} to {USERSOILtableName}")
			PG_helper.copyData2Database(USERSOILtableName[0],USERSOILtableName[1],
							USERSOILdataFile[0], USERSOILdataFile[1])
		else:
			USERSOILtableName=None
	if soilInitDataFile is not None:
		print(f"Copy data from {soilInitDataFile} to {Soil_Table}")
		PG_helper.copyData2Database(Soil_Table[0],Soil_Table[1],
							soilInitDataFile[0], soilInitDataFile[1])
	if soilInitLookupDataFile is not None:
		print(f"Copy data from {soilInitLookupDataFile} to {Soilremaptable}")
		PG_helper.copyData2Database(Soilremaptable[0],Soilremaptable[1],
							soilInitLookupDataFile[0], soilInitLookupDataFile[1])
	print(f"Preparing soil classification raster: {Soilraster}")
	print(f"Soil polygons from {Soil_Table}")
	sfv = settings.SoilFileVars
	raster_ID_field = sfv["FIELDNAME_RASTER_ID"]
	shapeTable=sfv["TABLENAME_RASTER_SWAT_ID_SHAPES"]
	if Soilremaptable is None:
		PG_helper.createShapeTable4Rasterization(
			result_raster_lookupTBL=sfv["TABLENAME_RASTER_SWAT_ID_LOOKUP"],
			result_shape_TBL=shapeTable,
			raster_ID_Field=raster_ID_field,
			id_Field=sfv["FIELDNAME_SWATSOILNAME"],
			shapeTBL_schema=Soil_Table[0],#settings.SoilFile[0], 
			shapeTBL=Soil_Table[1],#settings.SoilFile[1], 
			geom_col="shape",res_geom_col="shape")
	else:
		print(f"Soil to SWAT remap table in {Soilremaptable}")
		PG_helper.createShapeTableWithLookup4Rasterization(
			result_raster_lookupTBL=sfv["TABLENAME_RASTER_SWAT_ID_LOOKUP"],
			result_shape_TBL=shapeTable,
			raster_ID_Field=raster_ID_field,
			lookupTBL_schema=Soilremaptable[0],#settings.SoilvsSWATTable[0], 
			lookupTBL=Soilremaptable[1],#settings.SoilvsSWATTable[1], 
			lookupTBL_JoinField=sfv["FIELDNAME_SOILNAME_RM"],
			id_Field=sfv["FIELDNAME_SWATSOILNAME"],
			shapeTBL_schema=Soil_Table[0],#settings.SoilFile[0], 
			shapeTBL=Soil_Table[1],#settings.SoilFile[1], 
			shapeTBL_JoinField=sfv["FIELDNAME_SOILNAME_SO"],
			geom_col="shape",res_geom_col="shape")
	print("SOIL to SWAT:swatCodeIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(sloperaster,Soilraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)
	print("Soil raster prepared")
	if soilInitDataFile is not None:
		print(f"Delete {Soil_Table}")
		PG_helper.DropTable(Soil_Table)
	#if soilInitLookupDataFile is not None:
	#	print(f"Delete {Soilremaptable}")
	#	PG_helper.DropTable(Soilremaptable)
	#if USERSOILtableName is not None:
	#	print(f"Delete {USERSOILtableName}")
	#	PG_helper.DropTable(USERSOILtableName)

# preparation of Soil raster
def prepareSoilraster_nolookup(Soilraster,Soilfc,sloperaster):
	"""
	function for preparation of raster containing soil ids and codes
	Soilraster (OUT) - raster that will contain soil ids and codes
	Soilfc (IN) - polygon feature class containing soil data
	Soilremaptable (IN) - lookup table relating soils in Soilfc and SWAT soil data (as defined in table settings.USERSOIL_TABLE)
	sloperaster (IN) necessary for fixing the extent and cellsize
	"""
	print("Preparing soil classification raster:"+str(Soilraster))
	print("Soil polygons from "+str(Soilfc))
	
	sfv = settings.SoilFileVars
	raster_ID_field = sfv["FIELDNAME_RASTER_ID"]
	shapeTable=sfv["TABLENAME_RASTER_SWAT_ID_SHAPES"]
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=sfv["TABLENAME_RASTER_SWAT_ID_LOOKUP"],
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=sfv["FIELDNAME_SWATSOILNAME"],
		shapeTBL_schema=Soilfc[0],#settings.SoilFile[0], 
		shapeTBL=Soilfc[1],#settings.SoilFile[1], 
		geom_col="shape_1",res_geom_col="shape")

	print("SOIL to SWAT:swatCodeIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(sloperaster,Soilraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)

def PrepareGlobalHRUraster(catchmentraster,slopeclassraster,LUraster,Soilraster,globalHRUraster):
	"""	
	 function for delineation of HRUs by
	 combining catchmentID raster, slope class raster, landuse raster and soil raster into global HRU raster
		catchmentraster (IN) - raster containinng catchmentIDs (as obtained by function prepareCatchmentIDRaster)
		slopeclassraster (IN) - raster containinng slopeclass IDs (as obtained by function reclassifySlope)
		LUraster (IN) - raster containinng Landuse IDs and codes (as obtained by function prepareLUraster)
		Soilraster (IN) - raster containinng soil IDs and codes (as obtained by function prepareSoilraster)
		globalHRUraster (OUT) - raster that will contain unique combinations of 4 input rasters and corresponding lookup table
	"""
	from sqlalchemy import create_engine
	print("Combining rasters:")
	print("Catchment ID raster:"+str(catchmentraster))
	print("Slope class raster:"+str(slopeclassraster))
	print("Landuse classification raster:"+str(LUraster))
	print("Soil classification raster:"+str(Soilraster))

	so_count = None
	lu_count = None
	sl_count = np.max([sc[2] for sc in settings.SlopeClasses])+1
	engine = settings.pg_engine()
	PG_helper.create_Schema("hru",engine)
	lu_count = PG_helper.getMaxValue("raster_id","landuse_swat_raster_lookup","landuse",engine)+1
	so_count = PG_helper.getMaxValue("raster_id","soil_swat_raster_lookup","soil",engine)+1
	print({"so_count":so_count,"lu_count":lu_count,"sl_count":sl_count})
	GDAL_helper.copy2GTiffRaster(slopeclassraster,globalHRUraster,gdal.GDT_Int32,None,-1,-1)
	namedRasterBands={"c":catchmentraster,"sl":slopeclassraster,"lu":LUraster,"so":Soilraster}
	def numpyFunction(**namedArrays):
		return ((namedArrays["c"]*sl_count+(namedArrays["sl"]))*lu_count+namedArrays["lu"])*so_count+namedArrays["so"]
	GDAL_helper.rasterCalc(globalHRUraster,numpyFunction, **namedRasterBands)
	print("Global HRU raster prepared:"+str(globalHRUraster))

def prepareHRURasterID_lookupTable():
	print("HRU raster id lookup table preparing...")
	so_count = None
	lu_count = None
	sl_count = np.max([sc[2] for sc in settings.SlopeClasses])+1
	engine = settings.pg_engine()
	lu_count = PG_helper.getMaxValue("raster_id","landuse_swat_raster_lookup","landuse",engine)+1
	so_count = PG_helper.getMaxValue("raster_id","soil_swat_raster_lookup","soil",engine)+1

	stat = GDAL_helper.rasterZonalStat(settings.globalHRUraster)
	del stat["std"]
	del stat["mean"]
	del stat["min"]
	del stat["max"]
	id = np.array(stat["raster_id"])
	id_div,id_mod = np.divmod(id, so_count)
	stat['so_rid'] = id_mod
	id_div,id_mod = np.divmod(id_div,lu_count)
	stat['lu_rid'] = id_mod
	id_div,id_mod = np.divmod(id_div,sl_count)
	stat['sl_rid'] = id_mod
	stat['catch_rid'] =id_div
	print("rasterZonalStat ok")
	lookup = PG_helper.readSqlAsTable("SELECT raster_id as lu_rid,swatcode as lu FROM landuse.landuse_swat_raster_lookup",engine)
	stat = pnd.merge(stat, lookup, left_on='lu_rid', right_on='lu_rid')
	print("JOIN landuse_swat_raster_lookup ok")
	lookup = PG_helper.readSqlAsTable("SELECT raster_id as so_rid,swatcode as so FROM soil.soil_swat_raster_lookup",engine)
	stat = pnd.merge(stat, lookup, left_on='so_rid', right_on='so_rid')
	print("JOIN soil_swat_raster_lookup ok")
	lookup = PG_helper.readSqlAsTable("SELECT raster_id as catch_rid,catchmentid as catch FROM catchments.catch_raster_lookup",engine)
	stat = pnd.merge(stat, lookup, left_on='catch_rid', right_on='catch_rid')
	print("JOIN catch_raster_lookup ok")
	stat.to_sql("{0}".format('hru_rater_id_lookup'),con=engine,schema='{0}'.format('hru'),index=False,if_exists='replace',method="multi")
	print("HRU raster id lookup table prepared.")

def calculateHRUslope(globalHRUraster,sloperaster,HRUslopeTable):
	"""
	   function calculates average slope for each HRU	
	   globalHRUraster (IN) - raster that contain unique combinations of 4 input rasters and corresponding lookup table (as obtained by function PrepareGlobalHRUraster)
	   sloperaster (IN)  - raster containing slope values
	   HRUslopeTable (OUT) - table containing average slope for each HRU
	"""
	print("Calculating average terrain slope for each HRU")
	print("Global HRU raster:"+str(globalHRUraster)) 
	print("Slope raster:"+str(sloperaster))
	stat = GDAL_helper.rasterZonalStat(globalHRUraster,sloperaster,calcMean=True,calcStd=False)
	#del stat["count"]
	del stat["std"]
	#stat=pnd.DataFrame(stat,index=None)
	stat.rename(columns = {"mean":"slope"}, inplace = True)
	PG_helper.DropTable(HRUslopeTable[1],HRUslopeTable[0])
	engine = settings.pg_engine()
	stat.to_sql("{0}".format(HRUslopeTable[1]),con=engine,schema='{0}'.format(HRUslopeTable[0]),index=False )
	engine=None
	print("Average HRU slopes trasnferred to table:"+str(HRUslopeTable))

def calculateHRUelevation(globalHRUraster,DEMraster,HRUelevationTable):
	"""
	   function calculates average elevation for each HRU	
	   globalHRUraster (IN) - raster that contain unique combinations of 4 input rasters and corresponding lookup table (as obtained by function PrepareGlobalHRUraster)
	   DEMraster (IN)  - raster containing elevation values (DEM)
	   HRUelevationTable (OUT) - table containing average elevation for each HRU
	"""
	print("Calculating average terrain elevation for each HRU")
	print("Global HRU raster:"+str(globalHRUraster)) 
	print("DEM raster:"+str(DEMraster)) 
	stat = GDAL_helper.rasterZonalStat(globalHRUraster,DEMraster,calcMean=True,calcStd=False)
	del stat["count"]
	del stat["std"]
	#stat=pnd.DataFrame(stat,index=None)
	stat.rename(columns = {"mean":"elevation"}, inplace = False)
	PG_helper.DropTable(HRUelevationTable[1],HRUelevationTable[0])
	engine = settings.pg_engine()
	stat.to_sql("{0}".format(HRUelevationTable[1]),con=engine,schema='{0}'.format(HRUelevationTable[0]),index=False )
	engine=None
	print("Average HRU elevation transferred to table:"+str(HRUelevationTable))

def calculateCatchmentelevation(CatchmenRaster,DEMraster,CatchmentelevationTable):
	"""
	   function calculates average elevation for each catchment
	   globalHRUraster (IN) - raster that contain unique combinations of 4 input rasters and corresponding lookup table (as obtained by function PrepareGlobalHRUraster)
	   DEMraster (IN)  - raster containing elevation values (DEM)
	   CatchmentelevationTable (OUT) - table containing average elevation for eachcatchment
	"""
	print("Calculating average terrain elevation for each catchment")
	print("Global HRU raster:"+str(CatchmenRaster))
	print("DEM raster:"+str(DEMraster))
	stat = GDAL_helper.rasterZonalStat(CatchmenRaster,DEMraster,calcMean=True,calcStd=False)
	del stat["std"]
	#stat=pnd.DataFrame(stat,index=None)
	stat.rename(columns = {"mean":"elevation"}, inplace = False)
	PG_helper.DropTable(CatchmentelevationTable[1],CatchmentelevationTable[0])
	engine = settings.pg_engine()
	stat.to_sql("{0}".format(CatchmentelevationTable[1]),con=engine,schema='{0}'.format(CatchmentelevationTable[0]),index=False )
	engine=None
	print("Average catchment elevation transferred to table:"+str(CatchmentelevationTable))

def prepareHRUs(actionlist):
	"""
	 function runs all HRU delineation actions in a sequence
	 raster filenames are taken from corresponding variables in settings.py file	
	 actionlist (IN) is list of strings corresponding to actions
	 LANDUSE - prepareLUraster	
	 SOIL - prepareSoilraster
	 SLOPECLASSES -reclassifySlope
	 CATCHMENTID - prepareCatchmentIDRaster
	 GLOBALHRUS - PrepareGlobalHRUraster, calculateHRUslope, calculateCatchmentelevation
	 FILTEREDHRUS	 - PrepareFilteredHRUraster
	 DRAINAGE - drainage.prepareDrainageraster	
	"""	
	alist=[action.upper() for action in actionlist]
	if 'LANDUSE' in alist:
		prepareLUraster(settings.LandUse.Raster,settings.LandUse.TableShapes,
				  settings.LandUse.LUvsSWATTable,settings.SlopeFile,
				  DataFileShape=getattr(settings.LandUse,"DataFileShape",None),
				  DataFileLOOKUP=getattr(settings.LandUse,"DataFileLOOKUP",None))
	if 'LUGROUPS' in alist:
		prepareLUGroupsraster()
	if 'SOIL' in alist:
		if hasattr(settings,"Soil"):
			prepareSoilraster(settings.Soil.Raster,
					 settings.Soil.TableShapes,
					 settings.Soil.SoilvsSWATTable,
					 settings.SlopeFile,
					 settings.Soil.DataFile, settings.Soil.DataFileLOOKUP)
		else:
			prepareSoilraster(settings.SoilRasterFile,settings.SoilFile,settings.SoilvsSWATTable,settings.SlopeFile)
	if 'SLOPECLASSES' in alist:
		reclassifySlope(settings.SlopeFile, settings.slopeClassRaster, settings.SlopeClasses)
	if 'CATCHMENTID' in alist:
		prepareCatchmentIDRaster(settings.CatchmentIDRaster,settings.CatchmentFile,settings.SlopeFile)
	if 'GLOBALHRUS' in alist:
		PrepareGlobalHRUraster(settings.CatchmentIDRaster,settings.slopeClassRaster,settings.LandUse.Raster,settings.SoilRasterFile,settings.globalHRUraster)
		prepareHRURasterID_lookupTable()
		calculateHRUslope(settings.globalHRUraster,settings.SlopeFile,settings.HRUslopeTable)
		#calculateHRUelevation(settings.globalHRUraster,settings.DEMFile,settings.HRUelevationTable)
		calculateCatchmentelevation(settings.CatchmentIDRaster,settings.DEMFile,settings.CatchmentelevationTable)
	if 'DRAINAGE_RASTER' in alist:
		drainage.prepareDrainageraster(settings.Drainage.TableShapes,settings.Drainage.raster, 
								 settings.Drainage.DataFileName if hasattr(settings.Drainage,"DataFileName") else None)
	if 'HRU_DRAINAGE' in alist:
		drainage.prepareHRUdrainage(settings.globalHRUraster,settings.Drainage.raster,settings.Drainage.HRUDRAINAGE_TABLE)


