# -*- coding: utf-8 -*-
"""
Created on Mon May 26 14:29:40 2014

@author: Juris
"""
import os
import shutil
import settings
import observations
import pointsource_utils
import tableofcolumn
import datetime

import PG_helper
import geopandas as gpnd
import pandas as pnd
import numpy as np

def pointSourcesbyCatchments_manual(PS_catchment_table=None):
	if PS_catchment_table is None:
		PS_catchment_table = settings.PS_catchment_table
	engine = settings.pg_engine()
	fn = getattr(settings,"PS_ATTACHMENT_MANUAL",None)
	if (fn is not None) and (os.path.exists(fn)):
		df = pnd.read_csv(settings.PS_ATTACHMENT_MANUAL,sep="\t")
		for r in df.itertuples():
			PG_helper.executeSQL(
				"UPDATE {resTBL} SET catchmentid = {cmentid} WHERE psid={psid};".format(
					resTBL=PG_helper.getCompleteTableName(PS_catchment_table),
					cmentid=r.catchment_id,
					psid=r.point_source_id), engine)
	engine = None
	print(f"Updating point source attachment to catchment {PS_catchment_table} Ok")

def pointSourcesbyCatchments(PS_station_file=None,PS_catchment_table=None):
	"""
	function reads prepared monthly pointsource data and assign them to catchments
	"""
	if PS_station_file is None:
		PS_station_file = os.path.splitext(settings.PS_MONTHLY_FILE)[0]+'.sta'
	else:
		PS_station_file = os.path.splitext(PS_station_file)[0]+'.sta'

	if PS_catchment_table is None:
		PS_catchment_table = settings.PS_catchment_table

	print(f"Preparing point source feature class in {PS_catchment_table}")
	psdata=observations.TObservationData()
	psdata.ReadStations(PS_station_file)
	
	#from shapely.geometry import Point
	#d = {'col1': ['name1', 'name2'], 'geometry': [Point(1,2), Point(2,1)]}
	catchIDField=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()
	x,y = [],[]
	ids,names=[],[]
	d={settings.Field_PS_ID.lower():ids,settings.Field_PS_Name.lower():names}
	for sta in psdata.stations.values():
		ids.append(sta.id)
		names.append(sta.name)
		x.append(sta.x)
		y.append(sta.y)
	d['shape'] = gpnd.points_from_xy(x, y)
	gdf = gpnd.GeoDataFrame(d,crs=f"EPSG:{settings.CoordSyst.DefaultProj}",geometry="shape")
	gdf[catchIDField]=-1
	engine = settings.pg_engine()
	PG_helper.create_Schema(PS_catchment_table[0],engine)
	gdf.to_postgis(PS_catchment_table[1].lower(),
				engine,schema=PS_catchment_table[0],if_exists='replace')
	SQLtxt ="""
	UPDATE {resTBL} SET ({catchIDField}) = (SELECT {catchIDField} FROM
	( SELECT p1.{psidField},p2.{catchIDField} 
		FROM {resTBL} as p1 LEFT OUTER JOIN {catchTBL} as p2 ON (ST_Within(p1.shape,p2.shape) )
		) as jt
	WHERE {resTBL}.{psidField}=jt.{psidField});
	""".format(
		resTBL=PG_helper.getCompleteTableName(PS_catchment_table),
		catchTBL=PG_helper.getCompleteTableName(settings.CatchmentFile),
		psidField=settings.Field_PS_ID.lower(),
		catchIDField=catchIDField
		)
	PG_helper.executeSQL(SQLtxt,engine)
	engine = None
	print(f"Preparing point source feature class in {PS_catchment_table} Ok")

	pointSourcesbyCatchments_manual(PS_catchment_table)

	#gdbtools.CreateFeatureClass(settings.PS_catchment_table, "POINT", settings.defcoordSystTxt)
	#gdbtools.CreateDataWorkspace(settings.PS_catchment_table)
	#if not gdbtools.FieldExist(settings.PS_catchment_table,settings.Field_PS_ID):
	#	arcpy.AddField_management(in_table=settings.PS_catchment_table,field_name=settings.Field_PS_ID,field_type="LONG")
	#if not gdbtools.FieldExist(settings.PS_catchment_table,settings.Field_PS_Name):
	#	arcpy.AddField_management(in_table=settings.PS_catchment_table,field_name=settings.Field_PS_Name,field_type="TEXT")
	#if not gdbtools.FieldExist(settings.PS_catchment_table,settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]):
	#	arcpy.AddField_management(in_table=settings.PS_catchment_table,field_name=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],field_type="LONG")

	#arcpy.DeleteRows_management(settings.PS_catchment_table)
	#rows=arcpy.InsertCursor(settings.PS_catchment_table)
	#for sta in psdata.stations.values():
	#	row = rows.newRow() 
	#	row.setValue(settings.Field_PS_ID,sta.id)
	#	row.setValue(settings.Field_PS_Name,sta.name)
	#	pnt = arcpy.Point()
	#	pnt.X = sta.x
	#	pnt.Y = sta.y
	#	row.Shape=pnt
	#	rows.insertRow(row)
	#del psdata
	
	#tempFC="in_memory/spjoin"	
	### spatial join ->pointsources within catchments
	#arcpy.SpatialJoin_analysis(target_features=settings.PS_catchment_table,
	#						   join_features=settings.CatchmentFile,
	#						   out_feature_class=tempFC,
	#							match_option="WITHIN")
	##								field_mapping=fms)
	#arcpy.MakeFeatureLayer_management (settings.PS_catchment_table, "PSlayer")
	#arcpy.AddJoin_management("PSlayer",settings.Field_PS_ID,tempFC,settings.Field_PS_ID,"KEEP_ALL")
	#bn1=arcpy.Describe("PSlayer").basename
	#bn2=arcpy.Describe(tempFC).basename
	#arcpy.CalculateField_management("PSlayer",
 #                                   bn1+"."+settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
 #                                   "!"+bn2+"."+settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]+"_1"+"!",
 #                                   "PYTHON_9.3", "#")	
	#arcpy.Delete_management(tempFC)

def yearlypointSourcesbyCatchments():
	"""
	function reads yearly pointsource data rows and assign them to catchments
	"""
	DataFileName= getattr(settings,"DataFilePSyearly", None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.PS_YEARLY}")
		PG_helper.copyData2Database(settings.PS_YEARLY[0],settings.PS_YEARLY[1],DataFileName[0],DataFileName[1])
	print(f"Preparing yearly point source catchmentIDs in {settings.PS_YEARLY_CATCHMENT_TABLE}")
	engine = settings.pg_engine()
	#"SELECT AddGeometryColumn ({settings.PS_YEARLY_CATCHMENT_TABLE[0]},{settings.PS_YEARLY_CATCHMENT_TABLE[1].lower()},'geom',{settings.CoordSyst.DefaultProj},'POINT',2);"
	#"ALTER TABLE {table_name} ADD COLUMN catchIDField integer NOT NULL DEFAULT -1;"
	SQLtxt = 'SELECT * FROM "{0}".{1};'.format(*settings.PS_YEARLY)
	df = PG_helper.readSqlAsTable(SQLtxt,engine)
	df['shape'] = gpnd.points_from_xy(np.array(df['x']), np.array(df['y']))
	catchIDField=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()
	df[catchIDField]=-1
	gdf = gpnd.GeoDataFrame(df,crs=f"EPSG:{settings.CoordSyst.DefaultProj}",geometry="shape")
	gdf.to_postgis(settings.PS_YEARLY_CATCHMENT_TABLE[1].lower(),
				engine,schema=settings.PS_YEARLY_CATCHMENT_TABLE[0],if_exists='replace')
	SQLtxt ="""
	UPDATE {resTBL} SET ({catchIDField}) = (SELECT {catchIDField} FROM
	( SELECT p1.{psidField},p2.{catchIDField} 
		FROM {resTBL} as p1 LEFT OUTER JOIN {catchTBL} as p2 ON (ST_Within(p1.shape,p2.shape) )
		) as jt
	WHERE {resTBL}.{psidField}=jt.{psidField});
	""".format(
		resTBL=PG_helper.getCompleteTableName(settings.PS_YEARLY_CATCHMENT_TABLE),
		catchTBL=PG_helper.getCompleteTableName(settings.CatchmentFile),
		psidField=settings.PS_YEARLY_FIELDS["FN_ID"],
		catchIDField=catchIDField
		)
	PG_helper.executeSQL(SQLtxt,engine)

	if DataFileName is not None:
		print(f"Delete table {settings.PS_YEARLY}")
		PG_helper.DropTable(settings.PS_YEARLY,engine=engine)
	engine = None
	print(f"Preparing yearly point source catchmentIDs in {settings.PS_YEARLY_CATCHMENT_TABLE} OK")


def ReadPointSourceIDs(self, PS_catchment_table=None):
	"""
	function reads pointsource IDs to the TCatchment objects
	this is a method of catchments.TProject
	"""
	if PS_catchment_table is None:
		PS_catchment_table = settings.PS_catchment_table
	print(f"Reading point source IDs for catchments from {PS_catchment_table}")
	for cment in self.catchments.values():
		cment.pointSources=[]
	engine = settings.pg_engine()
	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(PS_catchment_table),
		fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				settings.Field_PS_ID]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			cid,ps = row
			c = self.catchments.get(cid)
			if c is not None:
				c.pointSources.append(ps)
	engine = None

	#if arcpy.Exists(settings.PS_catchment_table):
	#	rows=arcpy.SearchCursor(settings.PS_catchment_table)
	#	for row in rows:
	#		cid=row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
	#		if cid!=None and cid in self.catchments:
	#			self.catchments[cid].pointSources.append(row.getValue(settings.Field_PS_ID))
	#	del rows
	#else:
	#	print("WARNING: pointsource/catchment table:", settings.PS_catchment_table, " does not exist!")

## dictionary of substances
## key - substance id in intermediate PS txt file
## value - [ArcSWATid,multiplier] - Arcswatid - id of substance in timeseries table, multiplier- multiplier from units of intermediate  file to SWAT
psSubstances={
"Discharge":[37,1.0],  ## flow - m^3/day
"SS":[39,1e-6], ## suspended sediment - g/day=>tonne/day
"BOD7":[53,1e-3], ## BOD7 - g/day=>kg/day
"NO3":[45,1e-3], ## N-NO3 - g/day=>kg/day
"NO2":[49,1e-3], ## N-NO2 - g/day=>kg/day
"NH4":[47,1e-3], ## N-NH4 - g/day=>kg/day
"NORG":[41,1e-3], ## N-NOrg - g/day=>kg/day
"PO4":[51,1e-3], ## P-PO4 - g/day=>kg/day
"PORG":[43,1e-3] ## P-POrg - g/day=>kg/day
}
## list of substances as defined in raw pointsource data files
pointsource_rawsubstances=["SS","BOD7","NO3","NO2","NH4","NTOT","PO4","PTOT"]

def yearly_loadings_catchment(catchmentID,engine=None):
	loadings = {}
	l_engine = settings.pg_engine() if engine is None else engine
	with l_engine.connect() as con:
		## prepare sql statement that select all pointsources in catchment with ID=catchmentID
		## grouped by corodinates, year, name of poitnsource, type of pointsource and discharge
		## the rows of this query represent one event of  substances loading to waterbodies
		## discharge in 1000 m^3/year to m^3/day
		tbl = PG_helper.getCompleteTableName(settings.PS_YEARLY_CATCHMENT_TABLE)
		sql = """CREATE or replace FUNCTION iIF(
		condition boolean,  true_result anyelement,  false_result anyelement ) RETURNS anyelement AS $f$
		SELECT CASE WHEN condition THEN true_result ELSE false_result END $f$  LANGUAGE SQL IMMUTABLE;"""
		sql=sql+"select {0[FN_X]}, {0[FN_Y]}, {0[FN_YEAR]}, {0[FN_NAME]}, {0[FN_TYPE]}, {1}.{0[FN_FLOW]} * 1000.0/365.2422 as Discharge ".format(settings.PS_YEARLY_FIELDS, tbl)
		for subs in pointsource_rawsubstances:
			## substance mass flow in g/day = discharge (in 1000 m^3/day) * concentration (in mg/l) *1000/365.2422
			sql += ", " + "IIf(Sum(IIf({0[FN_SUBSTANCE]}='{1}',1::double precision,0::double precision))>0,Sum(IIf({0[FN_SUBSTANCE]}='{1}',{0[FN_VALUE]},0::double precision))/Sum(IIf({0[FN_SUBSTANCE]}='{1}',1::double precision,0::double precision)),Null)*{2}.{0[FN_FLOW]}*1000/365.2422 AS {1}".format(settings.PS_YEARLY_FIELDS, subs, tbl)
		sql += " FROM {0} where {1}={2} ".format(tbl, settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"], catchmentID)
		sql += " GROUP BY {0[FN_X]}, {0[FN_Y]}, {0[FN_YEAR]}, {0[FN_NAME]}, {0[FN_TYPE]}, {1}.{0[FN_FLOW]} ".format(settings.PS_YEARLY_FIELDS, tbl)
		sql += " ORDER BY {0[FN_X]}, {0[FN_Y]}, {0[FN_NAME]}, {0[FN_YEAR]}; ".format(settings.PS_YEARLY_FIELDS)
		#print(sql)
		#sql = """SELECT {0[FN_X]}, {0[FN_Y]}, {0[FN_YEAR]}, {0[FN_NAME]}, {0[FN_TYPE]}, 
		#AVG({0[FN_FLOW]})* 1000.0/365.2422 as Discharge,{0[FN_SUBSTANCE]}, 
		#AVG({0[FN_VALUE]}*{0[FN_FLOW]})*1000/365.2422 as {0[FN_SUBSTANCE]} 
		#FROM {1} where {2}={3} GROUP BY 
		#{0[FN_X]}, {0[FN_Y]}, {0[FN_NAME]}, {0[FN_YEAR]}, {0[FN_TYPE]}, {0[FN_FLOW]},{0[FN_SUBSTANCE]}
		#ORDER BY {0[FN_X]}, {0[FN_Y]}, {0[FN_NAME]}, {0[FN_YEAR]};""".format(
		#	settings.PS_YEARLY_FIELDS, tbl,
		#	settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"], catchmentID)
		#print(sql)
		rs = con.execute(sql)
		for rowo in rs:
			#row = rowo._asdict()
			row = {k.upper(): v for k, v in rowo.items()}
			pointsource_utils.FillEmptyVals_row(NamesValsDict=row, STCName=settings.PS_YEARLY_FIELDS["FN_TYPE"].upper())
			pointsource_utils.calculate_organic_nutrients(NamesValsDict=row)
			loadings_year = loadings.get(row[settings.PS_YEARLY_FIELDS["FN_YEAR"].upper()])
			if loadings_year == None:
				loadings_year = {}
				for subs in psSubstances:
					loadings_year[subs] = 0.0
				loadings[row[settings.PS_YEARLY_FIELDS["FN_YEAR"].upper()]] = loadings_year
			for subs in psSubstances:
				v = row.get(subs.upper())
				v = v if v != None else 0.0
				loadings_year[subs] += v 
	if engine is None:
		l_engine = None
	return loadings

# def updateMonthlyPointSources(self):
# 	"""
# 	this is function of mdbSetup.Tmdbsetup that updates monthly pointsources for one setup
# 	"""
# 	print("Updating point sources")
# 	startTSID=37
# 	endTSID=72
# 	psobs=self.watershed.project.pointsources
# 	## prepare yearly "small" poitnsource loadings for each catchment	
	
# 	# delete all pointsource entries from timeseries table
# 	self.MDBconnection.RunSQL("delete from timeseries where tstypeid>=37 and tstypeid<=71",commit=True)
# 	## start and end years of simulation
# 	startyear = settings.SimulationPeriod["IYR"]
# 	yearcount = settings.SimulationPeriod["NBYR"]
# 	# substance types 37,39,41,43,45,47,49,51,53,55,57,59,61,63, 65, 67, 69, 71 as defined in TSType table in mdb file for monthly records	
# 	engine = settings.pg_engine()
# 	for cment in self.watershed.catchments:
# 		yearly_loadings = yearly_loadings_catchment(cment.id,engine)
# 		if len(cment.pointSources)>0 or yearly_loadings != {}:

# 			# fill timeseries entries for every pointsource substance with zeros for every month of simulation, 
# 			loadings={}	
# 			for yy in range(startyear,startyear+yearcount):
# 				for mm in range(1,13):
# 					loadings[(yy,mm)]={}
# 					for i in range(startTSID,endTSID,2):
# 						loadings[(yy,mm)][i]=0.0

# 			if len(cment.pointSources)>0:
# 				## make sum of all monthly pointsource contributions to catchment
# 				print("Catchment {0}:{1} has {2} pointsource entries".format(cment.id,cment.localsubbasinnr,len(cment.pointSources)))
# 				sta=psobs.stations[cment.pointSources[0]].Copy()
# 				print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[0]]))
# 				for i in range(1,len(cment.pointSources)):
# 					sta.obsOpSum(psobs.stations[cment.pointSources[i]])
# 					print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[i]]))
# 				## fill timeseries with existing monthly data
# 				for dt,obs in sta.observations.items():
# 					#print dt,obs,psobs.stations[cment.pointSources[0]].observations[dt]
# 					ym=(dt.year,dt.month)
# 					if ym in loadings:
# 						for subs, sid in psSubstances.items(): ## for each substance
# 							if subs in obs:
# 								v = obs[subs]
# 								if v != None:
# 									v *= sid[1]
# 									loadings[ym][sid[0]]+=v
# 			## add yearly "small" pointsources to loadings in the actual years of measurements
# 			if 	yearly_loadings != {}:
# 				print("Catchment {0}: apply yearly data of small pointsources".format(cment.id))
# 				for year, load in yearly_loadings.items(): ## for each year in yearly_loadings
# 					for month in range(1,13):
# 						ym = (year, month)
# 						if ym in loadings:
# 							for subs, sid in psSubstances.items(): ## for each substance
# 								if subs in load:
# 									v = load[subs]
# 									if v != None:
# 										v *= sid[1]
# 										loadings[ym][sid[0]]+=v
								
# 			## transfer pointsource loadings to mdb file table timeseries
# 			#print "LOADINGS"
# 			for yy in range(startyear,startyear+yearcount):
# 				for mm in range(1,13):
# 					ym=(yy,mm)
# 					if ym in loadings:	
# 						#print ym,loadings[ym]
# 						for k,v in loadings[ym].items():
# 							ins1 = "Insert Into timeseries (FeatureID,TSTypeID,TSDateTime,TSValue) values ({3},{0},DateSerial({1},{2},1),{4})".format(k,yy,mm,cment.localsubbasinnr,v)
# 							self.MDBconnection.RunSQL(ins1,commit=False)

# 			# change pointsource type to recmonth (7) for all subbasins in which pointsources are included
# 			row={}
# 			row["TYPE"] = 7
# 			self.RunUpdateSQL('pp',cment.localsubbasinnr,values=row)

# 	engine= None
# 	self.MDBconnection.commit()

def PointSources(project, watershedlist = []):
	"""
	this is function returns dict of pointsources per catchment
	"""
	startTSID=37
	endTSID=72
	pointsources = tableofcolumn.TTable()
	startyear = settings.SimulationPeriod["IYR"]
	yearcount = settings.SimulationPeriod["NBYR"]
	pointsources.addColumn(datatype=tuple, name="Date")
	ymindex={}
	for yy in range(startyear,startyear+yearcount):
		for mm in range(1,13):
			ym=(yy,mm)
			pointsources.addRowList([ym])
			ymindex[ym]=pointsources.RowCount-1
	engine = settings.pg_engine()
	for wshed in project.watersheds.values():
		if watershedlist == [] or wshed.ProjectName() in watershedlist:
			psobs=wshed.project.pointsources
		## prepare yearly "small" poitnsource loadings for each catchment	
		## start and end years of simulation
		# substance types 37,39,41,43,45,47,49,51,53,55,57,59,61,63, 65, 67, 69, 71 as defined in TSType table in mdb file for monthly records	
			for cment in wshed.catchments:
				yearly_loadings = yearly_loadings_catchment(cment.id,engine)
				if len(cment.pointSources)>0 or yearly_loadings != {}:
		
		# fill timeseries entries for every pointsource substance with zeros for every month of simulation, 
					loadings={}	
					for yy in range(startyear,startyear+yearcount):
						for mm in range(1,13):
							loadings[(yy,mm)]={}
							for i in range(startTSID,endTSID,2):
								loadings[(yy,mm)][i]=0.0
		
					if len(cment.pointSources)>0:
		## make sum of all monthly pointsource contributions to catchment
						print("Catchment {0}:{1} has {2} pointsource entries".format(cment.id,cment.localsubbasinnr,len(cment.pointSources)))
						sta=psobs.stations[cment.pointSources[0]].Copy()
						print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[0]]))
						for i in range(1,len(cment.pointSources)):
							sta.obsOpSum(psobs.stations[cment.pointSources[i]])
							print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[i]]))
			## fill timeseries with existing monthly data
						for dt,obs in sta.observations.items():
			#				print dt,obs,psobs.stations[cment.pointSources[0]].observations[dt]
							ym=(dt.year,dt.month)
							if ym in loadings:
								for subs, sid in psSubstances.items(): ## for each substance
									if subs in obs:
										v = obs[subs]
										if v != None:
											v *= sid[1]
											loadings[ym][sid[0]]+=v
		## add yearly "small" pointsources to loadings in the actual years of measurements
					if 	yearly_loadings != {}:
						print("Catchment {0}: apply yearly data of small pointsources".format(cment.id))
						for year, load in yearly_loadings.items(): ## for each year in yearly_loadings
							for month in range(1,13):
								ym = (year, month)
								if ym in loadings:
									for subs, sid in psSubstances.items(): ## for each substance
										if subs in load:
											v = load[subs]
											if v != None:
												v *= sid[1]
												loadings[ym][sid[0]]+=v
										
					for k,v in psSubstances.items():
						col = pointsources.getCol((cment.id, v[0]))
						if col==None:
							col=pointsources.addColumn(datatype=float,name=(cment.id, v[0]))
					for yy in range(startyear,startyear+yearcount):
						for mm in range(1,13):
							ym=(yy,mm)
							index=ymindex.get(ym)
							if index != None:	
								for k,v in loadings[ym].items():
									col = pointsources.getCol((cment.id, k))
									if col!=None:
										col.Data[index]=v
	engine = None
	return pointsources
