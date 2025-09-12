# -*- coding: utf-8 -*-
"""
Created on Thu Mar 27 11:57:18 2014
routines for applying drainage
@author: Juris
"""
import os,csv
import settings
import numpy as np
import GDAL_helper
import PG_helper

def prepareDrainageraster(drainageFC,drainageraster, DataFileName=None):
	"""
	   function prepares drainage raster containing drainage type ('D' - drainage, 'G' - ditches, 'N' -none)
	   drainage input is from melioration database			
	   drainageFC (IN) - polygon feature class containing drainage types
	   drainageraster (OUT) - drainage raster
	"""
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {drainageFC}")
		PG_helper.copyData2Database(drainageFC[0],drainageFC[1],DataFileName[0],DataFileName[1],geometryType="MultiPolygon")
	print("Preparing melioration/drainage data raster from {0}".format(drainageFC))
	dfv = settings.Drainage
	shapeTable=dfv.TABLENAME_DRAINAGE_ID_SHAPES
	raster_ID_field=dfv.FIELDNAME_RASTER_ID
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL=dfv.TABLENAME_RASTER_DRAINAGE_ID_LOOKUP,
		result_shape_TBL=shapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field=settings.Drainage.FIELDNAME_TYPE,
		shapeTBL_schema=drainageFC[0],
		shapeTBL=drainageFC[1],
		geom_col="shape",res_geom_col="shape")
	print("Drainage to SWAT:DrainageIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(settings.SlopeFile, drainageraster,shapeDS, shapeTable, raster_ID_field)
	PG_helper.DropTable(shapeTable)
	print("Drainage raster {0} prepared".format(drainageraster))
	if DataFileName is not None:
		print(f"Remove table {drainageFC}")
		PG_helper.DropTable(drainageFC[0],drainageFC[1])

def prepareHRUdrainage(globalHRUraster,drainageraster,HRUdrainagetable):
	"""
	   function prepares table of drained cell count per each of the HRUs
	   globalHRUraster (IN) - raster that contain unique combinations of 4 input rasters and corresponding lookup table (as obtained by function PrepareGlobalHRUraster)
	   drainageraster (IN) - drainage raster
	   HRUdrainagetable (OUT) - table to store drainage data for each HRU
	"""
	print("Preparing HRU drainage data")
	engine = settings.pg_engine()
	field_count = PG_helper.getMaxValue(settings.Drainage.FIELDNAME_RASTER_ID,
									settings.Drainage.TABLENAME_RASTER_DRAINAGE_ID_LOOKUP,
									settings.Drainage.TableShapes[0],engine) + 1
	stat = GDAL_helper.tabulateArea(globalHRUraster,drainageraster,field_count)
	PG_helper.DropTable(HRUdrainagetable[1],HRUdrainagetable[0],engine)
	stat.to_sql("{0}".format(HRUdrainagetable[1]),con=engine,schema='{0}'.format(HRUdrainagetable[0]),index=False)
	engine=None
	print("HRU drainage data prepared in {0}".format(HRUdrainagetable))

def readDrainage(self,HRUdrainagetable): 
	"""
	 read drainage data from HRUdrainagetable and assign to self.HRUs (self is of type catchments.TProject)
	 this is the method of catchments.TProject	
	"""
	import time
	t1=time.time()
	print("Reading drainage...")
	engine = settings.pg_engine()
	cellArea = settings.RasterCellSize.dx*settings.RasterCellSize.dy
	ridf= settings.Drainage.FIELDNAME_RASTER_ID
	incaidlist = list(self.catchments.keys())
	if len(incaidlist)<200:
		incaidlist = "WHERE p2.{1} in ({0})".format( ",".join(map(str,incaidlist)),"catchmentid" )
	else:
		incaidlist=""
	sl_count = np.max([sc[2] for sc in settings.SlopeClasses])+1
	lu_count = PG_helper.getMaxValue("raster_id","landuse_swat_raster_lookup","landuse",engine)+1
	so_count = PG_helper.getMaxValue("raster_id","soil_swat_raster_lookup","soil",engine)+1
	
	SQLtxt="""WITH tbl1 as (SELECT *,div({ridf},{so_lu_sl}) as ca_rid FROM {TBL})
		SELECT p1.*,p2.catchmentid as catchmentid FROM tbl1 as p1 LEFT OUTER JOIN {calookupTBL} as p2 
		ON (p1.ca_rid=p2.raster_id) {inlist};""".format(
			TBL=PG_helper.getCompleteTableName(settings.Drainage.HRUDRAINAGE_TABLE),
			calookupTBL=PG_helper.getCompleteTableName((settings.CatchmentFile[0],
											   settings.CatchmentFileVars["TABLENAME_RASTER_SWAT_ID_LOOKUP"])),
			so_lu_sl = so_count*lu_count*sl_count,
			inlist = incaidlist,ridf=ridf
		)
	#print(SQLtxt)
	df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)

	#print('df 1', len(df))
	SQLtxt="SELECT * FROM {TBL};".format(TBL=PG_helper.getCompleteTableName(
				(settings.Drainage.TableShapes[0],
				 settings.Drainage.TABLENAME_RASTER_DRAINAGE_ID_LOOKUP)))
	#print(SQLtxt)
	loo_df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)
	loo_df = dict(zip(np.array(loo_df[settings.Drainage.FIELDNAME_TYPE.lower()]),np.array(loo_df[ridf])))
	drainedarea=np.array(df[str(loo_df[settings.Drainage.MELIORATION_ALLOWED_TYPES[0]])])
	for i in range(1,len(settings.Drainage.MELIORATION_ALLOWED_TYPES)):
		drainedarea += np.array(df[str(loo_df[settings.Drainage.MELIORATION_ALLOWED_TYPES[i]])])
	df['drainedarea'] = cellArea*drainedarea
	#df[ridf] = np.array(df[ridf]).astype(np.int32)
	df.sort_values(by=ridf,inplace=True)
	hruids = np.array(df[ridf])
	drainedareas = np.array(df['drainedarea'])
	for hruid, drainedarea in zip(hruids, drainedareas):
	#for idx, row in df.iterrows():
	#	hruid = int(row[ridf])
    #	drainedarea = row['drainedarea']
		hruObj = self.HRUs.get(hruid)
		if hruObj is not None:
			hruObj.drainedfraction = drainedarea/hruObj.area
	print('TTE:', time.time()-t1)