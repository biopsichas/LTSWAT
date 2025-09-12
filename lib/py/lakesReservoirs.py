# -*- coding: utf-8 -*-
"""
Created on Mon May 12 14:36:26 2014

@author: Juris
"""
import os
#import arcpy
#import gdbtools
import pandas as pd
import settings
from settings import TCatchmentType_table
import PG_helper
import GDAL_helper

## class for storing catchment lake&reservoir information
class TlakeInfo:
	def __init__(self):
		 self.psa = 0.0 #Area at normal water level (ha)
		 self.esa = 0.0 #Area at highest water levev (ha)
		 self.pvol = 0.0 #Volume at normal water level (10000 m3)
		 self.evol = 0.0 #Volume at highest water level (10000 m3)
		 self.tot_area = 0.0 # Total area of the lake before lake spliting by catchment
		 self.tot_volume = 0.0 # Total volume of the lake before lake spliting by catchment
	def Add(self,other):
		self.psa+=other.psa
		self.esa+=other.esa
		self.pvol+=other.pvol
		self.evol+=other.evol
		self.tot_area = max(other.tot_area,self.tot_area)
		self.tot_volume = max(other.tot_volume,self.tot_volume)
	def Null(self):
		 self.psa = 0.0 #Area at normal water level (ha)
		 self.esa = 0.0 #Area at highest water levev (ha)
		 self.pvol = 0.0 #Volume at normal water level (10000 m3)
		 self.evol = 0.0 #Volume at highest water level (10000 m3)
		 self.tot_area = 0.0
		 self.tot_volume = 0.0

def prepareLakesByCatchments():
	"""
	function prepares lake and reservoir geospatial data by model catchments
	"""
	print("Preparing lake and reservoir data")
	LR = settings.LakesReserv
	DataFileName = getattr(settings.LakesReserv, 'DataFile', None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.LakesReserv.TableShapes}")
		PG_helper.copyData2Database(settings.LakesReserv.TableShapes[0],settings.LakesReserv.TableShapes[1],DataFileName[0],DataFileName[1])
	SQLtxt= """
	DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS
	WITH lakes_by_catch AS (
		SELECT p1.objectid as lakes_reserv_id,{copyFields},p1.shape_area as {totArea}, p2.{catchidfn},
		CASE
		WHEN ST_CoveredBy(p2.shape, p1.shape) 
		THEN p2.shape
		ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape 
	FROM {lakeTBL} AS p1 
		LEFT OUTER JOIN {catchTBL} AS p2 
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) )
	)
	SELECT p1.lakes_reserv_id, p1.{catchidfn}, p1.shape,{copyFields},p1.{totArea},ST_Area(p1.shape) as {fieldArea}, p2.segmentid
	FROM lakes_by_catch AS p1
		LEFT OUTER JOIN {riverSegTBL} AS p2 
		ON ((p1.{catchidfn}=p2.{segidfn}) and ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) );
	--Query returned successfully in 34 secs 77 msec.
		""".format(
		resTBL='"{0}".{1}'.format(settings.lakesreservoirsbycatchments[0],settings.lakesreservoirsbycatchments[1]),
		lakeTBL='"{0}".{1}'.format(LR.TableShapes[0],LR.TableShapes[1]),
		riverSegTBL='"{0}".{1}'.format(settings.RiverSegmentFile[0],settings.RiverSegmentFile[1]),
		catchTBL='"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
		copyFields=",".join([ 'p1.'+i for i in 
			[LR.Field_RES_PSA, LR.Field_RES_ESA, LR.Field_RES_PVOL, LR.Field_RES_EVOL,LR.Field_Depth]]),
		fieldArea=LR.Field_Area,
		totArea = LR.Field_TotArea,
		catchidfn=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
		segidfn=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"]
		)
	PG_helper.executeSQL(SQLtxt)
	#if DataFileName is not None:
	#	print(f"Delete table {settings.LakesReserv.TableShapes}")
	#	PG_helper.DropTable(settings.LakesReserv.TableShapes[0],settings.LakesReserv.TableShapes[1])
	print("Lake and reservoir data prepared")
	
def readLakeReservoirInfo(self, makeReservoirs = True):
	"""
	function read for each of the catchments lake and reservoir info
	this is a function of Tproject object
	makeReservoirs: if True place reservoirs in the catchments else prepare only lakes.
	"""
	print("Reading lake and reservoir info for catchments...")
	engine = settings.pg_engine()
	fcatch_s=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	BZ = settings.BufferZone
	LR = settings.LakesReserv
	sqltxt = """SELECT {fields} FROM {TBL}""".format(
		TBL = PG_helper.getCompleteTableName(settings.lakesreservoirsbycatchments),
		fields=",".join([
			settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
			LR.Field_Area,LR.Field_TotArea,LR.Field_Depth,
			LR.Field_RES_PSA, LR.Field_RES_ESA, LR.Field_RES_PVOL, LR.Field_RES_EVOL])
		)
	if True: #with engine.connect() as con:
		#rs = con.execute(sqltxt)
		rs = PG_helper.readSqlAsTable(sqltxt, engine=engine)
		res_override_file = getattr(LR, "ReservoirOverrides", None)
		if res_override_file is not None:
			rs_override = pd.read_csv(res_override_file, sep='\t')
			rs=pd.concat([rs, rs_override], axis=0)


		for row in rs.itertuples():
			_,cid,sid,polarea,totarea,depth,PSA,ESA,PVOL,EVOL = row
			cment = self.catchments.get(cid)
			sid = None if pd.isnull(sid) else sid
			if cment is not None:
				sid = sid if makeReservoirs else None
				sid = 1 if cment.catchment_type is TCatchmentType_table.hasReservoirOnly else sid
				#cid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])  ## catchmentID
				#if cid in self.catchments:
				#cment=self.catchments[cid]
				#if makeReservoirs:
				#	sid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])  ## segmentID (null for lakes, non null for reservoirs)
				#else:
				#	sid = None
				par = settings.reservoirParams if sid is not None else settings.lakeParams
				## sum area and volume contributions from lakes and reservoirs
				#polarea=row.getValue("Shape_Area")	## polygon area
				#totarea = row.getValue("SHAPE_AR_1") ## total area of reservoir before splitting		
				#depth = row.getValue(settings.reservoirlakeFields["Depth"]) ## average depth of lake/reservoir
				if depth==0.0 or depth is None:
					depth=par["Default_depth"]
				info=TlakeInfo()
				polarea,totarea,PSA,ESA,PVOL,EVOL=(
				float(polarea),
				float(totarea),
				float(PSA) if PSA is not None else 0,
				float(ESA) if ESA is not None else 0,
				float(PVOL) if PVOL is not None else 0,
				float(EVOL) if EVOL is not None else 0)
				info.psa = PSA ## area at normal water level
				info.psa = polarea / 10000 if info.psa==0.0 else info.psa*polarea/totarea ## if not defined assume equal to polygon area (psa in hectares!) else account for reservoir splitting by catchments
				info.esa = ESA ## area at maximal water level
				info.esa = info.psa if info.esa==0.0 else info.esa*polarea/totarea ## if not defined assume equal to psa
				info.pvol = PVOL/10.0 ## volume at normal water level 10.0 accounts for  input data in 1000 m^3 !!
				info.pvol = info.psa*depth if info.pvol==0.0 else info.pvol*polarea/totarea ## if not defined equal to area*depth (in 10000 m^3=1ha*1m)
				info.evol = EVOL/10.0 ## volume at maximal water level 10.0 accounts for  input data in 1000 m^3 !!
				info.evol = info.pvol + info.psa*par["Default_waterlevel_range"] if info.evol==0.0 else info.evol*polarea/totarea
				info.tot_area = totarea / 10000 
				info.tot_volume = info.tot_area*depth
				#print( cid,sid,polarea,totarea,info.psa)
				if sid is not None:
					cment.reservoirs.Add(info)
				else:
					cment.lakes.Add(info)
	print("lake and reservoir info for catchments OK")
	#for cment in self.catchments.values():
	#	cment.lakes.Null()
	#	cment.reservoirs.Null()
	#if arcpy.Exists(settings.lakesreservoirsbycatchments):
	#	rows=arcpy.SearchCursor(settings.lakesreservoirsbycatchments)
	#	for row in rows:
	#		cid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])  ## catchmentID
	#		if cid in self.catchments:
	#			cment=self.catchments[cid]
	#			if makeReservoirs:
	#				sid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])  ## segmentID (null for lakes, non null for reservoirs)
	#			else:
	#				sid = None				
	#			par = settings.reservoirParams if sid!=None else settings.lakeParams
	#	## sum area and volume contributions from lakes and reservoirs
	#			polarea=row.getValue("Shape_Area")	## polygon area
	#			totarea = row.getValue("SHAPE_AR_1") ## total area of reservoir before splitting		
	#			depth = row.getValue(settings.reservoirlakeFields["Depth"]) ## average depth of lake/reservoir
	#			if depth==0.0:
	#				depth=par["Default_depth"]
	#			info=TlakeInfo()
	#			info.psa = row.getValue(settings.reservoirlakeFields["RES_PSA"]) ## area at normal water level
	#			info.psa = polarea / 10000 if info.psa==0.0 else info.psa*polarea/totarea ## if not defined assume equal to polygon area (psa in hectares!) else account for reservoir splitting by catchments
	#			info.esa = row.getValue(settings.reservoirlakeFields["RES_ESA"]) ## area at maximal water level
	#			info.esa = info.psa if info.esa==0.0 else info.esa*polarea/totarea ## if not defined assume equal to psa
	#			info.pvol = row.getValue(settings.reservoirlakeFields["RES_PVOL"])/10.0 ## volume at normal water level 10.0 accounts for  input data in 1000 m^3 !!
	#			info.pvol = info.psa*depth if info.pvol==0.0 else info.pvol*polarea/totarea ## if not defined equal to area*depth (in 10000 m^3=1ha*1m)
	#			info.evol = row.getValue(settings.reservoirlakeFields["RES_EVOL"])/10.0 ## volume at maximal water level 10.0 accounts for  input data in 1000 m^3 !!
	#			info.evol = info.pvol + info.psa*par["Default_waterlevel_range"] if info.evol==0.0 else info.evol*polarea/totarea
	#			#print cid,sid,polarea,totarea,info.psa
	#			if sid!=None:
	#				cment.reservoirs.Add(info)
	#			else:
	#				cment.lakes.Add(info)
	#	del rows	
	#else:
	#	print("WARNING lake&reservoir file ",settings.lakesreservoirsbycatchments," does not exist!")

def updateReservoirs(self):
	"""
		updates reservoir information in res table
		it s function of TmdbSetup
	"""
	print("Updating reservoir parameters")
	row={}
	b=False
	minimal_outlow_modulus = settings.reservoirParams.get("Minimal_outflow")
	active_depth = settings.reservoirParams.get("Active_depth")
	ddays = settings.reservoirParams.get("Drying_days", 60)
	dfraction = settings.reservoirParams.get("Dry_fraction", 0.33)
	
	for cment in self.watershed.catchments:
		if cment.hasReservoir():
			print("Catchment {0}:{1} has reservoir(s)".format(cment.localsubbasinnr, cment.id))
## applying depth limit for mixing given in settings
			if minimal_outlow_modulus != None and minimal_outlow_modulus>0.0:
				oflow = minimal_outlow_modulus*cment.totalarea/1000/86400.0
			else:
				oflow = 0.0

## active volume of reservoir
			volmult = 1.0
			depth = 0.0
			if cment.reservoirs.psa>0.0 and active_depth != None:
				depth = cment.reservoirs.pvol / cment.reservoirs.psa
				if depth>active_depth:
					volmult =active_depth/depth 
					vnew = cment.reservoirs.pvol*volmult
					vmin = ddays / (1-dfraction+0.00001) * oflow /1e4 * 86400.0
					if vnew < vmin and cment.reservoirs.pvol>0.0:
						volmult = min(1.0, vmin/cment.reservoirs.pvol)
			maxoflow = cment.reservoirs.pvol*volmult*1e4*(1-dfraction)/ ddays / 86400.0
			print("CID:",cment.id,"V_INI:",cment.reservoirs.pvol,"D_INI",depth,"OFLOW:",oflow,"MAXOFLOW:",maxoflow,"V_MODIFIED:",cment.reservoirs.pvol*volmult, "RATIO:",volmult)
					
			row["RES_PSA"] = cment.reservoirs.psa
			row["RES_ESA"] = cment.reservoirs.esa
			row["RES_PVOL"] = cment.reservoirs.pvol*volmult
			row["RES_EVOL"] = cment.reservoirs.evol*volmult
			row["RES_VOL"] = cment.reservoirs.pvol*volmult ## initial reservoir volume
			# average daily release rate (RES_RR) m^3/s, active volume of reservoir (evol-pvol) per settings.reservoirReleasetime days
			row["RES_RR"] = (cment.reservoirs.evol*volmult-cment.reservoirs.pvol*volmult)*10000.0/(settings.reservoirReleasetime*86400.0) 
			if minimal_outlow_modulus != None and minimal_outlow_modulus>0.0:
				for i in range(1,13):
## setting of minimal outflow of reservoirs equal to minimal_outlow_modulus times drainage area of catchment where reservoir is located
## 	minimal_outlow_modulus in mm/day is defined in settings.reservoirParams["Minimal_outflow"]			
## to switch off the setting assign	settings.reservoirParams["Minimal_outflow"] equal to 0.0			
					row["OFLOWMN"+str(i)] = min(oflow, maxoflow)
			
			self.RunUpdateSQL(tablename='res',SUBBASIN=cment.localsubbasinnr,values=row)
			b = True
	if b:		
		self.MDBconnection.connection.commit()
def updateLakes(self):
	"""
		updates lake&pond information in pnd table
		it s function of TmdbSetup
	"""
	print("Updating lake & pond parameters")
	row={}
	for cment in self.watershed.catchments:
		row["PND_FR"] = cment.lakes.psa *10000.0 / cment.area ## fraction of subbasin area drained into ponds == pond area?
		row["PND_PSA"] = cment.lakes.psa 
		row["PND_ESA"] = cment.lakes.esa
		row["PND_PVOL"] = cment.lakes.pvol
		row["PND_EVOL"] = cment.lakes.evol
		row["PND_VOL"] = cment.lakes.pvol ## initial reservoir volume
		self.RunUpdateSQL(tablename='pnd',SUBBASIN=cment.localsubbasinnr,values=row)
	self.MDBconnection.connection.commit()

def prepare_reservoir_lake_statistics_table(project, outtable):
	"""
	outputs lake and reservoir volumes and areas per catchment and stores then in outttable
	project catchments.Tproject object
	outtable  arcgis table name
	"""
	gdbtools.CreateTable(outtable)
	gdbtools.AddField(outtable, "CATCHMENTID", "LONG")
	gdbtools.AddField(outtable, "RES_PSA", "DOUBLE")
	gdbtools.AddField(outtable, "RES_ESA", "DOUBLE")
	gdbtools.AddField(outtable, "RES_PVOL", "DOUBLE")
	gdbtools.AddField(outtable, "RES_EVOL", "DOUBLE")
	gdbtools.AddField(outtable, "LAK_PSA", "DOUBLE")
	gdbtools.AddField(outtable, "LAK_ESA", "DOUBLE")
	gdbtools.AddField(outtable, "LAK_PVOL", "DOUBLE")
	gdbtools.AddField(outtable, "LAK_EVOL", "DOUBLE")
	arcpy.DeleteRows_management(outtable)	
	rows = arcpy.InsertCursor(outtable)
	for cid, cment in project.catchments.items():
		row = rows.newRow()
		row.CATCHMENTID = cid
		row.RES_PSA = cment.reservoirs.psa * 10000.0
		row.RES_ESA = cment.reservoirs.esa * 10000.0
		row.RES_PVOL = cment.reservoirs.pvol * 10000.0
		row.RES_EVOL = cment.reservoirs.evol * 10000.0
		row.LAK_PSA = cment.lakes.psa * 10000.0
		row.LAK_ESA = cment.lakes.esa * 10000.0
		row.LAK_PVOL = cment.lakes.pvol * 10000.0
		row.LAK_EVOL = cment.lakes.evol * 10000.0
		rows.insertRow(row)
	del rows
		
